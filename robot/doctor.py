"""AI doctor: when making a video still fails after all the fallbacks, ask a free AI for a minimal code patch.
The patch is applied only if: it touches one allowed robot/*.py file, never secrets / tokens / workflow files,
every robot/*.py still compiles, all modules import, and the no-network self-test passes. Then it is committed to the
robot branch, and the self-chain re-runs the slot. Max 2 doctor attempts per slot per day.
Usage: python doctor.py <day> <key>   (writes /tmp/doctor.json for save_state.py)"""
import json, os, re, subprocess, sys, glob, time
import heal

day, key = sys.argv[1], sys.argv[2]
MAX = 2
ALLOWED = {'yt.py', 'long.py', 'film.py', 'story.py', 'thumb.py', 'heal.py', 'due.py', 'ab.py', 'brain.py'}
FORBID = re.compile(r'YT_CLIENT|YT_REFRESH|REFRESH_TOKEN|CLIENT_SECRET|GROQ_KEY|HF_TOKEN|GH_TOKEN|GITHUB_TOKEN|GEMINI|OPENROUTER|secrets|x-access-token|Authorization|\.github|workflow|os\.environ\[|git push|api_key|apikey', re.I)
res = {'key': key, 'result': 'skipped', 'attempts': 0}

def done(**kv):
    res.update(kv); json.dump(res, open('/tmp/doctor.json', 'w')); print('doctor:', json.dumps(res)[:400]); raise SystemExit(0)

LOG = os.environ.get('DOCTOR_LOG') or '/tmp/out.log'  # brain.py passes the traceback of the failed step here
log = open(LOG, errors='ignore').read() if os.path.exists(LOG) else ''
kind, why = heal.classify(log)
if kind not in ('code', 'unknown'):
    done(why='not a code bug (%s: %s) - fallbacks / user action needed, no patch' % (kind, why[:150]))
try: used = int(((json.load(open('reasons.json')).get(day) or {}).get(key) or {}).get('doctor', 0))
except Exception: used = 0
if used >= MAX: done(why='doctor already tried %d times today for %s' % (used, key))

frames = re.findall(r'File "[^"]*/robot/(\w+\.py)", line (\d+)', log)
target = next((f for f, _ in reversed(frames) if f in ALLOWED), None)
if not target: done(why='failing line is not in an allowed robot file')
src = open(target).read()
L = src.splitlines(); hits = [int(l) for f, l in frames if f == target] or [1]
keep = sorted({i for h in hits for i in range(max(1, h - 35), min(len(L), h + 35) + 1)})
excerpt, prev = [], 0
for i in keep:
    if i != prev + 1: excerpt.append('# ... (other lines of the file) ...')
    excerpt.append(L[i - 1]); prev = i
excerpt = '\n'.join(excerpt)  # only the code around the failing lines (free AIs reject very big prompts)
tail = '\n'.join(log.strip().splitlines()[-80:])
tail = re.sub(r'(?i)(bearer\s+|key=|token=)\S+', r'\1***', tail)

def smoke():
    """compile every robot file + import the video modules + no-network ffmpeg self-test"""
    for f in glob.glob('*.py'):
        r = subprocess.run([sys.executable, '-m', 'py_compile', f], capture_output=True, text=True)
        if r.returncode: return False, 'compile %s: %s' % (f, r.stderr[-300:])
    r = subprocess.run([sys.executable, '-c', 'import heal, yt, long, film, thumb, brain'], capture_output=True, text=True, timeout=120)
    if r.returncode: return False, 'import: ' + r.stderr[-300:]
    for t in ('heal.py', 'brain.py'):
        r = subprocess.run([sys.executable, t, '--selftest'], capture_output=True, text=True, timeout=300, env=dict(os.environ, BRAIN_T0='', BRAIN_RESTART=''))
        if r.returncode: return False, 'selftest %s: %s' % (t, (r.stderr or r.stdout)[-300:])
    return True, 'ok'

def apply(reply, text):
    blocks = re.findall(r'<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE', reply.replace('\r\n', '\n'), re.S)
    if not blocks: raise ValueError('no edit blocks')
    changed = 0
    for old, new in blocks:
        if FORBID.search(old) or FORBID.search(new): raise ValueError('patch touches secrets / workflow - refused')
        if text.count(old) != 1: raise ValueError('SEARCH text not found exactly once')
        text = text.replace(old, new); changed += len(old.splitlines()) + len(new.splitlines())
    if changed > 80: raise ValueError('patch too big (%d lines)' % changed)
    return text

tried = []
for n in range(MAX - used):
    res['attempts'] += 1
    prompt = ('You fix a Python robot that makes YouTube videos for free (ffmpeg, edge-tts, free AI APIs). A run crashed.\n'
              'LOG TAIL:\n```\n%s\n```\nCODE FROM %s (around the failing lines):\n```python\n%s\n```\n%s'
              'Return ONLY minimal edit blocks for %s in this exact format (no prose):\n<<<<<<< SEARCH\n<exact existing lines>\n=======\n<new lines>\n>>>>>>> REPLACE\n'
              'Rules: smallest safe change that fixes the crash; keep all features; do not touch secrets, tokens, environment variable names, upload/login code or git; no new libraries; '
              'prefer a guard / fallback over deleting work.' % (tail[-3500:], target, excerpt[:9000], ('Previous attempt failed: %s\n' % tried[-1]) if tried else '', target))
    try:
        new = apply(heal.text(prompt), src)
        open(target, 'w').write(new)
        ok, msg = smoke()
        if not ok: raise ValueError('test failed: ' + msg)
    except Exception as e:
        open(target, 'w').write(src); tried.append(str(e)[:200]); print('doctor attempt', n + 1, 'failed:', e); continue
    m = 'robot doctor: fix %s in %s (slot %s %s, run %s)\n\n%s' % ((why.split(':')[0] or 'crash')[:40], target, key, day, os.environ.get('GITHUB_RUN_ID', ''), why[:300])
    G = ['git', '-c', 'user.name=Sai Agent doctor', '-c', 'user.email=sai-agent@users.noreply.github.com']
    subprocess.run(G + ['add', target], check=True)
    subprocess.run(G + ['commit', '-qm', m], check=True)
    for k in range(3):
        subprocess.run(G + ['pull', '-q', '--rebase', 'origin', 'robot'])
        if subprocess.run(G + ['push', '-q', 'origin', 'HEAD:robot']).returncode == 0:
            sha = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
            done(result='fixed', file=target, sha=sha, why=why[:200])
        time.sleep(5)
    done(result='failed', file=target, why='push failed')
done(result='failed', file=target, why='; '.join(tried)[:300])
