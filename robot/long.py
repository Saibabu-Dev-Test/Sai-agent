"""Sai Agent - 2 long (~10 min) YouTube videos a day with thumbnails (all free).
7AM IST + 7PM IST. Topics rotate: truths & facts, politics (world), Indian politics, mysteries, future technology, futuristic AI.
Script (AI) -> voice (edge-tts) -> 1920x1080 hi-res pictures (~1 per 12 s, max 48) -> still pictures (no zoom) + crossfades, sharp encode -> thumbnail -> YouTube."""
import os, re, json, time, random, subprocess, urllib.parse, xml.etree.ElementTree as ET
from yt import LANGS, LOC, get, llm, voice_mp3, dur, hf_clip, clean, captions, talk, day_index, expand, pictures, fill, clarity, CLARITY_MIN, upload as _up
import heal

TOPICS = [('Truths and Facts', 'surprising true facts and hidden truths most people do not know (science, history, human body, nature)'),
          ('Politics', 'the biggest world politics story this week: what happened, why, and what may happen next'),
          ('Indian Politics', 'the biggest Indian politics story this week: what happened, the different sides, and what it means for common people'),
          ('Mystery', 'one famous unsolved mystery (history, ocean, space or ancient places): the facts, the theories, and what is still unknown'),
          ('Future Technology', 'future technology that will change life in the next 10-30 years (energy, space, medicine, transport, robots)'),
          ('Futuristic AI', 'the future of artificial intelligence: what AI can do now, what is coming, benefits, dangers and how to prepare'),
          ('AI Updates', 'the newest AI tools, models and updates this week (ChatGPT, Gemini, Claude, open source AI): what is new and how normal people can use them'),
          ('Mobiles', 'the newest smartphones launched or coming soon (India prices, best features, camera, battery, which one to buy)'),
          ('Smartwatches and Gadgets', 'the newest smartwatches, earbuds and gadgets: features, India prices, worth buying or not'),
          ('New Inventions', 'amazing new inventions and discoveries from around the world this month and how they will help people'),
          ('Tech Updates', 'the biggest technology news and app updates this week (Android, iPhone, WhatsApp, Google, Instagram) explained simply')]

def news(q):
    try:
        root = ET.fromstring(get('https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q=' + urllib.parse.quote(q)))
        return [i.findtext('title') for i in root.iter('item')][:5]
    except Exception as e: print('news fail', e); return []

def plan():
    from yt import story
    st = story()
    if st:
        code, lang, voice = next((x for x in LANGS if x[0] == st.get('lang', 'te')), LANGS[0])
        return 0, code, lang, voice, (st.get('title') or 'Story')[:60], st
    day = day_index()  # day 0 = 2026-12-06 IST (TARGET_DAY when made ahead)
    h = time.gmtime().tm_hour
    slot = int(os.environ['SLOT']) if os.environ.get('SLOT', '').strip() else {1: 0, 13: 1}.get(h, 0)
    k = (day * 2 + slot) % len(TOPICS); name, about = TOPICS[k]
    code, lang, voice = LANGS[(day + slot + 3) % len(LANGS)]
    vl = (os.environ.get('VOICE_LANG') or 'te').strip()  # Telugu voice by default; other languages get subtitles
    if vl: code, lang, voice = next(x for x in LANGS if x[0] == vl)
    head = ''
    if name in ('Politics', 'Indian Politics'):
        hl = news('India politics' if name == 'Indian Politics' else 'world politics')
        if hl: head = ' Latest headlines to choose from: ' + ' | '.join(hl) + '. Be neutral and factual, show all sides, no insults, no fake claims.'
    elif name in ('Future Technology', 'Futuristic AI', 'AI Updates', 'Mobiles', 'Smartwatches and Gadgets', 'New Inventions', 'Tech Updates'):
        hl = news({'Futuristic AI': 'AI breakthrough', 'AI Updates': 'new AI model launch', 'Mobiles': 'smartphone launch India', 'Smartwatches and Gadgets': 'smartwatch launch',
                   'New Inventions': 'new invention', 'Tech Updates': 'tech news update'}.get(name, 'future technology breakthrough'))
        if hl: head = ' Recent news you may use: ' + ' | '.join(hl) + '.'
    return slot, code, lang, voice, name, 'Topic: ' + about + '.' + head + ' Only true, checkable facts; if something is a theory, say it is a theory.'

def story_long(name, st, lang):
    # the creator's own long story: read exactly, split into parts; AI only adds pictures, titles and tags
    text = st.get('text', '').strip(); film = st.get('kind') == 'film'
    if st.get('mode') == 'idea' or len(text.split()) < 300:
        return script(name, "The creator's own story idea (title: %s): %s. Write the full video from this idea; keep the creator's idea, characters and ending exactly." % (name, re.sub(r'\s+', ' ', text)) +
                      (' It is an animated short film with characters and dialogues.' if film else ''), lang)
    paras = [p.strip() for p in re.split(r'\n', text) if p.strip()]; target = max(80, len(text.split()) // 8)
    secs, cur = [], ''
    for p in paras:
        cur = (cur + '\n' + p).strip()
        if len(cur.split()) >= target: secs.append(cur); cur = ''
    if cur:
        if secs and len(cur.split()) < 40: secs[-1] += '\n' + cur
        else: secs.append(cur)
    style = 'cinematic 3D animated film style, same character looks in every picture' if film else 'realistic cinematic photo style'
    p = ("The creator's own story in %s, in %d numbered parts:\n%s\nCreator title: %s\nReply ONLY JSON: {\"scenes\": [[\"4 different vivid English image prompts for part 1 in story order, %s, no text\"], ... one list per part, %d lists],"
         " \"title_en\": \"English title, max 60 chars\", \"thumb_text\": \"2-4 BIG English words\", \"thumb_prompt\": \"English prompt: dramatic close-up of the main subject, bright colors, no text\","
         " \"titles\": {%s}, \"description\": \"3-4 lines in English, first person as the creator (I wrote this story...), no clickbait\", \"tags\": [\"25 YouTube tags that match this story\"], \"hashtags\": [\"8 hashtags without # that match this story\"]}" %
         (lang, len(secs), '\n'.join('%d. %s' % (i + 1, x[:700]) for i, x in enumerate(secs)), name, style, len(secs), ', '.join('"%s": "the creator title in %s"' % (c, n) for c, n in LOC)))
    j = {}
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('scenes'): break
        except Exception as e: print('story plan retry', e); j = {}
    sc = j.get('scenes') or []
    j['sections'] = [{'text': x, 'scenes': (sc[i] if i < len(sc) and isinstance(sc[i], list) else [name + ', ' + style])[:4]} for i, x in enumerate(secs)]
    j.setdefault('title_en', name); j.setdefault('titles', {})
    return j

def script(name, subj, lang):
    if isinstance(subj, dict): return story_long(name, subj, lang)
    """Step 1: small JSON (titles, tags, outline). Step 2: each part written separately (long JSON breaks)."""
    p = (('%s\nPlan a 10 minute YouTube video in %s.' + talk(lang).replace('%', '%%') + ' Reply ONLY JSON: {"title_en": "catchy English title, max 60 chars", "thumb_text": "2-4 BIG curiosity-making English words for the thumbnail, e.g. NOBODY KNOWS THIS",'
         ' "outline": ["8 short English points, one per part of the video, in order"],'
         ' "thumb_prompt": "English image prompt for a viral YouTube thumbnail: one bold subject close-up, shocked or curious expression or striking object, bright saturated colors, high contrast, simple background, no text",'
         ' "titles": {%s}, "description": "3-4 lines in English, first person as the channel creator talking to viewers (e.g. In this video I tell...), natural and different every time, no clickbait, no ALL CAPS", "tags": ["25 high-search YouTube tags that match the topic, mix of English and %s words"], "hashtags": ["8 hashtags without # that exactly match this video topic (no generic ones like viral or trending)"]}') %
         (subj, lang, ', '.join('"%s": "catchy title in %s"' % (c, l) for c, l in LOC), lang))
    j = None
    for _ in range(4):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if len(j.get('outline') or []) >= 5: break
        except Exception as e: print('plan retry', e); j = None
    if not j: raise RuntimeError('script failed')
    secs = []
    for k, pt in enumerate(j['outline'][:8]):
        q = ('%s\nVideo title: %s. Write part %d of %d: "%s". Write ONLY the spoken narration in %s, about 170 words, continue naturally from the previous part, '
             'no headings, no emojis%s.%s Then on a new line write SCENES: followed by 4 different vivid English image prompts separated by |, in the order the narration talks about them (realistic cinematic photo style, no text, NO real identifiable person or face - show places, objects, symbols, crowds from behind).' %
             (subj, j.get('title_en', name), k + 1, len(j['outline'][:8]), pt, lang, ', start with a strong hook' if k == 0 else (', end with a call to like and subscribe' if k == len(j['outline'][:8]) - 1 else ''), talk(lang)))
        for _ in range(3):
            try:
                t = llm(q); m = re.split(r'\n\s*\**SCENES\**\s*:', t, 1)
                txt = re.sub(r'[*#]', '', m[0]).strip(); sc = [x.strip(' *') for x in (m[1].split('|') if len(m) > 1 else [pt]) if x.strip()]
                if len(txt) > 200: secs.append({'text': txt, 'scenes': sc[:4] or [pt]}); break
            except Exception as e: print('part retry', e)
    if len(secs) < 5: raise RuntimeError('script failed')
    j['sections'] = clarity_sections(secs, lang, subj)
    return j

def clarity_sections(secs, lang, ctx, what='10 minute YouTube video'):
    """One cheap LLM call rates every part for a normal viewer; at most 3 confusing parts are rewritten once (yt.clarity)."""
    if os.environ.get('NO_CLARITY'): return secs
    try:
        p = ('These are the %d parts of the narration of a %s in %s, in order:\n%s\nFor a normal %s viewer who HEARS it once: score each part 1-10 for how easy it is to follow '
             '(one clear thread, simple spoken words, short sentences, clear who/what/why, no bookish words, no list of facts). Reply ONLY JSON: {"scores": [n, n, ...]}' %
             (len(secs), what, lang, '\n'.join('%d. %s' % (i + 1, s['text'][:1200]) for i, s in enumerate(secs)), lang))
        sc = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0)).get('scores') or []
        print('clarity scores', sc)
        bad = sorted([i for i, x in enumerate(sc[:len(secs)]) if float(x) < CLARITY_MIN], key=lambda i: float(sc[i]))[:3]
        for i in bad: secs[i]['text'] = clarity(secs[i]['text'], lang, ctx, 'part %d of a %s' % (i + 1, what))
    except Exception as e: print('clarity check skipped', str(e)[:120])
    return secs

def image(prompt, f, w=1920, h=1080):
    """Full-HD 16:9 picture (1920x1080) from Pollinations; backups keep the same shape."""
    for k in range(0 if heal.KNOB.get('skip_main_img') else 3):
        u = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(prompt + ', cinematic, sharp focus, highly detailed, 4k, 16:9') + '?width=%d&height=%d&nologo=true&enhance=true&seed=%d' % (w, h + 64, random.randint(1, 10**6))
        try:
            b = get(u, timeout=180, raw=True)
            if len(b) > 5000: open(f + '.raw', 'wb').write(b); return clean(f + '.raw', f, w, h)
        except Exception as e: print('img wait', e)
        if k < 2: time.sleep(46)  # free tier: 1 image every 45 s per IP
    from yt import backup_image
    return backup_image(prompt + ', cinematic, sharp focus, highly detailed', f, w, h)

def build(imgs, audio, clips, out='/tmp/long.mp4'):
    """Pictures shown STILL and fully visible (fitted on a blurred copy, no zoom / pan), crossfades, voice on top.
    Scenes with a real AI-animated clip use the clip (fitted the same way). 1920x1080, 30 fps, sharp encode."""
    if heal.KNOB.get('no_clips'): clips = {}
    if heal.KNOB.get('fewer') and len(imgs) > 8: imgs = imgs[::2]
    fade = 0.8; total = dur(audio) + 1.5; n = len(imgs); L = (total + fade * (n - 1)) / n
    items = list(imgs); nls = 0
    for i, c in sorted((clips or {}).items()):
        if i >= n or not c: continue
        try:
            seg = heal._clip_seg(c, '/tmp/lcseg%d.mp4' % i, 1920, 1080, 30, L)
            if os.environ.get('LIPSYNC') and nls < int(os.environ.get('LIPSYNC_MAX', '3')):
                from yt import lipsync
                o = lipsync(seg, audio, i * (L - fade), i); nls += o != seg; seg = o
            items[i] = seg
        except Exception as e: print('clip skipped', i, str(e)[:120])
    return heal.render(items, audio, out, 1920, 1080, 30, fade=fade, tail=1.5, prefix='/tmp/lf')

def section_prompts(sections, total, sec_per_img=12.0, lo=16, hi=48):
    """Picture prompts spread over the sections by how long each is spoken (~1 picture per 12 s), in narration order."""
    need = max(lo, min(hi, int(round(total / sec_per_img))))
    words = [max(1, len(s.get('text', '').split())) for s in sections]; W = sum(words); out = []
    for s, wd in zip(sections, words):
        out += expand(s.get('scenes') or [s.get('text', '')[:120]], max(1, int(round(need * wd / W))))
    return out[:hi]

def thumbnail(j, name, fallback, code='te', imgs=None, badge='NEW'):
    f = image(j.get('thumb_prompt') or name, '/tmp/thumb_raw.jpg') or fallback
    try:  # 3 different big-creator styles; robot shows each one for a day and keeps the one with most views
        from thumb import make_variants
        outs = make_variants([f] + [x for x in (imgs or []) if x and x != f][:2], {'hook': j.get('thumb_text') or name, 'code': code, 'badge': badge,
                             'local': re.sub(r'\s*#\w+', '', (j.get('titles') or {}).get(code, '') or '')})
        json.dump({'files': outs, 'cur': 0, 'set_at': time.time(), 'views': []}, open('/tmp/thumbs.json', 'w'))
        return outs[0]
    except Exception as e: print('3 thumbnails failed, one style used', e)
    try:  # bold 2-colour English hook + local-language title box (Anton + Noto fonts)
        from thumb import make_thumb
        return make_thumb(f, j.get('thumb_text') or name, re.sub(r'\s*#\w+', '', (j.get('titles') or {}).get(code, '') or ''), code)
    except Exception as e: print('fancy thumbnail failed, simple one', e)
    txt = re.sub(r"[^A-Za-z0-9 ?!-]", '', (j.get('thumb_text') or name)).upper()[:28]
    font = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    fs = min(96, int(1900 / max(len(txt), 1)))
    vf = ("scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,eq=contrast=1.15:saturation=1.3,"
          "drawbox=y=ih-230:w=iw:h=230:color=black@0.55:t=fill,"
          "drawtext=fontfile=%s:text='%s':fontsize=%d:fontcolor=yellow:borderw=6:bordercolor=black:x=(w-tw)/2:y=h-115-th/2" % (font, txt, fs))
    subprocess.run(['ffmpeg', '-y', '-i', f, '-vf', vf, '-q:v', '3', '/tmp/thumb.jpg'], check=True, capture_output=True)
    return '/tmp/thumb.jpg'

def set_thumb(vid, path):
    form = urllib.parse.urlencode({'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
                                   'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}).encode()
    try:
        at = json.loads(get('https://oauth2.googleapis.com/token', form))['access_token']
        get('https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=' + vid, open(path, 'rb').read(), {'Authorization': 'Bearer ' + at, 'Content-Type': 'image/jpeg'})
        print('thumbnail set')
    except Exception as e: print('thumbnail not set (channel needs phone verification for custom thumbnails):', getattr(e, 'read', lambda: b'')()[:200] or e)

if __name__ == '__main__':
    import brain  # agent loop: every big step tries smart alternatives (LLM picks the next one) until one works
    from yt import token; token(); print('youtube login ok')  # fail fast before making the video
    slot, code, lang, voice, name, subj = plan()
    print('long slot', slot, name, lang)
    j = brain.run('script', lambda s: script(name, subj, lang))
    text = '\n\n'.join(s['text'] for s in j['sections'])
    print('words', len(text.split()))
    from yt import MALE
    audio = brain.run('voice', lambda s: voice_mp3(text, MALE.get(code, voice), '/tmp/long_voice.mp3'))  # documentary male voice
    prompts = section_prompts(j['sections'], dur(audio)); print('pictures needed:', len(prompts))

    def make_imgs(s):
        imgs = pictures(lambda p, i: image(p, '/tmp/limg%d.jpg' % i), prompts, len(prompts), 4, float(os.environ.get('LONG_IMG_BUDGET', '2100')))
        if len(imgs) < 4: raise RuntimeError('images failed: only %d pictures' % len(imgs))
        return imgs

    def reuse():
        fs = brain.cached_pictures()
        if len(fs) < 4: raise RuntimeError('only %d cached pictures' % len(fs))
        return fs
    cards = lambda: [heal.text_card([s['text'][:90]], '/tmp/lcard%d.jpg' % k, 1920, 1080, code, k) for k, s in enumerate((j['sections'] * 2)[:12])]
    imgs = brain.run('images', make_imgs, alt={'reuse-cached': reuse, 'text-cards': cards})
    imgs = fill(imgs, min(len(prompts), max(len(imgs), 16)))

    def make_clips(s):
        clips = {}
        for i in range(6 if os.environ.get('STORY_ANIM') else 0):  # facts/news videos: still pictures, free GPU saved for stories
            try: clips[i] = hf_clip(imgs[i], prompts[i] + ', slow cinematic camera motion, natural movement', 100 + i); print('animated', i)
            except Exception as e: print('animation skipped', e); break
        return clips
    clips = brain.run('animation', make_clips, optional=True) or {}

    def make_video(s):
        if s == 'simple-slideshow': path = heal.slideshow(imgs, audio, '/tmp/long.mp4', 1920, 1080, 30)
        else: path = heal.video(lambda: build(imgs, audio, clips), imgs, audio, '/tmp/long.mp4', 1920, 1080, 30)
        print('video', dur(path), 's', len(imgs), 'pictures', len(clips), 'animated')
        return heal.ensure_video(path, imgs, audio, 1920, 1080, 30, name, [s['text'][:60] for s in j['sections']][:6], code)  # never upload a black video
    path = brain.run('render', make_video, [n for n in brain.STEPS['render'] if n != 'no-hook'])
    mood = 'cinematic' if (os.environ.get('STORY_ANIM') or re.search(r'Mystery|Politic', name)) else 'calm' if os.environ.get('STORY_ID') else 'light'
    path = heal.add_music(path, mood, day_index() + slot); j['music'] = heal.MUSIC.get('credit', '')  # soft CC0 bed, ducked under the voice
    th = thumbnail(j, name, imgs[0], code, imgs[1:], 'MY STORY' if os.environ.get('STORY_ID') else 'NEW')
    os.environ['PENDING_THUMB'] = th or ''  # kept with the video if the YouTube daily limit makes it wait
    if os.environ.get('NO_UPLOAD'): raise SystemExit(0)
    j['titles'] = {c: re.sub(r'\s*#Shorts', '', t) for c, t in (j.get('titles') or {}).items()}
    if 'en' not in j['titles'] and j.get('title_en'): j['titles']['en'] = j['title_en']
    os.environ['LONG'] = '1'
    vid = brain.run('upload', lambda s: heal.upload(_up, path, j, code, name)); print('uploaded: https://youtu.be/' + vid)
    set_thumb(vid, th)
    captions(vid, text, dur(audio), lang, [(c, n) for c, n in LOC if c != code][:5])  # 5 languages: daily caption quota (10k units, 400 each) shared by 9 videos
