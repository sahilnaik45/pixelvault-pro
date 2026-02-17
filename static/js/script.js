(function() {
    const state = { fileId: null, selectedFormat: null, imageData: null, isProcessing: false };

    const $ = id => document.getElementById(id);

    const els = {
        uploadSection: $('upload-section'),
        previewSection: $('preview-section'),
        convertingSection: $('converting-section'),
        successSection: $('success-section'),
        errorSection: $('error-section'),
        uploadZone: $('upload-zone'),
        fileInput: $('file-input'),
        progressCircle: $('progress-circle'),
        progressText: $('progress-text'),
        previewImage: $('preview-image'),
        formatBadge: $('format-badge'),
        fileName: $('file-name'),
        detailFormat: $('detail-format'),
        detailSize: $('detail-size'),
        detailResolution: $('detail-resolution'),
        detailMode: $('detail-mode'),
        formatSelector: $('format-selector'),
        btnConvert: $('btn-convert'),
        btnReset: $('btn-reset'),
        convertingStatus: $('converting-status'),
        summaryOriginal: $('summary-original'),
        summaryConverted: $('summary-converted'),
        sizeComparison: $('size-comparison'),
        finalResolution: $('final-resolution'),
        featuresApplied: $('features-applied'),
        btnDownload: $('btn-download'),
        btnConvertAnother: $('btn-convert-another'),
        errorMessage: $('error-message'),
        btnTryAgain: $('btn-try-again'),
        toastContainer: $('toast-container'),
        toggleOptions: $('toggle-options'),
        optionsContent: $('options-content'),
        removeBg: $('remove-bg'),
        upscaleSelect: $('upscale-select'),
        autoEnhance: $('auto-enhance'),
        hdr: $('hdr'),
        grayscale: $('grayscale'),
        sepia: $('sepia'),
        invert: $('invert'),
        vignette: $('vignette'),
        filterSelect: $('filter-select'),
        rotateSelect: $('rotate-select'),
        flipSelect: $('flip-select'),
        qualitySlider: $('quality-slider'),
        qualityValue: $('quality-value'),
        resizeWidth: $('resize-width'),
        resizeHeight: $('resize-height')
    };

    function showSection(name) {
        ['upload', 'preview', 'converting', 'success', 'error'].forEach(n => {
            const el = els[n + 'Section'];
            if (el) el.classList.toggle('hidden', n !== name);
        });
    }

    function showToast(msg, type = 'success') {
        const t = document.createElement('div');
        t.className = `toast toast-${type}`;
        t.innerHTML = `<i class="bi bi-${type === 'success' ? 'check-circle-fill' : 'exclamation-circle-fill'}"></i><span>${msg}</span>`;
        els.toastContainer.appendChild(t);
        setTimeout(() => t.remove(), 4000);
    }

    function updateProgress(pct) {
        if (els.progressCircle) els.progressCircle.style.strokeDashoffset = 283 - (pct / 100) * 283;
        if (els.progressText) els.progressText.textContent = Math.round(pct) + '%';
    }

    function reset() {
        state.fileId = null;
        state.selectedFormat = null;
        state.imageData = null;
        state.isProcessing = false;
        if (els.fileInput) els.fileInput.value = '';
        if (els.uploadZone) els.uploadZone.classList.remove('uploading', 'dragover');
        if (els.formatSelector) els.formatSelector.innerHTML = '';
        if (els.btnConvert) els.btnConvert.disabled = true;
        
        // Reset all options
        [els.removeBg, els.autoEnhance, els.hdr, els.grayscale, els.sepia, els.invert, els.vignette].forEach(el => {
            if (el) el.checked = false;
        });
        if (els.upscaleSelect) els.upscaleSelect.value = 'none';
        if (els.filterSelect) els.filterSelect.value = 'none';
        if (els.rotateSelect) els.rotateSelect.value = '0';
        if (els.flipSelect) els.flipSelect.value = 'none';
        if (els.qualitySlider) els.qualitySlider.value = 95;
        if (els.qualityValue) els.qualityValue.textContent = '95%';
        if (els.resizeWidth) els.resizeWidth.value = '';
        if (els.resizeHeight) els.resizeHeight.value = '';
        
        updateProgress(0);
        showSection('upload');
    }

    async function handleFile(file) {
        if (!file) return;
        const ext = file.name.split('.').pop().toLowerCase();
        const valid = ['png','jpg','jpeg','webp','bmp','gif','tiff','tif','heic','heif','ico'];
        if (!valid.includes(ext)) { showToast('Unsupported format', 'error'); return; }
        if (file.size > 25 * 1024 * 1024) { showToast('File too large (max 25MB)', 'error'); return; }
        
        state.isProcessing = true;
        els.uploadZone.classList.add('uploading');
        updateProgress(0);
        
        const formData = new FormData();
        formData.append('file', file);
        
        try {
            let p = 0;
            const iv = setInterval(() => { p = Math.min(p + 10, 90); updateProgress(p); }, 100);
            
            const res = await fetch('/api/analyze', { method: 'POST', body: formData });
            clearInterval(iv);
            updateProgress(100);
            
            const data = await res.json();
            if (!data.success) throw new Error(data.error || 'Analysis failed');
            
            state.imageData = data;
            state.fileId = data.file_id;
            
            // Show preview
            els.previewImage.src = URL.createObjectURL(file);
            els.formatBadge.textContent = data.detected_format;
            els.fileName.textContent = data.original_name;
            els.detailFormat.textContent = data.detected_format;
            els.detailSize.textContent = data.file_size_formatted;
            els.detailResolution.textContent = data.resolution;
            els.detailMode.textContent = data.color_mode;
            
            // Build format selector
            els.formatSelector.innerHTML = '';
            data.available_outputs.forEach(fmt => {
                const div = document.createElement('div');
                div.className = 'format-option' + (fmt.is_same ? ' same-format' : '');
                div.innerHTML = `<input type="radio" name="fmt" id="fmt-${fmt.id}" value="${fmt.id}" ${fmt.is_same ? 'disabled' : ''}>
                    <label for="fmt-${fmt.id}"><span class="format-name">${fmt.name}</span><span class="format-ext">.${fmt.extension}</span></label>`;
                els.formatSelector.appendChild(div);
                
                if (!fmt.is_same) {
                    div.querySelector('input').addEventListener('change', () => {
                        state.selectedFormat = fmt.id;
                        els.btnConvert.disabled = false;
                    });
                }
            });
            
            showSection('preview');
            showToast('Image ready!');
        } catch (e) {
            showToast(e.message, 'error');
            showSection('upload');
        } finally {
            state.isProcessing = false;
            els.uploadZone.classList.remove('uploading');
        }
    }

    async function convert() {
        if (!state.fileId || !state.selectedFormat) {
            showToast('Select a format first', 'error');
            return;
        }
        
        state.isProcessing = true;
        showSection('converting');
        
        const opts = {
            file_id: state.fileId,
            target_format: state.selectedFormat,
            remove_bg: els.removeBg?.checked || false,
            upscale: els.upscaleSelect?.value || 'none',
            enhance: els.autoEnhance?.checked || false,
            hdr: els.hdr?.checked || false,
            grayscale: els.grayscale?.checked || false,
            sepia: els.sepia?.checked || false,
            invert: els.invert?.checked || false,
            vignette: els.vignette?.checked || false,
            filter: els.filterSelect?.value || 'none',
            rotate: parseInt(els.rotateSelect?.value || '0'),
            flip: els.flipSelect?.value || 'none',
            quality: parseInt(els.qualitySlider?.value || '95'),
            resize_width: els.resizeWidth?.value ? parseInt(els.resizeWidth.value) : null,
            resize_height: els.resizeHeight?.value ? parseInt(els.resizeHeight.value) : null
        };
        
        // Build status
        let effects = [];
        if (opts.remove_bg) effects.push('Removing BG');
        if (opts.upscale !== 'none') effects.push('Upscaling to ' + opts.upscale.toUpperCase());
        if (opts.enhance) effects.push('Enhancing');
        if (opts.hdr) effects.push('HDR');
        els.convertingStatus.textContent = effects.length ? effects.join(' + ') + '...' : 'Converting...';
        
        try {
            const res = await fetch('/api/convert', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(opts)
            });
            
            const data = await res.json();
            if (!data.success) throw new Error(data.error || 'Conversion failed');
            
            // Show success
            els.summaryOriginal.textContent = `${state.imageData.detected_format} - ${state.imageData.file_size_formatted}`;
            els.summaryConverted.textContent = `${data.target_format} - ${data.output_size_formatted}`;
            
            // Size comparison
            const pct = Math.abs(data.size_change_percent);
            if (data.size_reduced) {
                els.sizeComparison.className = 'size-comparison';
                els.sizeComparison.innerHTML = `<i class="bi bi-graph-down-arrow"></i> ${pct}% smaller`;
            } else if (data.size_change_percent > 0) {
                els.sizeComparison.className = 'size-comparison increased';
                els.sizeComparison.innerHTML = `<i class="bi bi-graph-up-arrow"></i> ${pct}% larger`;
            } else {
                els.sizeComparison.innerHTML = 'Same size';
            }
            
            // Final resolution
            if (data.final_resolution) {
                els.finalResolution.innerHTML = `<i class="bi bi-aspect-ratio"></i> ${data.final_resolution}`;
                els.finalResolution.style.display = 'block';
            }
            
            // Features applied
            els.featuresApplied.innerHTML = '';
            if (data.features_applied && data.features_applied.length) {
                data.features_applied.forEach(f => {
                    const tag = document.createElement('span');
                    tag.className = 'feature-tag';
                    tag.innerHTML = `<i class="bi bi-check"></i> ${f}`;
                    els.featuresApplied.appendChild(tag);
                });
            }
            
            els.btnDownload.onclick = () => {
                window.location.href = data.download_url;
                showToast('Download started!');
            };
            
            showSection('success');
            showToast('Conversion complete!');
        } catch (e) {
            els.errorMessage.textContent = e.message;
            showSection('error');
            showToast(e.message, 'error');
        } finally {
            state.isProcessing = false;
        }
    }

    // Event listeners
    function init() {
        // Drag & Drop
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(e => {
            els.uploadZone?.addEventListener(e, ev => { ev.preventDefault(); ev.stopPropagation(); });
        });
        els.uploadZone?.addEventListener('dragenter', () => els.uploadZone.classList.add('dragover'));
        els.uploadZone?.addEventListener('dragleave', () => els.uploadZone.classList.remove('dragover'));
        els.uploadZone?.addEventListener('drop', e => {
            els.uploadZone.classList.remove('dragover');
            if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
        });
        els.uploadZone?.addEventListener('click', () => els.fileInput?.click());
        els.fileInput?.addEventListener('change', e => {
            if (e.target.files.length) handleFile(e.target.files[0]);
        });
        
        // Buttons
        els.btnConvert?.addEventListener('click', convert);
        els.btnReset?.addEventListener('click', reset);
        els.btnConvertAnother?.addEventListener('click', reset);
        els.btnTryAgain?.addEventListener('click', reset);
        
        // Options toggle
        els.toggleOptions?.addEventListener('click', () => {
            els.toggleOptions.classList.toggle('active');
            els.optionsContent?.classList.toggle('show');
        });
        
        // Quality slider
        els.qualitySlider?.addEventListener('input', () => {
            els.qualityValue.textContent = els.qualitySlider.value + '%';
        });
        
        showSection('upload');
        console.log('%c PixelVault Pro Ready! ', 'background:#c6a75e;color:#0f0f10;padding:10px;border-radius:5px;font-weight:bold');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
