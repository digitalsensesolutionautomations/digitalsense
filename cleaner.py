import os
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageOps

# Enable HEIC / HEIF / AVIF support in Pillow
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_SUPPORTED = True
except Exception:
    HEIF_SUPPORTED = False

# Detect ffmpeg path
def get_ffmpeg_path():
    ffmpeg_system = shutil.which("ffmpeg")
    if ffmpeg_system:
        return ffmpeg_system
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    return "ffmpeg"

FFMPEG_BIN = get_ffmpeg_path()

VIDEO_EXTS = {
    ".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", 
    ".3gp", ".flv", ".wmv", ".ts", ".mts", ".m2ts", ".ogv"
}

IMAGE_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", 
    ".avif", ".bmp", ".tiff", ".tif", ".gif", ".ico"
}

def detect_file_type(file_path: str) -> str:
    """
    Detects whether a file is an 'image', 'video', or 'unknown'
    using file extension and header inspection.
    """
    ext = Path(file_path).suffix.lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in IMAGE_EXTS:
        return "image"

    # Inspect magic bytes
    try:
        with open(file_path, "rb") as f:
            header = f.read(32)
        if len(header) >= 3 and header[:3] == b"\xff\xd8\xff":
            return "image" # JPEG
        if len(header) >= 8 and header[:8] == b"\x89PNG\r\n\x1a\n":
            return "image" # PNG
        if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
            return "image" # WEBP
        if len(header) >= 4 and header[:4] == b"GIF8":
            return "image" # GIF
        if len(header) >= 12 and b"ftyp" in header[4:12]:
            # MP4 / MOV / HEIC
            ftyp = header[8:12]
            if ftyp in (b"heic", b"heix", b"hevc", b"mif1", b"msf1"):
                return "image"
            return "video"
        if len(header) >= 4 and header[:4] == b"\x1a\x45\xdf\xa3":
            return "video" # MKV / WEBM
    except Exception:
        pass

    # Try opening as image with Pillow
    try:
        with Image.open(file_path) as img:
            img.verify()
            return "image"
    except Exception:
        pass

    return "unknown"

def clean_image(input_path: str, output_path: str, anti_ai: bool = False) -> str:
    """
    Strips EXIF, XMP, IPTC, MakerNotes, GPS, ICC, and device fingerprints.
    Converts HEIC/HEIF/AVIF to clean universal JPEG for 100% compatibility.
    Preserves correct orientation before stripping metadata.
    """
    with Image.open(input_path) as img:
        # Auto-rotate based on EXIF before removing EXIF
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        orig_format = (img.format or "").upper()
        orig_ext = Path(input_path).suffix.lower()

        # Decide output format
        # If HEIC/HEIF/AVIF/TIFF, convert to universally supported JPEG
        if orig_ext in (".heic", ".heif", ".avif", ".tiff", ".tif", ".bmp") or orig_format in ("HEIF", "TIFF", "BMP"):
            out_format = "JPEG"
            if not output_path.lower().endswith(".jpg") and not output_path.lower().endswith(".jpeg"):
                output_path = str(Path(output_path).with_suffix(".jpg"))
        elif orig_format == "PNG" or orig_ext == ".png":
            out_format = "PNG"
        elif orig_format == "WEBP" or orig_ext == ".webp":
            out_format = "WEBP"
        else:
            out_format = "JPEG"

        # Handle color modes
        if out_format == "JPEG":
            if img.mode in ("RGBA", "LA", "P"):
                # Composite over pure white background
                bg = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img_rgba = img.convert("RGBA")
                    bg.paste(img_rgba, mask=img_rgba.split()[-1])
                else:
                    bg.paste(img, mask=img.split()[-1])
                clean_img = bg
            elif img.mode != "RGB":
                clean_img = img.convert("RGB")
            else:
                clean_img = img.copy()
        else:
            # PNG / WEBP
            if img.mode not in ("RGB", "RGBA"):
                clean_img = img.convert("RGBA" if "A" in img.mode else "RGB")
            else:
                clean_img = img.copy()

        # Anti-AI micro-shift if enabled
        if anti_ai:
            from PIL import ImageEnhance
            # Subtle gamma/brightness dither to disrupt steganographic pixel hashes
            enhancer = ImageEnhance.Brightness(clean_img)
            clean_img = enhancer.enhance(1.001)

        # Save completely fresh without any EXIF, GPS, or vendor chunks
        save_kwargs = {}
        if out_format == "JPEG":
            save_kwargs = {"quality": 96, "optimize": True}
        elif out_format == "PNG":
            save_kwargs = {"optimize": True}
        elif out_format == "WEBP":
            save_kwargs = {"quality": 96, "lossless": False}

        clean_img.save(output_path, format=out_format, **save_kwargs)
        return output_path

def clean_video(input_path: str, output_path: str, anti_ai: bool = False) -> str:
    """
    Cleans metadata from video files using ffmpeg.
    - Drops private Apple/Google gyro and timed location data tracks (-dn -sn).
    - Lossless mode: fast stream copy with bitexact flags and moov faststart.
    - Anti-AI mode: subtle recode with micro-adjustment to disrupt pixel watermarks.
    """
    # Ensure MP4 output container for universal compatibility
    if not output_path.lower().endswith(".mp4"):
        output_path = str(Path(output_path).with_suffix(".mp4"))

    if anti_ai:
        cmd = [
            FFMPEG_BIN,
            "-y",
            "-i", input_path,
            "-map", "0:v:0?",
            "-map", "0:a:0?",
            "-dn",
            "-sn",
            "-map_metadata", "-1",
            "-map_metadata:s:v", "-1",
            "-map_metadata:s:a", "-1",
            "-vf", "eq=brightness=0.001:contrast=1.001",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",
            "-preset", "faster",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            "-fflags", "+bitexact",
            "-flags:v", "+bitexact",
            "-flags:a", "+bitexact",
            output_path
        ]
    else:
        cmd = [
            FFMPEG_BIN,
            "-y",
            "-i", input_path,
            "-map", "0:v:0?",
            "-map", "0:a:0?",
            "-dn",
            "-sn",
            "-map_metadata", "-1",
            "-map_metadata:s:v", "-1",
            "-map_metadata:s:a", "-1",
            "-c:v", "copy",
            "-c:a", "copy",
            "-movflags", "+faststart",
            "-fflags", "+bitexact",
            "-flags:v", "+bitexact",
            "-flags:a", "+bitexact",
            output_path
        ]

    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        # Fallback if stream copy fails (e.g. incompatible audio codec in MP4 container)
        fallback_cmd = [
            FFMPEG_BIN,
            "-y",
            "-i", input_path,
            "-map", "0:v:0?",
            "-map", "0:a:0?",
            "-dn",
            "-sn",
            "-map_metadata", "-1",
            "-map_metadata:s:v", "-1",
            "-map_metadata:s:a", "-1",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "19",
            "-preset", "faster",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            "-fflags", "+bitexact",
            "-flags:v", "+bitexact",
            "-flags:a", "+bitexact",
            output_path
        ]
        fallback_res = subprocess.run(fallback_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if fallback_res.returncode != 0:
            raise RuntimeError(f"FFmpeg failed: {fallback_res.stderr[-400:]}")

    return output_path

def process_file(file_path: str, output_path: str, anti_ai: bool = False) -> dict:
    file_type = detect_file_type(file_path)

    if file_type == "unknown":
        raise ValueError("File format pehchan me nahi aaya. Kripya valid photo ya video upload karein.")

    orig_size = os.path.getsize(file_path)

    if file_type == "video":
        final_output_path = clean_video(file_path, output_path, anti_ai=anti_ai)
    else:
        final_output_path = clean_image(file_path, output_path, anti_ai=anti_ai)

    clean_size = os.path.getsize(final_output_path)

    return {
        "file_type": file_type,
        "original_size": orig_size,
        "clean_size": clean_size,
        "output_path": final_output_path,
        "output_filename": Path(final_output_path).name,
        "anti_ai_applied": anti_ai,
        "metadata_stripped": [
            "EXIF & Camera Hardware Identifiers",
            "GPS Coordinates & Timed Location Tracks",
            "Apple / QuickTime Gyro & Sensor Data",
            "Creation & Modified Date Records",
            "Encoder Signatures (Google, Apple, Adobe)",
            "C2PA / AI Content Credentials Manifests"
        ]
    }
