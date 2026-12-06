"""Self-healing scheduler: every 15 min GitHub wakes this up. It picks the earliest video due today (IST) that is not done yet.
If GitHub skips a timer, the next wake-up still makes the missed video the same day."""
import json, os, time
JOBS = [('long', 0, 7, 0), ('short', 0, 9, 0), ('short', 1, 12, 0), ('short', 2, 15, 0), ('short', 3, 18, 0), ('long', 1, 19, 0), ('film', 0, 20, 0), ('series', 0, 20, 30), ('short', 4, 21, 0), ('short', 5, 22, 0)]
now = time.time() + 19800; today = time.strftime('%Y-%m-%d', time.gmtime(now)); mins = int(now % 86400 // 60)
try: done = json.load(open('done.json'))
except Exception: done = {}
d = done.get(today, [])
for kind, slot, hh, mm in JOBS:
    key = '%s%d' % (kind, slot)
    if hh * 60 + mm <= mins and key not in d and d.count('fail:' + key) < 3:
        print('due', kind, slot)
        with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as o: o.write('kind=%s\nslot=%d\nkey=%s\ntoday=%s\n' % (kind, slot, key, today))
        break
else: print('nothing due', today, mins)
