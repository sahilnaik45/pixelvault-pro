(function() {
    'use strict';

    const state = {
        currentFile: null,
        fileId: null,
        convertedFileId: null,
        selectedFormat: null,
        imageData: null,
        isProcessing: false,
        features: { background_removal: false }
    };

    const elements = {
        uploadSection: document.getElementById('upload-section'),
        previewSection: document.getElementById('preview-section'),
        convertingSection: document.getElementById('converting-section'),
        successSection: document.getElementById('success-section'),
        errorSection: document.getElementById('error-section'),
        uploadZone: document.getElementById('upload-zone'),
        fileInput: document.getElementById('file-input'),
        progressCircle: document.getElementById('progress-circle'),
        progressText: document.getElementById('progress-text'),
        previewImage: document.getElementById('preview-image'),
        formatBadge: document.getElementById('format-badge'),
        fileName: document.getElementById('file-name'),
        detailFormat: document.getElementById('detail-format'),
        detailSize: document.getElementById('detail-size'),
        detailResolution: document.getElementById('detail-resolution'),
        detailMode: document.getElementById('detail-mode'),
        formatSelector: document.getElementById('format-selector'),
        btnConvert: document.getElementById('btn-convert'),
        btnReset: document.getElementById('btn-reset'),
        convertingStatus: document.getElementById('converting-status'),
        summaryOriginal: document.getElementById('summary-original'),
        summaryConverted: document.getElementById('summary-converted'),
        sizeComparison: document.getElementById('size-comparison'),
        featuresApplied: document.getElementById('features-applied'),
        btnDownload: document.getElementById('btn-download'),
        btnConvertAnother: document.getElementById('btn-convert-another'),
        errorMessage: document.getElementById('error-message'),
        btnTryAgain: document.getElementById('btn-try-again'),
        toastContainer: document.getElementById('toast-container'),
        toggleOptions: document.getElementById('toggle-options'),
        optionsContent: document.getElementById('options-content'),
        removeBg: document.getElementById('remove-bg'),
        autoEnhance: document.getElementById('auto-enhance'),
        qualitySlider: document.getElementById('quality-slider'),
        qualityValue: document.getElementById('quality-value'),
        resizeWidth: document.getElementById('resize-width'),
        resizeHeight: document.getElementById('resize-height'),
        maintainAspect: document.getElementById('maintain-aspect'),
        bgRemovalOption: document.getElementById('bg-removal-option')
    };

    // Fetch available features
    async function fetchFeatures() {
        try {
            const response = await fetch('/api/features');
            const data = await response.json();
            state.features = data;
            if (!data.background_removal && elements.bgRemovalOption) {
                elements.bgRemovalOption.style.display = 'none';
            }
        } catch (e) { console.warn('Could not fetch features'); }
    }
    fetchFeatures();

    function showSection(sectionName) {
        ['upload', 'preview', 'converting', 'success', 'error'].forEach(name => {
            const section = elements[`${name}Section`];
            if (section) section.classList.toggle('hidden', name !== sectionName);
        });
    }

    function showToast(message, type = 'success') {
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
        elements.progressCircle.style.strokeDashoffset = offset;
        elements.progressText.textContent = `${Math.round(percent)}%`;
    }

    function resetState() {
        state.currentFile = null;
        state.fileId = null;
        state.convertedFileId = null;
        state.selectedFormat = null;
        state.imageData = null;
        state.isProcessing = false;
        elements.fileInput.value = '';
        elements.uploadZone.classList.remove('uploading', 'dragover');
        updateProgress(0);
        elements.formatSelector.innerHTML = '';
        elements.btnConvert.disabled = true;
        if (elements.removeBg) elements.removeBg.checked = false;
        if (elements.autoEnhance) elements.autoEnhance.checked = false;
        if (elements.qualitySlider) elements.qualitySlider.value = 95;
        if (elements.qualityValue) elements.qualityValue.textContent = '95%';
        if (elements.resizeWidth) elements.resizeWidth.value = '';
        if (elements.resizeHeight) elements.resizeHeight.value = '';
        cleanupFiles();
        showSection('upload');
    }

    async function cleanupFiles() {
        const fileIds = [];
        if (state.fileId) fileIds.push(state.fileId);
        if (state.convertedFileId) fileIds.push(state.convertedFileId);
        if (fileIds.length > 0) {
            try { await fetch('/api/cleanup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ file_ids: fileIds }) }); }
            catch (e) {}
        }
    }

    function handleFileSelect(file) {
        if (!file) return;
        const validExtensions = ['png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif', 'tiff', 'tif', 'heic', 'heif', 'ico'];
        const extension = file.name.split('.').pop().toLowerCase();
        if (!validExtensions.includes(extension)) { showToast('Unsupported file format', 'error'); return; }
        if (file.size > 10 * 1024 * 1024) { showToast('File too large. Maximum size is 10MB.', 'error'); return; }
        state.currentFile = file;
        uploadAndAnalyze(file);
    }

    async function uploadAndAnalyze(file) {
        state.isProcessing = true;
        elements.uploadZone.classList.add('uploading');
        updateProgress(0);
        const formData = new FormData();
        formData.append('file', file);
        try {
            let progress = 0;
            const interval = setInterval(() => { progress += Math.random() * 15; if (progress > 90) progress = 90; updateProgress(progress); }, 100);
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
        } catch (error) { showError(error.message); }
        finally { state.isProcessing = false; elements.uploadZone.classList.remove('uploading'); }
    }

    function displayPreview(file, data) {
        const previewUrl = URL.createObjectURL(file);
        elements.previewImage.src = previewUrl;
        elements.previewImage.onload = () => URL.revokeObjectURL(previewUrl);
        elements.formatBadge.textContent = data.detected_format;
        elements.fileName.textContent = data.original_name;
        elements.detailFormat.textContent = data.detected_format;
        elements.detailSize.textContent = data.file_size_formatted;
        elements.detailResolution.textContent = data.resolution;
        elements.detailMode.textContent = data.color_mode;
        buildFormatSelector(data.available_outputs);
    }

    function buildFormatSelector(formats) {
        elements.formatSelector.innerHTML = '';
        state.selectedFormat = null;
        elements.btnConvert.disabled = true;
        formats.forEach(format => {
            const option = document.createElement('div');
            option.className = 'format-option';
            option.innerHTML = `<input type="radio" name="format" id="format-${format.id}" value="${format.id}"><label for="format-${format.id}"><span class="format-name">${format.name}</span><span class="format-ext">.${format.extension}</span></label>`;
            elements.formatSelector.appendChild(option);
            option.querySelector('input').addEventListener('change', () => { state.selectedFormat = format.id; elements.btnConvert.disabled = false; updateBgRemovalVisibility(); });
        });
    }

    function updateBgRemovalVisibility() {
        if (!elements.bgRemovalOption) return;
        const supportsTransparency = ['png', 'webp', 'gif'].includes(state.selectedFormat);
        elements.bgRemovalOption.style.opacity = supportsTransparency ? '1' : '0.5';
        if (elements.removeBg) elements.removeBg.disabled = !supportsTransparency;
    }

    async function startConversion() {
        if (!state.fileId || !state.selectedFormat) { showToast('Please select a target format', 'error'); return; }
        
        const options = {
            file_id: state.fileId,
            target_format: state.selectedFormat,
            remove_bg: elements.removeBg ? elements.removeBg.checked : false,
            enhance: elements.autoEnhance ? elements.autoEnhance.checked : false,
            quality: elements.qualitySlider ? parseInt(elements.qualitySlider.value) : 95,
            resize_width: elements.resizeWidth && elements.resizeWidth.value ? parseInt(elements.resizeWidth.value) : null,
            resize_height: elements.resizeHeight && elements.resizeHeight.value ? parseInt(elements.resizeHeight.value) : null,
            maintain_aspect: elements.maintainAspect ? elements.maintainAspect.checked : true
        };

        state.isProcessing = true;
        showSection('converting');
        
        let statusText = `Converting to ${state.selectedFormat.toUpperCase()}`;
        if (options.remove_bg) statusText += ' + Removing background';
        if (options.enhance) statusText += ' + Enhancing';
        elements.convertingStatus.textContent = statusText + '...';

        try {
            const response = await fetch('/api/convert', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(options) });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.error || 'Conversion failed');
            state.convertedFileId = data.converted_file_id;
            displaySuccess(data);
            showSection('success');
            showToast('Image converted successfully!', 'success');
        } catch (error) { showError(error.message); }
        finally { state.isProcessing = false; }
    }

    function displaySuccess(data) {
        elements.summaryOriginal.textContent = `${state.imageData.detected_format} - ${state.imageData.file_size_formatted}`;
        elements.summaryConverted.textContent = `${data.target_format} - ${data.output_size_formatted}`;
        
        const percentChange = Math.abs(data.size_change_percent);
        if (data.size_reduced) {
            elements.sizeComparison.classList.remove('increased');
            elements.sizeComparison.innerHTML = `<i class="bi bi-graph-down-arrow"></i><span>Size reduced by <strong>${percentChange}%</strong></span>`;
        } else if (data.size_change_percent > 0) {
            elements.sizeComparison.classList.add('increased');
            elements.sizeComparison.innerHTML = `<i class="bi bi-graph-up-arrow"></i><span>Size increased by <strong>${percentChange}%</strong></span>`;
        } else {
            elements.sizeComparison.innerHTML = `<i class="bi bi-dash"></i><span>Size unchanged</span>`;
        }

        // Show features applied
        elements.featuresApplied.innerHTML = '';
        if (data.features_applied && data.features_applied.length > 0) {
            data.features_applied.forEach(feature => {
                const tag = document.createElement('span');
                tag.className = 'feature-tag';
                tag.innerHTML = `<i class="bi bi-check"></i> ${feature}`;
                elements.featuresApplied.appendChild(tag);
            });
        }

        elements.btnDownload.dataset.downloadUrl = data.download_url;
    }

    function downloadFile() {
        const url = elements.btnDownload.dataset.downloadUrl;
        if (!url) { showToast('Download URL not available', 'error'); return; }
        const link = document.createElement('a');
        link.href = url;
        link.download = '';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        showToast('Download started', 'success');
    }

    function showError(message) {
        elements.errorMessage.textContent = message;
        showSection('error');
        showToast(message, 'error');
    }

    function initDragAndDrop() {
        const zone = elements.uploadZone;
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(e => {
            zone.addEventListener(e, ev => { ev.preventDefault(); ev.stopPropagation(); });
            document.body.addEventListener(e, ev => { ev.preventDefault(); ev.stopPropagation(); });
        });
        ['dragenter', 'dragover'].forEach(e => zone.addEventListener(e, () => { if (!state.isProcessing) zone.classList.add('dragover'); }));
        ['dragleave', 'drop'].forEach(e => zone.addEventListener(e, () => zone.classList.remove('dragover')));
        zone.addEventListener('drop', e => { if (!state.isProcessing && e.dataTransfer.files.length > 0) handleFileSelect(e.dataTransfer.files[0]); });
        zone.addEventListener('click', () => { if (!state.isProcessing) elements.fileInput.click(); });
        elements.fileInput.addEventListener('change', e => { if (e.target.files.length > 0) handleFileSelect(e.target.files[0]); });
    }

    function initEventListeners() {
        elements.btnConvert.addEventListener('click', () => { if (!state.isProcessing) startConversion(); });
        elements.btnReset.addEventListener('click', resetState);
        elements.btnDownload.addEventListener('click', downloadFile);
        elements.btnConvertAnother.addEventListener('click', resetState);
        elements.btnTryAgain.addEventListener('click', resetState);

        // Advanced options toggle
        if (elements.toggleOptions) {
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
            let aspectRatio = 1;
            elements.resizeWidth.addEventListener('input', () => {
                if (elements.maintainAspect.checked && state.imageData) {
                    aspectRatio = state.imageData.width / state.imageData.height;
                    const w = parseInt(elements.resizeWidth.value) || 0;
                    if (w > 0) elements.resizeHeight.value = Math.round(w / aspectRatio);
                }
            });
            elements.resizeHeight.addEventListener('input', () => {
                if (elements.maintainAspect.checked && state.imageData) {
                    aspectRatio = state.imageData.width / state.imageData.height;
                    const h = parseInt(elements.resizeHeight.value) || 0;
                    if (h > 0) elements.resizeWidth.value = Math.round(h * aspectRatio);
                }
            });
        }

        document.addEventListener('keydown', e => {
            if (e.key === 'Escape') resetState();
            if (e.key === 'Enter' && state.selectedFormat && !state.isProcessing && !elements.previewSection.classList.contains('hidden')) startConversion();
        });

        window.addEventListener('beforeunload', cleanupFiles);
    }

    function init() {
        initDragAndDrop();
        initEventListeners();
        showSection('upload');
        console.log('%c PixelVault Pro ', 'background: linear-gradient(135deg, #c6a75e, #9a7b3a); color: #0f0f10; font-size: 16px; font-weight: bold; padding: 10px 20px; border-radius: 5px;');
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
