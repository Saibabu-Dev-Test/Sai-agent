"""Self-healing scheduler that WORKS AHEAD. Every wake-up it picks ONE video to make:
1. catch-up: a slot of today whose time already passed and is not done -> made now, published right away;
2. otherwise the next not-done slot of today/tomorrow (in time order) that is inside its make-ahead window.
   It is uploaded as private with publishAt = slot time, so YouTube makes it public exactly on time even if GitHub is slow.
   Windows: trending Shorts 3 h ahead (topics stay fresh), long videos 8 h, epics / film / series 20 h.
done.json stays keyed per day + slot (a video made today for tomorrow is saved under tomorrow) -> nothing is made twice.
A slot is skipped for the day after 3 fails. If YouTube login is broken (or the daily limit is hit) it waits instead of burning tries."""
import json, os, time
JOBS = [('long', 0, 7, 0), ('short', 0, 9, 0), ('short', 1, 12, 0), ('short', 2, 15, 0), ('short', 3, 18, 0), ('long', 1, 19, 0), ('film', 0, 20, 0), ('series', 0, 20, 30), ('short', 4, 21, 0), ('short', 5, 22, 0)]
TRENDING = {'short1', 'short2', 'short3'}
AHEAD_MIN = {'trend': 180, 'long': 480, 'other': 1200}
IST = 19800
now = time.time(); today = time.strftime('%Y-%m-%d', time.gmtime(now + IST)); tomorrow = time.strftime('%Y-%m-%d', time.gmtime(now + IST + 86400))

def rj(p, d):
    try: return json.load(open(p))
    except Exception: return d
done = rj('done.json', {}); reasons = rj('reasons.json', {})

def out(**kv):
    with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as o:
        for k, v in kv.items(): o.write('%s=%s\n' % (k, v))

def slot_ts(day, hh, mm):  # slot time (IST wall clock) as a UTC timestamp
    return time.mktime(time.strptime(day + ' %02d:%02d' % (hh, mm), '%Y-%m-%d %H:%M')) - time.timezone - IST

# YouTube login broken / daily limit hit very recently -> wait (the app shows the reason; retrying only burns the slot's 3 tries)
for day, keys in reasons.items():
    for key, r in (keys or {}).items():
        last = (r or {}).get('last') or {}
        wait = {'auth': 1800, 'quota': 3600}.get(last.get('kind'), 0)
        if wait and not last.get('ok') and now - last.get('ts', 0) < wait:
            print('waiting: %s (%s) - %s' % (last.get('kind'), key, last.get('msg', '')[:150])); raise SystemExit(0)

cands = []
for day in (today, tomorrow):
    d = done.get(day, [])
    for kind, slot, hh, mm in JOBS:
        key = '%s%d' % (kind, slot)
        r = (reasons.get(day) or {}).get(key) or {}
        waits = sum(1 for x in (r.get('history') or []) if not x.get('ok') and x.get('kind') in ('quota', 'auth'))  # YouTube limit / login: not the slot's fault
        if key in d or d.count('fail:' + key) - waits >= 3: continue
        late = 2 if (r.get('last') or {}).get('ok') is False else 0  # failed last time -> other due slots go first (one bad slot never blocks the rest)
        ts = slot_ts(day, hh, mm); mins_left = (ts - now) / 60
        if mins_left <= 0:
            if day != today: continue
            cands.append((0 + late, ts, kind, slot, key, day, 'catch-up (publish now)'))
        else:
            win = AHEAD_MIN['trend'] if key in TRENDING else AHEAD_MIN['long'] if kind == 'long' else AHEAD_MIN['other']
            if mins_left <= win: cands.append((1 + late, ts, kind, slot, key, day, 'ahead: scheduled public at %02d:%02d IST %s' % (hh, mm, day)))

if cands:
    _, ts, kind, slot, key, day, why = sorted(cands)[0]
    print('due', kind, slot, day, '|', why)
    out(kind=kind, slot=slot, key=key, today=day, publish=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ts)))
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
        out(kind='story', slot=0, key='story:' + sid, story=sid, today=today, publish='')
    else: print('nothing due', today, time.strftime('%H:%M', time.gmtime(now + IST)))
