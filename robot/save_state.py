"""Save the robot's state on the 'state' branch WITHOUT wiping the creator's stories:
done.json, videos.json, series.json, scripts/<vid>.json, stories/<id>.json status, thumbs/<vid>.json."""
import json, os, re, shutil, subprocess, sys, time, glob
day, key, ok = sys.argv[1], sys.argv[2], sys.argv[3] == 'success'
REPO = 'https://x-access-token:%s@github.com/%s.git' % (os.environ['GH_TOKEN'], os.environ['GITHUB_REPOSITORY'])
G = ['git', '-c', 'user.name=Sai Agent', '-c', 'user.email=sai-agent@users.noreply.github.com']
log = open('/tmp/out.log', errors='ignore').read() if os.path.exists('/tmp/out.log') else ''
doc = json.load(open('/tmp/doctor.json')) if os.path.exists('/tmp/doctor.json') else {}
KEEP = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 19800 - 3 * 86400))  # keep the last few days (work-ahead saves under tomorrow too)
try:
    from heal import classify; kind, why = classify(log)
except Exception as e: kind, why = 'unknown', 'reason check failed: %s' % e
if ok and kind not in ('black-fixed',): kind, why = 'ok', 'uploaded'

def apply(st):
    def rj(p, d):
        try: return json.load(open(os.path.join(st, p)))
        except Exception: return d
    done = rj('done.json', {}); done = {k: v for k, v in done.items() if k >= KEEP}
    fixed = (not ok) and doc.get('result') == 'fixed'  # the AI doctor committed a tested fix -> this try does not count as a fail
    if not key.startswith('story:'): done.setdefault(day, []).append(key if ok else ('fix:' if fixed else 'fail:') + key)
    json.dump(done, open(os.path.join(st, 'done.json'), 'w'))
    # why it failed (the app's YouTube Robot tab / watchdog can show it): reasons.json {day: {key: {last, doctor, history}}}
    rs = rj('reasons.json', {}); rs = {k: v for k, v in rs.items() if k >= KEEP}
    r = rs.setdefault(day, {}).setdefault(key, {'doctor': 0, 'history': []})
    last = {'ok': ok, 'kind': kind, 'msg': why, 'ts': int(time.time()), 'time': time.strftime('%Y-%m-%d %H:%M', time.gmtime(time.time() + 19800)),
            'run': os.environ.get('GITHUB_RUN_ID', '')}
    if doc: last['doctor'] = {k: doc.get(k) for k in ('result', 'file', 'sha', 'why', 'provider')}; r['doctor'] = r.get('doctor', 0) + int(doc.get('attempts', 0))
    r['last'] = last; r['history'] = (r.get('history') or [])[-5:] + [last]
    if os.path.exists('/tmp/brain.json'):  # brain memory: which strategy worked / failed per step today (next run starts with what worked)
        try:
            b = json.load(open('/tmp/brain.json')).get('steps') or {}
            mem = r.setdefault('brain', {})
            for step, strat in b.items():
                for name, v in strat.items():
                    m = mem.setdefault(step, {}).setdefault(name, {'ok': 0, 'fail': 0})
                    m['ok'] += int(v.get('ok', 0)); m['fail'] += int(v.get('fail', 0))
                    if v.get('err'): m['err'] = v['err'][:160]
        except Exception as e: print('brain memory not saved', e)
    json.dump(rs, open(os.path.join(st, 'reasons.json'), 'w'), ensure_ascii=False, indent=1)
    sc = None
    if os.path.exists('/tmp/script.json'):
        sc = json.load(open('/tmp/script.json')); os.makedirs(os.path.join(st, 'scripts'), exist_ok=True)
        json.dump(sc, open(os.path.join(st, 'scripts', sc['vid'] + '.json'), 'w'), ensure_ascii=False)
    v = rj('videos.json', [])
    tm = re.search(r'(?:title|long slot \d+|slot \d+)[: ]+(.{3,90})', log)
    for u in re.findall(r'uploaded: (https://\S+)', log):
        vid = re.sub(r'.*/', '', u)
        v.append({'day': day, 'key': key, 'url': u, 'vid': vid, 'topic': (sc or {}).get('topic', ''), 'title': (sc or {}).get('title') or (tm.group(1).strip() if tm else key),
                  'time': time.strftime('%Y-%m-%d %H:%M', time.gmtime(time.time() + 19800))})
    json.dump(v[-120:], open(os.path.join(st, 'videos.json'), 'w'), ensure_ascii=False)
    if os.path.exists('series.json'): shutil.copy('series.json', os.path.join(st, 'series.json'))
    if os.path.exists('/tmp/thumbs.json') and sc:  # 3 thumbnail styles waiting for the click test
        os.makedirs(os.path.join(st, 'thumbs'), exist_ok=True)
        t = json.load(open('/tmp/thumbs.json')); t['vid'] = sc['vid']
        for i, f in enumerate(t.get('files', [])):
            shutil.copy(f, os.path.join(st, 'thumbs', '%s_%d.jpg' % (sc['vid'], i))); t['files'][i] = 'thumbs/%s_%d.jpg' % (sc['vid'], i)
        json.dump(t, open(os.path.join(st, 'thumbs', sc['vid'] + '.json'), 'w'))
    if key.startswith('story:'):
        p = os.path.join(st, 'stories', key[6:] + '.json')
        if os.path.exists(p):
            s = json.load(open(p))
            if ok and sc: s.update(status='done', url=sc['url'], vid=sc['vid'])
            else:
                s['fails'] = s.get('fails', 0) + 1
                if s['fails'] >= 3: s['status'] = 'fail'
            s['last_run'] = time.strftime('%Y-%m-%d %H:%M', time.gmtime(time.time() + 19800))
            json.dump(s, open(p, 'w'), ensure_ascii=False, indent=1)

for attempt in range(4):
    st = '/tmp/st'; shutil.rmtree(st, ignore_errors=True)
    if subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', 'state', REPO, st]).returncode:
        subprocess.run(['git', 'init', '-q', st]); subprocess.run(['git', '-C', st, 'checkout', '-q', '-b', 'state'])
    apply(st)
    subprocess.run(['git', '-C', st, 'add', '-A'])
    subprocess.run(G[:1] + ['-C', st] + G[1:] + ['commit', '-qm', 'state ' + key])
    if subprocess.run(['git', '-C', st, 'push', '-q', REPO, 'state']).returncode == 0: print('state saved'); break
    print('push clash, retry'); time.sleep(5)

# phone notification for every uploaded video (free ntfy app, topic sai-yt-7d8a4afb7e)
import urllib.request
TOPIC = os.environ.get('NTFY_TOPIC') or 'sai-yt-7d8a4afb7e'
sc = json.load(open('/tmp/script.json')) if os.path.exists('/tmp/script.json') else {}
for u in dict.fromkeys(re.findall(r'uploaded: (https://\S+)', log)):
    try:
        urllib.request.urlopen(urllib.request.Request('https://ntfy.sh/' + TOPIC, data=('🎬 ' + (sc.get('title') or key) + '\n' + u).encode(),
            headers={'Title': 'YouTube lo upload ayyindi', 'Click': u, 'Tags': 'movie_camera', 'Priority': 'high'}), timeout=20); print('phone notification sent')
    except Exception as e: print('notification fail', e)
