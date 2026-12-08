"""Sai Agent robot - self-healing helpers (all free).
retry with backoff + provider fallback chains for every step, so one dead free service never stops a video:
  text : Groq -> Gemini -> OpenRouter :free -> HF router -> Pollinations (POST, gen, GET)
  image: (caller's Pollinations try) -> Pollinations turbo -> HF FLUX Space -> AI Horde -> Wikimedia Commons photo -> own art card
  voice: edge-tts -> gTTS -> espeak-ng
  music: soft CC0 background bed (robot/music, ducked under the voice) -> own ffmpeg ambient pad -> no music
  video: still pictures (fitted, no zoom) + crossfades -> simple still slideshow (always works)
  upload: retry transient errors; login errors -> clear REASON line; YouTube daily limit -> video + metadata saved to
          /tmp/pending.json (save_state keeps it on a draft release; the next run after the reset uploads it, nothing is dropped)
A provider that answers 401/402/403/410 is marked dead for the rest of this run (no time wasted on it again).
Self-test (no network, no upload): python heal.py --selftest"""
import os, re, json, time, random, subprocess, socket, urllib.parse, urllib.request, urllib.error

DEAD = {}  # provider -> why (this run only)
# knobs the brain (brain.py) turns for one strategy; defaults = the normal way
KNOB0 = {'prefer': [], 'lite': False, 'tts_order': None, 'voice_swap': False, 'simple_voice': False, 'img_first': None,
         'img_scale': 1.0, 'skip_main_img': False, 'no_hook': False, 'no_clips': False, 'fewer': False, 'no_music': False}
KNOB = dict(KNOB0)

def _ordered(steps, first):
    """steps whose name starts with one of `first` go to the front (stable)."""
    if not first: return steps
    return sorted(steps, key=lambda s: next((i for i, p in enumerate(first) if s[0].startswith(p)), 99))
UA = {'User-Agent': 'SaiAgentRobot/1.0 (https://github.com/Saibabu-Dev-Test/Sai-agent)'}  # Wikimedia asks for a real UA

def say(*a): print('[heal]', *a, flush=True)

def reason(kind, msg):
    """One clear line the save_state step stores in reasons.json (the app shows it)."""
    print('REASON: %s | %s' % (kind, re.sub(r'\s+', ' ', str(msg))[:300]), flush=True)

def http(url, data=None, headers=None, timeout=60, raw=False):
    h = dict(UA); h.update(headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout) as r:
            b = r.read(); return b if raw else b.decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:  # keep status + a short body for the log (the body can be read only once)
        try: e.body = re.sub(r'\s+', ' ', e.read().decode('utf-8', 'replace'))[:300]
        except Exception: e.body = ''
        raise

class BadReply(Exception):
    """The provider answered 200 but the reply is unusable (not JSON / missing fields / empty) -> next provider."""

def short_err(e):
    """'HTTP 429 | {"error": ...}' - status code + short body, for the log."""
    c = code_of(e); b = getattr(e, 'body', '') or ''
    return ('HTTP %d | %s' % (c, b[:160])) if c else ('%s: %s' % (type(e).__name__, str(e)[:160]))

def retry_after(e):
    """Seconds from a Retry-After header (429/503), else 0."""
    try:
        v = (getattr(e, 'headers', None) or {}).get('Retry-After') or (getattr(e, 'headers', None) or {}).get('retry-after')
        return float(v) if v else 0.0
    except Exception: return 0.0

def json_reply(t):
    """Lenient JSON from an LLM reply: strips ``` fences and text around the object, strict=False (raw newlines in strings),
    removes trailing commas. Raises BadReply if there is no JSON object."""
    if isinstance(t, dict): return t
    t = re.sub(r'```(?:json|JSON)?', '', str(t or '')).strip()
    a, b = t.find('{'), t.rfind('}')
    if a < 0 or b <= a: raise BadReply('no JSON object in reply: ' + t[:80])
    body = t[a:b + 1]
    for cand in (body, re.sub(r',\s*([}\]])', r'\1', body)):
        try:
            j = json.loads(cand, strict=False)
            if isinstance(j, dict): return j
        except Exception: pass
    raise BadReply('reply is not valid JSON: ' + body[:80])

def code_of(e): return getattr(e, 'code', 0) or 0

def is_dead(e):
    """Errors that will not get better by waiting (bad key, paid only, model gone)."""
    return code_of(e) in (401, 402, 403, 404, 410)

def transient(e):
    if isinstance(e, (socket.timeout, TimeoutError, ConnectionError)): return True
    if isinstance(e, urllib.error.HTTPError): return e.code in (408, 425, 429, 500, 502, 503, 504)
    if isinstance(e, urllib.error.URLError): return True
    return 'timed out' in str(e).lower() or 'temporarily' in str(e).lower()

def retry(fn, tries=3, base=4, what='', dead_key=None):
    """Run fn(); on transient errors wait base, 2*base, 4*base (+jitter) and try again."""
    last = None
    soft = bool(dead_key and dead_key.startswith('pollinations'))  # free no-key service: 402 = 'busy, wait', not 'paid only'
    if soft: base = max(base, 20)
    for k in range(tries):
        try: return fn()
        except SystemExit: raise
        except Exception as e:
            last = e
            if isinstance(e, BadReply): say(what, 'bad reply:', str(e)[:120]); break
            busy402 = soft and code_of(e) == 402
            if dead_key and is_dead(e) and not busy402: DEAD[dead_key] = short_err(e)[:120]; say(what or dead_key, 'off for this run:', short_err(e)); break
            ra = retry_after(e)
            mw = re.search(r'wait (\d+) seconds', getattr(e, 'body', '') or '')
            if busy402 and mw and k < tries - 1: w = int(mw.group(1)) + 2; say(what, 'free limit, waiting %ds as the provider asks' % w); time.sleep(w); continue
            if code_of(e) == 429 and ra:
                if ra > 90 or k >= tries - 1:
                    if dead_key: DEAD[dead_key] = 'rate limited (Retry-After %ds)' % ra
                    say(what, 'rate limited, Retry-After %ds -> next provider' % ra); break
                say(what, 'rate limited, waiting Retry-After %ds' % ra); time.sleep(ra + 1); continue
            if k < tries - 1 and (busy402 or transient(e) or not isinstance(e, urllib.error.HTTPError)):
                w = base * (2 ** k) + random.uniform(0, base); say(what, 'retry in %ds:' % w, short_err(e)); time.sleep(w)
            else: break
    raise last

def chain(steps, what, check=None):
    """steps = [(name, fn, tries)]: first one that returns something wins. check(out) -> the value to return
    (raise BadReply / return falsy when the reply is unusable: the chain then moves to the next provider)."""
    errs = []
    for name, fn, tries in steps:
        if name in DEAD: continue
        try:
            def run(fn=fn):
                o = fn()
                if check and o:
                    v = check(o)
                    if not v: raise BadReply('reply failed the check: ' + str(o)[:80])
                    return v
                return o
            out = retry(run, tries, what='%s %s' % (what, name), dead_key=name)
            if out: 
                if errs: say(what, 'done by', name, 'after', len(errs), 'failed')
                return out
            errs.append(name + ': empty')
        except SystemExit: raise
        except Exception as e: errs.append('%s: %s' % (name, short_err(e)[:120])); say(what, name, 'fail', short_err(e))
    raise RuntimeError('%s: all free providers failed (%s)' % (what, ' ; '.join(errs)[:600]))

# ---------------- text AI ----------------
def _oa(url, key, model, prompt, timeout=150, extra=None):
    h = {'Content-Type': 'application/json'}
    if key: h['Authorization'] = 'Bearer ' + key
    h.update(extra or {})
    t = http(url, json.dumps({'model': model, 'messages': [{'role': 'user', 'content': prompt}]}).encode(), h, timeout)
    j = json.loads(t); c = j['choices'][0]['message'].get('content') or ''
    if not c.strip(): raise RuntimeError('empty reply')
    return c

def env(*names):
    for n in names:
        v = re.sub(r'[^\x21-\x7e]', '', os.environ.get(n, ''))
        if v: return v
    return ''

GROQ_MODELS = []  # filled once per run from Groq's /models list (models change: llama-3.3-70b / 3.1-8b answered 404 on 2026-12-08)
GROQ_PREF = ('gpt-oss-120b', 'llama-4-maverick', 'kimi-k2', 'qwen3-32b', 'llama-4-scout', 'gpt-oss-20b', 'llama-3.3-70b', 'llama-3.1-8b')
_KEYS_LOGGED = []

def groq_models(key):
    """Chat models Groq serves right now (GET /openai/v1/models), best first. Falls back to a fixed list if the call fails."""
    if GROQ_MODELS: return GROQ_MODELS
    try:
        ids = [m['id'] for m in json.loads(http('https://api.groq.com/openai/v1/models', headers={'Authorization': 'Bearer ' + key}, timeout=30)).get('data', [])
               if m.get('active', True) is not False]
        ids = [i for i in ids if not re.search(r'whisper|tts|guard|prompt-guard|playai|orpheus|distil|compound', i, re.I)]
        rank = lambda i: next((k for k, p in enumerate(GROQ_PREF) if p in i), 50)
        GROQ_MODELS.extend(sorted(ids, key=rank)[:6]); say('groq models available:', ', '.join(GROQ_MODELS) or 'none')
    except Exception as e:
        say('groq /models failed:', short_err(e)); GROQ_MODELS.extend(['openai/gpt-oss-120b', 'openai/gpt-oss-20b'])
    return GROQ_MODELS

def text(prompt, timeout=150, check=None):
    """Free text AI chain. check(reply) validates each provider's reply INSIDE the chain (bad / unparsable -> next provider)."""
    groq, gem, orr, hf = env('GROQ_KEY', 'GROQ_API_KEY'), env('GEMINI_KEY', 'GEMINI_API_KEY'), env('OPENROUTER_KEY', 'OPENROUTER_API_KEY'), env('HF_TOKEN')
    if not _KEYS_LOGGED:
        miss = [n for n, v in (('GROQ_KEY', groq), ('GEMINI_KEY', gem), ('OPENROUTER_KEY', orr), ('HF_TOKEN', hf)) if not v]
        say('text AI keys missing:', ', '.join(miss) or 'none'); _KEYS_LOGGED.append(1)
    steps = []
    if groq:
        for m in groq_models(groq):  # separate free limits per model
            steps.append(('groq:' + m, lambda m=m: _oa('https://api.groq.com/openai/v1/chat/completions', groq, m, prompt, timeout), 2))
    if gem:
        for m in ('gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-2.5-flash-lite'):
            steps.append(('gemini:' + m, lambda m=m: _oa('https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', gem, m, prompt, timeout), 2))
    if orr:
        for m in ('openrouter/free', 'meta-llama/llama-3.3-70b-instruct:free', 'deepseek/deepseek-chat-v3-0324:free'):
            steps.append(('openrouter:' + m, lambda m=m: _oa('https://openrouter.ai/api/v1/chat/completions', orr, m, prompt, timeout, {'X-Title': 'Sai Agent robot'}), 2))
    if hf: steps.append(('hf-router', lambda: _oa('https://router.huggingface.co/v1/chat/completions', hf, 'meta-llama/Llama-3.3-70B-Instruct', prompt, timeout), 1))
    # free, no key (rate limited per IP -> longer backoff); 401/402 mark it off for the run
    steps.append(('pollinations', lambda: http('https://text.pollinations.ai/', json.dumps({'messages': [{'role': 'user', 'content': prompt}], 'model': 'openai'}).encode(), {'Content-Type': 'application/json'}, 180), 3))
    steps.append(('pollinations-gen', lambda: _oa('https://gen.pollinations.ai/v1/chat/completions', '', 'openai', prompt, 180), 1))
    if len(prompt) < 6000: steps.append(('pollinations-get', lambda: http('https://text.pollinations.ai/' + urllib.parse.quote(prompt[:6000]) + '?model=openai', timeout=180), 2))
    if KNOB.get('lite'): steps = [s for s in steps if re.search(r'8b|20b|lite|scout|pollinations', s[0])] or steps
    steps = _ordered(steps, KNOB.get('prefer'))
    try: return chain(steps, 'text', check)
    except RuntimeError:
        say('text: every provider failed once, waiting 60s for free limits, last try'); time.sleep(60)
        for k in [k for k in DEAD if k.startswith('pollinations') and 'HTTP 40' not in DEAD[k]]: DEAD.pop(k, None)
        return chain([s for s in steps if s[0].startswith('pollinations') or s[0].startswith('groq')], 'text (last try)', check)

def text_json(prompt, need=(), timeout=150):
    """text() whose reply must be a JSON object holding the `need` keys (non-empty); a provider whose reply is not -> next provider."""
    def ok(t):
        j = json_reply(t)
        miss = [k for k in need if not j.get(k)]
        if miss: raise BadReply('JSON without ' + ', '.join(miss))
        return j
    return text(prompt, timeout, ok)

# ---------------- images ----------------
def _save_img(b, f, w, h, minpx=0):
    """Keep the WHOLE picture at its own (high) resolution - no crop; the video builder fits it into the frame.
    Pictures smaller than minpx on the short side are refused (they would look blurry)."""
    if not b or len(b) < 5000: raise RuntimeError('image too small')
    open(f + '.src', 'wb').write(b)
    from PIL import Image
    im = Image.open(f + '.src'); im.load(); im = im.convert('RGB')
    if minpx and min(im.size) < minpx: raise RuntimeError('picture only %dx%d (blurry)' % im.size)
    big = max(w, h) * 4 // 3
    if max(im.size) > big: k = big / max(im.size); im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    im.save(f, quality=95, subsampling=0)
    return f

def _pol(prompt, f, w, h, model):
    u = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(prompt[:700]) + '?width=%d&height=%d&nologo=true&enhance=true&model=%s&seed=%d' % (w, h + 64, model, random.randint(1, 10**6))
    b = http(u, timeout=180, raw=True)
    if len(b) < 5000: raise RuntimeError('image too small')
    open(f + '.raw', 'wb').write(b)
    return crop_mark(f + '.raw', f, h)

def crop_mark(src, dst, h):
    """Cut the bottom 64/(h+64) strip (where a free service may put its mark); keep full resolution, no stretching."""
    from PIL import Image
    im = Image.open(src); im.load(); im = im.convert('RGB')
    im = im.crop((0, 0, im.width, int(im.height * h / (h + 64))))
    im.save(dst, quality=95, subsampling=0); return dst

def _hf_space(prompt, f, w, h):
    tok = env('HF_TOKEN'); hd = {'Content-Type': 'application/json'}
    if tok: hd['Authorization'] = 'Bearer ' + tok
    base = 'https://black-forest-labs-flux-1-schnell.hf.space/gradio_api'
    k = min(1.0, 1440 / max(w, h)); sw, sh = int(w * k) // 16 * 16, int(h * k) // 16 * 16  # same shape as the video, up to 1440 px
    eid = json.loads(http(base + '/call/infer', json.dumps({'data': [prompt[:600], 0, True, sw, sh, 4]}).encode(), hd, 60))['event_id']
    txt = http(base + '/call/infer/' + eid, None, hd, 180)
    ev = re.findall(r'event: (\w+)\ndata: (.*)', txt)
    if not ev or ev[-1][0] != 'complete': raise RuntimeError('HF space: ' + (ev[-1][1][:80] if ev else txt[:80]))
    d = json.loads(ev[-1][1])[0]; u = d.get('url') or (base + '/file=' + d['path'])
    return _save_img(http(u, None, hd, 120, raw=True), f, w, h)

HORDE_BUDGET = [float(os.environ.get('HORDE_BUDGET', '900'))]  # seconds per run for the slow free queue

def _horde(prompt, f, w, h):
    if HORDE_BUDGET[0] <= 30: raise RuntimeError('horde time budget used')
    t0 = time.time(); hd = {'apikey': '0000000000', 'Content-Type': 'application/json', 'Client-Agent': 'sai-agent:1:github'}
    sw, sh = (768, 448) if w > h else ((448, 768) if h > w else (512, 512))
    r = json.loads(http('https://aihorde.net/api/v2/generate/async', json.dumps({'prompt': prompt[:900], 'params': {'width': sw, 'height': sh, 'steps': 20, 'n': 1}, 'nsfw': False, 'censor_nsfw': True, 'r2': True}).encode(), hd, 60))
    rid = r['id']; lim = min(240, HORDE_BUDGET[0])
    try:
        while time.time() - t0 < lim:
            time.sleep(8)
            if json.loads(http('https://aihorde.net/api/v2/generate/check/' + rid, None, hd, 30)).get('done'): break
        else: raise RuntimeError('horde queue too slow')
        g = json.loads(http('https://aihorde.net/api/v2/generate/status/' + rid, None, hd, 60))['generations'][0]['img']
        b = http(g, raw=True, timeout=120) if g.startswith('http') else __import__('base64').b64decode(g)
        return _save_img(b, f, w, h)
    finally:
        HORDE_BUDGET[0] -= time.time() - t0
        try: urllib.request.urlopen(urllib.request.Request('https://aihorde.net/api/v2/generate/status/' + rid, method='DELETE', headers=hd), timeout=15)
        except Exception: pass

def _commons(prompt, f, w, h):
    """Real free-licence photo from Wikimedia Commons matching the main words of the prompt."""
    words = [x for x in re.findall(r'[A-Za-z]{4,}', prompt) if x.lower() not in {'cinematic', 'highly', 'detailed', 'vibrant', 'realistic', 'photo', 'style', 'vertical', 'image', 'scene', 'animated', 'movie', 'with', 'that', 'this', 'from', 'into', 'their', 'text', 'light', 'lighting', 'colors', 'colours', 'shot', 'close'}][:4]
    if not words: raise RuntimeError('no words')
    api = 'https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=8&prop=imageinfo&iiprop=url|mime&iiurlwidth=%d&gsrsearch=' % max(w, h, 1920)
    for q in (' '.join(words), ' '.join(words[:2])):
        pages = (json.loads(http(api + urllib.parse.quote('filetype:bitmap ' + q), timeout=30)).get('query') or {}).get('pages') or {}
        for p in sorted(pages.values(), key=lambda x: x.get('index', 99)):
            ii = (p.get('imageinfo') or [{}])[0]
            if ii.get('mime') in ('image/jpeg', 'image/png') and ii.get('thumburl'):
                try: return _save_img(http(ii['thumburl'], timeout=90, raw=True), f, w, h, 600)
                except Exception as e: say('commons image skip', str(e)[:80])
    raise RuntimeError('no commons photo')

def art_card(f, w, h):
    c = ['0x%06x' % random.randint(0, 0xffffff) for _ in range(3)]
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'gradients=s=%dx%d:c0=%s:c1=%s:c2=%s:n=3:seed=%d' % (w, h, c[0], c[1], c[2], random.randint(1, 9999)),
                    '-vf', 'noise=alls=8:allf=t', '-frames:v', '1', '-q:v', '2', f], check=True, capture_output=True)
    say('own art card used'); return f

def image(prompt, f, w, h, skip_first=True):
    """Backup pictures when the main free picture service is busy. Always returns a picture."""
    k = KNOB.get('img_scale') or 1.0
    if k < 1: w, h = max(256, int(w * k) // 16 * 16), max(256, int(h * k) // 16 * 16)  # smaller + faster; the video frame stays full size
    steps = [] if skip_first else [('pollinations-img', lambda: _pol(prompt, f, w, h, 'flux'), 2)]
    steps += [('pollinations-turbo', lambda: _pol(prompt, f, w, h, 'turbo'), 2),
              ('hf-flux-space', lambda: _hf_space(prompt, f, w, h), 1),
              ('ai-horde', lambda: _horde(prompt, f, w, h), 1),
              ('wikimedia', lambda: _commons(prompt, f, w, h), 2)]
    steps = _ordered(steps, [KNOB['img_first']] if KNOB.get('img_first') else [])
    try: return chain(steps, 'image')
    except Exception as e: say(str(e)[:200]); return art_card(f, w, h)

# ---------------- voice ----------------
def tts(text, voice, out):
    """edge-tts -> gTTS -> espeak-ng. Raises only if all three fail."""
    import asyncio
    def edge():
        import edge_tts; asyncio.run(edge_tts.Communicate(text, voice, rate='+2%').save(out)); return out if os.path.getsize(out) > 1000 else None
    def gtts():
        from gtts import gTTS; gTTS(text, lang=voice[:2]).save(out); return out
    def espeak():
        wav = out + '.wav'; subprocess.run(['espeak-ng', '-v', voice[:2], '-s', '150', '-w', wav, text[:20000]], check=True, capture_output=True)
        subprocess.run(['ffmpeg', '-y', '-i', wav, '-ar', '44100', '-b:a', '128k', out], check=True, capture_output=True); return out
    return chain(_ordered([('edge-tts', edge, 3), ('gtts', gtts, 3), ('espeak-ng', espeak, 1)], KNOB.get('tts_order')), 'voice')

# ---------------- background music (copyright-free only) ----------------
MUSIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'music')
MUSIC = {}  # what was used in this run: {'credit': ..., 'file': ...}

def pick_track(mood, seed=None):
    """A CC0 track of this mood from robot/music/music.json (rotates by day / seed). None if there is none."""
    try: tracks = json.load(open(os.path.join(MUSIC_DIR, 'music.json')))['tracks']
    except Exception as e: say('music list missing:', e); return None
    ok = [t for t in tracks if t.get('license', '').upper().startswith('CC0') and os.path.exists(os.path.join(MUSIC_DIR, t['file']))]
    same = [t for t in ok if t.get('mood') == mood] or ok
    if not same: return None
    k = seed if seed is not None else int(time.time() // 86400)
    return same[k % len(same)]

def ambient_pad(out, secs, mood='calm'):
    """Own background music made with ffmpeg only (no copyright at all): slow soft chords, swells, a little reverb."""
    chords = {'calm': [(146.83, 220.0, 293.66), (130.81, 196.0, 261.63), (110.0, 164.81, 220.0), (123.47, 185.0, 246.94)],
              'light': [(196.0, 246.94, 293.66), (164.81, 220.0, 261.63), (174.61, 220.0, 261.63), (146.83, 185.0, 220.0)],
              'cinematic': [(110.0, 130.81, 164.81), (87.31, 130.81, 174.61), (98.0, 146.83, 196.0), (82.41, 123.47, 164.81)]}.get(mood) or []
    seg = 8.0
    def pick(i):  # frequency of chord voice i for the current 8 s block
        c = [x[i] for x in chords]
        return 'if(lt(mod(t,%g),%g),%g,if(lt(mod(t,%g),%g),%g,if(lt(mod(t,%g),%g),%g,%g)))' % (seg * 4, seg, c[0], seg * 4, seg * 2, c[1], seg * 4, seg * 3, c[2], c[3])
    env = 'pow(sin(PI*mod(t,%g)/%g),2)' % (seg, seg)  # each chord swells in and out -> no clicks at chord changes
    voices = '+'.join('%g*sin(2*PI*(%s)*t)+%g*sin(2*PI*2*(%s)*t)' % (0.22, pick(i), 0.05, pick(i)) for i in range(3))
    expr = '(%s)*%s*0.6' % (voices, env)
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', "aevalsrc='%s':s=44100:d=%.2f" % (expr, secs), '-af',
                    'lowpass=f=1800,aecho=0.8:0.7:60|120:0.35|0.25,volume=0.8', '-ac', '2', '-b:a', '128k', out], check=True, capture_output=True, timeout=600)
    return out

def add_music(path, mood='calm', seed=None, gain_db=-18.0):
    """Soft background music under the narration: bed at voice -18 LU, ducked (sidechain) while someone talks so it sits
    about 22-26 dB under the voice during speech (measured: ~25.6 dB), fade in / out. Picture is copied untouched. Any problem -> the video stays as it was (music never blocks an upload)."""
    MUSIC.clear()
    if KNOB.get('no_music') or os.environ.get('NO_MUSIC'): return path
    d = _dur(path)
    if d < 3: return path
    t = pick_track(mood, seed); src = None
    if t: src = os.path.join(MUSIC_DIR, t['file'])
    else:
        try: src = ambient_pad('/tmp/pad.mp3', d + 1, mood)
        except Exception as e: say('ambient pad failed:', str(e)[:150]); return path
    out = re.sub(r'\.mp4$', '', path) + '_music.mp4'
    voice_lufs = -16.0
    fc = ('[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[v][sc];'
          '[1:a]aresample=48000,aformat=channel_layouts=stereo,highpass=f=50,equalizer=f=2800:t=q:w=1.5:g=-5,'  # leave room for the voice
          'loudnorm=I=%.1f:TP=-9:LRA=7,afade=t=in:st=0:d=2,afade=t=out:st=%.2f:d=3[m];'
          '[m][sc]sidechaincompress=threshold=0.05:ratio=3:attack=30:release=600:makeup=1[md];'
          '[v][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[a]') % (voice_lufs + gain_db, max(0.0, d - 3))
    try:
        subprocess.run(['ffmpeg', '-y', '-i', path, '-stream_loop', '-1', '-i', src, '-filter_complex', fc, '-map', '0:v', '-map', '[a]',
                        '-c:v', 'copy'] + AENC + ['-t', '%.3f' % d, '-movflags', '+faststart', out], check=True, capture_output=True, timeout=900)
        if abs(_dur(out) - d) > 1.0 or not probe(out)['audio']: raise RuntimeError('mixed length %.1f vs %.1f' % (_dur(out), d))
    except Exception as e:
        err = getattr(e, 'stderr', b'') or b''
        say('music mix failed, video kept without music:', str(e)[:150], err[-300:].decode('utf-8', 'replace') if isinstance(err, bytes) else '')
        return path
    if t: MUSIC.update(file=t['file'], credit='Background music: "%s" by %s (CC0 public domain, %s)' % (t['title'], t['artist'], t.get('source') or 'Free Music Archive'))
    else: MUSIC.update(file='ambient-pad', credit='Background music: own ambient pad (made by the channel)')
    os.replace(out, path); say('background music added (%s, %s)' % (mood, MUSIC['file'])); return path

# ---------------- video ----------------
def _dur(f):
    try: return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip())
    except Exception: return 0.0

def slideshow(imgs, audio, out, w=1920, h=1080, fps=30, max_total=None):
    """Last-resort video: still pictures (fitted inside the frame, NO zoom, no transitions) + voice. Very simple ffmpeg, so it nearly always works."""
    imgs = [x for x in imgs if x and os.path.exists(x) and not x.endswith('.mp4')]
    if not imgs: imgs = [art_card('/tmp/heal_card.jpg', w, h)]
    total = max(_dur(audio), 3.0) + 0.8
    if max_total: total = min(total, max_total)
    seg = total / len(imgs); lst = '/tmp/heal_list.txt'
    fr = [frame(x, '/tmp/heal_f%d.jpg' % i, w, h) for i, x in enumerate(imgs)]
    with open(lst, 'w') as fh:
        for x in fr: fh.write("file '%s'\nduration %.3f\n" % (x, seg))
        fh.write("file '%s'\n" % fr[-1])
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', audio, '-vf', 'fps=%d,setsar=1,scale=out_range=tv,format=yuv420p' % fps,
                    '-map', '0:v', '-map', '1:a'] + enc(fps) + AENC + ['-t', '%.3f' % total, '-movflags', '+faststart', out], check=True, capture_output=True)
    say('simple still slideshow made'); return out

def video(build_fn, imgs, audio, out, w, h, fps=30, max_total=None):
    """Try the fancy build; if ffmpeg breaks, make a simple slideshow so a video always gets made."""
    try: return build_fn()
    except Exception as e:
        err = getattr(e, 'stderr', b'') or b''
        say('video build failed:', str(e)[:150], (err[-300:].decode('utf-8', 'replace') if isinstance(err, bytes) else str(err)[-300:]))
        return slideshow(imgs, audio, out, w, h, fps, max_total)


# ---------------- real photos (people = ORIGINAL photos only, never AI faces) ----------------
CREDITS = []  # photo credits for the video description (Wikimedia attribution)

def _strip(h): return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', h or '')).strip()

def commons_info(file_title):
    """Author + licence of a Commons file, for the credit line."""
    try:
        j = json.loads(http('https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|extmetadata|mime&iiurlwidth=2000&titles=' + urllib.parse.quote(file_title), timeout=30))
        ii = list(j['query']['pages'].values())[0]['imageinfo'][0]; md = ii.get('extmetadata') or {}
        lic = _strip((md.get('LicenseShortName') or {}).get('value', ''))
        return {'url': ii.get('thumburl') or ii.get('url'), 'mime': ii.get('mime'), 'license': lic,
                'author': _strip((md.get('Artist') or {}).get('value', ''))[:60] or 'Wikimedia Commons',
                'free': not re.search(r'fair use|non-free', lic, re.I)}
    except Exception as e: say('commons info fail', str(e)[:80]); return None

def wiki_topic(q, lang=None):
    """Wikipedia page for a trending topic: title, short facts, is it a person, and its lead photo file.
    Hindi / Telugu trend titles are searched on that language's Wikipedia when English has nothing."""
    if lang is None:
        langs = ['hi', 'en'] if re.search('[\u0900-\u097f]', q) else (['te', 'en'] if re.search('[\u0c00-\u0c7f]', q) else ['en'])
        for lg in langs:
            r = wiki_topic(q, lg)
            if r: return r
        return None
    try:
        j = json.loads(http('https://%s.wikipedia.org/w/api.php?action=query&format=json&redirects=1&generator=search&gsrlimit=1&gsrsearch=%s&prop=pageimages|extracts|pageprops&piprop=name&exintro=1&explaintext=1&exsentences=6' % (lang, urllib.parse.quote(q)), timeout=30))
        p = list((j.get('query') or {}).get('pages', {}).values())[0]
    except Exception as e: say('wikipedia search fail', q, str(e)[:80]); return None
    qid = (p.get('pageprops') or {}).get('wikibase_item'); person = False
    if qid:
        try:
            c = json.loads(http('https://www.wikidata.org/w/api.php?action=wbgetclaims&format=json&property=P31&entity=' + qid, timeout=30))
            person = any(((x.get('mainsnak') or {}).get('datavalue') or {}).get('value', {}).get('id') == 'Q5' for x in c.get('claims', {}).get('P31', []))
        except Exception as e: say('wikidata fail', str(e)[:80])
    return {'title': p.get('title'), 'extract': p.get('extract', ''), 'person': person, 'image': p.get('pageimage'), 'lang': lang,
            'url': 'https://%s.wikipedia.org/wiki/%s' % (lang, urllib.parse.quote((p.get('title') or '').replace(' ', '_')))}

def real_photos(name, n, w, h, prefix='/tmp/real', lead_file=None, extra_urls=()):
    """Up to n real photos: Wikipedia lead photo, then more Commons photos of the same name, then news pictures (credited)."""
    out, seen = [], set()
    def take(url, credit, minpx=480):
        f = '%s%d.jpg' % (prefix, len(out))
        try: _save_img(http(url, timeout=90, raw=True), f, w, h, minpx); out.append(f); CREDITS.append(credit); return True
        except Exception as e: say('photo skip', str(e)[:80]); return False
    files = ['File:' + lead_file] if lead_file else []
    try:
        j = json.loads(http('https://commons.wikimedia.org/w/api.php?action=query&format=json&list=search&srnamespace=6&srlimit=12&srsearch=' + urllib.parse.quote('filetype:bitmap "%s"' % name), timeout=30))
        files += [x['title'] for x in j.get('query', {}).get('search', [])]
    except Exception as e: say('commons search fail', str(e)[:80])
    for ft in files:
        if len(out) >= n: break
        if ft in seen or re.search(r'logo|signature|flag|map|\.svg|\.pdf', ft, re.I): continue
        seen.add(ft); info = commons_info(ft)
        if info and info['free'] and info['url'] and info['mime'] in ('image/jpeg', 'image/png'):
            take(info['url'], '%s by %s (%s), via Wikimedia Commons' % (ft.replace('File:', ''), info['author'], info['license'] or 'free licence'), 600)
    for u, src in extra_urls:
        if len(out) >= n: break
        if u and u not in seen: seen.add(u); take(u, 'News photo: %s' % (src or 'news source'), 400)
    return out

def text_card(lines, f, w, h, code='te', seed=None):
    """Local picture: colour background + big text (a fact of the story). Needs no internet."""
    from PIL import Image, ImageDraw, ImageFilter
    random.seed(seed)
    c1 = tuple(random.randint(10, 90) for _ in range(3)); c2 = tuple(random.randint(90, 200) for _ in range(3))
    im = Image.new('RGB', (w, h), c1); d = ImageDraw.Draw(im)
    for y in range(h): d.line([(0, y), (w, y)], fill=tuple(int(c1[i] + (c2[i] - c1[i]) * y / h) for i in range(3)))
    from PIL import ImageFont
    size = max(28, int(min(w, h) / 11)); dv = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    lat = ImageFont.truetype(dv, size)
    try:
        from thumb import local_font
        fnt = local_font(code, size)
    except Exception: fnt = lat
    pick = lambda wd: lat if re.fullmatch(r'[\x00-\x7f]+', wd) else fnt  # English words in a Latin font, Indian script in Noto (no empty boxes)
    sp = d.textlength(' ', font=lat); maxw = int(w * 0.86); ls = []
    for t in lines:
        cur, cw = [], 0
        for wd in str(t).split():
            ww = d.textlength(wd, font=pick(wd))
            if cur and cw + sp + ww > maxw: ls.append(cur); cur, cw = [], 0
            cw += (sp if cur else 0) + ww; cur.append(wd)
        if cur: ls.append(cur)
    ls = ls[:7]; y = (h - len(ls) * size * 1.35) / 2
    for l in ls:
        lw = sum(d.textlength(wd, font=pick(wd)) for wd in l) + sp * (len(l) - 1); x = (w - lw) / 2
        for wd in l:
            d.text((x, y), wd, font=pick(wd), fill=(255, 255, 255), stroke_width=max(3, size // 14), stroke_fill=(0, 0, 0)); x += d.textlength(wd, font=pick(wd)) + sp
        y += size * 1.35
    im.save(f, quality=95, subsampling=0); return f

# ---------------- clear still-picture video (NO zoom / pan: pictures stay still and fully visible) ----------------
# Quality: x264 high profile, yuv420p, CRF 19, preset medium (VIDEO_PRESET / VIDEO_CRF env to change), AAC 192k, +faststart.
CRF = os.environ.get('VIDEO_CRF', '19'); PRESET = os.environ.get('VIDEO_PRESET', 'medium'); KNOB0['preset'] = PRESET
MAX_UP = 2.0  # never blow a small picture up more than 2x (no blurry stretching); the rest of the frame = blurred copy

def enc(fps):
    return ['-c:v', 'libx264', '-preset', PRESET, '-crf', CRF, '-maxrate', '20M', '-bufsize', '40M', '-pix_fmt', 'yuv420p', '-profile:v', 'high',
            '-color_range', 'tv', '-g', str(fps * 2), '-r', str(fps)]

AENC = ['-c:a', 'aac', '-b:a', '192k', '-ar', '48000']

def frame(src, dst, w, h):
    """Whole picture fitted INSIDE the w x h frame (nothing cut off), centred on a soft blurred + darkened copy of itself.
    Lanczos resize; upscale only as far as needed (max 2x). Picture that already has the frame's shape fills it edge to edge."""
    from PIL import Image, ImageFilter, ImageEnhance
    im = Image.open(src); im.load(); im = im.convert('RGB')
    iw, ih = im.size; s = min(w / iw, h / ih)
    if iw * s >= w - 12 and ih * s >= h - 12:  # same shape (AI pictures made for this frame) -> full frame, no bars
        out = im.resize((w, h), Image.LANCZOS)
    else:
        s = min(s, MAX_UP); fw, fh = max(2, int(round(iw * s))), max(2, int(round(ih * s)))
        c = max(w / iw, h / ih); bg = im.resize((max(w, int(iw * c) + 1), max(h, int(ih * c) + 1)), Image.BILINEAR)
        bx, by = (bg.width - w) // 2, (bg.height - h) // 2; bg = bg.crop((bx, by, bx + w, by + h))
        bg = bg.resize((w // 8, h // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((w, h), Image.BICUBIC)
        out = ImageEnhance.Brightness(bg).enhance(0.55)
        out.paste(im.resize((fw, fh), Image.LANCZOS), ((w - fw) // 2, (h - fh) // 2))
    out.save(dst, quality=95, subsampling=0); return dst

def _clip_seg(clip, dst, w, h, fps, L):
    """AI-animated clip (real motion, not a zoom): fitted inside the frame on its own blurred copy, ping-pong looped to L seconds."""
    fc = ('[0:v]fps=%d,setsar=1,split=2[c][f];[c]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,boxblur=30:2,eq=brightness=-0.18[bg];'
          '[f]scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,split[a][b];[b]reverse[r];'
          '[a][r]concat=n=2:v=1,loop=-1:size=32767,trim=duration=%.3f,setpts=PTS-STARTPTS,format=yuv420p[v]' % (fps, w, h, w, h, w, h, L))
    subprocess.run(['ffmpeg', '-y', '-i', clip, '-filter_complex', fc, '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', dst],
                   check=True, capture_output=True)
    return dst

def render(items, audio, out, w, h, fps=30, hook=None, fade=0.6, tail=0.8, max_total=None, prefix='/tmp/rf'):
    """Pictures shown still (no Ken Burns / zoompan), simple crossfade between them, voice on top.
    items: picture paths, or .mp4 AI clips (real animation) - both fitted inside the frame. Always yuv420p (phones play it)."""
    items = [x for x in items if x and os.path.exists(x)]
    if not items: items = [art_card(prefix + '_card.jpg', w, h)]
    total = max(_dur(audio), 3.0) + tail
    if max_total: total = min(total, max_total)
    while len(items) > 1 and (total + fade * (len(items) - 1)) / len(items) < 2.5: items = items[:-1]  # every picture at least ~2.5 s
    n = len(items); L = (total + fade * (n - 1)) / n
    ins, frames = [], []
    for i, f in enumerate(items):
        if f.endswith('.mp4'):
            ins += ['-i', _clip_seg(f, '%s_c%d.mp4' % (prefix, i), w, h, fps, L)]
        else:
            fr = frame(f, '%s%d.jpg' % (prefix, i), w, h); frames.append(fr)
            ins += ['-i', fr]
    nf = int(round(L * fps))  # a still picture is decoded ONCE and its frame repeated (fast, low memory)
    fc = ''.join(('[%d:v]settb=AVTB,fps=%d,setsar=1,scale=out_range=tv,format=yuv420p[s%d];' % (i, fps, i)) if items[i].endswith('.mp4') else
                 ('[%d:v]setsar=1,scale=out_range=tv,format=yuv420p,loop=loop=%d:size=1:start=0,setpts=N/%d/TB,fps=%d[s%d];' % (i, nf - 1, fps, fps, i)) for i in range(n)); last = 's0'
    for i in range(1, n):
        fc += '[%s][s%d]xfade=transition=fade:duration=%.2f:offset=%.3f[x%d];' % (last, i, fade, i * (L - fade), i); last = 'x%d' % i
    args = ['ffmpeg', '-y'] + ins + ['-i', audio]
    if hook and os.path.exists(hook):
        args += ['-i', hook]; fc += "[%s][%d:v]overlay=0:0:enable='lt(t,2.5)'[hk];" % (last, n + 1); last = 'hk'
    fc += '[%s]format=yuv420p[fin]' % last
    args += ['-filter_complex', fc, '-map', '[fin]', '-map', '%d:a' % n] + enc(fps) + AENC + ['-t', '%.3f' % total, '-movflags', '+faststart', out]
    subprocess.run(args, check=True, capture_output=True)
    say('still video made: %d pictures, %.1fs each, %.1fs, %dx%d' % (n, L, total, w, h)); return out

# ---------------- video health check (never upload a black / unplayable video) ----------------
def probe(path):
    try:
        j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path], capture_output=True, text=True).stdout or '{}')
    except Exception: j = {}
    v = [s for s in j.get('streams', []) if s.get('codec_type') == 'video']; a = [s for s in j.get('streams', []) if s.get('codec_type') == 'audio']
    return {'video': v[0] if v else None, 'audio': bool(a), 'dur': float((j.get('format') or {}).get('duration') or 0)}

def black_ratio(path, samples=24):
    """Share of sampled frames that are (almost) black, from ffmpeg signalstats brightness."""
    d = _dur(path)
    if d <= 0: return 1.0
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', 'fps=%.4f,scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-' % (samples / d), '-an', '-f', 'null', '-'], capture_output=True, text=True, timeout=600)
    ys = [float(x) for x in re.findall(r'YAVG=([\d.]+)', r.stdout)]
    if not ys: return 1.0
    return sum(1 for y in ys if y < 24) / len(ys)

def video_ok(path, min_dur=0, max_dur=0, size=None):
    p = probe(path); v = p['video']
    if not v: return False, 'no video stream'
    if not p['audio']: return False, 'no audio'
    if v.get('pix_fmt') != 'yuv420p': return False, 'pix_fmt %s (%s) - phones/YouTube show black' % (v.get('pix_fmt'), v.get('profile'))
    if min_dur and p['dur'] < min_dur: return False, 'length %.1fs is under the %ds minimum' % (p['dur'], min_dur)
    if max_dur and p['dur'] > max_dur: return False, 'length %.1fs is over the %ds maximum' % (p['dur'], max_dur)
    if size and (v.get('width'), v.get('height')) != tuple(size): return False, 'size %sx%s, wanted %dx%d' % (v.get('width'), v.get('height'), size[0], size[1])
    br = black_ratio(path)
    if br > 0.4: return False, '%d%% of frames are black' % int(br * 100)
    return True, 'ok (%.0fs, yuv420p, %d%% black)' % (p['dur'], int(br * 100))

def to_420(path):
    tmp = path + '.420.mp4'
    subprocess.run(['ffmpeg', '-y', '-i', path, '-vf', 'scale=out_range=tv,format=yuv420p'] + enc(30) + ['-c:a', 'copy', '-movflags', '+faststart', tmp], check=True, capture_output=True)
    os.replace(tmp, path); return path

def ensure_video(path, imgs, audio, w, h, fps=30, topic='', facts=(), code='te', people=False, min_dur=0, max_dur=0):
    """Hard check before upload. Wrong pixel format -> re-encode. Black -> rebuild with fallback visuals:
    real photos -> generated (never for real people) -> local text/colour cards, shown still (no zoom).
    Shorts: min_dur=120 / max_dur=178 - a Short outside that length is NOT uploaded."""
    chk = lambda: video_ok(path, min_dur, max_dur, (w, h))
    ok, why = chk()
    if ok: say('video check', why); return path
    say('video check FAILED:', why)
    if why.startswith('length'):
        a = _dur(audio)
        if (not min_dur or a + 0.5 >= min_dur) and (not max_dur or a <= max_dur - 1):  # voice is fine, the picture track was cut -> rebuild
            slideshow(imgs, audio, path, w, h, fps, max_dur - 1 if max_dur else None); ok, why = chk()
            if ok: reason('length-fixed', 'video length was wrong; rebuilt as still slideshow'); return path
        reason('length', 'video %s (voice %.0fs) - NOT uploaded' % (why, a)); raise SystemExit(6)
    if why.startswith('pix_fmt') or why.startswith('size'):
        if why.startswith('size'): slideshow(imgs, audio, path, w, h, fps, max_dur - 1 if max_dur else None)
        else: to_420(path)
        ok, why2 = chk()
        if ok: say('fixed by re-encode to yuv420p:', why2); return path
        why = why2
    good = [f for f in imgs if f and os.path.exists(f) and _img_bright(f) >= 24]
    words = topic or ' '.join(re.findall(r'[A-Za-z]{4,}', ' '.join(facts))[:4])
    need = max(4, len(imgs) // 2)
    if len(good) < need and words: good += real_photos(words, need - len(good), w, h, '/tmp/fbreal')
    if len(good) < need and not people:
        for i in range(need - len(good)):
            try: good.append(image(words or 'beautiful landscape', '/tmp/fbgen%d.jpg' % i, w, h, skip_first=False))
            except Exception: break
    k = 0
    while len(good) < need:
        good.append(text_card([(list(facts) or [topic or ''])[k % max(1, len(facts))]], '/tmp/fbcard%d.jpg' % k, w, h, code, k)); k += 1
    slideshow(good, audio, path, w, h, fps, max_dur - 1 if max_dur else None)
    ok, why3 = chk()
    if ok: reason('black-fixed', 'video was bad (%s); rebuilt with fallback pictures' % why); return path
    reason('black', 'video still bad after rebuild (%s) - NOT uploaded' % why3); raise SystemExit(5)

def _img_bright(f):
    try:
        from PIL import Image, ImageStat
        return ImageStat.Stat(Image.open(f).convert('L').resize((64, 64))).mean[0]
    except Exception: return 0

# ---------------- upload ----------------
def yt_error(e):
    try: body = e.read().decode('utf-8', 'replace') if hasattr(e, 'read') else ''
    except Exception: body = ''
    return body or str(e)

LIMIT_RE = r'quotaexceeded|uploadlimitexceeded|dailylimitexceeded|ratelimitexceeded|exceeded your quota|exceeded the number of videos'

def limit_until():
    """YouTube limit already known (due.py wrote limit.json from the pending queue) -> unix time it should be over, else 0."""
    try: return float(json.load(open('limit.json')).get('until', 0))
    except Exception: return 0.0

def save_pending(fn, a, k, why):
    """Upload blocked by the YouTube daily limit: keep everything needed to upload this exact video later.
    save_state.py puts the video (and thumbnail) on the draft release 'pending-uploads' and the entry in pending.json (state branch);
    the first run after the limit resets uploads it with publishAt in the future (see pending.py). The slot is NOT dropped."""
    try:
        path, j = a[0], (a[1] if len(a) > 1 else {})
        rec = {'video': path, 'fn': getattr(fn, '__name__', 'upload'), 'args': list(a[2:]), 'j': j, 'why': why, 'ts': int(time.time()),
               'kind': os.environ.get('FILM') or 'short', 'day': os.environ.get('TARGET_DAY', ''), 'publish_at': os.environ.get('PUBLISH_AT', ''),
               'story': os.environ.get('STORY_ID', ''), 'long': os.environ.get('LONG', ''), 'thumb': os.environ.get('PENDING_THUMB', ''),
               'music': MUSIC.get('credit', '')}
        json.dump(rec, open('/tmp/pending.json', 'w'), ensure_ascii=False, default=str)
        say('video kept for upload after the YouTube limit resets:', path)
    except Exception as e: say('could not keep the video for later:', e)

def upload(fn, *a, **k):
    """YouTube upload with retry on short outages. Daily limit -> video kept for the next run after the reset (not dropped,
    the slot's tries are not used). Login problems -> clear reason, no pointless retries."""
    lu = limit_until()
    if lu > time.time():  # limit already hit today: do not spend quota on a call that will fail, queue it straight away
        why = 'YouTube daily limit still active (until %s UTC)' % time.strftime('%Y-%m-%d %H:%M', time.gmtime(lu))
        save_pending(fn, a, k, 'uploadLimitExceeded'); reason('quota', why + '. Video saved; it is uploaded automatically after the reset.')
        raise SystemExit(3)
    for n in range(4):
        try: return fn(*a, **k)
        except SystemExit: raise
        except Exception as e:
            body = yt_error(e); low = body.lower()
            if re.search(LIMIT_RE, low):
                which = (re.findall(r'quotaExceeded|uploadLimitExceeded|dailyLimitExceeded|rateLimitExceeded', body) or ['uploadLimitExceeded'])[0]
                save_pending(fn, a, k, which)
                reason('quota', 'YouTube daily limit reached (%s). Video saved; it is uploaded automatically after the limit resets.' % which)
                raise SystemExit(3)
            if re.search(r'invalid_grant|unauthorized_client|invalid_client|autherror|401', low):
                reason('auth', 'YouTube login failed (%s) - make a new YT_REFRESH_TOKEN' % body[:120]); raise SystemExit(4)
            if n < 3 and (transient(e) or code_of(e) >= 500 or 'backenderror' in low):
                w = 20 * (3 ** n); say('upload retry in %ds:' % w, body[:150]); time.sleep(w); continue
            reason('upload', 'YouTube upload error: ' + body[:200]); raise

# ---------------- failure reason from a log ----------------
def classify(log):
    m = re.findall(r'^REASON: (\w+) \| (.*)$', log, re.M)
    if m: return m[-1][0], m[-1][1]
    tail = log[-6000:]
    if re.search(r'invalid_grant|YouTube login failed', tail): return 'auth', 'YouTube login failed (invalid_grant): refresh token expired or revoked - make a new YT_REFRESH_TOKEN'
    if re.search(r'quotaExceeded|uploadLimitExceeded|exceeded your quota', tail): return 'quota', 'YouTube daily upload/API limit reached'
    if re.search(r'all free providers failed|no AI text|script failed|story failed|images failed', tail):
        return 'provider', (re.findall(r'(?:RuntimeError|SystemExit): (.*)', tail) or ['free AI services busy'])[-1][:250]
    if re.search(r'The operation was canceled|cancelled', tail): return 'timeout', 'run cancelled / timed out'
    ex = re.findall(r'^(?:\S+ )?(\w+(?:Error|Exception)): (.*)$', tail, re.M)
    if 'Traceback' in tail and ex: return 'code', ('%s: %s' % ex[-1])[:250]
    return 'unknown', (tail.strip().splitlines() or ['no log'])[-1][:250]

# ---------------- self-test (no network, no upload) ----------------
def selftest():
    w, h = 640, 360
    a = art_card('/tmp/st_a.jpg', w, h); b = art_card('/tmp/st_b.jpg', w, h)
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=4', '-ar', '24000', '/tmp/st_voice.mp3'], check=True, capture_output=True)
    v = slideshow([a, b], '/tmp/st_voice.mp3', '/tmp/st_slide.mp4', w, h, 30)
    assert _dur(v) > 3, 'slideshow too short'
    r = render([a, b, a], '/tmp/st_voice.mp3', '/tmp/st_render.mp4', 360, 640, 30)
    ok, why = video_ok(r, 3, 10, (360, 640)); assert ok, why
    assert not video_ok(r, 120)[0], 'short-length check broken'
    assert classify('x\nREASON: auth | bad\n')[0] == 'auth'
    assert classify('Traceback (most recent call last):\nNameError: name x is not defined')[0] == 'code'
    d0 = _dur(r); m = add_music(r, 'calm', 0); ok, why = video_ok(m, 3, 10, (360, 640)); assert ok and abs(_dur(m) - d0) < 0.6 and MUSIC.get('file'), ('music', why, MUSIC)
    pad = ambient_pad('/tmp/st_pad.mp3', 5, 'cinematic'); assert 4 < _dur(pad) < 6, 'ambient pad'
    KNOB['prefer'] = ['gemini']; assert _ordered([('groq:a', 0, 1), ('gemini:b', 0, 1)], KNOB['prefer'])[0][0] == 'gemini:b'; KNOB.clear(); KNOB.update(KNOB0)
    print('heal selftest ok'); return True

if __name__ == '__main__':
    import sys
    if '--selftest' in sys.argv: selftest()
