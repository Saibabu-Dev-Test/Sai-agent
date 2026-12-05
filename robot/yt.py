"""Sai Agent - 5 YouTube Shorts a day, made by itself (all free).
9AM IST Ramayanam | 12PM India trending | 3PM + 6PM global trending | 9PM Mahabharatam / Bhagavad Gita.
Each Short: AI script -> AI voice (edge-tts, Indian languages rotate) -> AI images -> animated video (ffmpeg) -> YouTube.
Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (required); GROQ_KEY, HF_TOKEN (optional)."""
import os, re, json, time, random, subprocess, asyncio, urllib.parse, urllib.request, xml.etree.ElementTree as ET

LANGS = [('te', 'Telugu', 'te-IN-ShrutiNeural'), ('hi', 'Hindi', 'hi-IN-SwaraNeural'), ('en', 'English', 'en-IN-NeerjaNeural'),
         ('ta', 'Tamil', 'ta-IN-PallaviNeural'), ('kn', 'Kannada', 'kn-IN-SapnaNeural'), ('ml', 'Malayalam', 'ml-IN-SobhanaNeural'),
         ('mr', 'Marathi', 'mr-IN-AarohiNeural'), ('bn', 'Bengali', 'bn-IN-TanishaaNeural'), ('gu', 'Gujarati', 'gu-IN-DhwaniNeural')]
LOC = [('en', 'English'), ('hi', 'Hindi'), ('te', 'Telugu'), ('ta', 'Tamil'), ('kn', 'Kannada'), ('ml', 'Malayalam'), ('mr', 'Marathi'), ('bn', 'Bengali')]

def get(url, data=None, headers=None, timeout=60, raw=False):
    req = urllib.request.Request(url, data=data, headers=headers or {'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read(); return b if raw else b.decode('utf-8', 'replace')

def trends(geo):
    try:
        root = ET.fromstring(get('https://trends.google.com/trending/rss?geo=' + geo))
        return [i.findtext('title') for i in root.iter('item') if i.findtext('title')]
    except Exception as e: print('trends fail', geo, e); return []

def llm(prompt):
    key = os.environ.get('GROQ_KEY', '').strip()
    if key:
        try:
            body = json.dumps({'model': 'openai/gpt-oss-120b', 'messages': [{'role': 'user', 'content': prompt}]}).encode()
            t = get('https://api.groq.com/openai/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'sai-agent'}, 120)
            return json.loads(t)['choices'][0]['message']['content']
        except Exception as e: print('groq fail', e)
    for i in range(3):  # free, no key
        try: return get('https://text.pollinations.ai/', json.dumps({'messages': [{'role': 'user', 'content': prompt}], 'model': 'openai'}).encode(), {'Content-Type': 'application/json', 'User-Agent': 'sai-agent'}, 180)
        except Exception as e: print('pollinations text fail', e); time.sleep(20)
    raise RuntimeError('no AI text')

def plan():
    t = time.gmtime(); day = int((time.time() - 1796495400) // 86400)  # day 0 = 2026-12-06 IST
    slot = {3: 0, 6: 1, 9: 2, 12: 3, 15: 4}.get(t.tm_hour, int(os.environ.get('SLOT', '0') or 0))
    code, lang, voice = LANGS[(day + slot) % len(LANGS)]
    if slot == 0:
        n = day + 1
        subj = 'Ramayanam (Valmiki Ramayana) daily series, episode %d: tell the next small part of the story in order (start from Bala Kanda for episode 1 and move forward one event per episode), with its moral.' % n
        tag = 'Ramayanam'
    elif slot == 4:
        n = day // 2 + 1
        subj = ('Bhagavad Gita daily series, shloka %d: explain one shloka in order (chapter and verse), its meaning and how to use it in life today.' % n) if day % 2 else \
               ('Mahabharatam daily series, episode %d: tell the next small part of the Mahabharata story in order, with its lesson.' % n)
        tag = 'Mahabharatam BhagavadGita'
    elif slot == 1:
        top = trends('IN'); topic = top[0] if top else 'India news today'
        subj = 'Top trending topic in India today: "%s". Explain simply what it is and why it is trending.' % topic; tag = 'India trending'
    else:
        top = trends('US' if slot == 2 else 'GB') or trends('IN'); topic = top[0] if top else 'world news today'
        subj = 'Top trending topic in the world today: "%s". Explain simply what it is and why people are talking about it.' % topic; tag = 'world trending'
    return slot, code, lang, voice, subj, tag

def script(subj, lang):
    p = ('%s\nWrite a YouTube Short in %s. Reply ONLY JSON: {"narration": "spoken script in %s, about 80 words, warm storyteller voice, no emojis",'
         ' "scenes": ["4 vivid English image prompts for vertical illustrations, Indian art style for mythology, no text, no real people faces"],'
         ' "titles": {%s}, "description": "2 lines in English", "tags": ["8 tags"]}' %
         (subj, lang, lang, ', '.join('"%s": "short catchy title in %s"' % (c, l) for c, l in LOC)))
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('narration') and j.get('scenes'): return j
        except Exception as e: print('script retry', e)
    raise RuntimeError('script failed')

def voice_mp3(text, voice, out='/tmp/voice.mp3'):
    import edge_tts
    asyncio.run(edge_tts.Communicate(text, voice, rate='+5%').save(out))
    return out

def image(prompt, i):
    for k in range(6):
        u = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(prompt + ', cinematic, vibrant, highly detailed, vertical') + '?width=720&height=1280&nologo=true&seed=%d' % random.randint(1, 10**6)
        try:
            b = get(u, timeout=150, raw=True)
            if len(b) > 5000: f = '/tmp/img%d.jpg' % i; open(f, 'wb').write(b); return f
        except Exception as e: print('img wait', e)
        time.sleep(25)  # free tier: one image at a time
    return None

def dur(f): return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip())

def animate(imgs, audio, out='/tmp/short.mp4'):
    """Animation: each picture slowly zooms / pans (alternating), smooth cross-fades, voice on top."""
    total = min(dur(audio) + 0.8, 170); n = len(imgs); fade = 0.6
    seg = (total + fade * (n - 1)) / n; fr = int(seg * 30)
    moves = ["z='min(zoom+0.0012,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             "z='1.25':x='(iw-iw/zoom)*on/%d':y='ih/2-(ih/zoom/2)'" % fr,
             "z='max(1.25-0.0012*on,1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             "z='1.25':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*on/%d'" % fr]
    args = ['ffmpeg', '-y']
    for f in imgs: args += ['-i', f]
    args += ['-i', audio]
    fc = ''.join('[%d:v]scale=2160:3840,zoompan=%s:d=%d:s=1080x1920:fps=30,setsar=1,format=yuv420p[v%d];' % (i, moves[i % 4], fr, i) for i in range(n))
    last = 'v0'
    for i in range(1, n):
        fc += '[%s][v%d]xfade=transition=%s:duration=%s:offset=%.2f[x%d];' % (last, i, ['fade', 'slideleft', 'circleopen', 'smoothup'][i % 4], fade, i * (seg - fade), i); last = 'x%d' % i
    args += ['-filter_complex', fc.rstrip(';'), '-map', '[%s]' % last, '-map', '%d:a' % n, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-c:a', 'aac', '-shortest', out]
    subprocess.run(args, check=True, capture_output=True)
    return out

def upload(path, j, code, tag):
    form = urllib.parse.urlencode({'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
                                   'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}).encode()
    at = json.loads(get('https://oauth2.googleapis.com/token', form))['access_token']
    tt = j.get('titles') or {}
    def T(c): return ((tt.get(c) or tt.get('en') or tag).strip()[:88] + ' #Shorts')[:100]
    desc = (j.get('description') or '') + '\n\n' + '\n'.join(tt.get(c, '') for c, _ in LOC if tt.get(c)) + '\n\n#Shorts #' + ' #'.join(tag.split())
    meta = {'snippet': {'title': T(code), 'description': desc[:4900], 'tags': (j.get('tags') or [])[:12] + tag.split() + ['shorts'],
                        'categoryId': '27', 'defaultLanguage': code, 'defaultAudioLanguage': code},
            'status': {'privacyStatus': os.environ.get('YT_PRIVACY', 'public'), 'selfDeclaredMadeForKids': False},
            'localizations': {c: {'title': T(c), 'description': desc[:4900]} for c, _ in LOC if tt.get(c)}}
    vid = open(path, 'rb').read()
    req = urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status,localizations', data=json.dumps(meta).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(vid))})
    loc = urllib.request.urlopen(req, timeout=60).headers['Location']
    with urllib.request.urlopen(urllib.request.Request(loc, data=vid, method='PUT', headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'video/mp4'}), timeout=600) as r:
        return json.loads(r.read())['id']

if __name__ == '__main__':
    slot, code, lang, voice, subj, tag = plan()
    print('slot', slot, lang, '|', subj)
    j = script(subj, lang); print('narration:', j['narration'][:200])
    audio = voice_mp3(j['narration'], voice)
    imgs = [f for f in (image(s, i) for i, s in enumerate(j['scenes'][:4])) if f]
    if not imgs: raise SystemExit('images failed - next run retries')
    path = animate(imgs, audio); print('video', dur(path), 's')
    if os.environ.get('NO_UPLOAD'): raise SystemExit(0)
    print('uploaded: https://youtube.com/shorts/' + upload(path, j, code, tag))
