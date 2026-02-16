"""
PixelVault Pro - Universal Image Engine
Advanced Edition with AI Features
"""

import os
import uuid
import io
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_file, render_template
from werkzeug.utils import secure_filename
from PIL import Image, ImageEnhance, ImageFilter
import pillow_heif
import threading
import time

pillow_heif.register_heif_opener()

try:
    from rembg import remove as remove_bg
    REMBG_AVAILABLE = True
    print("[OK] rembg loaded - Background Removal ENABLED")
except ImportError:
    REMBG_AVAILABLE = False
    print("[WARNING] rembg not installed - Background Removal DISABLED")

try:
    import cv2
    import numpy as np
    OPENCV_AVAILABLE = True
    print("[OK] OpenCV loaded - Advanced Filters ENABLED")
except ImportError:
    OPENCV_AVAILABLE = False
    print("[WARNING] OpenCV not installed")

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(32).hex()
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
app.config['CONVERTED_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'converted')

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['CONVERTED_FOLDER'], exist_ok=True)

SUPPORTED_INPUT_FORMATS = {
    'png': {'mime': 'image/png', 'name': 'PNG'},
    'jpg': {'mime': 'image/jpeg', 'name': 'JPEG'},
    'jpeg': {'mime': 'image/jpeg', 'name': 'JPEG'},
    'webp': {'mime': 'image/webp', 'name': 'WebP'},
    'bmp': {'mime': 'image/bmp', 'name': 'BMP'},
    'gif': {'mime': 'image/gif', 'name': 'GIF'},
    'tiff': {'mime': 'image/tiff', 'name': 'TIFF'},
    'tif': {'mime': 'image/tiff', 'name': 'TIFF'},
    'heic': {'mime': 'image/heic', 'name': 'HEIC'},
    'heif': {'mime': 'image/heif', 'name': 'HEIF'},
    'ico': {'mime': 'image/x-icon', 'name': 'ICO'}
}

SUPPORTED_OUTPUT_FORMATS = {
    'png': {'mime': 'image/png', 'name': 'PNG', 'extension': 'png'},
    'jpeg': {'mime': 'image/jpeg', 'name': 'JPEG', 'extension': 'jpg'},
    'webp': {'mime': 'image/webp', 'name': 'WebP', 'extension': 'webp'},
    'bmp': {'mime': 'image/bmp', 'name': 'BMP', 'extension': 'bmp'},
    'gif': {'mime': 'image/gif', 'name': 'GIF', 'extension': 'gif'},
    'tiff': {'mime': 'image/tiff', 'name': 'TIFF', 'extension': 'tiff'},
    'ico': {'mime': 'image/x-icon', 'name': 'ICO', 'extension': 'ico'}
}

def get_file_extension(filename):
    return filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''

def is_allowed_file(filename):
    return get_file_extension(filename) in SUPPORTED_INPUT_FORMATS

def generate_unique_filename(ext):
    return f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex}.{ext}"

def format_file_size(size):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"

def normalize_format(fmt):
    if not fmt:
        return ''
    fmt = fmt.lower()
    if fmt in ('jpg', 'jpeg'):
        return 'jpeg'
    if fmt in ('tif', 'tiff'):
        return 'tiff'
    return fmt


class ImageProcessor:
    @staticmethod
    def remove_background(img):
        if not REMBG_AVAILABLE:
            raise ValueError("rembg not installed. Run: pip install rembg")
        buf = io.BytesIO()
        img.convert('RGBA').save(buf, format='PNG')
        buf.seek(0)
        result = remove_bg(buf.getvalue())
        return Image.open(io.BytesIO(result))
    
    @staticmethod
    def enhance(img, brightness=1.0, contrast=1.0, sharpness=1.0, saturation=1.0):
        if img.mode == 'RGBA':
            r, g, b, a = img.split()
            rgb = Image.merge('RGB', (r, g, b))
        else:
            rgb = img.convert('RGB')
            a = None
        
        if brightness != 1.0:
            rgb = ImageEnhance.Brightness(rgb).enhance(brightness)
        if contrast != 1.0:
            rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
        if sharpness != 1.0:
            rgb = ImageEnhance.Sharpness(rgb).enhance(sharpness)
        if saturation != 1.0:
            rgb = ImageEnhance.Color(rgb).enhance(saturation)
        
        if a:
            r, g, b = rgb.split()
            return Image.merge('RGBA', (r, g, b, a))
        return rgb
    
    @staticmethod
    def auto_enhance(img):
        return ImageProcessor.enhance(img, 1.05, 1.15, 1.3, 1.1)
    
    @staticmethod
    def apply_filter(img, name):
        filters = {
            'blur': ImageFilter.GaussianBlur(2),
            'sharpen': ImageFilter.SHARPEN,
            'smooth': ImageFilter.SMOOTH_MORE,
            'edge_enhance': ImageFilter.EDGE_ENHANCE_MORE,
            'emboss': ImageFilter.EMBOSS,
            'contour': ImageFilter.CONTOUR,
            'detail': ImageFilter.DETAIL
        }
        if name in filters:
            if img.mode == 'RGBA':
                r, g, b, a = img.split()
                rgb = Image.merge('RGB', (r, g, b)).filter(filters[name])
                r2, g2, b2 = rgb.split()
                return Image.merge('RGBA', (r2, g2, b2, a))
            return img.convert('RGB').filter(filters[name])
        return img
    
    @staticmethod
    def grayscale(img):
        if img.mode == 'RGBA':
            r, g, b, a = img.split()
            gray = img.convert('L').convert('RGB')
            r2, g2, b2 = gray.split()
            return Image.merge('RGBA', (r2, g2, b2, a))
        return img.convert('L').convert('RGB')
    
    @staticmethod
    def invert(img):
        from PIL import ImageOps
        if img.mode == 'RGBA':
            r, g, b, a = img.split()
            inv = ImageOps.invert(Image.merge('RGB', (r, g, b)))
            r2, g2, b2 = inv.split()
            return Image.merge('RGBA', (r2, g2, b2, a))
        return ImageOps.invert(img.convert('RGB'))
    
    @staticmethod
    def resize(img, w=None, h=None, keep_ratio=True):
        ow, oh = img.size
        if w and h and not keep_ratio:
            return img.resize((w, h), Image.Resampling.LANCZOS)
        if w and not h:
            h = int(oh * w / ow)
        elif h and not w:
            w = int(ow * h / oh)
        elif w and h:
            ratio = min(w/ow, h/oh)
            w, h = int(ow*ratio), int(oh*ratio)
        else:
            return img
        return img.resize((w, h), Image.Resampling.LANCZOS)
    
    @staticmethod
    def rotate(img, angle):
        return img.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    
    @staticmethod
    def flip(img, direction):
        if direction == 'horizontal':
            return img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        elif direction == 'vertical':
            return img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        return img
    
    @staticmethod
    def add_bg(img, color=(255,255,255)):
        if img.mode in ('RGBA', 'LA', 'PA'):
            bg = Image.new('RGB', img.size, color)
            if img.mode != 'RGBA':
                img = img.convert('RGBA')
            bg.paste(img, mask=img.split()[-1])
            return bg
        return img


class ImageConverter:
    @staticmethod
    def detect(path):
        with Image.open(path) as img:
            return {
                'format': img.format.lower() if img.format else None,
                'mode': img.mode,
                'width': img.size[0],
                'height': img.size[1],
                'has_alpha': img.mode in ('RGBA', 'LA', 'PA')
            }
    
    @staticmethod
    def convert(src, target_fmt, out_path, opts=None):
        opts = opts or {}
        target_fmt = target_fmt.lower()
        features = []
        
        with Image.open(src) as img:
            proc = img.copy()
            
            if opts.get('remove_bg'):
                if target_fmt in ('png', 'webp', 'tiff'):
                    proc = ImageProcessor.remove_background(proc)
                    features.append('Background Removed')
                else:
                    raise ValueError("Background removal needs PNG/WebP output")
            
            if opts.get('enhance'):
                proc = ImageProcessor.auto_enhance(proc)
                features.append('Auto Enhanced')
            
            filt = opts.get('filter', 'none')
            if filt != 'none':
                proc = ImageProcessor.apply_filter(proc, filt)
                features.append(f'Filter: {filt.title()}')
            
            if opts.get('grayscale'):
                proc = ImageProcessor.grayscale(proc)
                features.append('Grayscale')
            
            if opts.get('invert'):
                proc = ImageProcessor.invert(proc)
                features.append('Inverted')
            
            rot = opts.get('rotate', 0)
            if rot:
                proc = ImageProcessor.rotate(proc, int(rot))
                features.append(f'Rotated {rot}°')
            
            flip = opts.get('flip', 'none')
            if flip != 'none':
                proc = ImageProcessor.flip(proc, flip)
                features.append(f'Flipped {flip}')
            
            rw, rh = opts.get('resize_width'), opts.get('resize_height')
            if rw or rh:
                proc = ImageProcessor.resize(proc, int(rw) if rw else None, int(rh) if rh else None)
                features.append('Resized')
            
            quality = int(opts.get('quality', 95))
            bg = tuple(opts.get('bg_color', [255,255,255]))
            
            if target_fmt == 'jpeg':
                if proc.mode in ('RGBA', 'LA', 'PA', 'P'):
                    proc = ImageProcessor.add_bg(proc.convert('RGBA'), bg)
                elif proc.mode not in ('RGB', 'L'):
                    proc = proc.convert('RGB')
                proc.save(out_path, 'JPEG', quality=quality, optimize=True)
            
            elif target_fmt == 'png':
                if proc.mode not in ('RGB', 'RGBA', 'L', 'LA', 'P'):
                    proc = proc.convert('RGBA')
                proc.save(out_path, 'PNG', optimize=True)
            
            elif target_fmt == 'webp':
                if proc.mode not in ('RGB', 'RGBA'):
                    proc = proc.convert('RGBA')
                proc.save(out_path, 'WEBP', quality=quality)
            
            elif target_fmt == 'bmp':
                proc = ImageProcessor.add_bg(proc, bg) if proc.mode == 'RGBA' else proc.convert('RGB')
                proc.save(out_path, 'BMP')
            
            elif target_fmt == 'gif':
                proc = proc.convert('P', palette=Image.Palette.ADAPTIVE, colors=256)
                proc.save(out_path, 'GIF')
            
            elif target_fmt == 'tiff':
                proc.save(out_path, 'TIFF', compression='lzw')
            
            elif target_fmt == 'ico':
                proc = proc.convert('RGBA')
                if proc.width > 256 or proc.height > 256:
                    proc.thumbnail((256, 256), Image.Resampling.LANCZOS)
                proc.save(out_path, 'ICO')
            
            return {'features_applied': features}


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/features')
def api_features():
    return jsonify({
        'background_removal': REMBG_AVAILABLE,
        'opencv': OPENCV_AVAILABLE,
        'enhancement': True,
        'filters': True
    })

@app.route('/api/formats')
def api_formats():
    return jsonify({
        'input_formats': list(SUPPORTED_INPUT_FORMATS.keys()),
        'output_formats': [{'id': k, **v} for k, v in SUPPORTED_OUTPUT_FORMATS.items()]
    })

@app.route('/api/analyze', methods=['POST'])
def api_analyze():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file'}), 400
    
    f = request.files['file']
    if not f.filename or not is_allowed_file(f.filename):
        return jsonify({'success': False, 'error': 'Invalid file'}), 400
    
    ext = get_file_extension(f.filename)
    fname = generate_unique_filename(ext)
    path = os.path.join(app.config['UPLOAD_FOLDER'], fname)
    
    try:
        f.save(path)
        info = ImageConverter.detect(path)
        size = os.path.getsize(path)
        detected = info['format'] or ext
        norm = normalize_format(detected)
        
        outputs = [{'id': k, 'name': v['name'], 'extension': v['extension'], 
                    'is_same': normalize_format(k) == norm} 
                   for k, v in SUPPORTED_OUTPUT_FORMATS.items()]
        
        return jsonify({
            'success': True,
            'file_id': fname,
            'original_name': f.filename,
            'detected_format': detected.upper(),
            'file_size': size,
            'file_size_formatted': format_file_size(size),
            'width': info['width'],
            'height': info['height'],
            'resolution': f"{info['width']} x {info['height']}",
            'color_mode': info['mode'],
            'has_alpha': info['has_alpha'],
            'available_outputs': outputs,
            'features': {'background_removal': REMBG_AVAILABLE}
        })
    except Exception as e:
        if os.path.exists(path):
            os.remove(path)
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/convert', methods=['POST'])
def api_convert():
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': 'No data'}), 400
    
    file_id = data.get('file_id')
    target = data.get('target_format', '').lower()
    
    if not file_id or not target or target not in SUPPORTED_OUTPUT_FORMATS:
        return jsonify({'success': False, 'error': 'Invalid params'}), 400
    
    src = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(file_id))
    if not os.path.exists(src):
        return jsonify({'success': False, 'error': 'File not found'}), 404
    
    opts = {
        'remove_bg': data.get('remove_bg', False),
        'enhance': data.get('enhance', False),
        'filter': data.get('filter', 'none'),
        'grayscale': data.get('grayscale', False),
        'invert': data.get('invert', False),
        'rotate': data.get('rotate', 0),
        'flip': data.get('flip', 'none'),
        'resize_width': data.get('resize_width'),
        'resize_height': data.get('resize_height'),
        'quality': data.get('quality', 95),
        'bg_color': data.get('bg_color', [255,255,255])
    }
    
    try:
        out_ext = SUPPORTED_OUTPUT_FORMATS[target]['extension']
        out_name = generate_unique_filename(out_ext)
        out_path = os.path.join(app.config['CONVERTED_FOLDER'], out_name)
        
        result = ImageConverter.convert(src, target, out_path, opts)
        
        in_size = os.path.getsize(src)
        out_size = os.path.getsize(out_path)
        change = out_size - in_size
        pct = (change / in_size * 100) if in_size else 0
        
        return jsonify({
            'success': True,
            'converted_file_id': out_name,
            'target_format': target.upper(),
            'input_size_formatted': format_file_size(in_size),
            'output_size_formatted': format_file_size(out_size),
            'size_change_percent': round(pct, 1),
            'size_reduced': change < 0,
            'download_url': f'/api/download/{out_name}',
            'features_applied': result.get('features_applied', [])
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/download/<filename>')
def api_download(filename):
    path = os.path.join(app.config['CONVERTED_FOLDER'], secure_filename(filename))
    if not os.path.exists(path):
        return jsonify({'error': 'Not found'}), 404
    ext = get_file_extension(filename)
    mime = SUPPORTED_OUTPUT_FORMATS.get(ext, {}).get('mime', 'application/octet-stream')
    return send_file(path, mimetype=mime, as_attachment=True, download_name=f"converted.{ext}")

@app.route('/api/cleanup', methods=['POST'])
def api_cleanup():
    data = request.get_json() or {}
    for fid in data.get('file_ids', []):
        for folder in [app.config['UPLOAD_FOLDER'], app.config['CONVERTED_FOLDER']]:
            p = os.path.join(folder, secure_filename(fid))
            if os.path.exists(p):
                try: os.remove(p)
                except: pass
    return jsonify({'success': True})

if __name__ == '__main__':
    print("\n" + "="*60)
    print("  PixelVault Pro - Universal Image Engine")
    print("  Advanced Edition")
    print("="*60)
    print(f"  Server: http://127.0.0.1:5000")
    print(f"  Background Removal: {'YES' if REMBG_AVAILABLE else 'NO'}")
    print(f"  OpenCV: {'YES' if OPENCV_AVAILABLE else 'NO'}")
    print("="*60 + "\n")
    app.run(debug=True, host='127.0.0.1', port=5000)