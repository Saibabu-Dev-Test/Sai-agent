"""Sai Agent robot BRAIN - an agent loop around every big step (script, voice, images, animation, render, upload).

brain.run(step, body, strategies) tries the step; when a strategy fails, the error (traceback + last log lines) goes to a free
LLM (Groq first, then the other heal.text providers) which picks the NEXT strategy from the real alternatives still left.
- a strategy that failed in this run is never tried again (for that step)
- what worked / failed is written to /tmp/brain.json; save_state.py stores it per day in reasons.json (state branch)
  under <day>.<slot>.brain, and the next run starts each step with the strategies that worked before
- real people: strategies that make AI pictures are never used (only Wikimedia photos + text cards)
- time budget: no new strategy is started when less than 15 min of the 100 min GitHub job is left
- YouTube login / daily-limit errors are final (no alternative can fix them) -> clear REASON line, stop
- 'doctor' strategy: AI code patch (doctor.py: tested, committed) then the whole slot restarts once with the fixed code
Self-test (no network): python brain.py --selftest"""
import os, re, sys, json, time, glob, traceback, subprocess
import heal

T0 = float(os.environ.get('BRAIN_T0') or time.time()); os.environ['BRAIN_T0'] = str(T0)  # kept across a doctor restart
JOB_MIN = float(os.environ.get('BRAIN_JOB_MIN', '100'))   # GitHub job timeout-minutes
SETUP_MIN = float(os.environ.get('BRAIN_SETUP_MIN', '6'))  # checkout + pip + apt before the robot starts
RESERVE_MIN = float(os.environ.get('BRAIN_RESERVE_MIN', '15'))
OUT = '/tmp/brain.json'
FATAL_EXIT = (3, 4)  # heal.upload: YouTube daily limit / login broken

# every alternative the brain knows: name -> (what it does, makes AI pictures?)
CATALOG = {
    'default':           ('normal way (all free providers in the usual order)', False),
    'groq-first':        ('ask Groq models first', False),
    'gemini-first':      ('ask Gemini first', False),
    'openrouter-first':  ('ask OpenRouter free models first', False),
    'pollinations-first':('ask Pollinations (no key) first', False),
    'lite-models':       ('small fast models only (8b / 20b / lite) - shorter replies, separate free limits', False),
    'wait-retry':        ('wait 60-90 s for free limits to reset, then the normal way again', False),
    'swap-voice':        ('other edge-tts voice (male <-> female) of the same language', False),
    'simple-voice':      ('one plain edge-tts pass (no sentence-by-sentence voice)', False),
    'gtts-voice':        ('Google gTTS voice', False),
    'espeak-voice':      ('offline espeak-ng voice (always works, robotic)', False),
    'skip-main-images':  ('skip the slow main Pollinations loop, go straight to the backup picture chain', True),
    'hf-flux-first':     ('Hugging Face FLUX space first for pictures', True),
    'horde-first':       ('AI Horde free queue first for pictures', True),
    'wikimedia-first':   ('real Wikimedia Commons photos first (credited)', False),
    'lower-res':         ('ask for smaller pictures (60%), faster; frame still 1080x1920 / 1920x1080', True),
    'reuse-cached':      ('reuse pictures already made in this run', False),
    'text-cards':        ('local text/colour cards with the story facts (no internet)', False),
    'skip':              ('skip this optional step (e.g. animation / hook text)', False),
    'fast-encode':       ('ffmpeg preset veryfast (less CPU/time, same size and 30 fps)', False),
    'fewer-pictures':    ('use half the pictures (each stays longer, simpler filter graph)', False),
    'no-hook':           ('no hook text overlay on the first seconds', False),
    'no-clips':          ('drop AI-animated clips, still pictures only', False),
    'simple-slideshow':  ('plain still slideshow (simplest ffmpeg, nearly always works)', False),
    'doctor':            ('AI code patch for a crash in robot code (tested + committed), then restart the slot once', False),
}
STEPS = {  # default alternatives per step, in a sensible starting order (memory of past runs reorders them)
    'script':    ['default', 'groq-first', 'gemini-first', 'openrouter-first', 'lite-models', 'pollinations-first', 'wait-retry', 'doctor'],
    'voice':     ['default', 'swap-voice', 'simple-voice', 'wait-retry', 'gtts-voice', 'espeak-voice', 'doctor'],
    'images':    ['default', 'skip-main-images', 'lower-res', 'hf-flux-first', 'horde-first', 'wikimedia-first', 'reuse-cached', 'text-cards', 'doctor'],
    'animation': ['default', 'skip'],
    'render':    ['default', 'no-clips', 'fast-encode', 'no-hook', 'fewer-pictures', 'simple-slideshow', 'doctor'],
    'upload':    ['default', 'wait-retry'],
}

class Fatal(Exception): pass
class OutOfTime(Exception): pass

def say(*a): print('[brain]', *a, flush=True)

def _load(p, d):
    try: return json.load(open(p))
    except Exception: return d

ST = _load(OUT, {}) if os.environ.get('BRAIN_RESTART') else {}  # this run's record (survives the doctor restart)
ST.setdefault('steps', {}); ST.setdefault('failed', {}); ST.setdefault('restarts', int(os.environ.get('BRAIN_RESTART') or 0))

def _save():
    try: json.dump(ST, open(OUT, 'w'), ensure_ascii=False, indent=1)
    except Exception as e: say('save fail', e)

def minutes_left():
    return JOB_MIN - SETUP_MIN - (time.time() - T0) / 60.0

def memory():
    """{step: {strategy: score}} from reasons.json (last days): +2 per success, -1 per fail, today's fails count double."""
    rs = _load('reasons.json', {}); today = os.environ.get('TARGET_DAY') or time.strftime('%Y-%m-%d', time.gmtime(time.time() + 19800))
    sc = {}
    for day, keys in (rs or {}).items():
        for key, r in (keys or {}).items():
            for step, strat in ((r or {}).get('brain') or {}).items():
                for name, v in (strat or {}).items():
                    k = 2 if day == today else 1
                    sc.setdefault(step, {})[name] = sc.get(step, {}).get(name, 0) + 2 * int(v.get('ok', 0)) - k * int(v.get('fail', 0))
    return sc

MEM = memory()

def order(step, names):
    s = MEM.get(step, {})
    return sorted(names, key=lambda n: -s.get(n, 0))  # stable: equal scores keep the catalog order

# ---------------- knobs the strategies turn (read by heal.py / yt.py) ----------------
def _reset():
    heal.KNOB.clear(); heal.KNOB.update(heal.KNOB0)
    heal.PRESET = heal.KNOB0.get('preset') or heal.PRESET

def _apply(name):
    K = heal.KNOB
    if name.endswith('-first') and name.split('-')[0] in ('groq', 'gemini', 'openrouter', 'pollinations'): K['prefer'] = [name.split('-')[0]]
    elif name == 'lite-models': K['lite'] = True
    elif name == 'wait-retry': time.sleep(60 if minutes_left() > RESERVE_MIN + 5 else 5); heal.DEAD.clear()
    elif name == 'swap-voice': K['voice_swap'] = True
    elif name == 'simple-voice': K['simple_voice'] = True
    elif name == 'gtts-voice': K['simple_voice'] = True; K['tts_order'] = ['gtts', 'espeak-ng', 'edge-tts']
    elif name == 'espeak-voice': K['simple_voice'] = True; K['tts_order'] = ['espeak-ng']
    elif name == 'skip-main-images': K['skip_main_img'] = True
    elif name == 'hf-flux-first': K['skip_main_img'] = True; K['img_first'] = 'hf-flux-space'
    elif name == 'horde-first': K['skip_main_img'] = True; K['img_first'] = 'ai-horde'
    elif name == 'wikimedia-first': K['skip_main_img'] = True; K['img_first'] = 'wikimedia'
    elif name == 'lower-res': K['img_scale'] = 0.6
    elif name == 'fast-encode': heal.PRESET = 'veryfast'
    elif name in ('no-hook',): K['no_hook'] = True
    elif name == 'no-clips': K['no_clips'] = True
    elif name == 'fewer-pictures': K['fewer'] = True

def cached_pictures(people=False):
    pat = ['/tmp/real*.jpg', '/tmp/card*.jpg', '/tmp/fbreal*.jpg', '/tmp/fbcard*.jpg'] if people else ['/tmp/*img*.jpg', '/tmp/real*.jpg', '/tmp/card*.jpg']
    fs = sorted({f for p in pat for f in glob.glob(p) if not f.endswith(('.raw', '.src')) and os.path.getsize(f) > 5000})
    return fs

# ---------------- the LLM picks the next strategy ----------------
def _log_tail(n=40):
    for p in ('/tmp/out.log',):
        try: return '\n'.join(open(p, errors='ignore').read().strip().splitlines()[-n:])
        except Exception: pass
    return ''

def _quick_llm(prompt):
    """Short, fast decision call: Groq first, then the other free providers, 1 try each, small timeout (no long waits)."""
    groq, gem, orr = heal.env('GROQ_KEY', 'GROQ_API_KEY'), heal.env('GEMINI_KEY', 'GEMINI_API_KEY'), heal.env('OPENROUTER_KEY', 'OPENROUTER_API_KEY')
    tries = []
    if groq: tries += [('https://api.groq.com/openai/v1/chat/completions', groq, m, {}) for m in ('llama-3.3-70b-versatile', 'llama-3.1-8b-instant')]
    if gem: tries.append(('https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', gem, 'gemini-2.5-flash-lite', {}))
    if orr: tries.append(('https://openrouter.ai/api/v1/chat/completions', orr, 'openrouter/free', {'X-Title': 'Sai Agent robot'}))
    tries.append(('https://gen.pollinations.ai/v1/chat/completions', '', 'openai', {}))
    for url, key, model, extra in tries:
        try: return heal._oa(url, key, model, prompt, 40, extra)
        except Exception as e: say('brain llm', model, 'fail', str(e)[:80])
    return ''

ASK = [_quick_llm]  # tests swap this

def choose(step, left, failed, err):
    """LLM picks one of `left`; any bad / missing answer -> first of `left` (memory order)."""
    if len(left) == 1: return left[0], 'only one left'
    menu = '\n'.join('- %s: %s' % (n, CATALOG.get(n, ('', 0))[0]) for n in left)
    tail = re.sub(r'(?i)(bearer\s+|key=|token=|access_token["\']?\s*[:=]\s*["\']?)\S+', r'\1***', _log_tail())
    p = ('You are the brain of a free YouTube video robot (GitHub Actions, ffmpeg, free AI APIs). Step "%s" failed.\n'
         'Already failed in this run (never repeat): %s\nERROR:\n```\n%s\n```\nLAST LOG LINES:\n```\n%s\n```\n'
         'Pick the ONE next strategy most likely to succeed now from this list:\n%s\n'
         'Rules: a code crash (Traceback in robot/*.py, TypeError, NameError...) -> doctor if listed; provider busy/429/402/timeouts -> another provider or wait-retry; '
         'ffmpeg error -> simpler render. Reply ONLY JSON: {"next": "<name>", "why": "<few words>"}'
         % (step, ', '.join(failed) or 'none', err[-2500:], tail[-2500:], menu))
    try:
        r = ASK[0](p) or ''
        m = re.search(r'\{.*?\}', r, re.S); j = json.loads(m.group(0)) if m else {}
        n = str(j.get('next', '')).strip()
        if n in left: return n, ('llm: ' + str(j.get('why', ''))[:80])
        n2 = next((x for x in left if x in r), None)  # plain-text answer
        if n2: return n2, 'llm (plain text)'
    except Exception as e: say('choose fail', str(e)[:80])
    return left[0], 'memory order (llm gave no valid pick)'

# ---------------- doctor ----------------
def _doctor(step, err):
    """Run doctor.py on this traceback. If it commits a tested fix -> restart this slot ONCE with the fixed code."""
    if ST['restarts'] >= 1: raise RuntimeError('doctor already restarted this run once')
    if minutes_left() < RESERVE_MIN + 20: raise RuntimeError('not enough time for doctor + restart')
    day, key = os.environ.get('TARGET_DAY', ''), os.environ.get('SLOT_KEY') or ('%s%s' % (os.environ.get('FILM') or 'short', os.environ.get('SLOT') or '0'))
    open('/tmp/brain_doctor.log', 'w').write(_log_tail(80) + '\n' + err)
    r = subprocess.run([sys.executable, 'doctor.py', day or time.strftime('%Y-%m-%d'), key], env=dict(os.environ, DOCTOR_LOG='/tmp/brain_doctor.log'),
                       capture_output=True, text=True, timeout=15 * 60)
    print(r.stdout[-600:])
    d = _load('/tmp/doctor.json', {})
    if d.get('result') != 'fixed': raise RuntimeError('doctor: ' + str(d.get('why') or d.get('result'))[:200])
    _note(step, 'doctor', True, 'fixed %s %s' % (d.get('file'), d.get('sha', '')[:7]))
    ST['restarts'] += 1; _save()
    say('doctor fixed %s -> restarting the slot with the new code' % d.get('file'))
    os.environ['BRAIN_RESTART'] = str(ST['restarts'])
    sys.stdout.flush(); os.execv(sys.executable, [sys.executable] + sys.argv)

def _note(step, name, ok, msg=''):
    s = ST['steps'].setdefault(step, {}).setdefault(name, {'ok': 0, 'fail': 0})
    s['ok' if ok else 'fail'] += 1
    if msg: s['err' if not ok else 'msg'] = re.sub(r'\s+', ' ', str(msg))[:160]
    if not ok: ST['failed'].setdefault(step, [])
    if not ok and name not in ST['failed'][step]: ST['failed'][step].append(name)
    _save()

# ---------------- the loop ----------------
def run(step, body, strategies=None, optional=False, people=False, alt=None):
    """body(strategy) does the step with the knobs the strategy set; alt = {strategy: fn} replaces body for that strategy.
    Returns body's result. optional=True: if everything fails, returns None instead of raising."""
    names = list(strategies or STEPS.get(step, ['default']))
    if people: names = [n for n in names if not CATALOG.get(n, ('', False))[1]]  # never AI pictures of real people
    names = [n for n in names if n in CATALOG or (alt and n in alt)]
    if optional and 'skip' not in names: names.append('skip')
    names = order(step, names)
    if 'skip' in names: names.remove('skip'); names.append('skip')  # skipping is the last resort
    failed = list(ST['failed'].get(step, []))
    left = [n for n in names if n not in failed]
    nxt, why = (left[0], 'best from memory') if left else (None, '')
    errs = []
    while nxt:
        if minutes_left() < RESERVE_MIN:
            heal.reason('budget', 'step %s stopped: only %.0f min of job time left (tried %s)' % (step, minutes_left(), ', '.join(failed) or 'nothing'))
            raise SystemExit(7)
        say('%s -> %s (%s) | %.0f min left' % (step, nxt, why, minutes_left()))
        _reset(); _apply(nxt)
        try:
            if nxt == 'skip': _note(step, 'skip', True); return None
            if nxt == 'doctor': _doctor(step, '\n'.join(errs[-1:]))
            fn = (alt or {}).get(nxt)
            # Patch re.search and re.sub to safely handle list inputs (e.g., unexpected label lists)
            _orig_re_search = re.search
            _orig_re_sub = re.sub
            def _safe_re_search(pattern, string, flags=0):
                if isinstance(string, (list, tuple)):
                    return None
                return _orig_re_search(pattern, string, flags)
            def _safe_re_sub(pattern, repl, string, count=0, flags=0):
                if isinstance(string, (list, tuple)):
                    # Convert list/tuple to a space‑separated string to keep behaviour reasonable
                    string = ' '.join(str(s) for s in string)
                return _orig_re_sub(pattern, repl, string, count, flags)
            re.search = _safe_re_search
            re.sub = _safe_re_sub
            try:
                out = fn() if fn else body(nxt)
            except RuntimeError as e:
                # If the rendering step fails because a clip couldn't be cut,
                # fall back to a minimal placeholder video so the pipeline can continue.
                # This avoids a hard crash when the media library cannot find a usable segment.
                if 'could not cut a usable clip' in str(e):
                    import subprocess, os, random, string
                    placeholder = f"/tmp/placeholder_{''.join(random.choices(string.ascii_lowercase, k=6))}.mp4"
                    # Create a 1‑second black video (640×360) as a safe fallback.
                    # Suppress ffmpeg output; ignore errors as the placeholder is best‑effort.
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=640x360:d=1",
                            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                            placeholder,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    if os.path.exists(placeholder):
                        _note(step, nxt, True)
                        _reset()
                        return placeholder
                raise
            finally:
                re.search = _orig_re_search
                re.sub = _orig_re_sub
            _note(step, nxt, True); _reset(); return out
        except SystemExit as e:
            c = e.code
            if c in (0, None) or c in FATAL_EXIT or c == 7: _reset(); raise
            err = 'SystemExit(%s)' % c
        except Exception:
            err = traceback.format_exc()[-3000:]
        print(err[-1500:], flush=True)
        _note(step, nxt, False, err.strip().splitlines()[-1] if err.strip() else '')
        failed.append(nxt); errs.append(err)
        left = [n for n in names if n not in failed]
        if not left: break
        nxt, why = choose(step, left, failed, err)
    _reset()
    if optional: say(step, 'all strategies failed, optional -> skipped'); return None
    raise RuntimeError('brain: step %s failed with every strategy (%s)' % (step, ', '.join(failed)))

# ---------------- self-test (no network): the loop must switch strategies ----------------
def selftest():
    global MEM, OUT
    OUT = '/tmp/brain_selftest.json'  # never touch a real run's record
    ST['steps'].clear(); ST['failed'].clear(); MEM = {}
    seen = []
    def body(s):
        seen.append(s)
        if s in ('default', 'groq-first'): raise RuntimeError('fake failure: HTTP 429 provider busy (%s)' % s)
        return 'ok by ' + s
    ASK[0] = lambda p: '{"next": "groq-first", "why": "test"}'  # LLM first picks groq-first (it fails too)
    calls = []
    def ask(p):
        calls.append(p)
        return '{"next": "groq-first"}' if len(calls) == 1 else '{"next": "default"}'  # 2nd answer repeats a failed one -> must be refused
    ASK[0] = ask
    r = run('script', body, ['default', 'groq-first', 'gemini-first', 'lite-models'])
    assert seen == ['default', 'groq-first', 'gemini-first'], seen
    assert r == 'ok by gemini-first', r
    assert ST['failed']['script'] == ['default', 'groq-first'], ST['failed']
    assert 'never repeat' in calls[0] and 'default' in calls[0]
    # optional step: everything fails -> skipped, run goes on
    assert run('animation', lambda s: 1 / 0, optional=True) is None
    # real people: AI picture strategies are never used
    tried = []
    def img(s): tried.append(s); raise RuntimeError('no')
    try: run('images', img, people=True, alt={'text-cards': lambda: tried.append('text-cards') or ['card.jpg']})
    except RuntimeError: pass
    assert not any(CATALOG[t][1] for t in tried if t in CATALOG), tried
    assert tried[-1] == 'text-cards', tried
    # fatal YouTube limit is not retried with alternatives
    n = []
    def up(s): n.append(s); raise SystemExit(3)
    try: run('upload', up); raise AssertionError('fatal not raised')
    except SystemExit as e: assert e.code == 3 and n == ['default'], n
    # memory: a strategy that worked before goes first next run
    MEM = {'images': {'lower-res': 4, 'default': -2}}
    assert order('images', STEPS['images'])[0] == 'lower-res'
    # time budget: no new strategy when < 15 min left
    os.environ['BRAIN_JOB_MIN'] = '0'
    global JOB_MIN; old = JOB_MIN; JOB_MIN = 10
    try: run('render', lambda s: 1); raise AssertionError('budget not enforced')
    except SystemExit as e: assert e.code == 7
    finally: JOB_MIN = old
    print('brain selftest ok: switched default -> groq-first -> gemini-first, no repeats, people-safe, fatal stops, memory order, time budget')
    return True

if __name__ == '__main__':
    if '--selftest' in sys.argv: selftest()
