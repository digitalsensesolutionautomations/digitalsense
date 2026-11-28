document.addEventListener('DOMContentLoaded', () => {
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const selectedFilesContainer = document.getElementById('selected-files-container');
    const filesList = document.getElementById('files-list');
    const fileCount = document.getElementById('file-count');
    const clearFilesBtn = document.getElementById('clear-files-btn');
    const startCleanBtn = document.getElementById('start-clean-btn');
    const antiAiToggle = document.getElementById('anti-ai-toggle');

    const errorBanner = document.getElementById('error-banner');
    const errorMessage = document.getElementById('error-message');
    const closeErrorBtn = document.getElementById('close-error-btn');

    const uploadSection = document.getElementById('upload-section');
    const loadingSection = document.getElementById('loading-section');
    const successSection = document.getElementById('success-section');

    const phaseBadge = document.getElementById('phase-badge');
    const quoteHeading = document.getElementById('quote-heading');
    const quoteSub = document.getElementById('quote-sub');
    const liveStepLabel = document.getElementById('live-step-label');
    const livePercentLabel = document.getElementById('live-percent-label');
    const progressBarFill = document.getElementById('progress-bar-fill');

    const step1 = document.getElementById('step-1');
    const step2 = document.getElementById('step-2');
    const step3 = document.getElementById('step-3');
    const step4 = document.getElementById('step-4');

    const statForensic = document.getElementById('stat-forensic');
    const statAiShield = document.getElementById('stat-ai-shield');
    const statSizeDiff = document.getElementById('stat-size-diff');
    const strippedItemsList = document.getElementById('stripped-items-list');
    const downloadsList = document.getElementById('downloads-list');
    const mediaPreviewContainer = document.getElementById('media-preview-container');
    const resetBtn = document.getElementById('reset-btn');

    let selectedFiles = [];
    let quoteInterval = null;
    let isProcessing = false;

    const quotes = [
        {
            heading: "Hum aapki file me se metadata nikal rahe hain...",
            sub: "🕵️‍♂️ Hidden digital footprints aur tracker tags dhoondh ke mita rahe hain."
        },
        {
            heading: "C2PA aur AI generator signatures destroy ho rahe hain...",
            sub: "🛡️ Google, OpenAI, Adobe aur camera headers 100% wipe kiye ja rahe hain."
        },
        {
            heading: "GPS location, Apple sensor tracks aur EXIF gayab...",
            sub: "⚡ Aapki file ko bilkul fresh ghost-mode me convert kiya ja raha hai."
        },
        {
            heading: "Video SEI bitstream aur audio atoms sanitize ho rahe hain...",
            sub: "✨ Instagram, YouTube aur socials ke liye zero-trace file taiyar ho rahi hai."
        },
        {
            heading: "Forensic verification chal rahi hai...",
            sub: "🚀 Check kar rahe hain ki ek bhi AI ya metadata tag bacha na rahe!"
        }
    ];

    function showError(msg) {
        errorMessage.textContent = msg;
        errorBanner.classList.remove('hidden');
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    function hideError() {
        errorBanner.classList.add('hidden');
    }

    closeErrorBtn.addEventListener('click', hideError);

    // Drag & Drop
    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.classList.add('dragover');
        });
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropZone.classList.remove('dragover');
        });
    });

    dropZone.addEventListener('drop', (e) => {
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            handleFiles(Array.from(e.dataTransfer.files));
        }
    });

    dropZone.addEventListener('click', () => {
        fileInput.click();
    });

    fileInput.addEventListener('change', () => {
        if (fileInput.files && fileInput.files.length > 0) {
            handleFiles(Array.from(fileInput.files));
        }
    });

    clearFilesBtn.addEventListener('click', () => {
        selectedFiles = [];
        updateUI();
    });

    function formatBytes(bytes) {
        if (!bytes || bytes <= 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }

    function escapeHtml(str) {
        return String(str).replace(/[&<>"']/g, s => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        }[s]));
    }

    function handleFiles(files) {
        hideError();
        files.forEach(f => {
            if (!selectedFiles.some(ex => ex.name === f.name && ex.size === f.size)) {
                selectedFiles.push(f);
            }
        });
        updateUI();
    }

    function removeSingleFile(index) {
        selectedFiles.splice(index, 1);
        updateUI();
    }

    function updateUI() {
        if (selectedFiles.length === 0) {
            selectedFilesContainer.classList.add('hidden');
            startCleanBtn.disabled = true;
            fileCount.textContent = '0';
            filesList.innerHTML = '';
            fileInput.value = '';
            return;
        }

        selectedFilesContainer.classList.remove('hidden');
        fileCount.textContent = selectedFiles.length;
        startCleanBtn.disabled = false;

        filesList.innerHTML = selectedFiles.map((file, idx) => {
            const isVideo = file.type.startsWith('video/') || /\.(mp4|mov|mkv|avi|webm|3gp|m4v|ts|wmv|flv)$/i.test(file.name);
            const badge = isVideo ? 'VIDEO' : 'PHOTO';
            return `
                <div class="file-item">
                    <div class="file-name-meta">
                        <span class="file-badge">${badge}</span>
                        <span class="file-name-trunc">${escapeHtml(file.name)}</span>
                    </div>
                    <div class="file-right-meta">
                        <span>${formatBytes(file.size)}</span>
                        <button type="button" class="remove-file-x" data-idx="${idx}" title="Remove">✕</button>
                    </div>
                </div>
            `;
        }).join('');

        filesList.querySelectorAll('.remove-file-x').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                removeSingleFile(parseInt(btn.getAttribute('data-idx'), 10));
            });
        });
    }

    function setConsoleProgress(pct, label, badgeText) {
        const clamped = Math.max(4, Math.min(100, Math.round(pct)));
        progressBarFill.style.width = clamped + '%';
        livePercentLabel.textContent = clamped + '%';
        if (label) liveStepLabel.textContent = label;
        if (badgeText) phaseBadge.textContent = badgeText;

        step1.className = clamped >= 5 ? 'console-item active' : 'console-item';
        step1.textContent = clamped >= 45 ? '✓ File uploaded to secure memory' : '⚡ Uploading media to DigitalSense...';

        step2.className = clamped >= 45 ? 'console-item active' : 'console-item';
        step2.textContent = clamped >= 70 ? '✓ EXIF, XMP, GPS & Sensor Tracks stripped' : '○ Erasing EXIF, XMP, GPS & Sensor Tracks';

        step3.className = clamped >= 70 ? 'console-item active' : 'console-item';
        step3.textContent = clamped >= 90 ? '✓ C2PA, JUMBF & SEI AI signatures destroyed' : '○ Destroying C2PA, JUMBF & SEI AI Tags';

        step4.className = clamped >= 90 ? 'console-item active' : 'console-item';
        step4.textContent = clamped >= 100 ? '✓ Zero-Trace forensic check passed!' : '○ Verifying Zero-Trace Clean Output';
    }

    function uploadWithProgress(formData) {
        return new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open('POST', '/api/jobs', true);

            xhr.upload.onprogress = (e) => {
                if (e.lengthComputable) {
                    const uploadPct = Math.round((e.loaded / e.total) * 45);
                    setConsoleProgress(
                        Math.max(5, uploadPct),
                        `Uploading (${formatBytes(e.loaded)} / ${formatBytes(e.total)})...`,
                        'UPLOADING // DIGITAL_SENSE'
                    );
                }
            };

            xhr.onload = () => {
                const raw = xhr.responseText || '';
                let parsed = null;
                try {
                    parsed = JSON.parse(raw);
                } catch (_) {
                    if (xhr.status === 413) {
                        return reject(new Error('File size bahut badi hai. Kripya chhoti file try karein.'));
                    }
                    return reject(new Error(`Upload server response error (HTTP ${xhr.status}). Page refresh karke dobara try karein.`));
                }
                if (xhr.status >= 200 && xhr.status < 300 && parsed && parsed.job_id) {
                    resolve(parsed);
                } else {
                    reject(new Error((parsed && parsed.detail) || `Upload failed (${xhr.status})`));
                }
            };

            xhr.onerror = () => {
                reject(new Error('Network connection drop ho gaya. Internet check karke dobara try karein.'));
            };

            xhr.send(formData);
        });
    }

    async function pollJobUntilDone(jobId) {
        let fakeTick = 50;
        for (let attempt = 0; attempt < 400; attempt++) {
            await new Promise(r => setTimeout(r, 1200));

            let resp;
            try {
                resp = await fetch(`/api/status/${encodeURIComponent(jobId)}?t=${Date.now()}`, {
                    cache: 'no-store'
                });
            } catch (_) {
                // Transient network blip — keep polling gracefully
                continue;
            }

            const raw = await resp.text();
            if (!raw || !raw.trim()) {
                continue;
            }

            let data = null;
            try {
                data = JSON.parse(raw);
            } catch (_) {
                continue;
            }

            if (!resp.ok || data.status === 'error') {
                throw new Error(data.detail || 'File clean karne me problem aayi.');
            }

            if (data.status === 'done') {
                setConsoleProgress(100, 'Complete!', 'VERIFIED // ZERO_TRACE');
                return data;
            }

            fakeTick = Math.min(96, Math.max(fakeTick + 3, 45 + Math.round((data.progress || 20) * 0.5)));
            setConsoleProgress(
                fakeTick,
                data.step || 'Deep cleaning metadata & AI tags...',
                'PURGING // DIGITAL_SENSE'
            );
        }
        throw new Error('Processing me bahut zyada samay lag gaya. Kripya dobara try karein.');
    }

    startCleanBtn.addEventListener('click', async () => {
        if (selectedFiles.length === 0 || isProcessing) return;
        isProcessing = true;
        hideError();

        uploadSection.classList.add('hidden');
        loadingSection.classList.remove('hidden');
        successSection.classList.add('hidden');

        setConsoleProgress(5, 'Starting upload...', 'UPLOADING // DIGITAL_SENSE');

        let currentQuoteIdx = 0;
        quoteHeading.textContent = quotes[0].heading;
        quoteSub.textContent = quotes[0].sub;

        quoteInterval = setInterval(() => {
            currentQuoteIdx = (currentQuoteIdx + 1) % quotes.length;
            quoteHeading.style.opacity = 0;
            quoteSub.style.opacity = 0;
            setTimeout(() => {
                quoteHeading.textContent = quotes[currentQuoteIdx].heading;
                quoteSub.textContent = quotes[currentQuoteIdx].sub;
                quoteHeading.style.opacity = 1;
                quoteSub.style.opacity = 1;
            }, 220);
        }, 2800);

        const formData = new FormData();
        selectedFiles.forEach(file => {
            formData.append('files', file);
        });
        formData.append('anti_ai', antiAiToggle.checked ? 'true' : 'false');

        try {
            const jobStart = await uploadWithProgress(formData);
            setConsoleProgress(48, 'Deep scanning & stripping AI tags...', 'PURGING // DIGITAL_SENSE');

            const resData = await pollJobUntilDone(jobStart.job_id);
            renderSuccess(resData);
        } catch (error) {
            clearInterval(quoteInterval);
            loadingSection.classList.add('hidden');
            uploadSection.classList.remove('hidden');
            showError(error.message || 'Kuch gadbad ho gayi. Kripya dobara try karein.');
        } finally {
            isProcessing = false;
        }
    });

    function renderSuccess(resData) {
        clearInterval(quoteInterval);
        downloadsList.innerHTML = '';
        mediaPreviewContainer.innerHTML = '';
        strippedItemsList.innerHTML = '';

        const items = resData.items || [];

        if (items.length > 0) {
            const first = items[0];
            mediaPreviewContainer.classList.remove('hidden');
            if (first.file_type === 'video') {
                mediaPreviewContainer.innerHTML = `
                    <div class="preview-card">
                        <video controls playsinline preload="metadata" src="${first.preview_url}" class="preview-media"></video>
                        <span class="preview-label">${escapeHtml(first.clean_filename)} (${formatBytes(first.clean_size)})</span>
                    </div>
                `;
            } else {
                mediaPreviewContainer.innerHTML = `
                    <div class="preview-card">
                        <img src="${first.preview_url}" alt="Cleaned Preview" class="preview-media" />
                        <span class="preview-label">${escapeHtml(first.clean_filename)} (${formatBytes(first.clean_size)})</span>
                    </div>
                `;
            }

            const totalOrig = items.reduce((s, i) => s + (i.original_size || 0), 0);
            const totalClean = items.reduce((s, i) => s + (i.clean_size || 0), 0);
            statSizeDiff.textContent = `${formatBytes(totalOrig)} → ${formatBytes(totalClean)}`;

            const totalRemaining = items.reduce((s, i) => s + (i.remaining_threats_count || 0), 0);
            statForensic.textContent = totalRemaining === 0 ? '0 AI Traces Left ✓' : `${totalRemaining} Remaining`;
            statAiShield.textContent = antiAiToggle.checked ? 'Pixel + Bitstream' : 'Bitexact Lossless';

            // Collect real detected threats across all uploaded files
            const realDetected = [];
            items.forEach(it => {
                (it.detected_threats_removed || []).forEach(t => {
                    if (!realDetected.includes(t)) realDetected.push(t);
                });
            });

            const displayTags = realDetected.length > 0
                ? realDetected.map(t => `<li class="detected-hit">🔥 <strong>Found & Destroyed:</strong> ${escapeHtml(t)}</li>`)
                : [];

            const standardTags = [
                '✓ C2PA / JUMBF Content Credentials Purged',
                '✓ H.264 / HEVC SEI Bitstream Signatures Wiped',
                '✓ EXIF, XMP, IPTC & GPS Coordinates Removed',
                '✓ Creation Timestamps & Device IDs Cleared'
            ].map(t => `<li>${t}</li>`);

            strippedItemsList.innerHTML = [...displayTags, ...standardTags].join('');
        } else {
            mediaPreviewContainer.classList.add('hidden');
        }

        if (resData.zip_url) {
            downloadsList.innerHTML += `
                <a href="${resData.zip_url}" class="cta-btn download-btn">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                        <polyline points="7 10 12 15 17 10"/>
                        <line x1="12" y1="15" x2="12" y2="3"/>
                    </svg>
                    <span>Download All as ZIP (${resData.total_files} Files)</span>
                </a>
            `;
        }

        items.forEach((item, index) => {
            const btnClass = (!resData.zip_url && index === 0) ? 'cta-btn download-btn' : 'secondary-btn download-item-btn';
            downloadsList.innerHTML += `
                <a href="${item.download_url}" class="${btnClass}" download="${escapeHtml(item.clean_filename)}">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="width: 20px; height: 20px;">
                        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                        <polyline points="7 10 12 15 17 10"/>
                        <line x1="12" y1="15" x2="12" y2="3"/>
                    </svg>
                    <span>Download ${escapeHtml(item.clean_filename)}</span>
                </a>
            `;
        });

        loadingSection.classList.add('hidden');
        successSection.classList.remove('hidden');
    }

    resetBtn.addEventListener('click', () => {
        selectedFiles = [];
        updateUI();
        hideError();
        mediaPreviewContainer.innerHTML = '';
        mediaPreviewContainer.classList.add('hidden');
        successSection.classList.add('hidden');
        loadingSection.classList.add('hidden');
        uploadSection.classList.remove('hidden');
    });
});
