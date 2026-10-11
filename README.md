# 🛡️ DigitalSense — Deep AI & Metadata Purge

A mobile-friendly, cyber-themed web application designed to completely strip metadata, C2PA provenance manifests, EXIF/GPS coordinates, device footprints, and steganographic AI detection signatures from videos and images.

---

## ✨ Features

- **Photos & Videos Any Format**: Supports MP4, MOV, MKV, AVI, WEBM, JPG, PNG, WEBP, and more.
- **Pure Metadata Purge (Lossless & Instant)**: Strips all EXIF, GPS coordinates, camera model, date/time stamps, Google/Apple/Adobe author tags, and C2PA manifests with 0% quality loss.
- **Anti-AI Detection Shield**: Applies an imperceptible micro-shift (0.05% gamma & contrast dithering) to break pixel-level AI watermarking (like Google SynthID) so Instagram & social platforms don't auto-tag the media.
- **Futuristic & Mobile-First UI**: Dark glassmorphic design with animated cyber radar, live progress stats, and quirky Hindi/English loading quotes.
- **Zero Data Retention**: Files are processed in temporary isolated directories and removed immediately upon download.

---

## 🚀 Running Locally

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the application:
```bash
python app.py
```

3. Open your browser at:
```
http://localhost:8000
```

---

## 🌐 Deploying to Render (Free)

This application is ready for Render deployment using **Docker**:

1. Push this repository to **GitHub**.
2. Go to [Render Dashboard](https://dashboard.render.com/).
3. Click **New +** -> **Web Service**.
4. Connect your GitHub repository.
5. Render will automatically detect the `Dockerfile` (or `render.yaml`).
6. Click **Deploy Web Service** — Render will build the Docker container with FFmpeg and Python and deploy your live URL!
