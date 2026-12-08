"""Save the robot's state on the 'state' branch WITHOUT wiping the creator's stories:
news_used.json (tech news already turned into videos), done.json, videos.json, series.json, scripts/<vid>.json, stories/<id>.json status, thumbs/<vid>.json, pending.json.
YouTube daily limit: the finished video is kept as a draft-release asset + pending.json entry and the slot is marked
'pending:<key>' (see pending.py); a later kind=pending run reports what it uploaded in /tmp/pending_result.json."""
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

# YouTube limit hit: keep the finished video for the first run after the reset (the slot is not dropped, tries not used)
pend_new, to_delete = None, []
if key != 'pending' and not ok and kind == 'quota' and os.path.exists('/tmp/pending.json'):
    try:
        import pending as P
        rec = json.load(open('/tmp/pending.json'))
        pid = '%s_%s_%d' % (day, re.sub(r'\W', '-', key), int(time.time()))
        va = P.upload_asset(rec['video'], pid + '.mp4'); ta = None
        if rec.get('thumb') and os.path.exists(rec['thumb']):
            try: ta = P.upload_asset(rec['thumb'], pid + '.jpg')
            except Exception as e: print('thumbnail not kept', e)
        try: lu = float(json.load(open('limit.json')).get('until', 0))
        except Exception: lu = 0
        nt = lu if lu > time.time() else P.next_try(rec.get('why'))
        pend_new = {'id': pid, 'day': day, 'key': key, 'kind': rec.get('kind'), 'video_asset': va, 'thumb_asset': ta, 'created': int(time.time()),
                    'next_try': nt, 'tries': 0, 'why': rec.get('why'), 'rec': {k: v for k, v in rec.items() if k not in ('video', 'thumb')}}
        why = 'YouTube daily limit (%s): video kept, uploads automatically after %s IST' % (rec.get('why'), time.strftime('%Y-%m-%d %H:%M', time.gmtime(nt + 19800)))
        print('video kept for upload after the YouTube limit:', pid, '| next try', time.strftime('%Y-%m-%d %H:%M', time.gmtime(nt + 19800)), 'IST')
    except Exception as e: print('could not keep the video (the slot will be made again later):', e)
pres = None
if key == 'pending':
    try: pres = json.load(open('/tmp/pending_result.json'))
    except Exception: pres = {'done': [], 'retry': [], 'lost': []}

def _ts(x):
    try: return time.mktime(time.strptime(x, '%Y-%m-%dT%H:%M:%SZ')) - time.timezone
    except Exception: return 0

def apply(st):
    def rj(p, d):
        try: return json.load(open(os.path.join(st, p)))
        except Exception: return d
    done = rj('done.json', {}); done = {k: v for k, v in done.items() if k >= KEEP}
    fixed = (not ok) and doc.get('result') == 'fixed'  # the AI doctor committed a tested fix -> this try does not count as a fail
    if key != 'pending' and not key.startswith('story:'):
        done.setdefault(day, []).append(key if ok else ('pending:' + key) if pend_new else ('fix:' if fixed else 'fail:') + key)
    rs = rj('reasons.json', {}); rs = {k: v for k, v in rs.items() if k >= KEEP}
    stamp = lambda ok_, kind_, msg_: {'ok': ok_, 'kind': kind_, 'msg': msg_, 'ts': int(time.time()), 'time': time.strftime('%Y-%m-%d %H:%M', time.gmtime(time.time() + 19800)),
                                      'run': os.environ.get('GITHUB_RUN_ID', '')}
    # waiting-for-YouTube-limit queue (pending.json): add the new one / apply what the pending run did
    q = rj('pending.json', []); del to_delete[:]
    if pend_new: q.append(pend_new)
    up_map = {}
    if pres is not None:
        byid = {e['id']: e for e in q}
        for d in pres.get('done', []):
            e = byid.get(d['id'])
            if not e: continue
            e.update(done=True, done_ts=int(time.time()), published_for=_ts(d.get('publish_at', '')), vid=d.get('vid'))
            to_delete.extend(x for x in (e.get('video_asset'), e.get('thumb_asset')) if x)
            dl = done.setdefault(e['day'], [])
            if 'pending:' + e['key'] in dl: dl.remove('pending:' + e['key'])
            if not e['key'].startswith('story:'): dl.append(e['key'])
            rr = rs.setdefault(e['day'], {}).setdefault(e['key'], {'doctor': 0, 'history': []})
            l2 = stamp(True, 'ok', 'uploaded after the YouTube limit reset (public %s UTC)' % d.get('publish_at', '')); rr['last'] = l2; rr['history'] = (rr.get('history') or [])[-5:] + [l2]
            up_map[d.get('url')] = e
        for d in pres.get('retry', []):
            e = byid.get(d['id'])
            if e: e.update(next_try=d.get('next_try', time.time() + 3600), why=d.get('why'), tries=d.get('tries', e.get('tries', 0)))
        for d in pres.get('lost', []):
            e = byid.pop(d['id'], None)
            if not e: continue
            q = [x for x in q if x['id'] != d['id']]
            to_delete.extend(x for x in (e.get('video_asset'), e.get('thumb_asset')) if x)
            dl = done.setdefault(e['day'], [])
            if 'pending:' + e['key'] in dl: dl.remove('pending:' + e['key'])  # remade if that day is still today
            rr = rs.setdefault(e['day'], {}).setdefault(e['key'], {'doctor': 0, 'history': []})
            l2 = stamp(False, 'upload', 'waiting video given up: ' + d.get('why', '')); rr['last'] = l2; rr['history'] = (rr.get('history') or [])[-5:] + [l2]
            if e['key'].startswith('story:'):
                sp = os.path.join(st, 'stories', e['key'][6:] + '.json')
                if os.path.exists(sp):
                    s_ = json.load(open(sp)); s_['status'] = 'queued'; json.dump(s_, open(sp, 'w'), ensure_ascii=False, indent=1)
    q = [e for e in q if not e.get('done') or time.time() - e.get('done_ts', 0) < 86400]  # done ones kept 1 day (publish-time spacing)
    json.dump(q, open(os.path.join(st, 'pending.json'), 'w'), ensure_ascii=False)
    json.dump(done, open(os.path.join(st, 'done.json'), 'w'))
    # why it failed (the app's YouTube Robot tab / watchdog can show it): reasons.json {day: {key: {last, doctor, history}}}
    if key != 'pending':
        r = rs.setdefault(day, {}).setdefault(key, {'doctor': 0, 'history': []})
        last = stamp(ok, kind, why)
        if doc: last['doctor'] = {k: doc.get(k) for k in ('result', 'file', 'sha', 'why', 'provider')}; r['doctor'] = r.get('doctor', 0) + int(doc.get('attempts', 0))
        r['last'] = last; r['history'] = (r.get('history') or [])[-5:] + [last]
    else: r = {}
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
    # tech news already used (tech.py writes the items of a made video): never the same story twice; kept 21 days
    if os.path.exists('/tmp/news_used_new.json') and (ok or pend_new):
        try:
            nu = rj('news_used.json', []); have = {x.get('link') for x in nu}
            nu += [x for x in json.load(open('/tmp/news_used_new.json')) if x.get('link') not in have]
            nu = [x for x in nu if time.time() - x.get('ts', 0) < 21 * 86400][-3000:]
            json.dump(nu, open(os.path.join(st, 'news_used.json'), 'w'), ensure_ascii=False)
        except Exception as e: print('news_used not saved', e)
    sc = None
    if os.path.exists('/tmp/script.json'):
        sc = json.load(open('/tmp/script.json')); os.makedirs(os.path.join(st, 'scripts'), exist_ok=True)
        json.dump(sc, open(os.path.join(st, 'scripts', sc['vid'] + '.json'), 'w'), ensure_ascii=False)
    v = rj('videos.json', [])
    tm = re.search(r'(?:title|long slot \d+|slot \d+)[: ]+(.{3,90})', log)
    for u in re.findall(r'uploaded: (https://\S+)', log):
        vid = re.sub(r'.*/', '', u); pe = up_map.get(u) or {}
        v.append({'day': pe.get('day', day), 'key': pe.get('key', key), 'url': u, 'vid': vid, 'topic': (sc or {}).get('topic', ''), 'title': (sc or {}).get('title') or (tm.group(1).strip() if tm else key),
                  'time': time.strftime('%Y-%m-%d %H:%M', time.gmtime(time.time() + 19800))})
    json.dump(v[-120:], open(os.path.join(st, 'videos.json'), 'w'), ensure_ascii=False)
    if os.path.exists('series.json'): shutil.copy('series.json', os.path.join(st, 'series.json'))
    if os.path.exists('/tmp/thumbs.json') and sc:  # 3 thumbnail styles waiting for the click test
        os.makedirs(os.path.join(st, 'thumbs'), exist_ok=True)
        t = json.load(open('/tmp/thumbs.json')); t['vid'] = sc['vid']
        for i, f in enumerate(t.get('files', [])):
            shutil.copy(f, os.path.join(st, 'thumbs', '%s_%d.jpg' % (sc['vid'], i))); t['files'][i] = 'thumbs/%s_%d.jpg' % (sc['vid'], i)
        json.dump(t, open(os.path.join(st, 'thumbs', sc['vid'] + '.json'), 'w'))
    for pe in up_map.values():  # a creator story uploaded from the waiting queue
        if pe['key'].startswith('story:') and sc:
            p = os.path.join(st, 'stories', pe['key'][6:] + '.json')
            if os.path.exists(p):
                s = json.load(open(p)); s.update(status='done', url=sc['url'], vid=sc['vid']); json.dump(s, open(p, 'w'), ensure_ascii=False, indent=1)
    if key.startswith('story:'):
        p = os.path.join(st, 'stories', key[6:] + '.json')
        if os.path.exists(p):
            s = json.load(open(p))
            if ok and sc: s.update(status='done', url=sc['url'], vid=sc['vid'])
            elif pend_new: s['status'] = 'pending_upload'  # made; waits for the YouTube limit (not a fail)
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
    if subprocess.run(['git', '-C', st, 'push', '-q', REPO, 'state']).returncode == 0:
        print('state saved')
        if to_delete:
            try:
                import pending as P
                for a in to_delete: P.delete_asset(a)
            except Exception as e: print('kept assets not deleted', e)
        break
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
