import os
import re
import shutil
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Dict, List
from urllib.parse import quote

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from cleaner import process_file, detect_file_type

app = FastAPI(title="DigitalSense - Deep AI & Metadata Purge", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_cache(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".html", ".js", ".css")) or path.startswith("/api/status"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMP_DIR = BASE_DIR / "temp"
TEMP_DIR.mkdir(exist_ok=True)

# In-memory job tracker for async processing (prevents Cloudflare/Render 502 timeouts!)
JOBS: Dict[str, dict] = {}
JOBS_LOCK = threading.Lock()


def sanitize_filename(name: str) -> str:
    base = os.path.basename(name or "media_file")
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip()
    return base or "media_file"


def cleanup_old_sessions():
    """Removes temporary session directories and job states older than 45 minutes."""
    now = time.time()
    try:
        for item in TEMP_DIR.iterdir():
            if item.is_dir() and (now - item.stat().st_mtime > 2700):
                shutil.rmtree(item, ignore_errors=True)
    except Exception:
        pass

    with JOBS_LOCK:
        expired = [jid for jid, j in JOBS.items() if now - j.get("created_at", now) > 2700]
        for jid in expired:
            JOBS.pop(jid, None)


def _run_cleaning_job(job_id: str, saved_inputs: List[dict], work_dir: Path, anti_ai: bool):
    processed_items = []
    total = len(saved_inputs)

    try:
        for idx, entry in enumerate(saved_inputs, start=1):
            orig_name = entry["orig_name"]
            in_path = Path(entry["in_path"])

            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id]["step"] = f"Cleaning file {idx}/{total}: {orig_name}"
                    JOBS[job_id]["progress"] = int(((idx - 1) / max(total, 1)) * 85) + 10

            ftype = detect_file_type(str(in_path))
            if ftype == "unknown":
                if in_path.exists():
                    in_path.unlink(missing_ok=True)
                continue

            stem = Path(orig_name).stem or f"media_{idx}"
            ext = Path(orig_name).suffix or ".jpg"
            target_ext = ".mp4" if ftype == "video" else ext
            out_path = work_dir / f"{stem}_clean{target_ext}"

            # Avoid collision if multiple files share stem
            counter = 1
            while out_path.exists():
                out_path = work_dir / f"{stem}_clean_{counter}{target_ext}"
                counter += 1

            stats = process_file(str(in_path), str(out_path), anti_ai=anti_ai)
            clean_filename = stats["output_filename"]
            encoded_name = quote(clean_filename)

            processed_items.append({
                "original_name": orig_name,
                "clean_filename": clean_filename,
                "file_type": stats["file_type"],
                "original_size": stats["original_size"],
                "clean_size": stats["clean_size"],
                "anti_ai_applied": stats["anti_ai_applied"],
                "detected_threats_removed": stats["detected_threats_removed"],
                "remaining_threats_count": stats["remaining_threats_count"],
                "metadata_stripped": stats["metadata_stripped"],
                "download_url": f"/api/download/{job_id}/{encoded_name}",
                "preview_url": f"/api/preview/{job_id}/{encoded_name}"
            })

            if in_path.exists():
                in_path.unlink(missing_ok=True)

        if not processed_items:
            shutil.rmtree(work_dir, ignore_errors=True)
            with JOBS_LOCK:
                JOBS[job_id].update({
                    "status": "error",
                    "detail": "Supported photo ya video format nahi mila. Kripya valid photo/video file select karein."
                })
            return

        zip_url = None
        if len(processed_items) > 1:
            with JOBS_LOCK:
                if job_id in JOBS:
                    JOBS[job_id]["step"] = "Creating ZIP archive..."
                    JOBS[job_id]["progress"] = 95

            zip_filename = f"DigitalSense_Cleaned_{job_id}.zip"
            zip_path = work_dir / zip_filename
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as zipf:
                for item in processed_items:
                    file_on_disk = work_dir / item["clean_filename"]
                    if file_on_disk.exists():
                        zipf.write(file_on_disk, arcname=item["clean_filename"])
            zip_url = f"/api/download/{job_id}/{quote(zip_filename)}"

        result_payload = {
            "success": True,
            "session_id": job_id,
            "status": "done",
            "progress": 100,
            "items": processed_items,
            "zip_url": zip_url,
            "total_files": len(processed_items)
        }

        with JOBS_LOCK:
            JOBS[job_id].update(result_payload)

    except Exception as exc:
        shutil.rmtree(work_dir, ignore_errors=True)
        with JOBS_LOCK:
            if job_id in JOBS:
                JOBS[job_id].update({
                    "status": "error",
                    "detail": f"Processing error: {str(exc)}"
                })


@app.get("/health")
def health_check():
    return {"status": "ok", "app": "DigitalSense", "version": "3.0.0"}


@app.post("/api/jobs")
async def start_clean_job(
    files: List[UploadFile] = File(...),
    anti_ai: str = Form("false")
):
    """
    Async job endpoint: streams uploads to disk and immediately starts background cleaning,
    returning job_id in <100ms so Render/Cloudflare NEVER hits 502/504 gateway timeouts!
    """
    cleanup_old_sessions()

    if not files:
        raise HTTPException(status_code=400, detail="Koi file select nahi ki gayi.")

    anti_ai_bool = str(anti_ai).lower() in ("true", "1", "yes", "on")
    job_id = uuid.uuid4().hex[:10]
    work_dir = TEMP_DIR / job_id
    work_dir.mkdir(parents=True, exist_ok=True)

    saved_inputs = []
    try:
        for idx, uploaded_file in enumerate(files):
            orig_name = sanitize_filename(uploaded_file.filename or f"media_{idx}")
            in_path = work_dir / f"raw_{idx}_{orig_name}"
            with open(in_path, "wb") as buffer:
                while True:
                    chunk = await uploaded_file.read(1024 * 1024)
                    if not chunk:
                        break
                    buffer.write(chunk)
            await uploaded_file.close()
            if in_path.exists() and in_path.stat().st_size > 0:
                saved_inputs.append({"orig_name": orig_name, "in_path": str(in_path)})

        if not saved_inputs:
            shutil.rmtree(work_dir, ignore_errors=True)
            raise HTTPException(status_code=400, detail="Khali file mili. Kripya sahi photo ya video select karein.")

        with JOBS_LOCK:
            JOBS[job_id] = {
                "job_id": job_id,
                "status": "processing",
                "progress": 10,
                "step": "Scanning binary headers & C2PA signatures...",
                "created_at": time.time()
            }

        worker = threading.Thread(
            target=_run_cleaning_job,
            args=(job_id, saved_inputs, work_dir, anti_ai_bool),
            daemon=True
        )
        worker.start()

        return JSONResponse({
            "success": True,
            "job_id": job_id,
            "status": "processing"
        })

    except HTTPException:
        raise
    except Exception as exc:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Upload error: {str(exc)}")


@app.get("/api/status/{job_id}")
def get_job_status(job_id: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Session expire ho gaya hai. Kripya file dobara upload karein.")
        data = dict(job)

    if data.get("status") == "error":
        return JSONResponse(status_code=400, content={"success": False, "status": "error", "detail": data.get("detail")})

    return JSONResponse(data)


@app.post("/api/clean")
async def legacy_sync_clean(
    files: List[UploadFile] = File(...),
    anti_ai: str = Form("false")
):
    """
    Synchronous endpoint kept for backward compatibility / direct API calls.
    """
    resp = await start_clean_job(files=files, anti_ai=anti_ai)
    import json
    body = json.loads(resp.body.decode("utf-8"))
    job_id = body["job_id"]

    # Wait until background thread completes
    for _ in range(600):
        with JOBS_LOCK:
            job = dict(JOBS.get(job_id, {}))
        if job.get("status") == "done":
            return JSONResponse(job)
        if job.get("status") == "error":
            raise HTTPException(status_code=400, detail=job.get("detail", "Cleaning failed"))
        import asyncio
        await asyncio.sleep(0.25)

    raise HTTPException(status_code=504, detail="Processing timed out.")


def _safe_resolve(session_id: str, filename: str) -> Path:
    safe_session = re.sub(r"[^a-zA-Z0-9_-]", "", session_id)
    safe_name = os.path.basename(filename)
    file_path = (TEMP_DIR / safe_session / safe_name).resolve()
    if not str(file_path).startswith(str(TEMP_DIR.resolve())) or not file_path.exists():
        raise HTTPException(status_code=404, detail="File expire ho gayi ya nahi mili. Dobara clean karein.")
    return file_path


def _guess_media_type(ext: str) -> str:
    ext = ext.lower()
    mapping = {
        ".mp4": "video/mp4",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".zip": "application/zip"
    }
    return mapping.get(ext, "application/octet-stream")


@app.get("/api/download/{session_id}/{filename}")
def download_file(session_id: str, filename: str):
    file_path = _safe_resolve(session_id, filename)
    ascii_fallback = re.sub(r'[^a-zA-Z0-9._ -]', '_', file_path.name)
    encoded_utf8 = quote(file_path.name)
    headers = {
        "Content-Disposition": f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded_utf8}",
        "Cache-Control": "no-store"
    }
    return FileResponse(
        path=str(file_path),
        media_type=_guess_media_type(file_path.suffix),
        headers=headers
    )


@app.get("/api/preview/{session_id}/{filename}")
def preview_file(session_id: str, filename: str):
    file_path = _safe_resolve(session_id, filename)
    return FileResponse(
        path=str(file_path),
        media_type=_guess_media_type(file_path.suffix),
        headers={"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    )


app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=False)
