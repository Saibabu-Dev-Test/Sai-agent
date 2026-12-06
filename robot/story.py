"""Sai Agent - make a video from the creator's own story or idea typed in the app (stories/<id>.json)."""
import json, os, runpy
sid = os.environ['STORY_ID']; f = 'stories/%s.json' % sid; st = json.load(open(f))
os.environ['STORY_FILE'] = f; os.environ['VOICE_LANG'] = st.get('lang') or 'te'; os.environ.pop('PUBLISH_AT', None)
print('creator story', sid, st.get('kind'), st.get('lang'), st.get('mode'), '| title:', st.get('title'))
os.environ['SLOT'] = '0'
if st.get('kind', 'short') == 'short':
    runpy.run_path('yt.py', run_name='__main__')
else:
    if st.get('kind') == 'film': os.environ['STORY_ANIM'] = '1'
    runpy.run_path('long.py', run_name='__main__')
