document.addEventListener('DOMContentLoaded', () => {
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const selectedFilesContainer = document.getElementById('selected-files-container');
    const filesList = document.getElementById('files-list');
    const fileCount = document.getElementById('file-count');
    const clearFilesBtn = document.getElementById('clear-files-btn');
    const startCleanBtn = document.getElementById('start-clean-btn');
    const antiAiToggle = document.getElementById('anti-ai-toggle');

    const uploadSection = document.getElementById('upload-section');
    const loadingSection = document.getElementById('loading-section');
    const successSection = document.getElementById('success-section');

    const quoteHeading = document.getElementById('quote-heading');
    const quoteSub = document.getElementById('quote-sub');
    const statAiShield = document.getElementById('stat-ai-shield');
    const downloadsList = document.getElementById('downloads-list');
    const mediaPreviewContainer = document.getElementById('media-preview-container');
    const resetBtn = document.getElementById('reset-btn');

    let selectedFiles = [];
    let quoteInterval = null;

    const quotes = [
        {
            heading: "Hum aapki file me se metadata nikal rahe hain...",
            sub: "🕵️‍♂️ Digital footprints aur hidden tracker tags gayab ho rahe hain."
        },
        {
            heading: "AI signatures aur C2PA manifests erase ho rahe hain...",
            sub: "🛡️ Instagram aur socials ke auto-detector ab ise pakad nahi payenge."
        },
        {
            heading: "GPS coordinates, device ID aur timestamps saaf ho rahe hain...",
            sub: "⚡ File ko completely ghost-mode anonymize kiya ja raha hai."
        },
        {
            heading: "Audio aur video streams ko bitexact sanitize kiya ja raha hai...",
            sub: "✨ Zero quality loss ke saath 100% clean output ready ho raha hai."
        },
        {
            heading: "Bas kuch pal... final touches lagaye ja rahe hain!",
            sub: "🚀 Aapki file fresh aur download ke liye taiyar hai."
        }
    ];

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
        if (!bytes || bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }

    function handleFiles(files) {
        files.forEach(f => {
            if (!selectedFiles.some(existing => existing.name === f.name && existing.size === f.size)) {
                selectedFiles.push(f);
            }
        });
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

        filesList.innerHTML = selectedFiles.map((file) => {
            const isVideo = file.type.startsWith('video/') || /\.(mp4|mov|mkv|avi|webm|3gp|m4v)$/i.test(file.name);
            const badge = isVideo ? 'VIDEO' : 'IMAGE';
            return `
                <div class="file-item">
                    <div class="file-name-meta">
                        <span class="file-badge">${badge}</span>
                        <span>${file.name}</span>
                    </div>
                    <span style="color: var(--text-muted);">${formatBytes(file.size)}</span>
                </div>
            `;
        }).join('');
    }

    // Start Cleaning
    startCleanBtn.addEventListener('click', async () => {
        if (selectedFiles.length === 0) return;

        // Transition to loading
        uploadSection.classList.add('hidden');
        loadingSection.classList.remove('hidden');
        successSection.classList.add('hidden');

        // Quote rotator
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
            }, 250);
        }, 2800);

        const formData = new FormData();
        selectedFiles.forEach(file => {
            formData.append('files', file);
        });
        formData.append('anti_ai', antiAiToggle.checked);

        try {
            const response = await fetch('/api/clean', {
                method: 'POST',
                body: formData
            });

            // Bulletproof response parsing
            let rawText = '';
            try {
                rawText = await response.text();
            } catch (netErr) {
                throw new Error('Connection interrupted. Kripya connection check karke dobara try karein.');
            }

            if (!rawText || rawText.trim() === '') {
                if (response.status === 502 || response.status === 504) {
                    throw new Error('Server timeout: File process hone me zyada samay lag gaya. "Anti-AI" option band karke try karein (jo instant & lossless hai).');
                }
                throw new Error(`Server se khali response aaya (Status ${response.status}). Kripya dobara try karein.`);
            }

            let resData = null;
            try {
                resData = JSON.parse(rawText);
            } catch (jsonErr) {
                if (response.status === 502 || response.status === 504) {
                    throw new Error('Server timeout: File process hone me zyada samay lag gaya. "Anti-AI" option band karke try karein.');
                }
                throw new Error(`Server error (${response.status}): ${rawText.substring(0, 150)}`);
            }

            if (!response.ok || !resData.success) {
                throw new Error(resData?.detail || 'File processing me dikkat aayi.');
            }

            // Build download links & preview
            downloadsList.innerHTML = '';
            mediaPreviewContainer.innerHTML = '';

            const items = resData.items;

            // Media Preview for first item
            if (items.length > 0) {
                const first = items[0];
                mediaPreviewContainer.classList.remove('hidden');
                if (first.file_type === 'video') {
                    mediaPreviewContainer.innerHTML = `
                        <div class="preview-card">
                            <video controls playsinline preload="metadata" src="${first.preview_url}" class="preview-media"></video>
                            <span class="preview-label">${first.clean_filename} (${formatBytes(first.clean_size)})</span>
                        </div>
                    `;
                } else {
                    mediaPreviewContainer.innerHTML = `
                        <div class="preview-card">
                            <img src="${first.preview_url}" alt="Cleaned" class="preview-media" />
                            <span class="preview-label">${first.clean_filename} (${formatBytes(first.clean_size)})</span>
                        </div>
                    `;
                }
            } else {
                mediaPreviewContainer.classList.add('hidden');
            }

            // If multiple files, show ZIP download button on top
            if (resData.zip_url) {
                downloadsList.innerHTML += `
                    <a href="${resData.zip_url}" class="cta-btn download-btn" download>
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                            <polyline points="7 10 12 15 17 10"/>
                            <line x1="12" y1="15" x2="12" y2="3"/>
                        </svg>
                        <span>Download All as ZIP (${resData.total_files} Files)</span>
                    </a>
                `;
            }

            // Individual download buttons
            items.forEach(item => {
                downloadsList.innerHTML += `
                    <a href="${item.download_url}" class="secondary-btn download-item-btn" download="${item.clean_filename}">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width: 18px; height: 18px;">
                            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                            <polyline points="7 10 12 15 17 10"/>
                            <line x1="12" y1="15" x2="12" y2="3"/>
                        </svg>
                        <span>Download ${item.clean_filename}</span>
                    </a>
                `;
            });

            statAiShield.textContent = antiAiToggle.checked ? 'Active (Disrupted)' : 'Standard Strip';

            // Transition to success screen
            clearInterval(quoteInterval);
            loadingSection.classList.add('hidden');
            successSection.classList.remove('hidden');

        } catch (error) {
            clearInterval(quoteInterval);
            alert('Notice: ' + error.message);
            loadingSection.classList.add('hidden');
            uploadSection.classList.remove('hidden');
        }
    });

    // Reset button
    resetBtn.addEventListener('click', () => {
        selectedFiles = [];
        updateUI();
        mediaPreviewContainer.innerHTML = '';
        mediaPreviewContainer.classList.add('hidden');
        successSection.classList.add('hidden');
        loadingSection.classList.add('hidden');
        uploadSection.classList.remove('hidden');
    });
});
