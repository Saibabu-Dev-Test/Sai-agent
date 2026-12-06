"""Thumbnail test: each long video has 3 thumbnail styles. Every 24 h the next style goes live; views gained in each
24 h window are counted; after all 3 are tried, the style with most views stays for good. Free (YouTube API quota)."""
import json, os, glob, shutil, subprocess, time
from yt import token, get
REPO = 'https://x-access-token:%s@github.com/%s.git' % (os.environ['GH_TOKEN'], os.environ['GITHUB_REPOSITORY'])
st = '/tmp/ab'; shutil.rmtree(st, ignore_errors=True)
if subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', 'state', REPO, st]).returncode: raise SystemExit(0)
todo = [f for f in glob.glob(st + '/thumbs/*.json') if not json.load(open(f)).get('final') and time.time() - json.load(open(f)).get('set_at', 0) > 86400]
if not todo: print('thumbnail test: nothing to switch'); raise SystemExit(0)
at = token(); changed = False
for f in todo[:5]:
    t = json.load(open(f)); vid = t['vid']
    try:
        views = int(json.loads(get('https://www.googleapis.com/youtube/v3/videos?part=statistics&id=' + vid, headers={'Authorization': 'Bearer ' + at}))['items'][0]['statistics'].get('viewCount', 0))
    except Exception as e: print('views read fail', vid, e); continue
    t.setdefault('marks', []).append(views)  # views at the end of each window
    prev = t['marks'][-2] if len(t['marks']) > 1 else t.get('start_views', 0)
    t.setdefault('gain', []).append(views - prev)
    nxt = len(t['gain'])
    if nxt >= len(t['files']):
        nxt = max(range(len(t['gain'])), key=lambda i: t['gain'][i]); t['final'] = True
        print(vid, 'best thumbnail style', nxt, 'views per day', t['gain'])
    try:
        get('https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=' + vid, open(os.path.join(st, t['files'][nxt]), 'rb').read(),
            {'Authorization': 'Bearer ' + at, 'Content-Type': 'image/jpeg'})
        t.update(cur=nxt, set_at=time.time()); changed = True; print(vid, 'thumbnail style', nxt, 'live')
    except Exception as e: print('thumbnail set fail', vid, getattr(e, 'read', lambda: b'')()[:200] or e)
    json.dump(t, open(f, 'w'))
if changed:
    g = ['git', '-C', st, '-c', 'user.name=Sai Agent', '-c', 'user.email=sai-agent@users.noreply.github.com']
    subprocess.run(g + ['commit', '-qam', 'thumbnail test']); subprocess.run(g + ['push', '-q', REPO, 'state'])
