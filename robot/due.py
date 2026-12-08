"""TECH channel scheduler (5 videos a day, IST, from 2026-12-09). Self-healing scheduler that WORKS AHEAD. Every wake-up it picks ONE video to make:
1. catch-up: a slot of today whose time already passed and is not done -> made now, published right away;
2. otherwise the next not-done slot of today/tomorrow (in time order) that is inside its make-ahead window.
   It is uploaded as private with publishAt = slot time, so YouTube makes it public exactly on time even if GitHub is slow.
   Windows: trending Shorts 3 h ahead (topics stay fresh), long videos 8 h, epics / film / series 20 h.
done.json stays keyed per day + slot (a video made today for tomorrow is saved under tomorrow) -> nothing is made twice.
A slot is skipped for the day after 3 fails. If YouTube login is broken it waits instead of burning tries.
YouTube daily upload limit: the finished video is kept (pending.json on the state branch + draft release asset, see pending.py),
the slot is marked 'pending:<key>' (not made again, tries not used) and the first wake-up after the reset uploads it (kind=pending).
While the limit is known to be active, limit.json tells the make step to queue new videos without calling YouTube."""
import json, os, time, subprocess
# TECH channel (IST): 08:00 Mobiles Short (Godavari) | 12:00 AI Short (Hyderabad) | 16:00 Cars/EV Short (Godavari)
# 19:00 Tech-for-humans Short (Hyderabad, rotates a-e) | 21:00 tech roundup long video (dialect alternates by day). See tech.py / topics.py.
JOBS = [('short', 0, 8, 0), ('short', 1, 12, 0), ('short', 2, 16, 0), ('short', 3, 19, 0), ('long', 0, 21, 0)]
START_DAY = '2026-12-09'  # the tech schedule starts here (2026-12-08 already had its uploads)
TRENDING = {'short0', 'short1', 'short2', 'short3'}  # news: made at most 3 h ahead so it stays fresh
AHEAD_MIN = {'trend': 180, 'long': 240, 'other': 240}
IST = 19800
now = time.time(); today = time.strftime('%Y-%m-%d', time.gmtime(now + IST)); tomorrow = time.strftime('%Y-%m-%d', time.gmtime(now + IST + 86400))

def rj(p, d):
    try: return json.load(open(p))
    except Exception: return d
done = rj('done.json', {}); reasons = rj('reasons.json', {})
PENDING_MAX = 4  # while the YouTube limit is active, keep at most this many finished videos waiting (then wait instead of making more)
try: pending = json.load(open(os.environ['PENDING_FILE'])) if os.environ.get('PENDING_FILE') else json.loads(subprocess.run(['git', 'show', 'origin/state:pending.json'], capture_output=True, text=True, timeout=60).stdout or '[]')
except Exception: pending = []
waiting = [e for e in pending if not e.get('done')]

def out(**kv):
    with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as o:
        for k, v in kv.items(): o.write('%s=%s\n' % (k, v))

def slot_ts(day, hh, mm):  # slot time (IST wall clock) as a UTC timestamp
    return time.mktime(time.strptime(day + ' %02d:%02d' % (hh, mm), '%Y-%m-%d %H:%M')) - time.timezone - IST

# 1) a video that waited for the YouTube limit to reset and whose next try has come -> upload it first (a short job)
ready = [e for e in waiting if e.get('next_try', 0) <= now]
if ready:
    e = sorted(ready, key=lambda x: x.get('created', 0))[0]
    print('due pending upload', e.get('key'), e.get('day'), '| waited since', time.strftime('%Y-%m-%d %H:%M', time.gmtime(e.get('created', now) + IST)), 'IST')
    out(kind='pending', slot=0, key='pending', today=today, publish='')
    raise SystemExit(0)
limit = min([e.get('next_try', 0) for e in waiting if e.get('next_try', 0) > now] or [0])
if limit:  # known active limit: new videos are queued without calling YouTube (heal.upload reads limit.json)
    json.dump({'until': limit, 'waiting': len(waiting)}, open('limit.json', 'w'))
    print('YouTube limit active until %s IST, %d video(s) waiting' % (time.strftime('%Y-%m-%d %H:%M', time.gmtime(limit + IST)), len(waiting)))
    if len(waiting) >= PENDING_MAX: print('waiting: %d videos already wait for the YouTube limit - not making more now' % len(waiting)); raise SystemExit(0)
elif os.path.exists('limit.json'): os.remove('limit.json')

# YouTube login broken / daily limit hit very recently and the video could NOT be kept -> wait (retrying only burns time)
for day, keys in reasons.items():
    for key, r in (keys or {}).items():
        last = (r or {}).get('last') or {}
        if last.get('kind') == 'quota' and ('pending:' + key) in done.get(day, []): continue  # kept -> handled by the pending queue
        wait = {'auth': 1800, 'quota': 3600}.get(last.get('kind'), 0)
        if wait and not last.get('ok') and now - last.get('ts', 0) < wait:
            print('waiting: %s (%s) - %s' % (last.get('kind'), key, last.get('msg', '')[:150])); raise SystemExit(0)

cands = []
for day in (today, tomorrow):
    if day < START_DAY: continue
    d = done.get(day, [])
    for kind, slot, hh, mm in JOBS:
        key = '%s%d' % (kind, slot)
        r = (reasons.get(day) or {}).get(key) or {}
        waits = sum(1 for x in (r.get('history') or []) if not x.get('ok') and x.get('kind') in ('quota', 'auth'))  # YouTube limit / login: not the slot's fault
        if key in d or ('pending:' + key) in d or d.count('fail:' + key) - waits >= 3: continue  # pending = made, waiting for the YouTube limit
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
else:  # creator stories are disabled (tech-only channel)
    print('nothing due', today, time.strftime('%H:%M', time.gmtime(now + IST)))
