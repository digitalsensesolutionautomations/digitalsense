import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageOps

# Detect ffmpeg path
def get_ffmpeg_path():
    # 1. System PATH
    ffmpeg_system = shutil.which("ffmpeg")
    if ffmpeg_system:
        return ffmpeg_system
    # 2. imageio-ffmpeg bundled binary
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    return "ffmpeg"

FFMPEG_BIN = get_ffmpeg_path()

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".3gp", ".flv", ".wmv", ".m4v"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif"}

def clean_image(input_path: str, output_path: str, anti_ai: bool = False):
    """
    Cleans all metadata (EXIF, XMP, IPTC, MakerNotes, GPS, Color Profiles) from images.
    If anti_ai is enabled, adds an imperceptible pixel micro-shift to disrupt AI fingerprints.
    """
    with Image.open(input_path) as img:
        # Correct orientation before stripping EXIF
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass
        
        # Determine format
        fmt = img.format if img.format else "JPEG"
        if fmt.upper() in ["JPG", "JPEG"]:
            out_format = "JPEG"
        elif fmt.upper() == "PNG":
            out_format = "PNG"
        elif fmt.upper() == "WEBP":
            out_format = "WEBP"
        else:
            out_format = "JPEG"

        # Convert palette/CMYK to RGB/RGBA
        if img.mode in ("RGBA", "LA") and out_format == "JPEG":
            # Flatten transparency to white background for JPEG
            background = Image.new("RGB", img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1])
            clean_img = background
        elif img.mode not in ("RGB", "RGBA"):
            clean_img = img.convert("RGB")
        else:
            clean_img = img.copy()

        if anti_ai:
            # Apply micro-shift: imperceptible gamma & brightness adjustment (0.2%)
            # to break pixel-level hashing / SynthID signatures
            from PIL import ImageEnhance
            enhancer = ImageEnhance.Brightness(clean_img)
            clean_img = enhancer.enhance(1.002)

        # Save completely fresh without any EXIF or ancillary chunks
        save_kwargs = {}
        if out_format == "JPEG":
            save_kwargs = {"quality": 98, "optimize": True}
        elif out_format == "PNG":
            save_kwargs = {"optimize": True}
        elif out_format == "WEBP":
            save_kwargs = {"quality": 98, "lossless": False}

        clean_img.save(output_path, format=out_format, **save_kwargs)

def clean_video(input_path: str, output_path: str, anti_ai: bool = False):
    """
    Cleans metadata from video files using ffmpeg.
    - Lossless stream copy mode: pure metadata wipe, instant, 0 quality loss.
    - Anti-AI mode: subtle recode with micro-adjustment to break steganographic pixel watermarks.
    """
    if anti_ai:
        # Micro-adjustment: imperceptible contrast & brightness tweak to break pixel watermark hashes
        cmd = [
            FFMPEG_BIN,
            "-y",
            "-i", input_path,
            "-map_metadata", "-1",
            "-map_metadata:s:v", "-1",
            "-map_metadata:s:a", "-1",
            "-vf", "eq=brightness=0.001:contrast=1.001",
            "-c:v", "libx264",
            "-crf", "18",
            "-preset", "fast",
            "-c:a", "aac",
            "-b:a", "192k",
            "-fflags", "+bitexact",
            "-flags:v", "+bitexact",
            "-flags:a", "+bitexact",
            output_path
        ]
    else:
        # Pure Lossless copy: strips all metadata, creation times, encoder signatures, Google/Apple handler tags
        cmd = [
            FFMPEG_BIN,
            "-y",
            "-i", input_path,
            "-map_metadata", "-1",
            "-map_metadata:s:v", "-1",
            "-map_metadata:s:a", "-1",
            "-c:v", "copy",
            "-c:a", "copy",
            "-fflags", "+bitexact",
            "-flags:v", "+bitexact",
            "-flags:a", "+bitexact",
            output_path
        ]

    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {result.stderr[-500:]}")

def process_file(file_path: str, output_path: str, anti_ai: bool = False) -> dict:
    ext = Path(file_path).suffix.lower()
    is_video = ext in VIDEO_EXTENSIONS
    is_image = ext in IMAGE_EXTENSIONS

    if not is_video and not is_image:
        raise ValueError(f"Unsupported file extension: {ext}")

    orig_size = os.path.getsize(file_path)

    if is_video:
        clean_video(file_path, output_path, anti_ai=anti_ai)
        file_type = "video"
    else:
        clean_image(file_path, output_path, anti_ai=anti_ai)
        file_type = "image"

    clean_size = os.path.getsize(output_path)

    return {
        "file_type": file_type,
        "original_size": orig_size,
        "clean_size": clean_size,
        "anti_ai_applied": anti_ai,
        "metadata_stripped": [
            "EXIF & Hardware Profiles",
            "GPS & Location Coordinates",
            "Creation & Modification Timestamps",
            "Device & Camera Serial Numbers",
            "Encoder Signatures (Google, Adobe, Apple)",
            "C2PA / AI Provenance Manifests"
        ]
    }
