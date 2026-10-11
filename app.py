import os
import shutil
import uuid
import zipfile
from pathlib import Path
from typing import List

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from cleaner import process_file, VIDEO_EXTENSIONS, IMAGE_EXTENSIONS

app = FastAPI(title="DigitalSense - Deep AI & Metadata Purge", version="1.0.0")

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

def remove_temp_file(path: str):
    try:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
    except Exception:
        pass

@app.get("/health")
def health_check():
    return {"status": "ok", "app": "DigitalSense"}

@app.post("/api/clean")
async def clean_endpoint(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    anti_ai: bool = Form(False)
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    session_id = str(uuid.uuid4())[:8]
    work_dir = TEMP_DIR / session_id
    work_dir.mkdir(parents=True, exist_ok=True)

    processed_files = []
    
    try:
        for uploaded_file in files:
            orig_name = uploaded_file.filename or "unnamed_file"
            ext = Path(orig_name).suffix.lower()
            if ext not in VIDEO_EXTENSIONS and ext not in IMAGE_EXTENSIONS:
                continue

            stem = Path(orig_name).stem
            in_path = work_dir / f"orig_{orig_name}"
            out_filename = f"{stem}_clean{ext}"
            out_path = work_dir / out_filename

            # Save uploaded content
            with open(in_path, "wb") as buffer:
                shutil.copyfileobj(uploaded_file.file, buffer)

            # Process / Clean
            stats = process_file(str(in_path), str(out_path), anti_ai=anti_ai)
            stats["filename"] = out_filename
            stats["original_filename"] = orig_name
            stats["file_path"] = str(out_path)
            processed_files.append(stats)

        if not processed_files:
            shutil.rmtree(work_dir, ignore_errors=True)
            raise HTTPException(status_code=400, detail="No supported image or video files found.")

        # If single file, return direct download link or file
        if len(processed_files) == 1:
            item = processed_files[0]
            # Schedule folder cleanup after 15 minutes or background task
            # We return file with custom headers containing stats
            headers = {
                "X-Original-Size": str(item["original_size"]),
                "X-Clean-Size": str(item["clean_size"]),
                "X-File-Type": item["file_type"],
                "Access-Control-Expose-Headers": "Content-Disposition, X-Original-Size, X-Clean-Size, X-File-Type"
            }
            background_tasks.add_task(remove_temp_file, str(work_dir))
            return FileResponse(
                path=item["file_path"],
                filename=item["filename"],
                headers=headers
            )
        else:
            # Multi-file: package into ZIP
            zip_filename = f"DigitalSense_Cleaned_{session_id}.zip"
            zip_path = work_dir / zip_filename
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                for item in processed_files:
                    zipf.write(item["file_path"], arcname=item["filename"])

            background_tasks.add_task(remove_temp_file, str(work_dir))
            headers = {
                "Access-Control-Expose-Headers": "Content-Disposition"
            }
            return FileResponse(
                path=str(zip_path),
                filename=zip_filename,
                headers=headers
            )

    except Exception as e:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=str(e))

# Mount static folder
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)
