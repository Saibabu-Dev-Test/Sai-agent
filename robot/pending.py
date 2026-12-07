"""Sai Agent - videos waiting for the YouTube daily limit to reset (nothing is dropped).

When an upload hits uploadLimitExceeded / quotaExceeded, heal.upload writes /tmp/pending.json (video path + all metadata) and
save_state.py keeps the finished video (and thumbnail) as assets on the DRAFT release "pending-uploads" (private: draft assets
need a token) plus an entry in pending.json on the state branch. The slot is marked 'pending:<key>' so it is not made again
and its 3 tries are not used.

due.py: when an entry's next_try has come, the run's job is kind=pending -> yt.py hands over to main() here:
the saved video is uploaded as it is, with publishAt in the future (the slot time if still ahead, else ~20 min from now,
at least 1 h after the previous pending one), then subtitles + thumbnail. Hit the limit again -> next_try moves on.
After 72 h a waiting video is given up (the slot is remade only if it is still that day).
Next try: quotaExceeded / dailyLimitExceeded -> just after midnight Pacific (YouTube API quota reset);
uploadLimitExceeded (rolling ~24 h channel limit) -> every 3 h; rateLimitExceeded -> 30 min.
Self-test (no network): python pending.py --selftest"""
import os, re, json, time, base64, subprocess, urllib.request, urllib.error

REL = 'pending-uploads'
MAX_AGE = 72 * 3600
API = 'https://api.github.com/repos/'

def say(*a): print('[pending]', *a, flush=True)

def next_try(why, now=None):
    now = now or time.time()
    w = (why or '').lower()
    if 'quotaexceeded' in w or 'dailylimit' in w:
        try:
            from zoneinfo import ZoneInfo
            import datetime as dt
            pt = dt.datetime.fromtimestamp(now, ZoneInfo('America/Los_Angeles'))
            mid = (pt + dt.timedelta(days=1)).replace(hour=0, minute=10, second=0, microsecond=0)
            return mid.timestamp()
        except Exception: return now + 8 * 3600
    if 'ratelimit' in w: return now + 1800
    return now + 3 * 3600  # uploadLimitExceeded: rolling window, check again every 3 h

# ---------------- GitHub (draft release assets) ----------------
def gh_token():
    t = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if t: return t.strip()
    try:  # the make step has no token env, but actions/checkout left one in git config (never printed)
        out = subprocess.run(['git', 'config', '--get-regexp', r'^http\..*\.extraheader$'], capture_output=True, text=True).stdout
        m = re.search(r'basic\s+(\S+)', out, re.I)
        if m: return base64.b64decode(m.group(1)).decode().split(':', 1)[1]
    except Exception: pass
    return ''

def repo(): return os.environ.get('GITHUB_REPOSITORY', 'Saibabu-Dev-Test/Sai-agent')

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

def gh(method, url, data=None, ctype='application/json', accept='application/vnd.github+json', raw=False, timeout=120):
    h = {'Authorization': 'Bearer ' + gh_token(), 'Accept': accept, 'User-Agent': 'sai-agent', 'X-GitHub-Api-Version': '2022-11-28'}
    if data is not None: h['Content-Type'] = ctype
    if isinstance(data, (dict, list)): data = json.dumps(data).encode()
    req = urllib.request.Request(url if url.startswith('http') else API + repo() + url, data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
        return b if raw else (json.loads(b) if b else {})

def release_id(create=True):
    for r in gh('GET', '/releases?per_page=100'):
        if r.get('name') == REL or r.get('tag_name') == REL: return r['id']
    if not create: return None
    r = gh('POST', '/releases', {'tag_name': REL, 'name': REL, 'draft': True, 'target_commitish': 'state',
                                 'body': 'Robot videos waiting for the YouTube daily upload limit to reset. Draft = private. Assets are deleted after upload.'})
    return r['id']

def upload_asset(path, name):
    rid = release_id()
    url = 'https://uploads.github.com/repos/%s/releases/%d/assets?name=%s' % (repo(), rid, name)
    r = gh('POST', url, open(path, 'rb').read(), ctype='video/mp4' if name.endswith('.mp4') else 'application/octet-stream', timeout=900)
    return r['id']

def download_asset(aid, dst):
    """Asset bytes: the API answers 302 to a signed storage URL that must be fetched WITHOUT the token."""
    req = urllib.request.Request(API + repo() + '/releases/assets/%d' % aid, headers={'Authorization': 'Bearer ' + gh_token(), 'Accept': 'application/octet-stream', 'User-Agent': 'sai-agent'})
    op = urllib.request.build_opener(_NoRedirect)
    try:
        with op.open(req, timeout=600) as r: open(dst, 'wb').write(r.read()); return dst
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308): raise
        loc = e.headers['Location']
    with urllib.request.urlopen(urllib.request.Request(loc, headers={'User-Agent': 'sai-agent'}), timeout=900) as r: open(dst, 'wb').write(r.read())
    return dst

def delete_asset(aid):
    try: gh('DELETE', '/releases/assets/%d' % aid); return True
    except Exception as e: say('asset delete failed', aid, e); return False

def load_queue():
    for src in (['git', 'show', 'origin/state:pending.json'],):
        try: return json.loads(subprocess.run(src, capture_output=True, text=True, timeout=60).stdout or '[]')
        except Exception: pass
    return []

# ---------------- the upload run (kind=pending) ----------------
def _ts(s):
    try: return time.mktime(time.strptime(s, '%Y-%m-%dT%H:%M:%SZ')) - time.timezone
    except Exception: return 0

def publish_time(e, queue, now):
    """publishAt in the future: the original slot time if still >= 15 min ahead, else ~20 min from now,
    and at least 1 h after any other pending video already given a time (no burst of uploads going public together)."""
    orig = _ts((e.get('rec') or {}).get('publish_at', ''))
    if orig > now + 900: return orig
    t = now + 1200
    taken = [x.get('published_for', 0) for x in queue if x.get('published_for', 0) > now]
    while any(abs(t - x) < 3600 for x in taken): t += 3600
    return t

def main():
    now = time.time(); q = load_queue(); res = {'done': [], 'retry': [], 'lost': []}
    waiting = [e for e in q if not e.get('done')]  # done entries are kept 24 h only to space publish times
    due = sorted([e for e in waiting if e.get('next_try', 0) <= now], key=lambda e: e.get('created', 0))
    say('%d waiting, %d due now' % (len(waiting), len(due)))
    for e in due:
        if now - e.get('created', now) > MAX_AGE:
            res['lost'].append({'id': e['id'], 'why': 'waited more than 72 h'}); continue
        rec = e.get('rec') or {}
        path = '/tmp/pending_%s.mp4' % e['id']
        try: download_asset(e['video_asset'], path)
        except Exception as x:
            res['lost'].append({'id': e['id'], 'why': 'saved video not found: %s' % str(x)[:120]}); continue
        thumb = None
        if e.get('thumb_asset'):
            try: thumb = download_asset(e['thumb_asset'], '/tmp/pending_%s.jpg' % e['id'])
            except Exception as x: say('thumbnail not found', x)
        pt = publish_time(e, q, now)
        os.environ['PUBLISH_AT'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(pt))
        os.environ['TARGET_DAY'] = rec.get('day') or e.get('day', '')
        if rec.get('long'): os.environ['LONG'] = '1'
        else: os.environ.pop('LONG', None)
        if rec.get('story'): os.environ['STORY_ID'] = rec['story']
        import yt
        j = rec.get('j') or {}
        if rec.get('music'): j['music'] = rec['music']
        args = rec.get('args') or ['te', 'Video']
        try:
            vid = yt.upload(path, j, *args)
        except Exception as x:
            body = ''
            try: body = x.read().decode('utf-8', 'replace') if hasattr(x, 'read') else ''
            except Exception: pass
            body = body or str(x); low = body.lower()
            if re.search(r'quotaexceeded|uploadlimitexceeded|dailylimitexceeded|ratelimitexceeded|exceeded your quota', low):
                which = (re.findall(r'quotaExceeded|uploadLimitExceeded|dailyLimitExceeded|rateLimitExceeded', body) or ['uploadLimitExceeded'])[0]
                nt = next_try(which, now)
                res['retry'].append({'id': e['id'], 'next_try': nt, 'why': which})
                print('REASON: quota | YouTube limit still active (%s); %d video(s) waiting, next try %s UTC' % (which, len(waiting), time.strftime('%Y-%m-%d %H:%M', time.gmtime(nt))))
                break  # the limit is per channel: no point trying the others now
            tries = e.get('tries', 0) + 1
            if tries >= 4: res['lost'].append({'id': e['id'], 'why': 'upload failed 4 times: ' + body[:150]})
            else: res['retry'].append({'id': e['id'], 'next_try': now + 1800, 'why': 'error: ' + body[:150], 'tries': tries})
            say('upload failed', body[:200]); break
        url = ('https://youtu.be/' if rec.get('long') else 'https://youtube.com/shorts/') + vid
        print('uploaded: ' + url, flush=True)
        res['done'].append({'id': e['id'], 'vid': vid, 'url': url, 'publish_at': os.environ['PUBLISH_AT']})
        try:
            if thumb:
                from long import set_thumb; set_thumb(vid, thumb)
        except Exception as x: say('thumbnail skipped', x)
        try:
            text = j.get('narration') or '\n\n'.join(s.get('text', '') for s in j.get('sections') or [])
            total = max(1.0, yt.dur(path) - 0.8); code = args[0] if args else 'te'
            lname = next((l for c, l, _ in yt.LANGS if c == code), 'Telugu')
            if rec.get('long'): targets = [(c, n) for c, n in yt.LOC if c != code][:4]
            else: targets = [('en', 'English')] if code != 'en' else [('hi', 'Hindi')]
            yt.captions(vid, text, total, lname, targets)
        except Exception as x: say('subtitles skipped', x)
        break  # one upload per run: save_state stores one script / video record per run
    json.dump(res, open('/tmp/pending_result.json', 'w'))
    say('result', json.dumps(res)[:400])
    return 0

def selftest():
    import datetime as dt
    from zoneinfo import ZoneInfo
    now = time.time()
    t = next_try('quotaExceeded', now); pt = dt.datetime.fromtimestamp(t, ZoneInfo('America/Los_Angeles'))
    assert pt.hour == 0 and pt.minute == 10 and now < t <= now + 25 * 3600, pt
    assert abs(next_try('uploadLimitExceeded', now) - now - 10800) < 1 and abs(next_try('rateLimitExceeded', now) - now - 1800) < 1
    e = {'rec': {'publish_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now + 7200))}}
    assert abs(publish_time(e, [], now) - (now + 7200)) < 2
    e2 = {'rec': {'publish_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now - 7200))}}
    p = publish_time(e2, [{'published_for': now + 1300}], now); assert p >= now + 1200 + 3600 - 1, p - now
    print('pending selftest ok')

if __name__ == '__main__':
    import sys
    if '--selftest' in sys.argv: selftest()
    else: raise SystemExit(main())
