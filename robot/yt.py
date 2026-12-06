"""Sai Agent - 5 YouTube Shorts a day, made by itself (all free).
9AM IST Ramayanam | 12PM India trending | 3PM + 6PM global trending | 9PM Mahabharatam / Bhagavad Gita.
Each Short: AI script -> AI voice (edge-tts, Indian languages rotate) -> AI images -> animated video (ffmpeg) -> YouTube.
Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (required); GROQ_KEY, HF_TOKEN (optional)."""
import os, re, json, time, random, subprocess, asyncio, urllib.parse, urllib.request, xml.etree.ElementTree as ET
import heal  # self-healing: retries + free provider fallbacks + video health check

LANGS = [('te', 'Telugu', 'te-IN-ShrutiNeural'), ('hi', 'Hindi', 'hi-IN-SwaraNeural'), ('en', 'English', 'en-IN-NeerjaNeural'),
         ('ta', 'Tamil', 'ta-IN-PallaviNeural'), ('kn', 'Kannada', 'kn-IN-SapnaNeural'), ('ml', 'Malayalam', 'ml-IN-SobhanaNeural'),
         ('mr', 'Marathi', 'mr-IN-AarohiNeural'), ('bn', 'Bengali', 'bn-IN-TanishaaNeural'), ('gu', 'Gujarati', 'gu-IN-DhwaniNeural')]
LANGS_V = [(c, v) for c, _, v in LANGS]
LOC = [('en', 'English'), ('hi', 'Hindi'), ('te', 'Telugu'), ('ta', 'Tamil'), ('kn', 'Kannada'), ('ml', 'Malayalam'), ('mr', 'Marathi'), ('bn', 'Bengali')]

def get(url, data=None, headers=None, timeout=60, raw=False):
    req = urllib.request.Request(url, data=data, headers=headers or {'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read(); return b if raw else b.decode('utf-8', 'replace')

def day_index():
    """Day number of the video being made (day 0 = 2026-12-06 IST). Uses TARGET_DAY when the robot works ahead."""
    td = os.environ.get('TARGET_DAY', '').strip()
    if re.match(r'\d{4}-\d{2}-\d{2}$', td): return int((time.mktime(time.strptime(td, '%Y-%m-%d')) - time.mktime(time.strptime('2026-12-06', '%Y-%m-%d'))) // 86400 + 0.5)
    return int((time.time() - 1796495400) // 86400)

def talk(lang, devotional=False):
    """How the narration must sound: a real YouTuber talking to friends, not a book."""
    if devotional:
        return (' Narration style: a warm, friendly storyteller talking to the viewer like family - simple spoken %s (not bookish), short sentences, a question to the viewer now and then, light casual words like "chuddam", "asalu em jarigindante", "aa scene enti ante"; '
                'respectful to gods and saints (no "mama"/"ra" for them), clean language.' % lang)
    tel = lang == 'Telugu'
    return (' Narration style: like a popular %s YouTuber talking to friends - casual spoken %s with natural slang%s, short punchy sentences, ask the viewer questions, light fillers (not in every line). '
            'NOT formal or bookish. Keep it clean: no abuse, no vulgar words, no insults. Facts must stay accurate.%s' %
            (lang, 'Telugu / Tenglish' if tel else lang, ' (e.g. "ra", "mama", "chuddam ra", "asalu em jarigindante", "scene enti ante", "full mass")' if tel else ' of everyday speech',
             ' Write the narration in Telugu script (English words people really use can stay in English letters).' if tel else ''))

def trends(geo):
    return [t['title'] for t in trend_items(geo)]

def _tx(el, tag):
    for c in el.iter():
        if c.tag.split('}')[-1] == tag and (c.text or '').strip(): return c.text.strip()
    return ''

def trend_items(geo):
    """Google Trends daily RSS: title, traffic, and the news items Google attaches (title, url, source, picture)."""
    try:
        root = ET.fromstring(heal.retry(lambda: get('https://trends.google.com/trending/rss?geo=' + geo), 3, what='trends ' + geo))
    except Exception as e: print('trends fail', geo, e); return []
    out = []
    for it in root.iter('item'):
        t = it.findtext('title')
        if not t: continue
        news = []
        for n in it:
            if n.tag.split('}')[-1] == 'news_item':
                news.append({'title': _tx(n, 'news_item_title'), 'url': _tx(n, 'news_item_url'), 'source': _tx(n, 'news_item_source'), 'picture': _tx(n, 'news_item_picture')})
        out.append({'title': t, 'traffic': _tx(it, 'approx_traffic'), 'picture': _tx(it, 'picture'), 'picture_source': _tx(it, 'picture_source'), 'news': news})
    return out

def yt_popular(region='IN', n=5):
    """YouTube most popular videos right now (videos.list chart=mostPopular, 1 quota unit)."""
    try:
        at = token()
        j = json.loads(get('https://www.googleapis.com/youtube/v3/videos?part=snippet&chart=mostPopular&maxResults=%d&regionCode=%s' % (n, region), headers={'Authorization': 'Bearer ' + at}))
        return [{'title': x['snippet']['title'], 'channel': x['snippet']['channelTitle'], 'desc': x['snippet'].get('description', '')[:300]} for x in j.get('items', [])]
    except SystemExit: return []
    except Exception as e: print('youtube popular fail', e); return []

def news_facts(q, n=8):
    """Google News RSS (India edition): live headlines + short summaries + source, for facts only."""
    ed = 'hl=hi&gl=IN&ceid=IN:hi' if re.search('[\u0900-\u097f]', q) else ('hl=te&gl=IN&ceid=IN:te' if re.search('[\u0c00-\u0c7f]', q) else 'hl=en-IN&gl=IN&ceid=IN:en')
    try:
        root = ET.fromstring(heal.retry(lambda: get('https://news.google.com/rss/search?' + ed + '&q=' + urllib.parse.quote(q + ' when:2d')), 3, what='news'))
    except Exception as e: print('news fail', e); return []
    out = []
    for i in list(root.iter('item'))[:n]:
        d = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', i.findtext('description') or '')).strip()
        out.append({'title': i.findtext('title') or '', 'desc': d[:300], 'source': i.findtext('source') or '', 'date': i.findtext('pubDate') or ''})
    return out

def trend_topic(slot):
    """Real top trending topic right now. 12PM = India Google Trends, 3PM = world (US) Trends, 6PM = YouTube India most popular."""
    used = set()
    try: used = {v.get('topic', '').lower() for v in json.load(open('videos.json')) if v.get('day') == os.environ.get('TARGET_DAY')}
    except Exception: pass
    pick = None
    if slot == 3:
        for v in yt_popular('IN'):
            q = re.sub(r'[|#].*', '', v['title']).strip()[:80]
            if q.lower() not in used: pick = {'title': q, 'news': [], 'yt': v, 'region': 'IN'}; break
    if not pick:
        for geo in (['US', 'GB', 'IN'] if slot == 2 else ['IN', 'US']):
            items = [x for x in trend_items(geo) if x['title'].lower() not in used]
            if items: pick = dict(items[0], region=geo); break
    if not pick: return None
    facts = [n['title'] + ' (' + n['source'] + ')' for n in pick.get('news', []) if n.get('title')]
    nf = news_facts(pick['title'])
    facts += ['%s - %s (%s, %s)' % (x['title'], x['desc'], x['source'], x['date'][:16]) for x in nf]
    if pick.get('yt'): facts.append('YouTube trending video: "%s" by %s. %s' % (pick['yt']['title'], pick['yt']['channel'], pick['yt']['desc']))
    w = heal.wiki_topic(pick['title'])
    if w and w.get('extract') and set(re.findall(r'\w{3,}', w['title'].lower())) & set(re.findall(r'\w{3,}', (pick['title'] + ' ' + ' '.join(facts)).lower())):
        facts.append('Background (Wikipedia, %s): %s' % (w['title'], w['extract'][:700]))
    else: w = None
    pick.update(facts=facts[:14], wiki=w, person=bool(w is None or w.get('person')))  # unknown = treat as a real person (no AI pictures)
    print('trending topic:', pick['title'], '| region', pick['region'], '| person' if pick['person'] else '', '|', len(facts), 'live facts')
    return pick

def llm(prompt):
    return heal.text(prompt)  # Groq -> Gemini -> OpenRouter :free -> HF -> Pollinations, with retries

def llm_old(prompt):
    key = os.environ.get('GROQ_KEY', '').strip()
    if key:
        try:
            body = json.dumps({'model': 'openai/gpt-oss-120b', 'messages': [{'role': 'user', 'content': prompt}]}).encode()
            t = get('https://api.groq.com/openai/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'sai-agent'}, 120)
            return json.loads(t)['choices'][0]['message']['content']
        except Exception as e: print('groq fail', e)
    for m in ('llama-3.3-70b-versatile', 'llama-3.1-8b-instant'):  # Groq smaller models have separate limits
        if not key: break
        try:
            body = json.dumps({'model': m, 'messages': [{'role': 'user', 'content': prompt}]}).encode()
            return json.loads(get('https://api.groq.com/openai/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'sai-agent'}, 120))['choices'][0]['message']['content']
        except Exception as e: print('groq', m, 'fail', e)
    tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', ''))
    if tok:  # Hugging Face free router
        try:
            body = json.dumps({'model': 'meta-llama/Llama-3.3-70B-Instruct', 'messages': [{'role': 'user', 'content': prompt}]}).encode()
            return json.loads(get('https://router.huggingface.co/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok, 'User-Agent': 'sai-agent'}, 150))['choices'][0]['message']['content']
        except Exception as e: print('hf text fail', e)
    for i in range(3):  # free, no key
        try: return get('https://text.pollinations.ai/', json.dumps({'messages': [{'role': 'user', 'content': prompt}], 'model': 'openai'}).encode(), {'Content-Type': 'application/json', 'User-Agent': 'sai-agent'}, 180)
        except Exception as e: print('pollinations text fail', e); time.sleep(20)
    raise RuntimeError('no AI text')

def plan():
    st = story()
    if st:
        code, lang, voice = next((x for x in LANGS if x[0] == st.get('lang', 'te')), LANGS[0])
        return 0, code, lang, voice, st, (re.sub(r'[^\w ]', '', st.get('title', '')).strip() or 'Story')[:40]
    t = time.gmtime(); day = day_index()  # day 0 = 2026-12-06 IST
    slot = int(os.environ['SLOT']) if os.environ.get('SLOT', '').strip() else {3: 0, 6: 1, 9: 2, 12: 3, 15: 4}.get(t.tm_hour, 0)
    code, lang, voice = LANGS[(day + slot) % len(LANGS)]
    vl = (os.environ.get('VOICE_LANG') or 'te').strip()  # Telugu voice by default; other languages get subtitles
    if vl: code, lang, voice = next(x for x in LANGS if x[0] == vl)
    if slot == 0:
        n = day + 1
        subj = 'Ramayanam (Valmiki Ramayana) daily series, episode %d: tell the next small part of the story in order (start from Bala Kanda for episode 1 and move forward one event per episode), with its moral.' % n
        tag = 'Ramayanam'
    elif slot == 4:
        subj = 'Mahabharatam daily series, episode %d: tell the next small part of the Mahabharata story in order, with its lesson. Characters act: walk, talk, fight, ride chariots.' % (day + 1)
        tag = 'Mahabharatam'
    elif slot == 5:
        subj = 'Bhagavad Gita daily series, shloka %d: Krishna speaking to Arjuna on the chariot, explain one shloka in order (chapter and verse), its meaning and how to use it in life today.' % (day + 1)
        tag = 'BhagavadGita'
    else:  # real trending topic from live sources (Google Trends, YouTube most popular, Google News)
        tp = trend_topic(slot)
        tag = 'India trending' if slot != 2 else 'world trending'
        if tp: subj = {'trend': tp}
        else: subj = 'Top news in India today. Say clearly that this is a quick general update; do not invent specific claims about real people.'
    return slot, code, lang, voice, subj, tag

def trend_script(tp, lang):
    """Script ONLY from live facts. No invented claims about real people."""
    facts = '\n'.join('- ' + f for f in tp['facts']) or '- (no details found)'
    p = ('TRENDING NOW: "%s" (%s). LIVE FACTS from Google Trends / Google News / YouTube / Wikipedia:\n%s\n'
         'Write a YouTube Short in %s about why this is trending. Use ONLY the facts above: no new numbers, quotes, accusations, dates or claims; if something is unclear say "reports prakaram" / "inka clarity ledu". '
         'Do not judge or insult anyone.%s Reply ONLY JSON: {"narration": "spoken script in %s, about 80 words", "cards": ["4 very short on-screen fact lines in %s taken from the facts, max 8 words each"],'
         ' "scenes": ["4 English image prompts showing ONLY places, objects, crowds from behind, stadiums, symbols - NO real person, NO faces"], "hook": "2-4 BIG English words", "titles": {%s},'
         ' "description": "3-4 lines in English, first person as the channel creator, mention it is based on news reports", "tags": ["20 YouTube tags for this topic"], "hashtags": ["8 hashtags without # for this topic"], "sources": ["news sources used"]}' %
         (tp['title'], tp.get('traffic') or 'top trend', facts, lang, talk(lang), lang, lang, ', '.join('"%s": "short catchy title in %s"' % (c, l) for c, l in LOC)))
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('narration'): j.setdefault('scenes', []); j['trend'] = tp; return j
        except Exception as e: print('trend script retry', e)
    raise RuntimeError('script failed')

def script(subj, lang):
    if isinstance(subj, dict) and subj.get('trend'): return trend_script(subj['trend'], lang)
    if isinstance(subj, dict): return story_short(subj, lang)
    era = ('Visuals MUST look like ancient India of that epic era: authentic traditional clothing (dhoti, angavastram, silk saree, uttariya), gold temple jewellery, crowns (kireetam), bows and arrows, chariots, palaces and ashrams of carved stone and wood, forests, rivers; NO modern clothes, buildings, vehicles, guns or gadgets. Each image prompt must say this explicitly. '
           if re.search(r'Ramayan|Mahabhar|Gita', subj) else 'Images must show the topic realistically in its real setting. ')
    p = (era + '%s\nWrite a YouTube Short in %s.' + talk(lang, bool(re.search(r'Ramayan|Mahabhar|Gita', subj))) + ' Reply ONLY JSON: {"narration": "spoken script in %s, about 80 words, for stories include 1-2 short character lines in double quotes, no emojis",'
         ' "scenes": ["4 vivid English image prompts, cinematic 3D animated movie style (like a high quality animated film), each one moment of the story with a clear action to animate, no text, no real people faces"],'
         ' "motions": ["4 short English motion prompts, one per scene, e.g. Rama draws his bow slowly, wind moves the clothes"], "hook": "2-4 BIG English words that make people stop scrolling, e.g. RAMA vs RAVANA", "titles": {%s}, "description": "3-4 lines in English, first person as the channel creator talking to viewers (e.g. In this video I tell...), natural and different every time, no clickbait, no ALL CAPS", "tags": ["25 high-search YouTube tags that match the topic for this topic, mix of English and %s words"], "hashtags": ["8 hashtags without # that exactly match this video topic (no generic ones like viral or trending)"]}' %
         (subj, lang, lang, ', '.join('"%s": "short catchy title in %s"' % (c, l) for c, l in LOC), lang))
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('narration') and j.get('scenes'): return j
        except Exception as e: print('script retry', e)
    raise RuntimeError('script failed')

MALE = {'te': 'te-IN-MohanNeural', 'hi': 'hi-IN-MadhurNeural', 'en': 'en-IN-PrabhatNeural', 'ta': 'ta-IN-ValluvarNeural', 'kn': 'kn-IN-GaganNeural',
        'ml': 'ml-IN-MidhunNeural', 'mr': 'mr-IN-ManoharNeural', 'bn': 'bn-IN-BashkarNeural', 'gu': 'gu-IN-NiranjanNeural'}

def voice_mp3(text, voice, out='/tmp/voice.mp3'):
    try: return human_voice(text, voice, out)
    except Exception as e:
        print('human voice failed, simple voice used:', e)
        return heal.tts(text, voice, out)  # edge-tts (retries) -> gTTS -> espeak-ng

def human_voice(text, voice, out):
    """Human-like voice: sentence by sentence with natural pace and pitch changes, real pauses,
    dialogue in quotes spoken by a second (other-gender) voice, then light room warmth so it does not sound robotic."""
    import edge_tts
    code = voice[:2]; other = MALE.get(code) if voice != MALE.get(code) else dict(LANGS_V).get(code, voice)
    bits = [x for x in re.split(r'([\"\u201c\u201d][^\"\u201c\u201d]{3,}[\"\u201c\u201d])', text) if x.strip()]
    parts = []
    for x in bits:
        q = x.strip()[0] in '"\u201c\u201d'
        for sent in [y for y in re.split(r'(?<=[.!?\u0964,])\s+', x.strip(' "\u201c\u201d')) if y.strip()]:
            parts.append((sent, other if q else voice))
    files = []; base = random.randint(-4, 2); edge_bad = 0
    for i, (sent, v) in enumerate(parts):
        f = '/tmp/vp%d.mp3' % i
        if os.path.exists(f): os.remove(f)
        q = sent.rstrip()[-1:] == '?'
        # a person talking: pace moves a little around one base speed, questions lift the pitch, short lines a bit quicker
        rate = '%+d%%' % (base + random.randint(-3, 3) + (3 if len(sent) < 40 else 0)); pitch = '%+dHz' % ((4 if q else 0) + random.randint(-2, 2))
        for k in range(3 if edge_bad < 4 else 1):
            try: asyncio.run(edge_tts.Communicate(sent, v, rate=rate, pitch=pitch).save(f)); break
            except Exception as e: print('tts retry', e); time.sleep(2 + 3 * k)
        if not os.path.exists(f) or os.path.getsize(f) < 500:
            edge_bad += 1
            try: heal.tts(sent, v, f)  # never drop a sentence: edge again -> gTTS -> espeak
            except Exception as e: print('sentence voice lost', e); continue
        files.append(f)
        gap = (0.6 if q else 0.45) if sent.rstrip()[-1:] in '.!?\u0964' else 0.18
        g = '/tmp/vg%d.mp3' % i
        subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', '%.2f' % (gap + random.uniform(0, 0.15)), '-q:a', '4', g], capture_output=True)
        files.append(g)
    if not files: raise RuntimeError('no tts')
    open('/tmp/vlist.txt', 'w').write(''.join("file '%s'\n" % f for f in files if os.path.exists(f)))
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', '/tmp/vlist.txt', '-af',
                    'highpass=f=70,equalizer=f=180:t=q:w=1:g=2,equalizer=f=3500:t=q:w=1:g=1.5,aecho=0.8:0.5:12:0.04,acompressor=threshold=-18dB:ratio=2.5,loudnorm=I=-15',
                    '-ar', '44100', '-b:a', '160k', out], check=True, capture_output=True)
    return out

def clean(src, dst, w, h):
    """Own picture only: cut off the bottom strip where a free image service may put its mark."""
    subprocess.run(['ffmpeg', '-y', '-i', src, '-vf', 'crop=iw:ih*%d/%d:0:0,scale=%d:%d' % (h, h + 64, w, h), '-q:v', '2', dst], check=True, capture_output=True)
    return dst

def backup_image(prompt, f, w, h):
    """When the free picture service is out of limit: Pollinations turbo -> HF FLUX Space -> AI Horde -> Wikimedia photo -> own art card."""
    return heal.image(prompt, f, w, h)

def backup_image_old(prompt, f, w, h):
    tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', ''))
    if tok:
        for m in ('black-forest-labs/FLUX.1-schnell', 'stabilityai/stable-diffusion-xl-base-1.0'):
            try:
                b = get('https://router.huggingface.co/hf-inference/models/' + m, json.dumps({'inputs': prompt, 'parameters': {'width': w - w % 16, 'height': h - h % 16}}).encode(),
                        {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json', 'Accept': 'image/jpeg', 'User-Agent': 'sai-agent'}, 120, raw=True)
                if len(b) > 5000:
                    open(f + '.hf', 'wb').write(b)
                    subprocess.run(['ffmpeg', '-y', '-i', f + '.hf', '-vf', 'scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d' % (w, h, w, h), '-q:v', '2', f], check=True, capture_output=True)
                    print('image from HF', m); return f
            except Exception as e: print('hf image fail', m, str(e)[:120])
    c = ['0x%06x' % random.randint(0, 0xffffff) for _ in range(3)]
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'gradients=s=%dx%d:c0=%s:c1=%s:c2=%s:n=3:seed=%d' % (w, h, c[0], c[1], c[2], random.randint(1, 9999)),
                    '-vf', 'noise=alls=8:allf=t', '-frames:v', '1', '-q:v', '2', f], check=True, capture_output=True)
    print('own art card used'); return f

def image(prompt, i):
    for k in range(3):
        u = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(prompt + ', cinematic, vibrant, highly detailed, vertical') + '?width=720&height=1344&nologo=true&seed=%d' % random.randint(1, 10**6)
        try:
            b = get(u, timeout=150, raw=True)
            if len(b) > 5000: f = '/tmp/img%d.jpg' % i; open(f + '.raw', 'wb').write(b); return clean(f + '.raw', f, 720, 1280)
        except Exception as e: print('img wait', e)
        if k < 2: time.sleep(46)  # free tier: 1 image every 45 s per IP
    return backup_image(prompt + ', cinematic, vibrant, highly detailed', '/tmp/img%d.jpg' % i, 720, 1280)

def hf_clip(img, motion, i):
    """Real AI animation (free HF ZeroGPU, Wan 2.2 image->video). Needs HF_TOKEN for daily free GPU quota."""
    import base64
    sp = os.environ.get('HF_SPACE', 'zerogpu-aoti/wan2-2-fp8da-aoti-faster')
    base = 'https://' + re.sub(r'[/._]', '-', sp.lower()) + '.hf.space/gradio_api'
    h = {'Content-Type': 'application/json', 'User-Agent': 'sai-agent'}
    tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', ''))
    if tok: h['Authorization'] = 'Bearer ' + tok
    b64 = 'data:image/jpeg;base64,' + base64.b64encode(open(img, 'rb').read()).decode()
    body = json.dumps({'data': [{'url': b64, 'meta': {'_type': 'gradio.FileData'}}, motion + ', smooth natural cinematic motion, animated film', 6, '', 3.5, 1, 1, 42, True]}).encode()
    eid = json.loads(get(base + '/call/generate_video', body, h))['event_id']
    txt = get(base + '/call/generate_video/' + eid, None, h, timeout=400)
    ev = re.findall(r'event: (\w+)\ndata: (.*)', txt)
    if not ev or ev[-1][0] != 'complete': raise RuntimeError('HF: ' + (ev[-1][1][:120] if ev else txt[:120]))
    d = json.loads(ev[-1][1]); v = d[0].get('video', d[0]) if isinstance(d[0], dict) else d[0]
    u = v.get('url') or (base + '/file=' + v['path'])
    f = '/tmp/clip%d.mp4' % i; open(f, 'wb').write(get(u, None, {'User-Agent': 'sai-agent', **({'Authorization': h['Authorization']} if tok else {})}, 300, raw=True))
    return f

def lipsync(seg, audio, start, i):
    """Free lip-sync (LatentSync, Apache-2.0, on Hugging Face free GPU): mouth of the character in the first ~8 s of a scene follows the voice.
    Uses the same daily free GPU as animation; on any failure the scene stays as it was."""
    try:
        sp = os.environ.get('LIPSYNC_SPACE', 'fffiloni/LatentSync')
        base = 'https://' + re.sub(r'[/._]', '-', sp.lower()) + '.hf.space/gradio_api'
        tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', '')); auth = {'Authorization': 'Bearer ' + tok} if tok else {}
        L = min(dur(seg), 8.0)
        subprocess.run(['ffmpeg', '-y', '-i', seg, '-t', '%.2f' % L, '-r', '25', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '/tmp/ls_v.mp4'], check=True, capture_output=True)
        subprocess.run(['ffmpeg', '-y', '-ss', '%.2f' % start, '-t', '%.2f' % L, '-i', audio, '-ar', '16000', '-ac', '1', '/tmp/ls_a.wav'], check=True, capture_output=True)
        up = subprocess.run(['curl', '-s', '-X', 'POST', base + '/upload', *sum([['-H', '%s: %s' % kv] for kv in auth.items()], []), '-F', 'files=@/tmp/ls_v.mp4', '-F', 'files=@/tmp/ls_a.wav'], capture_output=True, text=True, timeout=300).stdout
        pv, pa = json.loads(up)
        fd = lambda p: {'path': p, 'meta': {'_type': 'gradio.FileData'}}
        h = {'Content-Type': 'application/json', 'User-Agent': 'sai-agent', **auth}
        eid = json.loads(get(base + '/call/generate_lip_sync_video', json.dumps({'data': [fd(pv), fd(pa)]}).encode(), h))['event_id']
        txt = get(base + '/call/generate_lip_sync_video/' + eid, None, h, timeout=600)
        ev = re.findall(r'event: (\w+)\ndata: (.*)', txt)
        if not ev or ev[-1][0] != 'complete': raise RuntimeError(ev[-1][1][:120] if ev else txt[:120])
        v = json.loads(ev[-1][1])[0]; u = v.get('url') or (base + '/file=' + v['path'])
        open('/tmp/ls_out.mp4', 'wb').write(get(u, None, {'User-Agent': 'sai-agent', **auth}, 300, raw=True))
        w, hh = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', seg], capture_output=True, text=True).stdout.strip().split(',')[:2]
        fps = '30' if int(w) < int(hh) else '25'
        out = seg.replace('.mp4', '_ls.mp4')
        subprocess.run(['ffmpeg', '-y', '-i', '/tmp/ls_out.mp4', '-i', seg, '-filter_complex',
                        '[0:v]scale=%s:%s,fps=%s,setsar=1,format=yuv420p[a];[1:v]trim=start=%.2f,setpts=PTS-STARTPTS,fps=%s,setsar=1,format=yuv420p[b];[a][b]concat=n=2:v=1[v]' % (w, hh, fps, L, fps),
                        '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', out], check=True, capture_output=True)
        print('lip-sync done scene', i); return out
    except Exception as e:
        print('lip-sync skipped scene', i, str(e)[:150]); return seg

def dur(f): return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip())

def animate(imgs, audio, clips=None, out='/tmp/short.mp4'):
    """Each scene = real AI animated clip when available, else slow zoom/pan on the picture; smooth transitions; voice on top."""
    clips = clips or {}
    total = min(dur(audio) + 0.8, 170); n = len(imgs); fade = 0.6
    seg = (total + fade * (n - 1)) / n; fr = int(seg * 30)
    moves = ["z='min(zoom+0.0012,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             "z='1.25':x='(iw-iw/zoom)*on/%d':y='ih/2-(ih/zoom/2)'" % fr,
             "z='max(1.25-0.0012*on,1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             "z='1.25':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*on/%d'" % fr]
    segs = []
    for i, f in enumerate(imgs):
        o = '/tmp/seg%d.mp4' % i
        if clips.get(i):  # animated clip: ping-pong loop to fill the scene
            subprocess.run(['ffmpeg', '-y', '-i', clips[i], '-filter_complex', '[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1,loop=-1:size=32767,trim=duration=%.2f,setpts=PTS-STARTPTS,format=yuv420p[v]' % seg,
                            '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', o], check=True, capture_output=True)
            if os.environ.get('LIPSYNC') and sum(1 for x in segs if x.endswith('_ls.mp4')) < int(os.environ.get('LIPSYNC_MAX', '2')):
                o = lipsync(o, audio, i * (seg - fade), i)
        else:
            subprocess.run(['ffmpeg', '-y', '-i', f, '-filter_complex', '[0:v]scale=2160:3840,zoompan=%s:d=%d:s=1080x1920:fps=30,setsar=1,format=yuv420p[v]' % (moves[i % 4], fr),
                            '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast', o], check=True, capture_output=True)
        segs.append(o)
    args = ['ffmpeg', '-y']
    for o in segs: args += ['-i', o]
    args += ['-i', audio]
    hook = os.environ.get('HOOK_PNG', '')
    if hook and os.path.exists(hook) and out.endswith('short.mp4'): args += ['-i', hook]
    else: hook = ''
    fc = ''.join('[%d:v]settb=AVTB,fps=30,format=yuv420p[s%d];' % (i, i) for i in range(n)); last = 's0'
    for i in range(1, n):
        fc += '[%s][s%d]xfade=transition=%s:duration=%s:offset=%.2f[x%d];' % (last, i, ['fade', 'slideleft', 'circleopen', 'smoothup'][i % 4], fade, i * (seg - fade), i); last = 'x%d' % i
    if hook: fc += '[%s][%d:v]overlay=0:0:enable=\'lt(t,2.5)\'[hk];' % (last, n + 1); last = 'hk'
    fc += '[%s]scale=out_range=tv,format=yuv420p[fin];' % last; last = 'fin'  # BLACK SCREEN FIX: without this the Short came out as H.264 4:4:4 (yuvj444p) = black on phones
    args += ['-filter_complex', fc.rstrip(';'), '-map', '[%s]' % last, '-map', '%d:a' % n, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-color_range', 'tv', '-c:a', 'aac', '-shortest', '-movflags', '+faststart', out]
    subprocess.run(args, check=True, capture_output=True)
    return out

def publish_status():
    """Made early, goes public exactly at its slot time (YouTube scheduled publish). If the slot already passed, public now."""
    st = {'privacyStatus': os.environ.get('YT_PRIVACY', 'public'), 'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': True}
    pa = os.environ.get('PUBLISH_AT', '')
    try:
        if pa and time.mktime(time.strptime(pa, '%Y-%m-%dT%H:%M:%SZ')) - time.timezone > time.time() + 900:  # YouTube needs publishAt clearly in the future
            st.update(privacyStatus='private', publishAt=pa); print('scheduled public at', pa, 'UTC')
    except Exception as e: print('publishAt skip', e)
    return st

def upload(path, j, code, tag):
    form = urllib.parse.urlencode({'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
                                   'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}).encode()
    at = token()
    tt = j.get('titles') or {}
    sx = '' if os.environ.get('LONG') else ' #Shorts'
    ep = ' | Ep %d' % (day_index() + 1) if tag in ('Ramayanam', 'Mahabharatam', 'BhagavadGita') else ''  # daily episode: 2026-12-06 = Ep 1
    def T(c): return ((re.sub(r'\s*\|?\s*(Ep|Episode)\s*\d+', '', tt.get(c) or tt.get('en') or tag).strip()[:80] + ep + sx))[:100]
    # Hashtags: up to 10 that match the topic, no generic spam tags (YouTube ignores ALL hashtags if a video has more than 60; first 3 show above the title)
    lang = {'te': 'telugu', 'hi': 'hindi', 'ta': 'tamil', 'kn': 'kannada', 'ml': 'malayalam', 'en': 'english'}.get(code, 'telugu')
    base = ['Shorts'] if sx else []
    base += [lang, lang + 'stories', lang + 'news' if 'news' in tag.lower() else lang + 'story', 'India']
    hs, seen = [], set()
    for h in [re.sub(r'\W', '', x) for x in (j.get('hashtags') or []) + tag.split() + base]:
        if h and h.lower() not in seen and len(hs) < 10: seen.add(h.lower()); hs.append(h)
    cr = j.get('credits') or []
    own = ('Based on live news reports (%s). Voice made with AI tools; photos of real people are real photos (credits below), never AI-made.' % ', '.join((j.get('sources') or [])[:4] or ['Google News'])) if j.get('trend') else 'Story, voice and pictures are my own, made with AI tools.'
    desc = (j.get('description') or '') + '\n\n' + '\n'.join(tt.get(c, '') for c, _ in LOC if tt.get(c)) + '\n\n' + own + ('\n\nPhoto credits:\n' + '\n'.join('- ' + c for c in cr[:8]) if cr else '') + '\n\n' + ' '.join('#' + h for h in hs)
    tags, n = [], 0  # tags box: max 500 characters
    for t in (j.get('tags') or []) + tag.split() + hs:
        t = str(t).strip().lstrip('#')
        if t and t.lower() not in [x.lower() for x in tags] and n + len(t) + 3 < 480: tags.append(t); n += len(t) + 3
    meta = {'snippet': {'title': T(code), 'description': desc[:4900], 'tags': tags,
                        'categoryId': '27', 'defaultLanguage': code, 'defaultAudioLanguage': code},
            'status': publish_status(),
            'localizations': {c: {'title': T(c), 'description': desc[:4900]} for c, _ in LOC if tt.get(c)}}
    vid = open(path, 'rb').read()
    req = urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status,localizations', data=json.dumps(meta).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(vid))})
    loc = urllib.request.urlopen(req, timeout=60).headers['Location']
    with urllib.request.urlopen(urllib.request.Request(loc, data=vid, method='PUT', headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'video/mp4'}), timeout=600) as r:
        vid_id = json.loads(r.read())['id']
    try:  # full script, so the app can open it when the video is tapped
        txt = j.get('narration') or '\n\n'.join(x.get('text', '') for x in j.get('sections') or [])
        json.dump({'vid': vid_id, 'url': 'https://youtu.be/' + vid_id, 'title': T(code), 'lang': code, 'tag': tag, 'script': txt,
                   'story': os.environ.get('STORY_ID', ''), 'topic': (j.get('trend') or {}).get('title', ''), 'credits': j.get('credits') or [], 'time': time.strftime('%Y-%m-%d %H:%M', time.gmtime(time.time() + 19800))},
                  open('/tmp/script.json', 'w'), ensure_ascii=False)
    except Exception as e: print('script save skipped', e)
    return vid_id

def story():
    # the creator's own story / idea written in the Sai Agent app (stories/<id>.json on the state branch)
    f = os.environ.get('STORY_FILE')
    return json.load(open(f)) if f and os.path.exists(f) else None

def story_short(st, lang):
    text = re.sub(r'\s+', ' ', st.get('text', '')).strip(); words = text.split()
    if st.get('mode') == 'idea' or len(words) < 40:
        return script("The creator's own story idea (title: %s): %s. Turn this idea into a short spoken story. Keep the creator's idea, characters, place and ending exactly; do not change the story." % (st.get('title', ''), text), lang)
    if len(words) > 330:  # Shorts max ~3 min
        cut = ' '.join(words[:330]); m = re.search(r'^(.*[.!?\u0964])', cut, re.S); text = m.group(1) if m else cut
    p = ("This is the creator's own story, read exactly as the narration of a YouTube Short in %s:\n<<<%s>>>\nCreator title: %s\nReply ONLY JSON: {\"scenes\": [\"4 vivid English image prompts in story order, cinematic 3D animated movie style, each one moment of THIS story with a clear action, no text\"],"
         " \"motions\": [\"4 short English motion prompts, one per scene\"], \"hook\": \"2-4 BIG English words that make people stop scrolling\", \"titles\": {%s}, \"description\": \"3-4 lines in English, first person as the creator (I wrote this story...), no clickbait\","
         " \"tags\": [\"25 YouTube tags that match this story, English and %s\"], \"hashtags\": [\"8 hashtags without # that match this story\"]}" %
         (lang, text, st.get('title', ''), ', '.join('"%s": "the creator title in %s"' % (c, l) for c, l in LOC), lang))
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('scenes'): j['narration'] = text; return j
        except Exception as e: print('story meta retry', e)
    raise RuntimeError('story script failed')

def token():
    form = urllib.parse.urlencode({'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
                                   'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}).encode()
    try: return heal.retry(lambda: json.loads(get('https://oauth2.googleapis.com/token', form))['access_token'], 3, what='youtube login')
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read() or b'{}')
        except Exception: err = {}
        heal.reason('auth', 'YouTube login failed: %s %s - refresh token expired or revoked: make a new YT_REFRESH_TOKEN (and publish the Google OAuth app so tokens stop expiring every 7 days)' % (err.get('error'), err.get('error_description', '')))
        raise SystemExit('YouTube login failed: %s %s' % (err.get('error'), err.get('error_description', '')))

def srt_time(t): return '%02d:%02d:%02d,%03d' % (t // 3600, t % 3600 // 60, int(t % 60), int(t * 1000) % 1000)

def captions(vid, text, total, src_lang, targets):
    """Subtitles in other languages, so each viewer can watch in the language they pick (free YouTube API)."""
    parts = [p.strip() for p in re.split(r'(?<=[.!?\u0964])\s+', text) if p.strip()]
    if not parts: return
    w = [max(len(p), 1) for p in parts]; s = sum(w); times = []; t = 0.0
    for x in w: d = total * x / s; times.append((t, t + d)); t += d
    at = token()
    def tr_chunk(ch, lname):
        for _ in range(3):
            try:
                out = llm('Translate each numbered line from %s to %s. Reply ONLY the same numbered lines (%d lines, format "N. text"), nothing else.\n%s' % (src_lang, lname, len(ch), '\n'.join('%d. %s' % (i + 1, p) for i, p in enumerate(ch))))
                got = {int(m.group(1)): m.group(2).strip() for m in re.finditer(r'^\s*(\d+)[.)]\s*(.+)$', out or '', re.M)}
                if len(got) >= len(ch) * 0.8: return [got.get(i + 1, ch[i]) for i in range(len(ch))]
            except Exception as e: print('caption translate retry', str(e)[:100])
        return None
    for code, lname in targets:
        if True:
            tr = []
            for k in range(0, len(parts), 15):
                c = tr_chunk(parts[k:k + 15], lname)
                if c is None: tr = None; break
                tr += c
        if not tr: print('caption skipped', code); continue
        srt = '\n'.join('%d\n%s --> %s\n%s\n' % (i + 1, srt_time(a), srt_time(b), str(x).strip()) for i, ((a, b), x) in enumerate(zip(times, tr)))
        meta = json.dumps({'snippet': {'videoId': vid, 'language': code, 'name': lname, 'isDraft': False}})
        bd = 'saiagent' + str(random.randint(10**8, 10**9))
        body = ('--%s\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n%s\r\n--%s\r\nContent-Type: application/octet-stream\r\n\r\n' % (bd, meta, bd)).encode() + srt.encode('utf-8') + ('\r\n--%s--' % bd).encode()
        try:
            get('https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart', body, {'Authorization': 'Bearer ' + at, 'Content-Type': 'multipart/related; boundary=' + bd}); print('subtitles', lname)
        except Exception as e: print('subtitle upload fail', code, getattr(e, 'read', lambda: b'')()[:200] or e)

if __name__ == '__main__':
    token(); print('youtube login ok')  # fail fast before making the video
    slot, code, lang, voice, subj, tag = plan()
    print('slot', slot, lang, '|', subj)
    j = script(subj, lang); print('narration:', j['narration'][:200])
    audio = voice_mp3(j['narration'], voice)
    tp = j.get('trend'); heal.CREDITS.clear()
    if tp:  # real people = their ORIGINAL photos only (Wikimedia, credited); AI pictures only for non-person scenes
        w = tp.get('wiki') or {}
        imgs = heal.real_photos(w.get('title') or tp['title'], 3, 720, 1280, '/tmp/real', w.get('image'),
                                [(n.get('picture'), n.get('source')) for n in tp.get('news', []) if n.get('picture')] + ([(tp.get('picture'), tp.get('picture_source'))] if tp.get('picture') else []))
        if not tp.get('person'):
            for i, s in enumerate(j.get('scenes', [])[:4 - len(imgs)]): imgs.append(image(s + ', no people, no faces', 10 + i))
        cards = j.get('cards') or [tp['title']]
        for k in range(max(0, 4 - len(imgs))): imgs.append(heal.text_card([cards[k % len(cards)]], '/tmp/card%d.jpg' % k, 720, 1280, code, k))
        j['credits'] = list(heal.CREDITS)
    else:
        imgs = [f for f in (image(s, i) for i, s in enumerate(j['scenes'][:4])) if f]
    if not imgs: raise SystemExit('images failed - next run retries')
    mot = j.get('motions') or []; clips = {}
    ANIM = slot in (0, 4, 5)
    if ANIM: os.environ['LIPSYNC'] = '1'  # full animation only for Ramayanam, Mahabharatam, Gita (free GPU is limited); news/facts = picture motion
    for i, f in enumerate(imgs if ANIM and not tp else []):  # real animation while free GPU quota lasts
        try: clips[i] = hf_clip(f, (mot[i] if i < len(mot) else j['scenes'][i]) + ', characters move naturally: walking, talking with lip movement, gestures, as the scene needs', i); print('animated scene', i)
        except Exception as e: print('animation skipped', i, e); break
    try:  # big hook text on the first 2.5 seconds (Shorts feed shows the first frame)
        from thumb import make_hook_png
        os.environ['HOOK_PNG'] = make_hook_png(j.get('hook') or str(tag), re.sub(r'\s*#\w+', '', (j.get('titles') or {}).get(code, '')), code)
    except Exception as e: print('hook text skipped', e)
    path = heal.video(lambda: animate(imgs, audio, clips), imgs, audio, '/tmp/short.mp4', 1080, 1920, 30); print('video', dur(path), 's,', len(clips), 'animated scenes')
    path = heal.ensure_video(path, imgs, audio, 1080, 1920, 30, (tp or {}).get('title', ''), j.get('cards') or [], code, bool(tp and tp.get('person')))  # never upload a black video
    if os.environ.get('NO_UPLOAD'): raise SystemExit(0)
    vid = heal.upload(upload, path, j, code, tag); print('uploaded: https://youtube.com/shorts/' + vid)
    captions(vid, j['narration'], dur(audio), lang, [('en', 'English')] if code != 'en' else [('hi', 'Hindi')])  # 1 extra language per Short (free API daily limit)
