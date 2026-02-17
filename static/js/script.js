const state = {
        currentFile: null,
        fileId: null,
        convertedFileId: null,
        selectedFormat: null,
        imageData: null,
        isProcessing: false,
        features: { background_removal: false, opencv: false }
    };

    const elements = {};
    const elementIds = [
        'upload-section', 'preview-section', 'converting-section', 'success-section', 'error-section',
        'upload-zone', 'file-input', 'progress-circle', 'progress-text', 'preview-image', 'format-badge',
        'file-name', 'detail-format', 'detail-size', 'detail-resolution', 'detail-mode', 'format-selector',
        'btn-convert', 'btn-reset', 'converting-status', 'summary-original', 'summary-converted',
        'size-comparison', 'features-applied', 'btn-download', 'btn-convert-another', 'error-message',
        'btn-try-again', 'toast-container', 'toggle-options', 'options-content', 'remove-bg',
        'auto-enhance', 'quality-slider', 'quality-value', 'resize-width', 'resize-height',
        'maintain-aspect', 'bg-removal-option', 'grayscale', 'invert', 'filter-select', 'rotate-select', 'flip-select',
        'upscale-select', 'hdr', 'sepia', 'vignette'
    ];

    function initElements() {
        elementIds.forEach(id => {
            const camelId = id.replace(/-([a-z])/g, g => g[1].toUpperCase());
            elements[camelId] = document.getElementById(id);
        });
    }

    async function fetchFeatures() {
        try {
            const response = await fetch('/api/features');
            const data = await response.json();
            state.features = data;
            
            if (!data.background_removal && elements.bgRemovalOption) {
                elements.bgRemovalOption.style.opacity = '0.5';
                const input = elements.bgRemovalOption.querySelector('input');
                if (input) input.disabled = true;
                const desc = elements.bgRemovalOption.querySelector('.option-desc');
                if (desc) desc.textContent = 'Install rembg: pip install rembg';
            }
            
            const statusEl = document.getElementById('feature-status');
            if (statusEl) {
                statusEl.textContent = data.background_removal ? 'AI-Powered' : 'Basic Mode';
            }
        } catch (e) { console.warn('Could not fetch features'); }
    }

    function showSection(sectionName) {
        ['upload', 'preview', 'converting', 'success', 'error'].forEach(name => {
            const section = elements[`${name}Section`];
            if (section) section.classList.toggle('hidden', name !== sectionName);
        });
    }

    function showToast(message, type = 'success') {
        if (!elements.toastContainer) return;
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.innerHTML = `<i class="bi ${type === 'success' ? 'bi-check-circle-fill' : 'bi-exclamation-circle-fill'} toast-icon"></i><span class="toast-message">${message}</span><button class="toast-close"><i class="bi bi-x"></i></button>`;
        elements.toastContainer.appendChild(toast);
        toast.querySelector('.toast-close').addEventListener('click', () => removeToast(toast));
        setTimeout(() => removeToast(toast), 5000);
    }

    function removeToast(toast) {
        if (toast && toast.parentNode) {
            toast.classList.add('removing');
            setTimeout(() => { if (toast.parentNode) toast.parentNode.removeChild(toast); }, 300);
        }
    }

    function updateProgress(percent) {
        const offset = 283 - (percent / 100) * 283;
        if (elements.progressCircle) elements.progressCircle.style.strokeDashoffset = offset;
        if (elements.progressText) elements.progressText.textContent = `${Math.round(percent)}%`;
    }

    function resetState() {
        state.currentFile = null;
        state.fileId = null;
        state.convertedFileId = null;
        state.selectedFormat = null;
        state.imageData = null;
        state.isProcessing = false;
        
        if (elements.fileInput) elements.fileInput.value = '';
        if (elements.uploadZone) elements.uploadZone.classList.remove('uploading', 'dragover');
        updateProgress(0);
        if (elements.formatSelector) elements.formatSelector.innerHTML = '';
        if (elements.btnConvert) elements.btnConvert.disabled = true;
        
        // Reset all options
        if (elements.removeBg) elements.removeBg.checked = false;
        if (elements.autoEnhance) elements.autoEnhance.checked = false;
        if (elements.grayscale) elements.grayscale.checked = false;
        if (elements.invert) elements.invert.checked = false;
        if (elements.qualitySlider) elements.qualitySlider.value = 95;
        if (elements.qualityValue) elements.qualityValue.textContent = '95%';
        if (elements.resizeWidth) elements.resizeWidth.value = '';
        if (elements.resizeHeight) elements.resizeHeight.value = '';
        if (elements.filterSelect) elements.filterSelect.value = 'none';
        if (elements.rotateSelect) elements.rotateSelect.value = '0';
        if (elements.flipSelect) elements.flipSelect.value = 'none';

        // Reset new options
        if (elements.upscaleSelect) elements.upscaleSelect.value = 'none';
        if (elements.hdr) elements.hdr.checked = false;
        if (elements.sepia) elements.sepia.checked = false;
        if (elements.vignette) elements.vignette.checked = false;
        
        cleanupFiles();
        showSection('upload');
    }

    async function cleanupFiles() {
        const fileIds = [];
        if (state.fileId) fileIds.push(state.fileId);
        if (state.convertedFileId) fileIds.push(state.convertedFileId);
        if (fileIds.length > 0) {
            try { 
                await fetch('/api/cleanup', { 
                    method: 'POST', 
                    headers: { 'Content-Type': 'application/json' }, 
                    body: JSON.stringify({ file_ids: fileIds }) 
                }); 
            } catch (e) {}
        }
    }

    function handleFileSelect(file) {
        if (!file) return;
        const validExtensions = ['png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif', 'tiff', 'tif', 'heic', 'heif', 'ico'];
        const extension = file.name.split('.').pop().toLowerCase();
        if (!validExtensions.includes(extension)) { 
            showToast('Unsupported file format', 'error'); 
            return; 
        }
        if (file.size > 10 * 1024 * 1024) { 
            showToast('File too large. Maximum 10MB.', 'error'); 
            return; 
        }
        state.currentFile = file;
        uploadAndAnalyze(file);
    }

    async function uploadAndAnalyze(file) {
        state.isProcessing = true;
        if (elements.uploadZone) elements.uploadZone.classList.add('uploading');
        updateProgress(0);
        
        const formData = new FormData();
        formData.append('file', file);
        
        try {
            let progress = 0;
            const interval = setInterval(() => { 
                progress += Math.random() * 15; 
                if (progress > 90) progress = 90; 
                updateProgress(progress); 
            }, 100);
            
            const response = await fetch('/api/analyze', { method: 'POST', body: formData });
            clearInterval(interval);
            updateProgress(100);
            
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.error || 'Failed to analyze image');
            
            state.imageData = data;
            state.fileId = data.file_id;
            
            await new Promise(r => setTimeout(r, 300));
            displayPreview(file, data);
            showSection('preview');
            showToast('Image analyzed successfully', 'success');
        } catch (error) { 
            showError(error.message); 
        } finally { 
            state.isProcessing = false; 
            if (elements.uploadZone) elements.uploadZone.classList.remove('uploading'); 
        }
    }

    function displayPreview(file, data) {
        const previewUrl = URL.createObjectURL(file);
        if (elements.previewImage) {
            elements.previewImage.src = previewUrl;
            elements.previewImage.onload = () => URL.revokeObjectURL(previewUrl);
        }
        if (elements.formatBadge) elements.formatBadge.textContent = data.detected_format;
        if (elements.fileName) elements.fileName.textContent = data.original_name;
        if (elements.detailFormat) elements.detailFormat.textContent = data.detected_format;
        if (elements.detailSize) elements.detailSize.textContent = data.file_size_formatted;
        if (elements.detailResolution) elements.detailResolution.textContent = data.resolution;
        if (elements.detailMode) elements.detailMode.textContent = data.color_mode;
        buildFormatSelector(data.available_outputs);
    }

    function buildFormatSelector(formats) {
        if (!elements.formatSelector) return;
        elements.formatSelector.innerHTML = '';
        state.selectedFormat = null;
        if (elements.btnConvert) elements.btnConvert.disabled = true;
        
        formats.forEach(format => {
            const option = document.createElement('div');
            option.className = 'format-option';
            if (format.is_same) option.classList.add('same-format');
            
            option.innerHTML = `
                <input type="radio" name="format" id="format-${format.id}" value="${format.id}" ${format.is_same ? 'disabled' : ''}>
                <label for="format-${format.id}" ${format.is_same ? 'title="Same as source format"' : ''}>
                    <span class="format-name">${format.name}</span>
                    <span class="format-ext">.${format.extension}</span>
                </label>
            `;
            elements.formatSelector.appendChild(option);
            
            if (!format.is_same) {
                option.querySelector('input').addEventListener('change', () => {
                    state.selectedFormat = format.id;
                    if (elements.btnConvert) elements.btnConvert.disabled = false;
                    updateBgRemovalVisibility();
                });
            }
        });
    }

    function updateBgRemovalVisibility() {
        if (!elements.bgRemovalOption || !state.features.background_removal) return;
        const supportsTransparency = ['png', 'webp', 'gif', 'tiff'].includes(state.selectedFormat);
        elements.bgRemovalOption.style.opacity = supportsTransparency ? '1' : '0.5';
        const checkbox = elements.bgRemovalOption.querySelector('input');
        if (checkbox) {
            checkbox.disabled = !supportsTransparency;
            if (!supportsTransparency) checkbox.checked = false;
        }
    }

    async function startConversion() {
        if (!state.fileId || !state.selectedFormat) { 
            showToast('Please select a target format', 'error'); 
            return; 
        }
        
        // Gather all options
        const options = {
            file_id: state.fileId,
            target_format: state.selectedFormat,
            remove_bg: elements.removeBg ? elements.removeBg.checked : false,
            enhance: elements.autoEnhance ? elements.autoEnhance.checked : false,
            grayscale: elements.grayscale ? elements.grayscale.checked : false,
            invert: elements.invert ? elements.invert.checked : false,
            filter: elements.filterSelect ? elements.filterSelect.value : 'none',
            rotate: elements.rotateSelect ? parseInt(elements.rotateSelect.value) : 0,
            flip: elements.flipSelect ? elements.flipSelect.value : 'none',
            quality: elements.qualitySlider ? parseInt(elements.qualitySlider.value) : 95,
            resize_width: elements.resizeWidth && elements.resizeWidth.value ? parseInt(elements.resizeWidth.value) : null,
            resize_height: elements.resizeHeight && elements.resizeHeight.value ? parseInt(elements.resizeHeight.value) : null,
            maintain_aspect: elements.maintainAspect ? elements.maintainAspect.checked : true,
            upscale: elements.upscaleSelect ? elements.upscaleSelect.value : 'none',
            hdr: elements.hdr ? elements.hdr.checked : false,
            sepia: elements.sepia ? elements.sepia.checked : false,
            vignette: elements.vignette ? elements.vignette.checked : false
        };

        state.isProcessing = true;
        showSection('converting');
        
        // Build status text
        let effects = [];
        if (options.remove_bg) effects.push('Removing background');
        if (options.enhance) effects.push('Enhancing');
        if (options.grayscale) effects.push('Grayscale');
        if (options.invert) effects.push('Inverting');
        if (options.filter !== 'none') effects.push(`Filter: ${options.filter}`);
        if (options.rotate !== 0) effects.push(`Rotate: ${options.rotate}°`);
        if (options.flip !== 'none') effects.push(`Flip: ${options.flip}`);
        if (options.upscale !== 'none') effects.push(`Upscale: ${options.upscale}`);
        if (options.hdr) effects.push('HDR');
        if (options.sepia) effects.push('Sepia');
        if (options.vignette) effects.push('Vignette');
        
        if (elements.convertingStatus) {
            elements.convertingStatus.textContent = effects.length > 0 
                ? `Converting to ${state.selectedFormat.toUpperCase()} + ${effects.join(', ')}...`
                : `Converting to ${state.selectedFormat.toUpperCase()}...`;
        }

        try {
            const response = await fetch('/api/convert', { 
                method: 'POST', 
                headers: { 'Content-Type': 'application/json' }, 
                body: JSON.stringify(options) 
            });
            const data = await response.json();
            
            if (!response.ok || !data.success) throw new Error(data.error || 'Conversion failed');
            
            state.convertedFileId = data.converted_file_id;
            displaySuccess(data);
            showSection('success');
            showToast('Image converted successfully!', 'success');
        } catch (error) { 
            showError(error.message); 
        } finally { 
            state.isProcessing = false; 
        }
    }

    function displaySuccess(data) {
        if (elements.summaryOriginal) {
            elements.summaryOriginal.textContent = `${state.imageData.detected_format} - ${state.imageData.file_size_formatted}`;
        }
        if (elements.summaryConverted) {
            elements.summaryConverted.textContent = `${data.target_format} - ${data.output_size_formatted}`;
        }
        
        const percentChange = Math.abs(data.size_change_percent);
        if (elements.sizeComparison) {
            if (data.size_reduced) {
                elements.sizeComparison.classList.remove('increased');
                elements.sizeComparison.innerHTML = `<i class="bi bi-graph-down-arrow"></i><span>Size reduced by <strong>${percentChange}%</strong></span>`;
            } else if (data.size_change_percent > 0) {
                elements.sizeComparison.classList.add('increased');
                elements.sizeComparison.innerHTML = `<i class="bi bi-graph-up-arrow"></i><span>Size increased by <strong>${percentChange}%</strong></span>`;
            } else {
                elements.sizeComparison.innerHTML = `<i class="bi bi-dash"></i><span>Size unchanged</span>`;
            }
        }

        // Show features applied
        if (elements.featuresApplied) {
            elements.featuresApplied.innerHTML = '';
            if (data.features_applied && data.features_applied.length > 0) {
                data.features_applied.forEach(feature => {
                    const tag = document.createElement('span');
                    tag.className = 'feature-tag';
                    tag.innerHTML = `<i class="bi bi-check"></i> ${feature}`;
                    elements.featuresApplied.appendChild(tag);
                });
            }
        }

        if (elements.btnDownload) {
            elements.btnDownload.dataset.downloadUrl = data.download_url;
        }
    }

    function downloadFile() {
        if (!elements.btnDownload) return;
        const url = elements.btnDownload.dataset.downloadUrl;
        if (!url) { 
            showToast('Download URL not available', 'error'); 
            return; 
        }
        const link = document.createElement('a');
        link.href = url;
        link.download = '';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        showToast('Download started', 'success');
    }

    function showError(message) {
        if (elements.errorMessage) elements.errorMessage.textContent = message;
        showSection('error');
        showToast(message, 'error');
    }

    function initDragAndDrop() {
        const zone = elements.uploadZone;
        if (!zone) return;
        
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(e => {
            zone.addEventListener(e, ev => { ev.preventDefault(); ev.stopPropagation(); });
            document.body.addEventListener(e, ev => { ev.preventDefault(); ev.stopPropagation(); });
        });
        
        ['dragenter', 'dragover'].forEach(e => {
            zone.addEventListener(e, () => { 
                if (!state.isProcessing) zone.classList.add('dragover'); 
            });
        });
        
        ['dragleave', 'drop'].forEach(e => {
            zone.addEventListener(e, () => zone.classList.remove('dragover'));
        });
        
        zone.addEventListener('drop', e => { 
            if (!state.isProcessing && e.dataTransfer.files.length > 0) {
                handleFileSelect(e.dataTransfer.files[0]); 
            }
        });
        
        zone.addEventListener('click', () => { 
            if (!state.isProcessing && elements.fileInput) elements.fileInput.click(); 
        });
        
        if (elements.fileInput) {
            elements.fileInput.addEventListener('change', e => { 
                if (e.target.files.length > 0) handleFileSelect(e.target.files[0]); 
            });
        }
    }

    function initEventListeners() {
        // Main buttons
        if (elements.btnConvert) {
            elements.btnConvert.addEventListener('click', () => { 
                if (!state.isProcessing) startConversion(); 
            });
        }
        if (elements.btnReset) elements.btnReset.addEventListener('click', resetState);
        if (elements.btnDownload) elements.btnDownload.addEventListener('click', downloadFile);
        if (elements.btnConvertAnother) elements.btnConvertAnother.addEventListener('click', resetState);
        if (elements.btnTryAgain) elements.btnTryAgain.addEventListener('click', resetState);

        // Advanced options toggle
        if (elements.toggleOptions && elements.optionsContent) {
            elements.toggleOptions.addEventListener('click', () => {
                elements.toggleOptions.classList.toggle('active');
                elements.optionsContent.classList.toggle('show');
            });
        }

        // Quality slider
        if (elements.qualitySlider && elements.qualityValue) {
            elements.qualitySlider.addEventListener('input', () => {
                elements.qualityValue.textContent = `${elements.qualitySlider.value}%`;
            });
        }

        // Maintain aspect ratio logic
        if (elements.resizeWidth && elements.resizeHeight && elements.maintainAspect) {
            elements.resizeWidth.addEventListener('input', () => {
                if (elements.maintainAspect.checked && state.imageData) {
                    const ratio = state.imageData.width / state.imageData.height;
                    const w = parseInt(elements.resizeWidth.value) || 0;
                    if (w > 0) elements.resizeHeight.value = Math.round(w / ratio);
                }
            });
            elements.resizeHeight.addEventListener('input', () => {
                if (elements.maintainAspect.checked && state.imageData) {
                    const ratio = state.imageData.width / state.imageData.height;
                    const h = parseInt(elements.resizeHeight.value) || 0;
                    if (h > 0) elements.resizeWidth.value = Math.round(h * ratio);
                }
            });
        }

        // Keyboard shortcuts
        document.addEventListener('keydown', e => {
            if (e.key === 'Escape') resetState();
            if (e.key === 'Enter' && state.selectedFormat && !state.isProcessing) {
                if (elements.previewSection && !elements.previewSection.classList.contains('hidden')) {
                    startConversion();
                }
            }
        });

        // Cleanup on page unload
        window.addEventListener('beforeunload', cleanupFiles);
    }

   (function() {
    function init() {
        initElements();
        fetchFeatures();
        initDragAndDrop();
        initEventListeners();
        showSection('upload');
        console.log('%c PixelVault Pro ', 'background: linear-gradient(135deg, #c6a75e, #9a7b3a); color: #0f0f10; font-size: 16px; font-weight: bold; padding: 10px 20px; border-radius: 5px;');
        console.log('%c Advanced Image Engine Ready! ', 'color: #c6a75e;');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();