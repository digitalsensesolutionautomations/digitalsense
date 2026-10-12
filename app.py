import os
import shutil
import time
import uuid
import zipfile
from pathlib import Path
from typing import List

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from cleaner import process_file, detect_file_type

app = FastAPI(title="DigitalSense - Deep AI & Metadata Purge", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMP_DIR = BASE_DIR / "temp"
TEMP_DIR.mkdir(exist_ok=True)

def cleanup_old_sessions():
    """Removes temporary session directories older than 1 hour."""
    now = time.time()
    try:
        for item in TEMP_DIR.iterdir():
            if item.is_dir() and (now - item.stat().st_mtime > 3600):
                shutil.rmtree(item, ignore_errors=True)
    except Exception:
        pass

@app.get("/health")
def health_check():
    return {"status": "ok", "app": "DigitalSense", "version": "2.0.0"}

@app.post("/api/clean")
async def clean_endpoint(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    anti_ai: bool = Form(False)
):
    background_tasks.add_task(cleanup_old_sessions)

    if not files:
        raise HTTPException(status_code=400, detail="Koi file upload nahi ki gayi.")

    session_id = uuid.uuid4().hex[:10]
    work_dir = TEMP_DIR / session_id
    work_dir.mkdir(parents=True, exist_ok=True)

    processed_items = []

    try:
        for uploaded_file in files:
            orig_name = uploaded_file.filename or "media_file"
            orig_name = os.path.basename(orig_name)
            stem = Path(orig_name).stem or "clean"
            ext = Path(orig_name).suffix or ".bin"

            in_path = work_dir / f"input_{orig_name}"

            # Stream uploaded chunks to disk to preserve memory
            with open(in_path, "wb") as buffer:
                while chunk := await uploaded_file.read(1024 * 1024):
                    buffer.write(chunk)

            # Detect file type
            ftype = detect_file_type(str(in_path))
            if ftype == "unknown":
                continue

            target_ext = ".mp4" if ftype == "video" else ext
            target_out_name = f"{stem}_clean{target_ext}"
            out_path = work_dir / target_out_name

            # Process file
            stats = process_file(str(in_path), str(out_path), anti_ai=anti_ai)
            clean_filename = stats["output_filename"]

            processed_items.append({
                "original_name": orig_name,
                "clean_filename": clean_filename,
                "file_type": stats["file_type"],
                "original_size": stats["original_size"],
                "clean_size": stats["clean_size"],
                "anti_ai_applied": stats["anti_ai_applied"],
                "metadata_stripped": stats["metadata_stripped"],
                "download_url": f"/api/download/{session_id}/{clean_filename}",
                "preview_url": f"/api/preview/{session_id}/{clean_filename}"
            })

            # Clean raw input file immediately to save disk
            if in_path.exists():
                in_path.unlink()

        if not processed_items:
            shutil.rmtree(work_dir, ignore_errors=True)
            raise HTTPException(
                status_code=400, 
                detail="Supported photo ya video format nahi mila. Kripya valid media file upload karein."
            )

        # If multiple files, create ZIP
        zip_url = None
        if len(processed_items) > 1:
            zip_filename = f"DigitalSense_Cleaned_{session_id}.zip"
            zip_path = work_dir / zip_filename
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                for item in processed_items:
                    file_on_disk = work_dir / item["clean_filename"]
                    if file_on_disk.exists():
                        zipf.write(file_on_disk, arcname=item["clean_filename"])
            zip_url = f"/api/download/{session_id}/{zip_filename}"

        return JSONResponse({
            "success": True,
            "session_id": session_id,
            "items": processed_items,
            "zip_url": zip_url,
            "total_files": len(processed_items)
        })

    except HTTPException:
        raise
    except Exception as e:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

@app.get("/api/download/{session_id}/{filename}")
def download_file(session_id: str, filename: str):
    file_path = TEMP_DIR / session_id / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File expire ho gayi ya nahi mili.")

    # Determine media type
    ext = file_path.suffix.lower()
    media_type = "application/octet-stream"
    if ext == ".mp4":
        media_type = "video/mp4"
    elif ext in (".jpg", ".jpeg"):
        media_type = "image/jpeg"
    elif ext == ".png":
        media_type = "image/png"
    elif ext == ".webp":
        media_type = "image/webp"
    elif ext == ".zip":
        media_type = "application/zip"

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )

@app.get("/api/preview/{session_id}/{filename}")
def preview_file(session_id: str, filename: str):
    file_path = TEMP_DIR / session_id / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File expire ho gayi ya nahi mili.")

    ext = file_path.suffix.lower()
    media_type = "video/mp4" if ext == ".mp4" else "image/jpeg"
    return FileResponse(
        path=str(file_path),
        media_type=media_type
    )

# Mount static folder
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)
