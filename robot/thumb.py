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


# ---------- 3 different big-creator styles per video (the robot tests each one and keeps the one with most views) ----------
def _cover(src, W, H):
    im = Image.open(src).convert('RGB'); im = im.crop((0, 0, im.width, int(im.height * 0.93)))
    s = max(W / im.width, H / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2; im = im.crop((l, t, l + W, t + H))
    im = ImageEnhance.Contrast(im).enhance(1.22); im = ImageEnhance.Color(im).enhance(1.4)
    return im.filter(ImageFilter.UnsharpMask(2, 130, 3))

def _badge(d, xy, text, code, bg, fg='white', size=46, right=False):
    f = local_font(code, size) if re.search(r'[^\x00-\x7f]', text) else font('Anton', size)
    w = int(d.textlength(text, font=f)) + 36; h = int(size * 1.5)
    x, y = xy; x = x - w if right else x
    d.rounded_rectangle([x, y, x + w, y + h], 14, fill=bg, outline='white', width=4)
    d.text((x + 18, y + h // 2), text, font=f, fill=fg, anchor='lm')

def _arrow(d, x, y, s=1.0, color='#FFE600'):
    pts = [(0, 30), (110, 30), (110, 0), (170, 55), (110, 110), (110, 80), (0, 80)]
    pts = [(x + px * s, y + py * s) for px, py in pts]
    d.polygon(pts, fill=color, outline='black'); d.line(pts + [pts[0]], fill='black', width=6)

def _glow(im, box, color=(255, 230, 0)):
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).ellipse(box, fill=255); m = m.filter(ImageFilter.GaussianBlur(40))
    return Image.composite(Image.new('RGB', im.size, color), im, m.point(lambda v: v * 0.45))

def badges(info):
    lang = {'te': 'తెలుగు', 'hi': 'हिंदी', 'ta': 'தமிழ்', 'kn': 'ಕನ್ನಡ', 'ml': 'മലയാളം', 'en': 'ENGLISH'}
    return (info.get('badge') or 'NEW').upper()[:14], lang.get(info.get('code', 'te'), '')

def make_variants(imgs, info, out_prefix='/tmp/thumbv'):
    """imgs: 2-3 picture files of the video. info: hook, local (title in viewer language), code, badge (e.g. EP 3 / NEW / 10 FACTS), sub (2nd short line)."""
    W, H = 1280, 720; code = info.get('code', 'te'); hook = info.get('hook', ''); local = info.get('local', ''); b1, lb = badges(info)
    outs = []
    # A: subject right + glow, 2-colour hook left, title box, badges
    im = _cover(imgs[0], W, H); im = _glow(im, (W * 0.5, H * 0.05, W * 1.05, H * 0.95))
    g = Image.new('L', (W, 1)); [g.putpixel((x, 0), int(220 * max(0, 1 - x / (W * 0.62)) ** 1.3)) for x in range(W)]
    im = Image.composite(Image.new('RGB', (W, H), 'black'), im, g.resize((W, H)))
    d = ImageDraw.Draw(im); draw_text(im, hook, local, code, W, H)
    _badge(d, (W - 24, 22), lb, code, '#E1191E', right=True); _badge(d, (W - 24, 112), b1, 'en', '#111111', '#FFE600', right=True)
    outs.append(out_prefix + '0.jpg'); im.save(outs[-1], quality=92)
    # B: split screen of two moments with a diagonal cut + big centred hook + arrow (before/after, vs style)
    a = _cover(imgs[0], W, H); b = _cover(imgs[1 % len(imgs)], W, H)
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).polygon([(W * 0.55, 0), (W, 0), (W, H), (W * 0.45, H)], fill=255)
    im = Image.composite(b, a, m); d = ImageDraw.Draw(im)
    d.line([(W * 0.55, 0), (W * 0.45, H)], fill='white', width=14); d.line([(W * 0.55, 0), (W * 0.45, H)], fill='#FFE600', width=6)
    dark = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(dark).rectangle([0, H - 250, W, H], fill=(0, 0, 0, 170)); im.paste(dark, (0, 0), dark)
    d = ImageDraw.Draw(im); hk = re.sub(r'[^A-Za-z0-9 ?!\'-]', '', hook).upper()[:30]
    f, ls = fit(d, hk, 'Anton', W - 120, 1, 150, maxh=170)
    d.text((W // 2, H - 150), ls[0] if ls else '', font=f, fill='#FFE600', anchor='mm', stroke_width=8, stroke_fill='black')
    if local:
        lf, lls = fit(d, local[:50], code, W - 160, 1, 50, local=True)
        d.text((W // 2, H - 40), lls[0] if lls else '', font=lf, fill='white', anchor='mm', stroke_width=4, stroke_fill='black')
    _arrow(d, int(W * 0.30), int(H * 0.22), 1.1); _badge(d, (24, 22), b1, 'en', '#E1191E')
    _badge(d, (W - 24, 22), lb, code, '#111111', '#FFE600', right=True)
    outs.append(out_prefix + '1.jpg'); im.save(outs[-1], quality=92)
    # C: viewer-language title is the hero (huge), zoomed subject, red ring highlight, yellow frame
    im = _cover(imgs[2 % len(imgs)], W, H)
    g = Image.new('L', (W, 1)); [g.putpixel((x, 0), int(200 * max(0, 1 - x / (W * 0.7)))) for x in range(W)]
    im = Image.composite(Image.new('RGB', (W, H), (20, 0, 0)), im, g.resize((W, H)))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W - 1, H - 1], outline='#FFE600', width=18)
    big = local or hook
    lf, lls = fit(d, big[:44], code, int(W * 0.6), 3, 120, local=bool(local), maxh=int(H * 0.62))
    y = 60
    for i, l in enumerate(lls):
        d.text((50, y), l, font=lf, fill='#FFFFFF' if i % 2 == 0 else '#FFE600', stroke_width=max(5, lf.size // 12), stroke_fill='black'); y += int(lf.size * 1.4)
    sub = re.sub(r'[^A-Za-z0-9 ?!\'-]', '', hook).upper()[:24] if local else ''
    if sub:
        sf = font('Anton', 64); w = int(d.textlength(sub, font=sf)) + 40
        d.rectangle([40, H - 130, 40 + w, H - 40], fill='#E1191E'); d.text((60, H - 85), sub, font=sf, fill='white', anchor='lm')
    _badge(d, (W - 30, H - 120), b1, 'en', '#111111', '#FFE600', right=True)
    outs.append(out_prefix + '2.jpg'); im.save(outs[-1], quality=92)
    return outs
