"""Sai Agent - eye-catching thumbnails and Shorts hook text (free fonts: Anton + Noto, OFL)."""
import os, re, urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

SCRIPT = {'te': 'Telugu', 'hi': 'Devanagari', 'ta': 'Tamil', 'kn': 'Kannada', 'ml': 'Malayalam', 'en': ''}

def font(name, size):
    p = '/tmp/fonts/' + name + '.ttf'
    if not os.path.exists(p):
        os.makedirs('/tmp/fonts', exist_ok=True)
        url = ('https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf' if name == 'Anton' else
               'https://github.com/notofonts/notofonts.github.io/raw/main/fonts/%s/hinted/ttf/%s.ttf' % (name.replace('-Bold', ''), name))
        try: urllib.request.urlretrieve(url, p)
        except Exception as e: print('font download failed', name, e); return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', size)
    return ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)

def local_font(code, size):
    s = SCRIPT.get(code, '')
    return font('NotoSans%s-Bold' % s, size) if s else font('Anton', size)

def wrap(d, text, f, maxw):
    lines, cur = [], ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + ([cur] if cur else [])

def fit(d, text, name_or_code, maxw, maxlines, big, local=False, maxh=99999):
    for size in range(big, 30, -6):
        f = local_font(name_or_code, size) if local else font('Anton', size)
        ls = wrap(d, text, f, maxw)
        if len(ls) <= maxlines and len(ls) * size * 1.08 <= maxh and all(d.textlength(l, font=f) <= maxw for l in ls): return f, ls
    return f, ls[:maxlines]

def draw_text(img, hook, local, code, W, H, vertical=False):
    d = ImageDraw.Draw(img)
    hook = re.sub(r'[^A-Za-z0-9 ?!\'-]', '', hook or '').upper().strip()[:34]
    maxw = int(W * (0.86 if vertical else 0.58))
    x0 = int(W * 0.07) if vertical else 40
    y = int(H * 0.12) if vertical else 50
    lf = lls = None
    if local:
        lf, lls = fit(d, local.strip()[:60], code, maxw, 2, 84 if vertical else 64, local=True)
    room = int(H * 0.4) if vertical else (H - 60 - (int(lf.size * 1.45) * len(lls) + 30 if local else 0) - y)
    f, ls = fit(d, hook, 'Anton', maxw, 3, 170 if vertical else 150, maxh=room)
    for i, l in enumerate(ls):  # alternate yellow / white words lines, thick black outline
        d.text((x0, y), l, font=f, fill='#FFE600' if i % 2 == 0 else '#FFFFFF', stroke_width=max(6, f.size // 14), stroke_fill='black')
        y += int(f.size * 1.08)
    if local:
        lh = int(lf.size * 1.45)
        by = (y + 30) if vertical else (H - 40 - lh * len(lls))
        bw = int(max(d.textlength(l, font=lf) for l in lls)) + 50
        d.rounded_rectangle([x0 - 14, by - 8, x0 - 14 + bw, by + lh * len(lls) + 6], 18, fill='#E1191E')
        for l in lls:
            d.text((x0 + 10, by), l, font=lf, fill='white', stroke_width=2, stroke_fill='#7a0000'); by += lh
    return img

def make_thumb(src, hook, local, code, out='/tmp/thumb.jpg'):
    W, H = 1280, 720
    im = Image.open(src).convert('RGB'); im = im.crop((0, 0, im.width, int(im.height * 0.93)))  # drop free-image mark strip
    s = max(W / im.width, H / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2; im = im.crop((l, t, l + W, t + H))
    im = ImageEnhance.Contrast(im).enhance(1.2); im = ImageEnhance.Color(im).enhance(1.35); im = im.filter(ImageFilter.UnsharpMask(2, 120, 3))
    g = Image.new('L', (W, 1)); [g.putpixel((x, 0), int(215 * max(0, 1 - x / (W * 0.66)) ** 1.3)) for x in range(W)]
    im = Image.composite(Image.new('RGB', (W, H), 'black'), im, g.resize((W, H)))  # dark left side so text pops, subject stays bright on right
    d = ImageDraw.Draw(im); d.rectangle([0, 0, W, 10], fill='#E1191E'); d.rectangle([0, H - 10, W, H], fill='#E1191E')
    draw_text(im, hook, local, code, W, H).save(out, quality=92)
    return out

def make_hook_png(hook, local, code, out='/tmp/hook.png'):
    """Transparent 1080x1920 overlay with the hook text for the first seconds of a Short."""
    W, H = 1080, 1920
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh = Image.new('L', (1, H)); [sh.putpixel((0, y), int(170 * max(0, 1 - y / (H * 0.5)))) for y in range(H)]
    im.paste(Image.new('RGBA', (W, H), (0, 0, 0, 255)), (0, 0), sh.resize((W, H)))
    draw_text(im, hook, local, code, W, H, vertical=True).save(out)
    return out
