"""Sai Agent - daily animated short films + a never-ending series (all free, all own content).
8:00 PM IST short film (genre rotates every day), 8:30 PM IST next episode of the running series.
Story (AI) -> narrator + character voices -> 1920x1080 AI pictures in one animated style (~1 per 10 s) -> still pictures (no zoom) + crossfades,
real AI animation for the first scenes while free GPU lasts -> thumbnail -> YouTube + subtitles."""
import os, re, json, time
from yt import LANGS, LOC, llm, voice_mp3, dur, hf_clip, captions, MALE, talk, day_index, pictures, fill, upload as _up
import heal
from long import image, build, thumbnail, set_thumb, section_prompts, clarity_sections

GENRES = ['Motivational', 'Comedy', 'Suspense Thriller', 'Horror', 'Murder Mystery', 'Romance', 'Strong Girl Hero (female lead)', 'Family Emotional',
          'Sci-Fi', 'Action Adventure', 'Fantasy', 'Crime Investigation', 'Village Drama', 'Friendship', 'Ghost Comedy', 'Survival']
STYLE = 'Pixar-like 3D animated movie still, expressive characters, cinematic lighting, rich colors'
RULES = ('Original story, no real celebrities, no existing movie or book characters. YouTube-safe: no gore, no sexual content, no hate. '
         'Few characters (2-4) with simple names, ONE main storyline the viewer can follow by ear. Narrator tells the story; characters speak short lines in double quotes, '
         'and the narrator says who speaks before each line. Natural everyday spoken style, short sentences.')
RULES_TALK = lambda lang: RULES + talk(lang)

def plan():
    day = day_index()  # day 0 = 2026-12-06 IST (TARGET_DAY when made ahead)
    kind = os.environ.get('FILM', 'film')
    vl = (os.environ.get('VOICE_LANG') or 'te').strip()
    code, lang, voice = next(x for x in LANGS if x[0] == vl)
    return day, kind, code, lang, voice

def story(kind, day, lang, series):
    if kind == 'series':
        if not series.get('title'):
            g = GENRES[(day * 5 + 3) % len(GENRES)]
            head = 'Create a NEW long-running animated web series (genre: %s) and write EPISODE 1.' % g
        else:
            head = ('Write EPISODE %d of the animated web series "%s" (genre: %s). Main characters: %s. Story so far: %s. Continue the story, add a new twist, end on a cliffhanger.'
                    % (day + 1, series['title'], series['genre'], series.get('characters', ''), series.get('recap', '')))
    else:
        g = GENRES[day % len(GENRES)]
        head = 'Write a complete animated short film (genre: %s) with a clear beginning, middle, twist and satisfying ending.' % g
    p = ('%s %s\nLanguage of narration: %s. Reply ONLY JSON: {"title_en": "catchy English title, max 55 chars", "genre": "genre", "series_title": "series name (same as before if continuing)",'
         ' "characters": "names + one-line look of each main character (keep the same every episode)", "thumb_text": "2-4 BIG English words", '
         '"thumb_prompt": "English prompt: dramatic close-up of the main character, %s, bright colors, no text", "outline": ["7 short English scene points in order"],'
         ' "titles": {%s}, "description": "3-4 lines in English, first person as the channel creator talking to viewers (e.g. In this video I tell...), natural and different every time, no clickbait, no ALL CAPS", "tags": ["25 YouTube tags that match the topic, English and %s"], "hashtags": ["8 hashtags without # that exactly match this video topic (no generic ones like viral or trending)"], "recap": "3-sentence English summary of everything that happened so far, for the next episode"}'
         % (head, RULES_TALK(lang), lang, STYLE, ', '.join('"%s": "catchy title in %s"' % (c, l) for c, l in LOC), lang))
    j = None
    for _ in range(4):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if len(j.get('outline') or []) >= 5: break
        except Exception as e: print('plan retry', e); j = None
    if not j: raise RuntimeError('story failed')
    secs = []; out = j['outline'][:7]
    for k, pt in enumerate(out):
        q = ('%s\n%s\nTitle: %s. Characters: %s. Write scene %d of %d: "%s". ONLY the spoken story in %s, about 150 words, narrator plus short character lines in double quotes, continue naturally%s. '
             'Then on a new line write SCENES: and 4 different English image prompts in story order separated by | (same characters, same look, %s, no text).' %
             (head, RULES_TALK(lang), j.get('title_en'), j.get('characters', ''), k + 1, len(out), pt, lang,
              ', start with a gripping hook' if k == 0 else (', end with a strong ending line and ask viewers to like, subscribe and comment' if k == len(out) - 1 else ''), STYLE))
        for _ in range(3):
            try:
                t = llm(q); m = re.split(r'\n\s*\**SCENES\**\s*:', t, 1)
                txt = re.sub(r'[*#]', '', m[0]).strip(); sc = [x.strip(' *') + ', ' + STYLE for x in (m[1].split('|') if len(m) > 1 else [pt]) if x.strip()]
                if len(txt) > 150: secs.append({'text': txt, 'scenes': sc[:4]}); break
            except Exception as e: print('scene retry', e)
    if len(secs) < 4: raise RuntimeError('story failed')
    j['sections'] = clarity_sections(secs, lang, head, 'animated short film')
    return j

if __name__ == '__main__':
    import brain  # agent loop: every big step tries smart alternatives (LLM picks the next one) until one works
    from yt import token; token(); print('youtube login ok')  # fail fast before making the video
    day, kind, code, lang, voice = plan()
    try: series = json.load(open('series.json'))
    except Exception: series = {}
    j = brain.run('script', lambda s: story(kind, day, lang, series))
    if kind == 'series':
        ep = day + 1  # one episode per day: 2026-12-06 = Ep 1, next day Ep 2 ...
        title = series.get('title') or j.get('series_title') or j.get('title_en')
        j['title_en'] = '%s | Episode %d' % (title, ep)
        j['titles'] = {c: '%s | Ep %d' % (t, ep) for c, t in (j.get('titles') or {}).items()}
    print(kind, j.get('genre'), j.get('title_en'), lang)
    text = '\n\n'.join(s['text'] for s in j['sections']); print('words', len(text.split()))
    audio = brain.run('voice', lambda s: voice_mp3(text, MALE.get(code, voice), '/tmp/film_voice.mp3'))
    prompts = section_prompts(j['sections'], dur(audio), 10.0); print('pictures needed:', len(prompts))

    def make_imgs(s):
        imgs = pictures(lambda p, i: image(p, '/tmp/fimg%d.jpg' % i), prompts, len(prompts), 4, float(os.environ.get('LONG_IMG_BUDGET', '2100')))
        if len(imgs) < 4: raise RuntimeError('images failed: only %d pictures' % len(imgs))
        return imgs

    def reuse():
        fs = brain.cached_pictures()
        if len(fs) < 4: raise RuntimeError('only %d cached pictures' % len(fs))
        return fs
    cards = lambda: [heal.text_card([s['text'][:90]], '/tmp/fcard%d.jpg' % k, 1920, 1080, code, k) for k, s in enumerate((j['sections'] * 2)[:12])]
    imgs = brain.run('images', make_imgs, alt={'reuse-cached': reuse, 'text-cards': cards})
    imgs = fill(imgs, min(len(prompts), max(len(imgs), 16)))
    os.environ['LIPSYNC'] = '1'

    def make_clips(s):
        clips = {}
        for i in range(min(len(imgs), 8)):  # really animated scenes while free GPU lasts, else still pictures
            try: clips[i] = hf_clip(imgs[i], prompts[i] + ', characters moving as the scene needs: walking, running, dancing, fighting, talking with lip movement, animated film', 200 + i); print('animated', i)
            except Exception as e: print('animation skipped', e); break
        return clips
    clips = brain.run('animation', make_clips, optional=True) or {}

    def make_video(s):
        if s == 'simple-slideshow': path = heal.slideshow(imgs, audio, '/tmp/film.mp4', 1920, 1080, 30)
        else: path = heal.video(lambda: build(imgs, audio, clips, '/tmp/film.mp4'), imgs, audio, '/tmp/film.mp4', 1920, 1080, 30)
        print('video', dur(path), 's', len(imgs), 'pictures', len(clips), 'animated')
        return heal.ensure_video(path, imgs, audio, 1920, 1080, 30, j.get('genre', ''), [j.get('title_en', '')], code)  # never upload a black video
    path = brain.run('render', make_video, [n for n in brain.STEPS['render'] if n != 'no-hook'])
    path = heal.add_music(path, 'light' if re.search(r'Comedy|Friendship|Romance', str(j.get('genre', ''))) else 'cinematic', day)  # soft CC0 bed, ducked under the voice
    j['music'] = heal.MUSIC.get('credit', '')
    th = thumbnail(j, j.get('genre', 'Short Film'), imgs[0], code, imgs[1:], ('EP %d' % ep) if kind == 'series' else 'SHORT FILM')
    os.environ['PENDING_THUMB'] = th or ''  # kept with the video if the YouTube daily limit makes it wait
    if os.environ.get('NO_UPLOAD'): raise SystemExit(0)
    if 'en' not in j['titles']: j['titles']['en'] = j['title_en']
    os.environ['LONG'] = '1'
    vid = brain.run('upload', lambda s: heal.upload(_up, path, j, code, 'Animated ' + ('Series' if kind == 'series' else 'Short Film'))); print('uploaded: https://youtu.be/' + vid)
    set_thumb(vid, th)
    captions(vid, text, dur(audio), lang, [(c, n) for c, n in LOC if c != code][:4])
    if kind == 'series':
        json.dump({'title': title, 'genre': series.get('genre') or j.get('genre'), 'characters': series.get('characters') or j.get('characters'),
                   'episode': ep, 'recap': j.get('recap', '')}, open('series.json', 'w'), ensure_ascii=False)
