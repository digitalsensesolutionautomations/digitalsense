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
    const downloadBtn = document.getElementById('download-btn');
    const resetBtn = document.getElementById('reset-btn');
    const statAiShield = document.getElementById('stat-ai-shield');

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
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }

    function handleFiles(files) {
        files.forEach(f => {
            // avoid duplicates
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

        filesList.innerHTML = selectedFiles.map((file, idx) => {
            const isVideo = file.type.startsWith('video/') || /\.(mp4|mov|mkv|avi|webm|3gp)$/i.test(file.name);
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
        }, 3000);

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

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Metadata cleaning failed');
            }

            // Get filename from Content-Disposition if present
            let filename = 'cleaned_file.mp4';
            const disposition = response.headers.get('Content-Disposition');
            if (disposition && disposition.includes('filename=')) {
                const matches = disposition.match(/filename=["']?([^"']+)["']?/);
                if (matches && matches[1]) {
                    filename = matches[1];
                }
            } else if (selectedFiles.length === 1) {
                const orig = selectedFiles[0].name;
                const lastDot = orig.lastIndexOf('.');
                filename = lastDot !== -1 
                    ? `${orig.substring(0, lastDot)}_clean${orig.substring(lastDot)}`
                    : `${orig}_clean`;
            } else {
                filename = 'DigitalSense_Cleaned_Files.zip';
            }

            const blob = await response.blob();
            const downloadUrl = window.URL.createObjectURL(blob);

            // Setup download button
            downloadBtn.href = downloadUrl;
            downloadBtn.download = filename;

            statAiShield.textContent = antiAiToggle.checked ? 'Active (Disrupted)' : 'Standard Strip';

            // Transition to success screen
            clearInterval(quoteInterval);
            loadingSection.classList.add('hidden');
            successSection.classList.remove('hidden');

        } catch (error) {
            clearInterval(quoteInterval);
            alert('Error: ' + error.message);
            loadingSection.classList.add('hidden');
            uploadSection.classList.remove('hidden');
        }
    });

    // Reset button
    resetBtn.addEventListener('click', () => {
        selectedFiles = [];
        updateUI();
        successSection.classList.add('hidden');
        loadingSection.classList.add('hidden');
        uploadSection.classList.remove('hidden');
    });
});
