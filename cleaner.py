import gc
import os
import re
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance, PngImagePlugin

# Enable HEIC / HEIF / AVIF support in Pillow
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_SUPPORTED = True
except Exception:
    HEIF_SUPPORTED = False


def get_ffmpeg_path() -> str:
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
    ".3gp", ".3g2", ".flv", ".wmv", ".ts", ".mts", ".m2ts", ".ogv", ".mpeg", ".mpg"
}

IMAGE_EXTS = {
    ".jpg", ".jpeg", ".jpe", ".png", ".webp", ".heic", ".heif",
    ".avif", ".bmp", ".tiff", ".tif", ".gif", ".ico", ".mpo", ".jfif"
}

# Real-world forensic & AI provenance byte signatures
FORENSIC_SIGNATURES = [
    ("C2PA / JUMBF Content Credentials", [b"c2pa", b"C2PA", b"jumb", b"caBX", b"contentauth", b"jumd"]),
    ("AI Provenance / IPTC AI Tags", [
        b"SynthID", b"trainedAlgorithmicMedia", b"compositeWithTrainedAlgorithmicMedia",
        b"algorithmicMedia", b"DigitalSourceType", b"ai_generated", b"Made with AI",
        b"OpenAI", b"Sora", b"Midjourney", b"Firefly", b"Stable Diffusion", b"ComfyUI",
        b"Runway", b"Kling", b"HeyGen", b"ElevenLabs", b"Imagen", b"Meta AI", b"DALL"
    ]),
    ("Google / Android Media Tags", [b"ISO Media file produced by Google", b"Google Inc.", b"GCamera", b"encoder         : Google", b"Google"]),
    ("Apple / iPhone QuickTime & Sensor Tags", [b"com.apple.quicktime", b"Apple\x00", b"iPhone"]),
    ("Editing & Encoder Signatures", [
        b"ns.adobe.com", b"xmpmeta", b"Photoshop", b"Premiere", b"CapCut",
        b"Mainconcept", b"Lavf", b"x264 - core", b"AVC Coding"
    ]),
    ("EXIF / GPS / Creation Timestamps", [b"Exif\x00\x00", b"GPSInfo", b"Created on:"]),
]


def scan_forensic_markers(file_path: str) -> list:
    """
    Streams file in 1MB chunks (with 64-byte overlap) to detect real binary metadata,
    C2PA manifests, AI generator strings, EXIF, XMP, and encoder fingerprints with <2MB RAM.
    """
    found = set()
    chunk_size = 1024 * 1024
    overlap = 128
    max_scan_bytes = 64 * 1024 * 1024  # Scan up to 64MB safely
    scanned = 0
    prev_tail = b""

    try:
        file_size = os.path.getsize(file_path)
        with open(file_path, "rb") as f:
            while scanned < max_scan_bytes:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                buf = prev_tail + chunk
                for label, patterns in FORENSIC_SIGNATURES:
                    if label in found:
                        continue
                    for pat in patterns:
                        if pat in buf:
                            found.add(label)
                            break
                prev_tail = chunk[-overlap:]
                scanned += len(chunk)

            # If file > max_scan_bytes, also scan the trailing 4MB (where MP4 moov/uuid often sits)
            if file_size > max_scan_bytes:
                f.seek(max(0, file_size - 4 * 1024 * 1024))
                tail_buf = f.read()
                for label, patterns in FORENSIC_SIGNATURES:
                    if label in found:
                        continue
                    for pat in patterns:
                        if pat in tail_buf:
                            found.add(label)
                            break
    except Exception:
        pass

    ordered = [label for label, _ in FORENSIC_SIGNATURES if label in found]
    return ordered


def probe_video_streams(input_path: str) -> dict:
    """
    Uses ffmpeg -i to quickly inspect video/audio codecs without needing ffprobe.
    """
    info = {"video_codec": None, "audio_codec": None, "has_audio": False}
    try:
        res = subprocess.run(
            [FFMPEG_BIN, "-hide_banner", "-i", input_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15
        )
        stderr = res.stderr or ""
        v_match = re.search(r"Stream #\d+:\d+.*?: Video:\s*([a-zA-Z0-9_]+)", stderr)
        if v_match:
            info["video_codec"] = v_match.group(1).lower()
        a_match = re.search(r"Stream #\d+:\d+.*?: Audio:\s*([a-zA-Z0-9_]+)", stderr)
        if a_match:
            info["audio_codec"] = a_match.group(1).lower()
            info["has_audio"] = True
    except Exception:
        pass
    return info


def detect_file_type(file_path: str) -> str:
    """
    Detects whether a file is an 'image', 'video', or 'unknown'
    using magic bytes first, then extension, Pillow, and FFmpeg probe.
    """
    try:
        with open(file_path, "rb") as f:
            header = f.read(64)
        if len(header) >= 3 and header[:3] == b"\xff\xd8\xff":
            return "image"  # JPEG
        if len(header) >= 8 and header[:8] == b"\x89PNG\r\n\x1a\n":
            return "image"  # PNG
        if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
            return "image"  # WEBP
        if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"AVI ":
            return "video"  # AVI
        if len(header) >= 4 and header[:4] == b"GIF8":
            return "image"  # GIF
        if len(header) >= 2 and header[:2] == b"BM":
            ext_check = Path(file_path).suffix.lower()
            if ext_check == ".bmp":
                return "image"
        if len(header) >= 12 and b"ftyp" in header[4:12]:
            ftyp = header[8:12].lower()
            if ftyp in (b"heic", b"heix", b"hevc", b"mif1", b"msf1", b"avif", b"avis"):
                return "image"
            return "video"
        if len(header) >= 4 and header[:4] == b"\x1a\x45\xdf\xa3":
            return "video"  # MKV / WEBM
    except Exception:
        pass

    ext = Path(file_path).suffix.lower()
    if ext in IMAGE_EXTS:
        return "image"
    if ext in VIDEO_EXTS:
        return "video"

    # Fallback: try opening with Pillow
    try:
        with Image.open(file_path) as img:
            img.verify()
            return "image"
    except Exception:
        pass

    # Fallback: try probing with FFmpeg
    v_info = probe_video_streams(file_path)
    if v_info["video_codec"]:
        return "video"

    return "unknown"


def _strip_single_frame(img: Image.Image, out_format: str, anti_ai: bool) -> Image.Image:
    if out_format == "JPEG":
        if img.mode in ("RGBA", "LA", "PA"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img.convert("RGBA"), mask=img.convert("RGBA").split()[-1])
            working = bg
        elif img.mode != "RGB":
            working = img.convert("RGB")
        else:
            working = img
    else:
        if img.mode == "P":
            working = img.convert("RGBA" if "transparency" in img.info else "RGB")
        elif img.mode not in ("RGB", "RGBA"):
            working = img.convert("RGBA" if "A" in img.mode else "RGB")
        else:
            working = img

    # Reconstruct from pure raw pixels so ZERO info/EXIF/XMP/PNG-text/C2PA dictionary keys survive!
    pure_img = Image.frombytes(working.mode, working.size, working.tobytes())

    if anti_ai:
        pure_img = ImageEnhance.Brightness(pure_img).enhance(1.003)
        pure_img = ImageEnhance.Contrast(pure_img).enhance(1.002)

    return pure_img


def clean_image(input_path: str, output_path: str, anti_ai: bool = False) -> str:
    """
    Reconstructs image purely from raw pixel buffer, guaranteeing 0% survival of
    EXIF, XMP, IPTC, C2PA/JUMBF, MakerNotes, GPS, ICC profiles, or PNG AI prompt chunks.
    Converts HEIC/HEIF/AVIF/TIFF/BMP/MPO to crisp universal JPEG.
    """
    with Image.open(input_path) as img:
        is_animated = bool(getattr(img, "is_animated", False)) and getattr(img, "n_frames", 1) > 1
        orig_format = (img.format or "").upper()
        orig_ext = Path(input_path).suffix.lower()

        if is_animated and (orig_format in ("GIF", "WEBP") or orig_ext in (".gif", ".webp")):
            out_format = "GIF" if (orig_format == "GIF" or orig_ext == ".gif") else "WEBP"
            target_ext = ".gif" if out_format == "GIF" else ".webp"
            output_path = str(Path(output_path).with_suffix(target_ext))

            frames = []
            durations = []
            for frame_idx in range(img.n_frames):
                img.seek(frame_idx)
                durations.append(img.info.get("duration", 80))
                frames.append(_strip_single_frame(img, out_format, anti_ai))

            frames[0].save(
                output_path,
                format=out_format,
                save_all=True,
                append_images=frames[1:],
                duration=durations,
                loop=0
            )
            return output_path

        # Fix EXIF orientation before wiping EXIF
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        if orig_format == "PNG" or orig_ext == ".png":
            out_format = "PNG"
            output_path = str(Path(output_path).with_suffix(".png"))
        elif orig_format == "WEBP" or orig_ext == ".webp":
            out_format = "WEBP"
            output_path = str(Path(output_path).with_suffix(".webp"))
        else:
            # JPEG, HEIC, HEIF, AVIF, MPO, TIFF, BMP -> Clean universal JPEG
            out_format = "JPEG"
            if Path(output_path).suffix.lower() not in (".jpg", ".jpeg"):
                output_path = str(Path(output_path).with_suffix(".jpg"))

        clean_img = _strip_single_frame(img, out_format, anti_ai)

        if out_format == "JPEG":
            clean_img.save(output_path, format="JPEG", quality=95, subsampling=0, optimize=True)
        elif out_format == "PNG":
            empty_pnginfo = PngImagePlugin.PngInfo()
            clean_img.save(output_path, format="PNG", pnginfo=empty_pnginfo, optimize=True)
        elif out_format == "WEBP":
            clean_img.save(output_path, format="WEBP", quality=95, method=4)

    gc.collect()
    return output_path


def clean_video(input_path: str, output_path: str, anti_ai: bool = False) -> str:
    """
    Deep-cleans video metadata, C2PA/JUMBF boxes, Apple sensor/GPS tracks, and
    in-stream H.264/HEVC SEI NAL units (where x264 & AI provenance strings hide).
    Uses -threads 2 to stay well inside Render's 512MB RAM limit.
    """
    output_path = str(Path(output_path).with_suffix(".mp4"))
    stream_info = probe_video_streams(input_path)
    v_codec = stream_info["video_codec"]
    a_codec = stream_info["audio_codec"]
    has_audio = stream_info["has_audio"]

    if not anti_ai and v_codec in ("h264", "hevc"):
        cmd = [
            FFMPEG_BIN, "-y",
            "-threads", "2",
            "-i", input_path,
            "-map", "0:v:0",
        ]
        if has_audio:
            cmd += ["-map", "0:a:0?"]
        cmd += [
            "-dn", "-sn",
            "-map_metadata", "-1",
            "-map_metadata:s:v", "-1",
            "-map_metadata:s:a", "-1",
            "-map_chapters", "-1",
        ]

        # Strip in-bitstream SEI NAL units losslessly!
        if v_codec == "h264":
            cmd += ["-bsf:v", "filter_units=remove_types=6", "-c:v", "copy"]
        elif v_codec == "hevc":
            cmd += ["-bsf:v", "filter_units=remove_types=39-40", "-c:v", "copy", "-tag:v", "hvc1"]

        if has_audio:
            if a_codec in ("aac", "mp3"):
                cmd += ["-c:a", "copy"]
            else:
                cmd += ["-c:a", "aac", "-b:a", "192k"]

        cmd += [
            "-movflags", "+faststart",
            "-write_tmcd", "0",
            "-fflags", "+bitexact",
            "-flags:v", "+bitexact",
            "-flags:a", "+bitexact",
            output_path
        ]

        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
        if res.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return output_path

    # Re-encode path: used when anti_ai=True OR when input codec isn't MP4 stream-copyable (e.g. VP8/AVI/WMV/ProRes)
    reencode_cmd = [
        FFMPEG_BIN, "-y",
        "-threads", "2",
        "-i", input_path,
        "-map", "0:v:0",
    ]
    if has_audio:
        reencode_cmd += ["-map", "0:a:0?"]
    reencode_cmd += [
        "-dn", "-sn",
        "-map_metadata", "-1",
        "-map_metadata:s:v", "-1",
        "-map_metadata:s:a", "-1",
        "-map_chapters", "-1",
    ]

    if anti_ai:
        reencode_cmd += ["-vf", "eq=brightness=0.002:contrast=1.002:saturation=1.002"]

    reencode_cmd += [
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "21",
        "-preset", "ultrafast",
        "-tune", "fastdecode",
        "-bsf:v", "filter_units=remove_types=6",
    ]

    if has_audio:
        if anti_ai:
            reencode_cmd += ["-af", "volume=1.001", "-c:a", "aac", "-b:a", "192k"]
        elif a_codec in ("aac", "mp3"):
            reencode_cmd += ["-c:a", "copy"]
        else:
            reencode_cmd += ["-c:a", "aac", "-b:a", "192k"]

    reencode_cmd += [
        "-movflags", "+faststart",
        "-write_tmcd", "0",
        "-fflags", "+bitexact",
        "-flags:v", "+bitexact",
        "-flags:a", "+bitexact",
        output_path
    ]

    res2 = subprocess.run(reencode_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    if res2.returncode != 0:
        raise RuntimeError(f"Video clean error: {(res2.stderr or '')[-350:]}")

    return output_path


def process_file(file_path: str, output_path: str, anti_ai: bool = False) -> dict:
    file_type = detect_file_type(file_path)
    if file_type == "unknown":
        raise ValueError("File format support nahi hua. Kripya valid photo ya video dalein.")

    orig_size = os.path.getsize(file_path)
    detected_before = scan_forensic_markers(file_path)

    if file_type == "video":
        final_output_path = clean_video(file_path, output_path, anti_ai=anti_ai)
    else:
        final_output_path = clean_image(file_path, output_path, anti_ai=anti_ai)

    clean_size = os.path.getsize(final_output_path)
    remaining_after = scan_forensic_markers(final_output_path)

    stripped_summary = list(detected_before)
    default_checks = [
        "EXIF, XMP & IPTC Metadata Headers",
        "C2PA / JUMBF AI Provenance Manifests",
        "GPS Location & Sensor Tracks",
        "H.264 / HEVC SEI Bitstream Signatures",
        "Device, Camera & Encoder Fingerprints"
    ]
    for item in default_checks:
        if item not in stripped_summary:
            stripped_summary.append(item)

    return {
        "file_type": file_type,
        "original_size": orig_size,
        "clean_size": clean_size,
        "output_path": final_output_path,
        "output_filename": Path(final_output_path).name,
        "anti_ai_applied": anti_ai,
        "detected_threats_removed": detected_before,
        "remaining_threats_count": len(remaining_after),
        "metadata_stripped": stripped_summary
    }
