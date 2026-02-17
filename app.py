"""
PixelVault Pro - Universal Image Engine
Features: Remove.bg + AI Upscaler (16K) + Filters + Enhancements
"""

import os
import uuid
import io
import requests
from datetime import datetime
from flask import Flask, request, jsonify, send_file, render_template
from werkzeug.utils import secure_filename
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import pillow_heif

pillow_heif.register_heif_opener()

# ============ API KEYS ============
REMOVEBG_API_KEY = os.environ.get('REMOVEBG_API_KEY', '')
DEEPAI_API_KEY = os.environ.get('DEEPAI_API_KEY', '')

# Feature availability
REMOVEBG_AVAILABLE = bool(REMOVEBG_API_KEY)
UPSCALE_AVAILABLE = bool(DEEPAI_API_KEY)

print("\n" + "="*50)
print("  PixelVault Pro - Feature Status")
print("="*50)
print(f"  Remove.bg: {'✅ ENABLED' if REMOVEBG_AVAILABLE else '❌ DISABLED (Set REMOVEBG_API_KEY)'}")
print(f"  AI Upscale: {'✅ ENABLED' if UPSCALE_AVAILABLE else '❌ DISABLED (Set DEEPAI_API_KEY)'}")
print("="*50 + "\n")

# ============ APP CONFIG ============
app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(32).hex()
app.config['MAX_CONTENT_LENGTH'] = 25 * 1024 * 1024  # 25MB for upscaled images
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
app.config['CONVERTED_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'converted')

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['CONVERTED_FOLDER'], exist_ok=True)

# ============ SUPPORTED FORMATS ============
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

# Upscale presets
UPSCALE_PRESETS = {
    '2x': 2,
    '4x': 4,
    '8x': 8,
    'hd': (1920, 1080),
    'fullhd': (1920, 1080),
    '2k': (2560, 1440),
    '4k': (3840, 2160),
    '8k': (7680, 4320),
    '16k': (15360, 8640)
}

# ============ HELPER FUNCTIONS ============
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


# ============ IMAGE PROCESSOR CLASS ============
class ImageProcessor:
    
    @staticmethod
    def remove_background(img):
        """Remove background using Remove.bg API"""
        if not REMOVEBG_API_KEY:
            raise ValueError("Background removal not configured. Set REMOVEBG_API_KEY.")
        
        # Convert to bytes
        img_bytes = io.BytesIO()
        save_format = 'PNG' if img.mode == 'RGBA' else 'JPEG'
        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGB')
        img.save(img_bytes, format=save_format)
        img_bytes.seek(0)
        
        try:
            response = requests.post(
                'https://api.remove.bg/v1.0/removebg',
                files={'image_file': ('image.png', img_bytes, 'image/png')},
                data={'size': 'auto'},
                headers={'X-Api-Key': REMOVEBG_API_KEY},
                timeout=120
            )
            
            if response.status_code == 200:
                return Image.open(io.BytesIO(response.content))
            elif response.status_code == 402:
                raise ValueError("Remove.bg credits exhausted. Get more at remove.bg")
            elif response.status_code == 403:
                raise ValueError("Invalid Remove.bg API key")
            else:
                error = response.json().get('errors', [{}])[0].get('title', 'Unknown error')
                raise ValueError(f"Remove.bg error: {error}")
        except requests.exceptions.Timeout:
            raise ValueError("Background removal timeout. Try smaller image.")
        except requests.exceptions.RequestException as e:
            raise ValueError(f"Network error: {str(e)}")
    
    @staticmethod
    def ai_upscale(img):
        """AI Upscale using Deep AI API (2x each call)"""
        if not DEEPAI_API_KEY:
            raise ValueError("AI Upscale not configured. Set DEEPAI_API_KEY.")
        
        # Convert to bytes
        img_bytes = io.BytesIO()
        if img.mode == 'RGBA':
            # Deep AI doesn't handle RGBA well, convert to RGB
            bg = Image.new('RGB', img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        
        try:
            response = requests.post(
                "https://api.deepai.org/api/torch-srgan",
                files={'image': img_bytes},
                headers={'api-key': DEEPAI_API_KEY},
                timeout=180
            )
            
            if response.status_code == 200:
                result = response.json()
                if 'output_url' in result:
                    # Download the upscaled image
                    img_response = requests.get(result['output_url'], timeout=120)
                    if img_response.status_code == 200:
                        return Image.open(io.BytesIO(img_response.content))
                raise ValueError("Failed to get upscaled image")
            else:
                raise ValueError(f"Deep AI error: {response.text}")
        except requests.exceptions.Timeout:
            raise ValueError("AI upscale timeout. Try smaller image.")
        except Exception as e:
            raise ValueError(f"Upscale error: {str(e)}")
    
    @staticmethod
    def upscale_image(img, target):
        """
        Upscale image to target resolution
        target can be: '2x', '4x', '8x', 'hd', '2k', '4k', '8k', '16k', or (width, height) tuple
        """
        original_size = img.size
        
        # Parse target
        if isinstance(target, str):
            target = target.lower()
            if target in UPSCALE_PRESETS:
                preset = UPSCALE_PRESETS[target]
                if isinstance(preset, int):
                    # Multiplier (2x, 4x, etc.)
                    target_size = (original_size[0] * preset, original_size[1] * preset)
                else:
                    # Resolution (4k, 8k, etc.)
                    target_size = preset
            else:
                raise ValueError(f"Unknown upscale preset: {target}")
        elif isinstance(target, (tuple, list)) and len(target) == 2:
            target_size = tuple(target)
        else:
            raise ValueError("Invalid upscale target")
        
        # Calculate how many AI upscale passes needed
        current_w, current_h = original_size
        target_w, target_h = target_size
        
        # If AI upscale available and image needs significant upscaling
        if UPSCALE_AVAILABLE and (target_w > current_w * 1.5 or target_h > current_h * 1.5):
            # Use AI upscale for better quality
            upscale_passes = 0
            while current_w < target_w or current_h < target_h:
                if upscale_passes >= 3:  # Max 3 AI passes (8x total)
                    break
                try:
                    img = ImageProcessor.ai_upscale(img)
                    current_w, current_h = img.size
                    upscale_passes += 1
                    print(f"AI Upscale pass {upscale_passes}: {current_w}x{current_h}")
                except Exception as e:
                    print(f"AI upscale failed: {e}, falling back to LANCZOS")
                    break
        
        # Final resize to exact target (using high-quality LANCZOS)
        if img.size != target_size:
            # Maintain aspect ratio
            img.thumbnail(target_size, Image.Resampling.LANCZOS)
            
            # If exact size needed, resize without aspect ratio
            if img.size != target_size:
                # Create canvas with exact size
                canvas = Image.new('RGBA' if img.mode == 'RGBA' else 'RGB', target_size, (255, 255, 255))
                # Paste centered
                x = (target_size[0] - img.size[0]) // 2
                y = (target_size[1] - img.size[1]) // 2
                canvas.paste(img, (x, y))
                img = canvas
        
        return img
    
    @staticmethod
    def smart_upscale(img, target_resolution):
        """
        Smart upscale - combines AI upscaling with LANCZOS for best quality
        Supports: 2x, 4x, 8x, HD, 2K, 4K, 8K, 16K
        """
        original_w, original_h = img.size
        
        # Parse resolution
        target = target_resolution.lower().strip()
        
        if target in ('2x', '4x', '8x'):
            multiplier = int(target[0])
            target_w = original_w * multiplier
            target_h = original_h * multiplier
        elif target in ('hd', 'fullhd', '1080p'):
            target_w, target_h = 1920, 1080
        elif target in ('2k', '1440p'):
            target_w, target_h = 2560, 1440
        elif target in ('4k', '2160p', 'uhd'):
            target_w, target_h = 3840, 2160
        elif target in ('8k', '4320p'):
            target_w, target_h = 7680, 4320
        elif target in ('16k', '8640p'):
            target_w, target_h = 15360, 8640
        else:
            # Try to parse as WxH
            try:
                parts = target.replace('x', ',').replace('*', ',').split(',')
                target_w, target_h = int(parts[0]), int(parts[1])
            except:
                raise ValueError(f"Unknown resolution: {target_resolution}")
        
        # Calculate scale factor
        scale_w = target_w / original_w
        scale_h = target_h / original_h
        scale_factor = max(scale_w, scale_h)
        
        print(f"Upscaling: {original_w}x{original_h} -> {target_w}x{target_h} ({scale_factor:.1f}x)")
        
        # Strategy: Use AI upscale if available and scale > 1.5x
        if UPSCALE_AVAILABLE and scale_factor > 1.5:
            current_img = img
            passes = 0
            max_passes = 4  # 2^4 = 16x max with AI
            
            while passes < max_passes:
                current_w, current_h = current_img.size
                if current_w >= target_w and current_h >= target_h:
                    break
                
                try:
                    print(f"  AI Upscale pass {passes + 1}...")
                    current_img = ImageProcessor.ai_upscale(current_img)
                    passes += 1
                except Exception as e:
                    print(f"  AI upscale failed: {e}")
                    break
            
            img = current_img
        
        # Final resize to exact dimensions using LANCZOS
        if img.size[0] != target_w or img.size[1] != target_h:
            # Calculate aspect-ratio preserving size
            orig_ratio = original_w / original_h
            target_ratio = target_w / target_h
            
            if orig_ratio > target_ratio:
                # Image is wider
                new_w = target_w
                new_h = int(target_w / orig_ratio)
            else:
                # Image is taller
                new_h = target_h
                new_w = int(target_h * orig_ratio)
            
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        
        return img
    
    @staticmethod
    def enhance(img, brightness=1.0, contrast=1.0, sharpness=1.0, saturation=1.0):
        """Apply image enhancements"""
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
        """Auto-enhance with optimal settings"""
        return ImageProcessor.enhance(img, 1.05, 1.15, 1.3, 1.1)
    
    @staticmethod
    def hdr_effect(img):
        """Apply HDR-like effect"""
        img = ImageProcessor.enhance(img, 1.1, 1.4, 1.5, 1.2)
        return img
    
    @staticmethod
    def apply_filter(img, name):
        """Apply image filters"""
        filters = {
            'blur': ImageFilter.GaussianBlur(2),
            'sharpen': ImageFilter.SHARPEN,
            'smooth': ImageFilter.SMOOTH_MORE,
            'edge_enhance': ImageFilter.EDGE_ENHANCE_MORE,
            'emboss': ImageFilter.EMBOSS,
            'contour': ImageFilter.CONTOUR,
            'detail': ImageFilter.DETAIL,
            'edge': ImageFilter.FIND_EDGES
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
        if img.mode == 'RGBA':
            r, g, b, a = img.split()
            inv = ImageOps.invert(Image.merge('RGB', (r, g, b)))
            r2, g2, b2 = inv.split()
            return Image.merge('RGBA', (r2, g2, b2, a))
        return ImageOps.invert(img.convert('RGB'))
    
    @staticmethod
    def sepia(img):
        """Apply sepia tone"""
        if img.mode == 'RGBA':
            r, g, b, a = img.split()
            rgb = Image.merge('RGB', (r, g, b))
        else:
            rgb = img.convert('RGB')
            a = None
        
        pixels = rgb.load()
        for i in range(rgb.width):
            for j in range(rgb.height):
                r, g, b = pixels[i, j]
                tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                pixels[i, j] = (min(255, tr), min(255, tg), min(255, tb))
        
        if a:
            r, g, b = rgb.split()
            return Image.merge('RGBA', (r, g, b, a))
        return rgb
    
    @staticmethod
    def vignette(img, strength=0.5):
        """Apply vignette effect"""
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Create vignette mask
        w, h = img.size
        mask = Image.new('L', (w, h), 0)
        
        for x in range(w):
            for y in range(h):
                # Distance from center
                dx = (x - w/2) / (w/2)
                dy = (y - h/2) / (h/2)
                d = (dx*dx + dy*dy) ** 0.5
                # Vignette value
                v = 1 - (d * strength)
                v = max(0, min(1, v))
                mask.putpixel((x, y), int(v * 255))
        
        # Apply mask
        result = Image.composite(img, Image.new('RGB', img.size, (0, 0, 0)), mask)
        return result
    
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
    def add_bg(img, color=(255, 255, 255)):
        if img.mode in ('RGBA', 'LA', 'PA'):
            bg = Image.new('RGB', img.size, color)
            if img.mode != 'RGBA':
                img = img.convert('RGBA')
            bg.paste(img, mask=img.split()[-1])
            return bg
        return img


# ============ IMAGE CONVERTER CLASS ============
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
            
            # 1. BACKGROUND REMOVAL (First)
            if opts.get('remove_bg'):
                if target_fmt in ('png', 'webp', 'tiff'):
                    proc = ImageProcessor.remove_background(proc)
                    features.append('Background Removed')
                else:
                    raise ValueError("Background removal needs PNG/WebP output")
            
            # 2. AI UPSCALE
            upscale = opts.get('upscale', 'none')
            if upscale and upscale != 'none':
                proc = ImageProcessor.smart_upscale(proc, upscale)
                features.append(f'Upscaled to {upscale.upper()}')
            
            # 3. ENHANCEMENTS
            if opts.get('enhance'):
                proc = ImageProcessor.auto_enhance(proc)
                features.append('Auto Enhanced')
            
            if opts.get('hdr'):
                proc = ImageProcessor.hdr_effect(proc)
                features.append('HDR Effect')
            
            # 4. FILTERS
            filt = opts.get('filter', 'none')
            if filt and filt != 'none':
                proc = ImageProcessor.apply_filter(proc, filt)
                features.append(f'Filter: {filt.title()}')
            
            if opts.get('grayscale'):
                proc = ImageProcessor.grayscale(proc)
                features.append('Grayscale')
            
            if opts.get('sepia'):
                proc = ImageProcessor.sepia(proc)
                features.append('Sepia')
            
            if opts.get('invert'):
                proc = ImageProcessor.invert(proc)
                features.append('Inverted')
            
            if opts.get('vignette'):
                proc = ImageProcessor.vignette(proc)
                features.append('Vignette')
            
            # 5. TRANSFORMS
            rot = opts.get('rotate', 0)
            if rot:
                proc = ImageProcessor.rotate(proc, int(rot))
                features.append(f'Rotated {rot}°')
            
            flip = opts.get('flip', 'none')
            if flip and flip != 'none':
                proc = ImageProcessor.flip(proc, flip)
                features.append(f'Flipped {flip}')
            
            # 6. RESIZE (if not using upscale)
            if not upscale or upscale == 'none':
                rw, rh = opts.get('resize_width'), opts.get('resize_height')
                if rw or rh:
                    proc = ImageProcessor.resize(proc, int(rw) if rw else None, int(rh) if rh else None)
                    features.append('Resized')
            
            # 7. SAVE
            quality = int(opts.get('quality', 95))
            bg = tuple(opts.get('bg_color', [255, 255, 255]))
            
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
            
            final_w, final_h = proc.size
            return {
                'features_applied': features,
                'final_width': final_w,
                'final_height': final_h
            }


# ============ ROUTES ============
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/offline.html')
def offline():
    return render_template('offline.html')

@app.route('/api/features')
def api_features():
    return jsonify({
        'background_removal': REMOVEBG_AVAILABLE,
        'ai_upscale': UPSCALE_AVAILABLE,
        'upscale_presets': list(UPSCALE_PRESETS.keys()),
        'enhancement': True,
        'filters': True,
        'resize': True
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
            'features': {
                'background_removal': REMOVEBG_AVAILABLE,
                'ai_upscale': UPSCALE_AVAILABLE
            }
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
        'upscale': data.get('upscale', 'none'),
        'enhance': data.get('enhance', False),
        'hdr': data.get('hdr', False),
        'filter': data.get('filter', 'none'),
        'grayscale': data.get('grayscale', False),
        'sepia': data.get('sepia', False),
        'invert': data.get('invert', False),
        'vignette': data.get('vignette', False),
        'rotate': data.get('rotate', 0),
        'flip': data.get('flip', 'none'),
        'resize_width': data.get('resize_width'),
        'resize_height': data.get('resize_height'),
        'quality': data.get('quality', 95),
        'bg_color': data.get('bg_color', [255, 255, 255])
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
            'features_applied': result.get('features_applied', []),
            'final_resolution': f"{result.get('final_width', 0)} x {result.get('final_height', 0)}"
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
    return send_file(path, mimetype=mime, as_attachment=True, download_name=f"pixelvault_converted.{ext}")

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


# ============ MAIN ============
if __name__ == '__main__':
    print("\n" + "="*60)
    print("  PixelVault Pro - Universal Image Engine")
    print("  Remove.bg + AI Upscaler (16K)")
    print("="*60)
    print(f"  Server: http://127.0.0.1:5000")
    print(f"  Background Removal: {'✅' if REMOVEBG_AVAILABLE else '❌'}")
    print(f"  AI Upscale (16K): {'✅' if UPSCALE_AVAILABLE else '❌'}")
    print("="*60 + "\n")
    app.run(debug=True, host='127.0.0.1', port=5000)