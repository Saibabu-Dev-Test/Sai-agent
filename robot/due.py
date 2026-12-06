"""Self-healing scheduler: every 15 min GitHub wakes this up. It picks the earliest video due today (IST) that is not done yet.
If GitHub skips a timer, the next wake-up still makes the missed video the same day."""
import json, os, time
JOBS = [('long', 0, 7, 0), ('short', 0, 9, 0), ('short', 1, 12, 0), ('short', 2, 15, 0), ('short', 3, 18, 0), ('long', 1, 19, 0), ('film', 0, 20, 0), ('series', 0, 20, 30), ('short', 4, 21, 0), ('short', 5, 22, 0)]
now = time.time() + 19800; today = time.strftime('%Y-%m-%d', time.gmtime(now)); mins = int(now % 86400 // 60)
try: done = json.load(open('done.json'))
except Exception: done = {}
d = done.get(today, [])
LEAD = {'short': 35, 'long': 50, 'film': 60, 'series': 60}  # start early so the video is ready and goes public exactly on time
for kind, slot, hh, mm in JOBS:
    key = '%s%d' % (kind, slot)
    if hh * 60 + mm - LEAD[kind] <= mins and key not in d and d.count('fail:' + key) < 3:
        print('due', kind, slot)
        with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as o: o.write('kind=%s\nslot=%d\nkey=%s\ntoday=%s\npublish=%s\n' % (kind, slot, key, today, time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.mktime(time.strptime(today + ' %02d:%02d' % (hh, mm), '%Y-%m-%d %H:%M')) - time.timezone - 19800))))
        break
else:
    # nothing scheduled right now -> make the creator's own story/idea from the app (oldest queued first)
    import glob
    q = []
    for f in glob.glob('stories/*.json'):
        try: s = json.load(open(f))
        except Exception: continue
        if s.get('status') == 'queued' and s.get('fails', 0) < 3: q.append((s.get('created', ''), s.get('id') or f[8:-5]))
    if q:
        sid = sorted(q)[0][1]; print('creator story due', sid)
        with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as o: o.write('kind=story\nslot=0\nkey=story:%s\nstory=%s\ntoday=%s\npublish=\n' % (sid, sid, today))
    else: print('nothing due', today, mins)
