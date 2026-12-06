"""Sai Agent - 5 a day Instagram Reel + YouTube Short, made by itself (free).
Trending topic (Google Trends India) -> AI idea -> free AI image -> free HF GPU video -> Instagram Reel.
Secrets (GitHub repo settings): IG_USER_ID, IG_TOKEN (Instagram professional account), HF_TOKEN (free), GROQ_KEY (free, optional)."""
import os, re, json, time, random, urllib.parse, urllib.request, xml.etree.ElementTree as ET

def get(url, data=None, headers=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers=headers or {'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read().decode('utf-8', 'replace')

def trending():
    try:
        root = ET.fromstring(get('https://trends.google.com/trending/rss?geo=' + os.environ.get('IG_GEO', 'IN')))
        items = [i.findtext('title') for i in root.iter('item') if i.findtext('title')]
        if items: return items[0], items[:5]
    except Exception as e: print('trends fail', e)
    return 'Amazing facts about India', []

def idea_for(topic):
    key = os.environ.get('GROQ_KEY', '').strip()
    if key:
        try:
            body = json.dumps({'model': 'openai/gpt-oss-120b', 'messages': [{'role': 'user', 'content':
                'Trending topic: "%s". Reply ONLY JSON {"scene": "one vivid visual scene in English for a 5s vertical AI video, no text, no real faces of real people", "caption": "short Instagram caption in Telugu+English with 5 hashtags"}' % topic}]}).encode()
            t = get('https://api.groq.com/openai/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'sai-agent'})
            c = json.loads(t)['choices'][0]['message']['content']
            j = json.loads(re.search(r'\{.*\}', c, re.S).group(0))
            if j.get('scene'): return j['scene'], j.get('caption') or topic
        except Exception as e: print('groq fail', e)
    return 'cinematic scene about ' + topic, topic + ' 🔥 #trending #india #telugu #reels #ai'

def hf_video(scene):
    sp = os.environ.get('HF_SPACE', 'zerogpu-aoti/wan2-2-fp8da-aoti-faster')
    base = 'https://' + re.sub(r'[/._]', '-', sp.lower()) + '.hf.space/gradio_api'
    img = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(scene + ', cinematic, vertical, high detail') + '?width=480&height=832&nologo=true&seed=%d' % random.randint(1, 10**6)
    h = {'Content-Type': 'application/json', 'User-Agent': 'sai-agent'}
    tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', ''))
    if tok: h['Authorization'] = 'Bearer ' + tok
    body = json.dumps({'data': [{'url': img, 'meta': {'_type': 'gradio.FileData'}}, scene + ', smooth natural motion, cinematic', 6, '', 3.5, 1, 1, 42, True]}).encode()
    eid = json.loads(get(base + '/call/generate_video', body, h))['event_id']
    txt = get(base + '/call/generate_video/' + eid, None, h, timeout=600)
    ev = re.findall(r'event: (\w+)\ndata: (.*)', txt)
    if not ev or ev[-1][0] != 'complete': raise RuntimeError('HF video failed: ' + (ev[-1][1][:200] if ev else txt[:200]))
    d = json.loads(ev[-1][1]); v = d[0].get('video', d[0]) if isinstance(d[0], dict) else d[0]
    return v.get('url') or (base + '/file=' + v['path'])

def slideshow(scene, out='/tmp/short.mp4'):
    """Free fallback when HF GPU quota is over: 4 AI images -> 12s vertical still-picture video (ffmpeg, no zoom)."""
    import subprocess
    files = []
    for i, v in enumerate(['', ', close-up detail', ', wide angle', ', dramatic lighting']):
        u = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(scene + v + ', cinematic, vertical, high detail') + '?width=1080&height=1920&nologo=true&seed=%d' % random.randint(1, 10**6)
        for _ in range(3):
            try:
                b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sai-agent'}), timeout=120).read()
                if len(b) > 5000: f = '/tmp/s%d.jpg' % i; open(f, 'wb').write(b); files.append(f); break
            except Exception as e: print('img fail', e); time.sleep(10)
    if not files: raise RuntimeError('no images')
    args = ['ffmpeg', '-y']
    for f in files: args += ['-loop', '1', '-t', '3', '-i', f]
    zp = ''.join('[%d:v]scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,setsar=1,scale=out_range=tv,format=yuv420p[v%d];' % (i, i) for i in range(len(files)))  # still, no zoom
    args += ['-filter_complex', zp + ''.join('[v%d]' % i for i in range(len(files))) + 'concat=n=%d:v=1:a=0,format=yuv420p[o]' % len(files), '-map', '[o]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    subprocess.run(args, check=True, capture_output=True)
    return out

def yt_post(video_url, caption, topic):
    """YouTube Shorts upload (free YouTube Data API, ~6 uploads/day quota). Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN."""
    form = urllib.parse.urlencode({'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
                                   'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}).encode()
    at = json.loads(get('https://oauth2.googleapis.com/token', form))['access_token']
    vid = open(video_url, 'rb').read() if video_url.startswith('/') else urllib.request.urlopen(urllib.request.Request(video_url, headers={'User-Agent': 'sai-agent'}), timeout=300).read()
    title = (re.sub(r'#\S+', '', caption).strip() or topic)[:85] + ' #Shorts'
    tags = [t[1:] for t in re.findall(r'#\w+', caption)][:10] + ['shorts', 'ai']
    meta = json.dumps({'snippet': {'title': title, 'description': caption + '\n#Shorts', 'tags': tags, 'categoryId': '24'},
                       'status': {'privacyStatus': os.environ.get('YT_PRIVACY', 'public'), 'selfDeclaredMadeForKids': False}}).encode()
    req = urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', data=meta, method='POST',
        headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(vid))})
    loc = urllib.request.urlopen(req, timeout=60).headers['Location']
    up = urllib.request.Request(loc, data=vid, method='PUT', headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'video/mp4'})
    with urllib.request.urlopen(up, timeout=600) as r: return json.loads(r.read())['id']

def ig_post(video_url, caption):
    uid, tok = os.environ['IG_USER_ID'].strip(), os.environ['IG_TOKEN'].strip()
    g = 'https://graph.instagram.com/v21.0/'  # Instagram API with Instagram Login
    try:  # keep the 60-day token alive (refresh each run, best effort)
        nt = json.loads(get('https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=' + urllib.parse.quote(tok))).get('access_token')
        if nt: tok = nt
    except Exception as e: print('token refresh skipped', e)
    c = json.loads(get(g + uid + '/media', urllib.parse.urlencode({'media_type': 'REELS', 'video_url': video_url, 'caption': caption, 'access_token': tok}).encode()))
    cid = c['id']
    for _ in range(40):
        time.sleep(15)
        st = json.loads(get(g + cid + '?fields=status_code&access_token=' + urllib.parse.quote(tok))).get('status_code')
        print('status', st)
        if st == 'FINISHED': break
        if st == 'ERROR': raise RuntimeError('Instagram video process error')
    return json.loads(get(g + uid + '/media_publish', urllib.parse.urlencode({'creation_id': cid, 'access_token': tok}).encode()))['id']

if __name__ == '__main__':
    topic, top = trending()
    slot = {3: 0, 6: 1, 9: 2, 12: 3, 15: 4}.get(time.gmtime().tm_hour, 0)  # 5 posts a day, each a different trending topic
    if len(top) > slot: topic = top[slot]
    print('slot', slot, 'topic:', topic, top)
    scene, caption = idea_for(topic); print('scene:', scene)
    url = None
    for i in range(3):  # self-healing: retry
        try: url = hf_video(scene); break
        except Exception as e: print('video try', i + 1, 'failed:', e); time.sleep(30)
    if not url:  # self-healing: free GPU busy -> AI still-picture video instead
        try: url = slideshow(scene); print('fallback slideshow video')
        except Exception as e: raise SystemExit('video failed (%s) - next run retries' % e)
    print('video:', url)
    done = 0
    if os.environ.get('YT_REFRESH_TOKEN'):
        try: print('youtube short: https://youtube.com/shorts/' + yt_post(url, caption, topic)); done += 1
        except Exception as e: print('youtube fail', e)
    if os.environ.get('IG_TOKEN') and not url.startswith('/'):
        try: print('instagram posted:', ig_post(url, caption)); done += 1
        except Exception as e: print('instagram fail', e)
    if not done: raise SystemExit('ee run lo post avvaledu - YouTube/Instagram secrets check cheyyali')
