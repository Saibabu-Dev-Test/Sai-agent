"""Sai Agent - 5 YouTube Shorts a day, made by itself (all free).
9AM IST Ramayanam | 12PM India trending | 3PM + 6PM global trending | 9PM Mahabharatam / Bhagavad Gita.
Each Short (2:00-2:50, vertical 1080x1920): AI script (simple spoken Telugu, one clear story, LLM clarity self-check) -> human-like voice
(edge-tts per sentence, natural pace, 150-350 ms pauses, text made speakable, light EQ/compression) -> length check (extend / shorten)
-> ~1 hi-res picture per 5 s -> still pictures (no zoom) with crossfades, sharp encode (ffmpeg) -> pre-upload check (yuv420p, not black, >= 120 s)
-> soft CC0 background music ducked under the voice (robot/music) -> YouTube (daily limit hit -> kept and uploaded after the reset, pending.py).
Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (required); GROQ_KEY, HF_TOKEN (optional)."""
import os, re, json, time, random, subprocess, asyncio, urllib.parse, urllib.request, xml.etree.ElementTree as ET
import heal  # self-healing: retries + free provider fallbacks + video health check

LANGS = [('te', 'Telugu', 'te-IN-ShrutiNeural'), ('hi', 'Hindi', 'hi-IN-SwaraNeural'), ('en', 'English', 'en-IN-NeerjaNeural'),
         ('ta', 'Tamil', 'ta-IN-PallaviNeural'), ('kn', 'Kannada', 'kn-IN-SapnaNeural'), ('ml', 'Malayalam', 'ml-IN-SobhanaNeural'),
         ('mr', 'Marathi', 'mr-IN-AarohiNeural'), ('bn', 'Bengali', 'bn-IN-TanishaaNeural'), ('gu', 'Gujarati', 'gu-IN-DhwaniNeural')]
LANGS_V = [(c, v) for c, _, v in LANGS]
LOC = [('en', 'English'), ('hi', 'Hindi'), ('te', 'Telugu'), ('ta', 'Tamil'), ('kn', 'Kannada'), ('ml', 'Malayalam'), ('mr', 'Marathi'), ('bn', 'Bengali')]

SHORT_MIN, SHORT_MAX = 120.0, 172.0  # spoken length of a Short (s): at least 2:00, and under 3:00 so YouTube keeps it a Short
VID_MAX = 175.0                       # hard cap of the whole video
SEC_PER_IMG = 5.0                     # one picture every ~5 s
IMG_BUDGET = float(os.environ.get('IMG_BUDGET', '1500'))  # seconds allowed for fetching pictures, then the ones we have are reused
VARIANTS = ['', ', wide establishing shot', ', close-up detail shot', ', different camera angle', ', from another side, dramatic light', ', over-the-shoulder view']

def get(url, data=None, headers=None, timeout=60, raw=False):
    req = urllib.request.Request(url, data=data, headers=headers or {'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read(); return b if raw else b.decode('utf-8', 'replace')

def day_index():
    """Day number of the video being made (day 0 = 2026-12-06 IST). Uses TARGET_DAY when the robot works ahead."""
    td = os.environ.get('TARGET_DAY', '').strip()
    if re.match(r'\d{4}-\d{2}-\d{2}$', td): return int((time.mktime(time.strptime(td, '%Y-%m-%d')) - time.mktime(time.strptime('2026-12-06', '%Y-%m-%d'))) // 86400 + 0.5)
    return int((time.time() - 1796495400) // 86400)

def talk(lang, devotional=False):
    """How the narration must sound: a real person explaining to a friend - simple, clear, one story. Not a book, not an AI."""
    tel = lang == 'Telugu'
    base = (' HOW TO WRITE IT: like a popular %s YouTuber talking to a friend sitting next to them. Simple everyday spoken %s that a 12-year-old village kid understands. '
            'Short sentences (mostly 5-12 words). One idea per sentence. NO bookish / grandhika / Sanskrit-heavy / flowery words, NO poetry, NO list of facts, NO headings, NO bullet points. '
            'Tell ONE storyline with a clear beginning, middle and end, in time order. Always make clear WHO it is about, WHAT happened and WHY. '
            'Start with a hook in the first 2 sentences (a surprising moment or a question). Connect sentences naturally ("appudu", "kani", "anduke", "taruvata") instead of jumping. '
            'End with a clear ending and the lesson / takeaway in one simple line, then one short line asking to like and subscribe. '
            'Write numbers as spoken words, no symbols, no emojis, no hashtags, no brackets, no stage directions.' % (lang, 'Telugu' if tel else lang))
    if tel: base += ' Write in Telugu script; English words that people really say in Telugu talk (phone, video, school, news) can stay, but no English abbreviations - write them as said.'
    if devotional:
        return base + (' Tone: warm and respectful, like an elder at home telling the story to family. Light natural words like "chudandi", "asalu em jarigindante" only once or twice. '
                       'Respectful to gods and saints (no "mama"/"ra" for them). Clean language.')
    return base + (' Tone: friendly and lively, natural like real talk (a few light words like "chudandi", "asalu em jarigindante", "simple ga cheppalante" - not in every line). '
                   'Clean: no abuse, no vulgar words, no insults. Facts must stay accurate.')

CLARITY_MIN = 8

def clarity(text, lang, ctx='', what='YouTube Short'):
    """Cheap self-check: the same free LLM chain rates how easy the narration is for a normal viewer; if it is confusing
    (score < CLARITY_MIN) it is rewritten ONCE in simple spoken language with the same story, facts and length. Never blocks."""
    if os.environ.get('NO_CLARITY') or not text or len(text.split()) < 30: return text
    p = ('You are checking the narration of a %s in %s for a normal %s viewer (not a scholar). Narration:\n<<<%s>>>\n%s\n'
         'Score 1-10 how easy it is to follow when HEARD once: one clear storyline, beginning-middle-end, clear who/what/why, simple spoken words, short sentences, no bookish words, no list of facts, clear ending. '
         'If the score is below %d, rewrite it: same language, same story and facts (add nothing new), about the same length (%d words), keep the hook, the ending and the like/subscribe line.%s '
         'Reply ONLY JSON: {"score": n, "problems": ["short list"], "rewrite": "the full new narration, or empty string if score >= %d"}' %
         (what, lang, lang, text, ctx[:2500], CLARITY_MIN, len(text.split()), talk(lang), CLARITY_MIN))
    try:
        j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0)); sc = float(j.get('score') or 0)
        new = re.sub(r'[*#]', '', str(j.get('rewrite') or '')).strip()
        print('clarity score %.0f/10' % sc, '|', '; '.join(str(x) for x in (j.get('problems') or [])[:4])[:200])
        if sc < CLARITY_MIN and new and 0.75 <= len(new.split()) / max(1, len(text.split())) <= 1.3:
            print('narration rewritten for clarity'); return new
    except Exception as e: print('clarity check skipped', str(e)[:120])
    return text

def trends(geo):
    return [t['title'] for t in trend_items(geo)]

def _tx(el, tag):
    for c in el.iter():
        if c.tag.split('}')[-1] == tag and (c.text or '').strip(): return c.text.strip()
    return ''

def trend_items(geo):
    """Google Trends daily RSS: title, traffic, and the news items Google attaches (title, url, source, picture)."""
    try:
        root = ET.fromstring(heal.retry(lambda: get('https://trends.google.com/trending/rss?geo=' + geo), 3, what='trends ' + geo))
    except Exception as e: print('trends fail', geo, e); return []
    out = []
    for it in root.iter('item'):
        t = it.findtext('title')
        if not t: continue
        news = []
        for n in it:
            if n.tag.split('}')[-1] == 'news_item':
                news.append({'title': _tx(n, 'news_item_title'), 'url': _tx(n, 'news_item_url'), 'source': _tx(n, 'news_item_source'), 'picture': _tx(n, 'news_item_picture')})
        out.append({'title': t, 'traffic': _tx(it, 'approx_traffic'), 'picture': _tx(it, 'picture'), 'picture_source': _tx(it, 'picture_source'), 'news': news})
    return out

def yt_popular(region='IN', n=5):
    """YouTube most popular videos right now (videos.list chart=mostPopular, 1 quota unit)."""
    try:
        at = token()
        j = json.loads(get('https://www.googleapis.com/youtube/v3/videos?part=snippet&chart=mostPopular&maxResults=%d&regionCode=%s' % (n, region), headers={'Authorization': 'Bearer ' + at}))
        return [{'title': x['snippet']['title'], 'channel': x['snippet']['channelTitle'], 'desc': x['snippet'].get('description', '')[:300]} for x in j.get('items', [])]
    except SystemExit: return []
    except Exception as e: print('youtube popular fail', e); return []

def news_facts(q, n=8):
    """Google News RSS (India edition): live headlines + short summaries + source, for facts only."""
    ed = 'hl=hi&gl=IN&ceid=IN:hi' if re.search('[\u0900-\u097f]', q) else ('hl=te&gl=IN&ceid=IN:te' if re.search('[\u0c00-\u0c7f]', q) else 'hl=en-IN&gl=IN&ceid=IN:en')
    try:
        root = ET.fromstring(heal.retry(lambda: get('https://news.google.com/rss/search?' + ed + '&q=' + urllib.parse.quote(q + ' when:2d')), 3, what='news'))
    except Exception as e: print('news fail', e); return []
    out = []
    for i in list(root.iter('item'))[:n]:
        d = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', i.findtext('description') or '')).strip()
        out.append({'title': i.findtext('title') or '', 'desc': d[:300], 'source': i.findtext('source') or '', 'date': i.findtext('pubDate') or ''})
    return out

def trend_topic(slot):
    """Real top trending topic right now. 12PM = India Google Trends, 3PM = world (US) Trends, 6PM = YouTube India most popular."""
    used = set()
    try: used = {v.get('topic', '').lower() for v in json.load(open('videos.json')) if v.get('day') == os.environ.get('TARGET_DAY')}
    except Exception: pass
    pick = None
    if slot == 3:
        for v in yt_popular('IN'):
            q = re.sub(r'[|#].*', '', v['title']).strip()[:80]
            if q.lower() not in used: pick = {'title': q, 'news': [], 'yt': v, 'region': 'IN'}; break
    if not pick:
        for geo in (['US', 'GB', 'IN'] if slot == 2 else ['IN', 'US']):
            items = [x for x in trend_items(geo) if x['title'].lower() not in used]
            if items: pick = dict(items[0], region=geo); break
    if not pick: return None
    facts = [n['title'] + ' (' + n['source'] + ')' for n in pick.get('news', []) if n.get('title')]
    nf = news_facts(pick['title'])
    facts += ['%s - %s (%s, %s)' % (x['title'], x['desc'], x['source'], x['date'][:16]) for x in nf]
    if pick.get('yt'): facts.append('YouTube trending video: "%s" by %s. %s' % (pick['yt']['title'], pick['yt']['channel'], pick['yt']['desc']))
    w = heal.wiki_topic(pick['title'])
    if w and w.get('extract') and set(re.findall(r'\w{3,}', w['title'].lower())) & set(re.findall(r'\w{3,}', (pick['title'] + ' ' + ' '.join(facts)).lower())):
        facts.append('Background (Wikipedia, %s): %s' % (w['title'], w['extract'][:700]))
    else: w = None
    pick.update(facts=facts[:14], wiki=w, person=bool(w is None or w.get('person')))  # unknown = treat as a real person (no AI pictures)
    print('trending topic:', pick['title'], '| region', pick['region'], '| person' if pick['person'] else '', '|', len(facts), 'live facts')
    return pick

def llm(prompt):
    return heal.text(prompt)  # Groq -> Gemini -> OpenRouter :free -> HF -> Pollinations, with retries

def llm_old(prompt):
    key = os.environ.get('GROQ_KEY', '').strip()
    if key:
        try:
            body = json.dumps({'model': 'openai/gpt-oss-120b', 'messages': [{'role': 'user', 'content': prompt}]}).encode()
            t = get('https://api.groq.com/openai/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'sai-agent'}, 120)
            return json.loads(t)['choices'][0]['message']['content']
        except Exception as e: print('groq fail', e)
    for m in ('llama-3.3-70b-versatile', 'llama-3.1-8b-instant'):  # Groq smaller models have separate limits
        if not key: break
        try:
            body = json.dumps({'model': m, 'messages': [{'role': 'user', 'content': prompt}]}).encode()
            return json.loads(get('https://api.groq.com/openai/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'sai-agent'}, 120))['choices'][0]['message']['content']
        except Exception as e: print('groq', m, 'fail', e)
    tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', ''))
    if tok:  # Hugging Face free router
        try:
            body = json.dumps({'model': 'meta-llama/Llama-3.3-70B-Instruct', 'messages': [{'role': 'user', 'content': prompt}]}).encode()
            return json.loads(get('https://router.huggingface.co/v1/chat/completions', body, {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + tok, 'User-Agent': 'sai-agent'}, 150))['choices'][0]['message']['content']
        except Exception as e: print('hf text fail', e)
    for i in range(3):  # free, no key
        try: return get('https://text.pollinations.ai/', json.dumps({'messages': [{'role': 'user', 'content': prompt}], 'model': 'openai'}).encode(), {'Content-Type': 'application/json', 'User-Agent': 'sai-agent'}, 180)
        except Exception as e: print('pollinations text fail', e); time.sleep(20)
    raise RuntimeError('no AI text')

def plan():
    st = story()
    if st:
        code, lang, voice = next((x for x in LANGS if x[0] == st.get('lang', 'te')), LANGS[0])
        return 0, code, lang, voice, st, (re.sub(r'[^\w ]', '', st.get('title', '')).strip() or 'Story')[:40]
    t = time.gmtime(); day = day_index()  # day 0 = 2026-12-06 IST
    slot = int(os.environ['SLOT']) if os.environ.get('SLOT', '').strip() else {3: 0, 6: 1, 9: 2, 12: 3, 15: 4}.get(t.tm_hour, 0)
    code, lang, voice = LANGS[(day + slot) % len(LANGS)]
    vl = (os.environ.get('VOICE_LANG') or 'te').strip()  # Telugu voice by default; other languages get subtitles
    if vl: code, lang, voice = next(x for x in LANGS if x[0] == vl)
    if slot == 0:
        n = day + 1
        subj = 'Ramayanam (Valmiki Ramayana) daily series, episode %d: tell the next small part of the story in order (start from Bala Kanda for episode 1 and move forward one event per episode), with its moral.' % n
        tag = 'Ramayanam'
    elif slot == 4:
        subj = 'Mahabharatam daily series, episode %d: tell the next small part of the Mahabharata story in order, with its lesson. Characters act: walk, talk, fight, ride chariots.' % (day + 1)
        tag = 'Mahabharatam'
    elif slot == 5:
        subj = 'Bhagavad Gita daily series, shloka %d: Krishna speaking to Arjuna on the chariot, explain one shloka in order (chapter and verse), its meaning and how to use it in life today.' % (day + 1)
        tag = 'BhagavadGita'
    else:  # real trending topic from live sources (Google Trends, YouTube most popular, Google News)
        tp = trend_topic(slot)
        tag = 'India trending' if slot != 2 else 'world trending'
        if tp: subj = {'trend': tp}
        else: subj = 'Top news in India today. Say clearly that this is a quick general update; do not invent specific claims about real people.'
    return slot, code, lang, voice, subj, tag

def trend_script(tp, lang):
    """Script ONLY from live facts. No invented claims about real people."""
    facts = '\n'.join('- ' + f for f in tp['facts']) or '- (no details found)'
    p = ('TRENDING NOW: "%s" (%s). LIVE FACTS from Google Trends / Google News / YouTube / Wikipedia:\n%s\n'
         'Write a YouTube Short in %s about why this is trending. Use ONLY the facts above: no new numbers, quotes, accusations, dates or claims; if something is unclear say "reports prakaram" / "inka clarity ledu". '
         'Do not judge or insult anyone.%s The Short must last 2 to 2.8 minutes when spoken. STRUCTURE (one clear thread, simple words): 1) hook - the most surprising fact as a question or one punchy line; '
         '2) who / what this is, in plain words, as if the viewer never heard of it; 3) what happened, step by step in time order; 4) why people are talking about it; 5) what may come next (only from the facts); '
         '6) one simple closing line + a question to the viewers + like and subscribe. Do NOT read out a list of facts - explain them like a story. '
         'Reply ONLY JSON: {"narration": "spoken script in %s, about 330 words (2 to 2.8 minutes spoken)", "cards": ["8 very short on-screen fact lines in %s taken from the facts, max 8 words each"],'
         ' "scenes": ["12 different English image prompts showing ONLY places, objects, crowds from behind, stadiums, symbols - NO real person, NO faces"], "hook": "2-4 BIG English words", "titles": {%s},'
         ' "description": "3-4 lines in English, first person as the channel creator, mention it is based on news reports", "tags": ["20 YouTube tags for this topic"], "hashtags": ["8 hashtags without # for this topic"], "sources": ["news sources used"]}' %
         (tp['title'], tp.get('traffic') or 'top trend', facts, lang, talk(lang), lang, lang, ', '.join('"%s": "short catchy title in %s"' % (c, l) for c, l in LOC)))
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('narration'):
                j.setdefault('scenes', []); j['trend'] = tp; j['_ctx'] = 'Use ONLY these live facts - add no new numbers, names, quotes, dates or claims:\n' + facts
                j['narration'] = clarity(j['narration'], lang, j['_ctx']); return j
        except Exception as e: print('trend script retry', e)
    raise RuntimeError('script failed')

def script(subj, lang):
    if isinstance(subj, dict) and subj.get('trend'): return trend_script(subj['trend'], lang)
    if isinstance(subj, dict): return story_short(subj, lang)
    era = ('Visuals MUST look like ancient India of that epic era: authentic traditional clothing (dhoti, angavastram, silk saree, uttariya), gold temple jewellery, crowns (kireetam), bows and arrows, chariots, palaces and ashrams of carved stone and wood, forests, rivers; NO modern clothes, buildings, vehicles, guns or gadgets. Each image prompt must say this explicitly. '
           if re.search(r'Ramayan|Mahabhar|Gita', subj) else 'Images must show the topic realistically in its real setting. ')
    p = ((era.replace('%', '%%') + '%s\nWrite a YouTube Short in %s.' + talk(lang, bool(re.search(r'Ramayan|Mahabhar|Gita', subj))).replace('%', '%%') + ' The Short must last 2 to 2.8 minutes when spoken. STRUCTURE: 1) hook in 1-2 lines; 2) for a series episode, one or two lines of where the story is now, so a new viewer understands; 3) who is in this part and where they are; 4) what happens, step by step in time order (ONE event, not many); 5) the turning point and why it happens; 6) how it ends; 7) the lesson in one simple line; 8) like and subscribe in one line.'
         ' Reply ONLY JSON: {"narration": "spoken script in %s, about 330 words (2 to 2.8 minutes spoken), simple spoken words, for stories include 3-5 short character lines in double quotes (each line says who is speaking just before it), no emojis",'
         ' "scenes": ["12 vivid English image prompts in story order, cinematic 3D animated movie style (like a high quality animated film), each a different moment of the story with a clear action, no text, no real people faces"],'
         ' "motions": ["4 short English motion prompts, one per scene, e.g. Rama draws his bow slowly, wind moves the clothes"], "hook": "2-4 BIG English words that make people stop scrolling, e.g. RAMA vs RAVANA", "titles": {%s}, "description": "3-4 lines in English, first person as the channel creator talking to viewers (e.g. In this video I tell...), natural and different every time, no clickbait, no ALL CAPS", "tags": ["25 high-search YouTube tags that match the topic for this topic, mix of English and %s words"], "hashtags": ["8 hashtags without # that exactly match this video topic (no generic ones like viral or trending)"]}') %
         (subj, lang, lang, ', '.join('"%s": "short catchy title in %s"' % (c, l) for c, l in LOC), lang))
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('narration') and j.get('scenes'):
                j['_ctx'] = 'Story / topic: ' + subj + ' ' + era
                j['narration'] = clarity(j['narration'], lang, 'Story / topic: ' + subj)  # AI-written text only (creator's exact text never goes here)
                return j
        except Exception as e: print('script retry', e)
    raise RuntimeError('script failed')

MALE = {'te': 'te-IN-MohanNeural', 'hi': 'hi-IN-MadhurNeural', 'en': 'en-IN-PrabhatNeural', 'ta': 'ta-IN-ValluvarNeural', 'kn': 'kn-IN-GaganNeural',
        'ml': 'ml-IN-MidhunNeural', 'mr': 'mr-IN-ManoharNeural', 'bn': 'bn-IN-BashkarNeural', 'gu': 'gu-IN-NiranjanNeural'}

def voice_mp3(text, voice, out='/tmp/voice.mp3'):
    if heal.KNOB.get('voice_swap'):  # brain strategy: other voice (male <-> female) of the same language
        c = voice[:2]; voice = MALE.get(c, voice) if voice != MALE.get(c) else dict(LANGS_V).get(c, voice)
    if heal.KNOB.get('simple_voice'): return heal.tts(speakable(text, voice[:2]), voice, out)  # brain strategy: one plain pass / gTTS / espeak
    try: return human_voice(text, voice, out)
    except Exception as e:
        print('human voice failed, simple voice used:', e)
        return heal.tts(speakable(text, voice[:2]), voice, out)  # edge-tts (retries) -> gTTS -> espeak-ng

TE_LETTER = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', ['ఏ', 'బీ', 'సీ', 'డీ', 'ఈ', 'ఎఫ్', 'జీ', 'హెచ్', 'ఐ', 'జే', 'కే', 'ఎల్', 'ఎమ్', 'ఎన్', 'ఓ', 'పీ', 'క్యూ', 'ఆర్', 'ఎస్', 'టీ', 'యూ', 'వీ', 'డబ్ల్యూ', 'ఎక్స్', 'వై', 'జెడ్']))
TE_WORDS = {'ISRO': 'ఇస్రో', 'NASA': 'నాసా', 'NATO': 'నాటో', 'UNESCO': 'యునెస్కో', 'COVID': 'కోవిడ్', 'SEBI': 'సెబీ', 'DRDO': 'డీఆర్డీఓ', 'OK': 'ఓకే',
            'vs': 'వర్సెస్', 'VS': 'వర్సెస్', 'Mr': 'మిస్టర్', 'Dr': 'డాక్టర్', 'km': 'కిలోమీటర్లు', 'kg': 'కిలోలు', 'Rs': 'రూపాయలు'}

def speakable(text, code='te'):
    """Text the TTS can read like a person: no emoji / symbols / markdown / links / stage directions; numbers and short
    English abbreviations written the way people say them (Telugu: AI -> ఏఐ, IPL -> ఐపీఎల్, 50% -> 50 శాతం, ₹500 -> 500 రూపాయలు)."""
    t = re.sub(r'https?://\S+|www\.\S+', ' ', text)
    t = re.sub(r'\[[^\]]*\]|\((?:pause|music|laughs?|sighs?|smiles?|whispers?)[^)]*\)', ' ', t, flags=re.I)  # stage directions
    t = re.sub(r'#(\w+)', r'\1', t)
    t = re.sub(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]', '', t)  # emoji
    t = re.sub(r'(\d),(\d{2,3})', r'\1\2', t)  # 1,00,000 -> 100000
    te = code == 'te'
    t = re.sub(r'(?:₹|Rs\.?|INR)\s*(\d[\d.]*)', (r'\1 రూపాయలు' if te else r'\1 rupees'), t)
    t = re.sub(r'(\d)\s*%', (r'\1 శాతం' if te else r'\1 percent'), t)
    t = t.replace('&', ' మరియు ' if te else ' and ').replace('+', ' ప్లస్ ' if te else ' plus ').replace('@', ' ')
    t = re.sub(r'(\d+)\s*-\s*(\d+)', (r'\1 నుంచి \2' if te else r'\1 to \2'), t)
    t = re.sub(r'[*_~`|<>{}^=\\/]+', ' ', t)
    t = re.sub(r'\s*[-–—]{1,3}\s*', ', ', t)  # dashes -> a small breath
    t = re.sub(r'\.{2,}|…', '. ', t)
    if te:
        for k, v in TE_WORDS.items(): t = re.sub(r'\b%s\b\.?' % re.escape(k), v, t)
        t = re.sub(r'\b([A-Z]{2,5})s?\b', lambda m: ''.join(TE_LETTER.get(c, c) for c in m.group(1)), t)  # AI, IPL, BJP, CEO
    t = re.sub(r'\s+([,.!?\u0964])', r'\1', t)
    return re.sub(r'\s{2,}', ' ', t).strip()

def _sentences(text):
    """Sentences (not comma pieces: a comma inside one TTS call keeps the natural rise and fall of the voice).
    Very long sentences are split at a comma near the middle so no single call sounds rushed."""
    out = []
    for sent in [y.strip() for y in re.split(r'(?<=[.!?\u0964])\s+|\n+', text) if y.strip()]:
        while len(sent) > 260 and ',' in sent[80:-40]:
            k = sent.find(',', len(sent) // 2 - 40)
            if k < 0: break
            out.append(sent[:k + 1].strip()); sent = sent[k + 1:].strip()
        out.append(sent)
    return out

def _tts_one(sent, v, f, rate, pitch):
    import edge_tts
    asyncio.run(edge_tts.Communicate(sent, v, rate=rate, pitch=pitch).save(f))

def human_voice(text, voice, out):
    """Human-like voice: one TTS call per sentence at a natural pace (+0..+5 %), each sentence's own leading/trailing
    silence cut, then real pauses of 150-350 ms (a bit longer after a question), dialogue in quotes spoken by a second
    (other-gender) voice, light EQ + compression + loudness so it sounds like a clean microphone, not a robot."""
    code = voice[:2]; other = MALE.get(code) if voice != MALE.get(code) else dict(LANGS_V).get(code, voice)
    bits = [x for x in re.split(r'([\"\u201c\u201d][^\"\u201c\u201d]{3,}[\"\u201c\u201d])', text) if x.strip()]
    parts = []
    for x in bits:
        q = x.strip()[0] in '"\u201c\u201d'
        for sent in _sentences(speakable(x.strip(' "\u201c\u201d'), code)):
            if re.search(r'\w', sent): parts.append((sent, other if q else voice))
    files = []; base = random.randint(1, 4); edge_bad = 0
    for i, (sent, v) in enumerate(parts):
        f = '/tmp/vp%d.mp3' % i; w = '/tmp/vp%d.wav' % i
        for x in (f, w):
            if os.path.exists(x): os.remove(x)
        q = sent.rstrip()[-1:] == '?'
        rate = '%+d%%' % max(0, min(6, base + random.randint(-1, 1) + (1 if len(sent) < 40 else 0)))
        pitch = '%+dHz' % ((3 if q else 0) + random.randint(-1, 1))
        for k in range(3 if edge_bad < 4 else 1):
            try: _tts_one(sent, v, f, rate, pitch); break
            except Exception as e: print('tts retry', str(e)[:120]); time.sleep(2 + 3 * k)
        if not os.path.exists(f) or os.path.getsize(f) < 500:
            edge_bad += 1
            try: heal.tts(sent, v, f)  # never drop a sentence: edge again -> gTTS -> espeak
            except Exception as e: print('sentence voice lost', e); continue
        # cut the silence edge-tts puts before/after every sentence, so the pauses below are the real ones
        r = subprocess.run(['ffmpeg', '-y', '-i', f, '-af', 'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,'
                            'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse', '-ar', '24000', '-ac', '1', w], capture_output=True)
        if r.returncode or not os.path.exists(w) or os.path.getsize(w) < 2000:
            subprocess.run(['ffmpeg', '-y', '-i', f, '-ar', '24000', '-ac', '1', w], capture_output=True)
        if not os.path.exists(w): continue
        files.append(w)
        end = sent.rstrip()[-1:]
        gap = random.uniform(0.27, 0.35) if end in '?!' else random.uniform(0.2, 0.32) if end in '.\u0964' else random.uniform(0.15, 0.22)
        g = '/tmp/vg%d.wav' % i
        subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', '%.3f' % gap, g], capture_output=True)
        files.append(g)
    if not files: raise RuntimeError('no tts')
    open('/tmp/vlist.txt', 'w').write(''.join("file '%s'\n" % f for f in files if os.path.exists(f)))
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', '/tmp/vlist.txt', '-af', VOICE_FX, '-ar', '44100', '-b:a', '160k', out], check=True, capture_output=True)
    return out

# clean-microphone sound: cut rumble, a touch of warmth and presence, gentle compression, even loudness (-16 LUFS)
VOICE_FX = ('highpass=f=75,lowpass=f=13000,equalizer=f=200:t=q:w=1:g=1.5,equalizer=f=450:t=q:w=1.2:g=-1.5,equalizer=f=3200:t=q:w=1.2:g=2,'
            'acompressor=threshold=-20dB:ratio=2.5:attack=8:release=150:makeup=2,loudnorm=I=-16:TP=-1.5:LRA=9,aresample=44100')

def clean(src, dst, w, h):
    """Own picture only: cut off the bottom strip where a free image service may put its mark. Full resolution kept (no stretching)."""
    return heal.crop_mark(src, dst, h)

def backup_image(prompt, f, w, h):
    """When the free picture service is out of limit: Pollinations turbo -> HF FLUX Space -> AI Horde -> Wikimedia photo -> own art card."""
    return heal.image(prompt, f, w, h)

def backup_image_old(prompt, f, w, h):
    tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', ''))
    if tok:
        for m in ('black-forest-labs/FLUX.1-schnell', 'stabilityai/stable-diffusion-xl-base-1.0'):
            try:
                b = get('https://router.huggingface.co/hf-inference/models/' + m, json.dumps({'inputs': prompt, 'parameters': {'width': w - w % 16, 'height': h - h % 16}}).encode(),
                        {'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json', 'Accept': 'image/jpeg', 'User-Agent': 'sai-agent'}, 120, raw=True)
                if len(b) > 5000:
                    open(f + '.hf', 'wb').write(b)
                    subprocess.run(['ffmpeg', '-y', '-i', f + '.hf', '-vf', 'scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d' % (w, h, w, h), '-q:v', '2', f], check=True, capture_output=True)
                    print('image from HF', m); return f
            except Exception as e: print('hf image fail', m, str(e)[:120])
    c = ['0x%06x' % random.randint(0, 0xffffff) for _ in range(3)]
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'gradients=s=%dx%d:c0=%s:c1=%s:c2=%s:n=3:seed=%d' % (w, h, c[0], c[1], c[2], random.randint(1, 9999)),
                    '-vf', 'noise=alls=8:allf=t', '-frames:v', '1', '-q:v', '2', f], check=True, capture_output=True)
    print('own art card used'); return f

def image(prompt, i, w=1080, h=1920):
    """Full-HD vertical picture (1080x1920) from Pollinations; backups keep the same shape."""
    for k in range(0 if heal.KNOB.get('skip_main_img') else 3):
        u = 'https://image.pollinations.ai/prompt/' + urllib.parse.quote(prompt + ', cinematic, vibrant, sharp focus, highly detailed, 4k, vertical') + '?width=%d&height=%d&nologo=true&enhance=true&seed=%d' % (w, h + 64, random.randint(1, 10**6))
        try:
            b = get(u, timeout=180, raw=True)
            if len(b) > 5000: f = '/tmp/img%d.jpg' % i; open(f + '.raw', 'wb').write(b); return clean(f + '.raw', f, w, h)
        except Exception as e: print('img wait', e)
        if k < 2: time.sleep(46)  # free tier: 1 image every 45 s per IP
    return backup_image(prompt + ', cinematic, vibrant, sharp focus, highly detailed', '/tmp/img%d.jpg' % i, w, h)

def expand(prompts, n):
    """n different picture prompts from the AI's scene list, kept in story order: a scene that must cover more time
    gets extra pictures of itself from another angle / shot (never the same picture twice in a row)."""
    prompts = [str(p) for p in prompts if p and str(p).strip()] or ['beautiful cinematic scene']
    out, seen = [], {}
    for k in range(n):
        i = min(len(prompts) - 1, k * len(prompts) // max(n, 1)); v = seen.get(i, 0); seen[i] = v + 1
        out.append(prompts[i] + VARIANTS[v % len(VARIANTS)])
    return out

def pictures(make, prompts, need, minimum=4, budget=IMG_BUDGET):
    """Make up to `need` pictures within the time budget; after it, reuse the ones we have (never blocks the run)."""
    out, t0 = [], time.time()
    for k, p in enumerate(prompts[:need]):
        if len(out) >= minimum and time.time() - t0 > budget: print('picture time budget used: %d of %d made, reusing' % (len(out), need)); break
        try:
            f = make(p, k)
            if f: out.append(f)
        except Exception as e: print('picture skipped', k, str(e)[:120])
    return out

def fill(imgs, need):
    """Repeat pictures (in a different order) when fewer than needed, so no picture stays too long on screen."""
    if not imgs or len(imgs) >= need: return imgs
    out, k = list(imgs), 0
    while len(out) < need:
        c = imgs[k % len(imgs)]; k += 1
        if c != out[-1] or len(imgs) == 1: out.append(c)
    return out

def need_imgs(audio, lo=8, hi=34):
    return max(lo, min(hi, int(round((dur(audio) + 0.8) / SEC_PER_IMG))))

def atempo(audio, factor):
    out = audio.replace('.mp3', '_fit.mp3')
    subprocess.run(['ffmpeg', '-y', '-i', audio, '-filter:a', 'atempo=%.4f' % factor, '-ar', '44100', '-b:a', '192k', out], check=True, capture_output=True)
    return out

def fit_length(j, voice, lang, lo=SHORT_MIN, hi=SHORT_MAX, out='/tmp/voice.mp3'):
    """Voice the narration; a Short must be 2:00-2:50. Too short -> AI extends the script (creator stories: only an intro + outro
    is added, their text stays exact); too long -> AI shortens it. Re-voiced each time, max 3 rounds; last resort for long = slight speed-up."""
    audio = voice_mp3(j['narration'], voice, out)
    for k in range(3):
        d = dur(audio); words = max(1, len(j['narration'].split())); print('voice length %.1fs, %d words' % (d, words))
        if lo <= d <= hi: break
        rate = words / max(d, 1.0); goal = int(rate * (148 if d < lo else 150)) + 5
        new = None
        try:
            if j.get('_own'):
                if d >= lo: break  # creator text is never shortened by AI (speed-up below)
                add = int(rate * 148) - len(j['_own'].split()) + 10  # words to add around the exact story
                p = ('This is the creator\'s own story, read exactly in a YouTube Short in %s:\n<<<%s>>>\nThe Short must last at least 2 minutes, so write a spoken INTRO (before the story) and OUTRO (after it: the lesson, a question to viewers, like and subscribe), '
                     'together about %d words, in %s, same warm spoken style. Do not retell or change the story. Reply ONLY JSON: {"intro": "...", "outro": "..."}' % (lang, j['_own'], add, lang))
                x = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
                if x.get('intro') or x.get('outro'): new = ' '.join(t for t in (x.get('intro', '').strip(), j['_own'], x.get('outro', '').strip()) if t)
            else:
                p = ('This is the narration of a YouTube Short in %s. It has %d words and lasts %d seconds when spoken; it must last between 2:05 and 2:45, so it needs about %d words.\n<<<%s>>>\n'
                     '%s it to about %d words, same language, same spoken style, same order and ending (keep the call to like and subscribe).%s %s\nReply ONLY the new narration text: no title, no notes, no emojis, no JSON.' %
                     (lang, words, d, goal, j['narration'], 'Expand (more detail, explanation, questions to the viewer, the lesson)' if d < lo else 'Shorten', goal, talk(lang), j.get('_ctx', '')[:3500]))
                t = re.sub(r'[*#]', '', llm(p)).strip().strip('<>').strip()
                if t.startswith('{'):
                    try: t = json.loads(re.search(r'\{.*\}', t, re.S).group(0)).get('narration', '')
                    except Exception: t = ''
                nw = len(t.split())
                if (d < lo and nw > words) or (d > hi and 0 < nw < words): new = t
        except Exception as e: print('length fix retry', str(e)[:150])
        if not new: continue
        j['narration'] = new; audio = voice_mp3(new, voice, out)
    d = dur(audio)
    if d > hi:  # still too long: small speed-up, at most 15 %
        f = min(1.15, d / (hi - 1)); audio = atempo(audio, f); print('voice sped up x%.2f -> %.1fs' % (f, dur(audio)))
    if dur(audio) > hi + 2 and j.get('_own'):  # creator story far too long: keep whole sentences that fit
        sents = re.split(r'(?<=[.!?\u0964])\s+', j['narration']); keep = max(1, int(len(sents) * (hi - 5) / dur(audio)))
        j['narration'] = ' '.join(sents[:keep]); audio = voice_mp3(j['narration'], voice, out)
    print('final voice length %.1fs (Short needs %d-%ds)' % (dur(audio), lo, hi))
    return audio

def hf_clip(img, motion, i):
    """Real AI animation (free HF ZeroGPU, Wan 2.2 image->video). Needs HF_TOKEN for daily free GPU quota."""
    import base64
    sp = os.environ.get('HF_SPACE', 'zerogpu-aoti/wan2-2-fp8da-aoti-faster')
    base = 'https://' + re.sub(r'[/._]', '-', sp.lower()) + '.hf.space/gradio_api'
    h = {'Content-Type': 'application/json', 'User-Agent': 'sai-agent'}
    tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', ''))
    if tok: h['Authorization'] = 'Bearer ' + tok
    b64 = 'data:image/jpeg;base64,' + base64.b64encode(open(img, 'rb').read()).decode()
    body = json.dumps({'data': [{'url': b64, 'meta': {'_type': 'gradio.FileData'}}, motion + ', smooth natural cinematic motion, animated film', 6, '', 3.5, 1, 1, 42, True]}).encode()
    eid = json.loads(get(base + '/call/generate_video', body, h))['event_id']
    txt = get(base + '/call/generate_video/' + eid, None, h, timeout=400)
    ev = re.findall(r'event: (\w+)\ndata: (.*)', txt)
    if not ev or ev[-1][0] != 'complete': raise RuntimeError('HF: ' + (ev[-1][1][:120] if ev else txt[:120]))
    d = json.loads(ev[-1][1]); v = d[0].get('video', d[0]) if isinstance(d[0], dict) else d[0]
    u = v.get('url') or (base + '/file=' + v['path'])
    f = '/tmp/clip%d.mp4' % i; open(f, 'wb').write(get(u, None, {'User-Agent': 'sai-agent', **({'Authorization': h['Authorization']} if tok else {})}, 300, raw=True))
    return f

def lipsync(seg, audio, start, i):
    """Free lip-sync (LatentSync, Apache-2.0, on Hugging Face free GPU): mouth of the character in the first ~8 s of a scene follows the voice.
    Uses the same daily free GPU as animation; on any failure the scene stays as it was."""
    try:
        sp = os.environ.get('LIPSYNC_SPACE', 'fffiloni/LatentSync')
        base = 'https://' + re.sub(r'[/._]', '-', sp.lower()) + '.hf.space/gradio_api'
        tok = re.sub(r'[^\x21-\x7e]', '', os.environ.get('HF_TOKEN', '')); auth = {'Authorization': 'Bearer ' + tok} if tok else {}
        L = min(dur(seg), 8.0)
        subprocess.run(['ffmpeg', '-y', '-i', seg, '-t', '%.2f' % L, '-r', '25', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '/tmp/ls_v.mp4'], check=True, capture_output=True)
        subprocess.run(['ffmpeg', '-y', '-ss', '%.2f' % start, '-t', '%.2f' % L, '-i', audio, '-ar', '16000', '-ac', '1', '/tmp/ls_a.wav'], check=True, capture_output=True)
        up = subprocess.run(['curl', '-s', '-X', 'POST', base + '/upload', *sum([['-H', '%s: %s' % kv] for kv in auth.items()], []), '-F', 'files=@/tmp/ls_v.mp4', '-F', 'files=@/tmp/ls_a.wav'], capture_output=True, text=True, timeout=300).stdout
        pv, pa = json.loads(up)
        fd = lambda p: {'path': p, 'meta': {'_type': 'gradio.FileData'}}
        h = {'Content-Type': 'application/json', 'User-Agent': 'sai-agent', **auth}
        eid = json.loads(get(base + '/call/generate_lip_sync_video', json.dumps({'data': [fd(pv), fd(pa)]}).encode(), h))['event_id']
        txt = get(base + '/call/generate_lip_sync_video/' + eid, None, h, timeout=600)
        ev = re.findall(r'event: (\w+)\ndata: (.*)', txt)
        if not ev or ev[-1][0] != 'complete': raise RuntimeError(ev[-1][1][:120] if ev else txt[:120])
        v = json.loads(ev[-1][1])[0]; u = v.get('url') or (base + '/file=' + v['path'])
        open('/tmp/ls_out.mp4', 'wb').write(get(u, None, {'User-Agent': 'sai-agent', **auth}, 300, raw=True))
        w, hh = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', seg], capture_output=True, text=True).stdout.strip().split(',')[:2]
        fps = '30' if int(w) < int(hh) else '25'
        out = seg.replace('.mp4', '_ls.mp4')
        subprocess.run(['ffmpeg', '-y', '-i', '/tmp/ls_out.mp4', '-i', seg, '-filter_complex',
                        '[0:v]scale=%s:%s,fps=%s,setsar=1,format=yuv420p[a];[1:v]trim=start=%.2f,setpts=PTS-STARTPTS,fps=%s,setsar=1,format=yuv420p[b];[a][b]concat=n=2:v=1[v]' % (w, hh, fps, L, fps),
                        '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', out], check=True, capture_output=True)
        print('lip-sync done scene', i); return out
    except Exception as e:
        print('lip-sync skipped scene', i, str(e)[:150]); return seg

def dur(f): return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip())

def animate(imgs, audio, clips=None, out='/tmp/short.mp4'):
    """Pictures shown STILL and fully visible (fitted on a blurred copy, no zoom / pan), simple crossfades, voice on top.
    Scenes with a real AI-animated clip use the clip (fitted the same way), with optional lip-sync. 1080x1920, 30 fps, sharp encode."""
    clips = clips or {}; fade = 0.6
    if heal.KNOB.get('no_clips'): clips = {}
    if heal.KNOB.get('fewer') and len(imgs) > 8: imgs = imgs[::2]
    total = min(dur(audio) + 0.8, VID_MAX); n = len(imgs); L = (total + fade * (n - 1)) / n
    items = list(imgs); nls = 0
    for i, c in sorted(clips.items()):
        if i >= n or not c: continue
        try:
            seg = heal._clip_seg(c, '/tmp/cseg%d.mp4' % i, 1080, 1920, 30, L)
            if os.environ.get('LIPSYNC') and nls < int(os.environ.get('LIPSYNC_MAX', '2')):
                o = lipsync(seg, audio, i * (L - fade), i); nls += o != seg; seg = o
            items[i] = seg
        except Exception as e: print('clip skipped', i, str(e)[:120])
    hook = os.environ.get('HOOK_PNG', '') if out.endswith('short.mp4') and not heal.KNOB.get('no_hook') else ''
    return heal.render(items, audio, out, 1080, 1920, 30, hook=hook, fade=fade, max_total=VID_MAX, prefix='/tmp/sf')

def publish_status():
    """Made early, goes public exactly at its slot time (YouTube scheduled publish). If the slot already passed, public now."""
    st = {'privacyStatus': os.environ.get('YT_PRIVACY', 'public'), 'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': True}
    pa = os.environ.get('PUBLISH_AT', '')
    try:
        if pa and time.mktime(time.strptime(pa, '%Y-%m-%dT%H:%M:%SZ')) - time.timezone > time.time() + 900:  # YouTube needs publishAt clearly in the future
            st.update(privacyStatus='private', publishAt=pa); print('scheduled public at', pa, 'UTC')
    except Exception as e: print('publishAt skip', e)
    return st

def upload(path, j, code, tag):
    form = urllib.parse.urlencode({'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
                                   'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}).encode()
    at = token()
    tt = j.get('titles') or {}
    sx = '' if os.environ.get('LONG') else ' #Shorts'
    ep = ' | Ep %d' % (day_index() + 1) if tag in ('Ramayanam', 'Mahabharatam', 'BhagavadGita') else ''  # daily episode: 2026-12-06 = Ep 1
    def T(c): return ((re.sub(r'\s*\|?\s*(Ep|Episode)\s*\d+', '', tt.get(c) or tt.get('en') or tag).strip()[:80] + ep + sx))[:100]
    # Hashtags: up to 10 that match the topic, no generic spam tags (YouTube ignores ALL hashtags if a video has more than 60; first 3 show above the title)
    lang = {'te': 'telugu', 'hi': 'hindi', 'ta': 'tamil', 'kn': 'kannada', 'ml': 'malayalam', 'en': 'english'}.get(code, 'telugu')
    base = ['Shorts'] if sx else []
    base += [lang, lang + 'stories', lang + 'news' if 'news' in tag.lower() else lang + 'story', 'India']
    hs, seen = [], set()
    for h in [re.sub(r'\W', '', x) for x in (j.get('hashtags') or []) + tag.split() + base]:
        if h and h.lower() not in seen and len(hs) < 10: seen.add(h.lower()); hs.append(h)
    cr = j.get('credits') or []
    own = ('Based on live news reports (%s). Voice made with AI tools; photos of real people are real photos (credits below), never AI-made.' % ', '.join((j.get('sources') or [])[:4] or ['Google News'])) if j.get('trend') else 'Story, voice and pictures are my own, made with AI tools.'
    mus = j.get('music') or heal.MUSIC.get('credit', '')  # CC0 needs no credit, we still name the artist
    desc = (j.get('description') or '') + '\n\n' + '\n'.join(tt.get(c, '') for c, _ in LOC if tt.get(c)) + '\n\n' + own + ('\n\nPhoto credits:\n' + '\n'.join('- ' + c for c in cr[:8]) if cr else '') + ('\n\n' + mus if mus else '') + '\n\n' + ' '.join('#' + h for h in hs)
    tags, n = [], 0  # tags box: max 500 characters
    for t in (j.get('tags') or []) + tag.split() + hs:
        t = str(t).strip().lstrip('#')
        if t and t.lower() not in [x.lower() for x in tags] and n + len(t) + 3 < 480: tags.append(t); n += len(t) + 3
    meta = {'snippet': {'title': T(code), 'description': desc[:4900], 'tags': tags,
                        'categoryId': '27', 'defaultLanguage': code, 'defaultAudioLanguage': code},
            'status': publish_status(),
            'localizations': {c: {'title': T(c), 'description': desc[:4900]} for c, _ in LOC if tt.get(c)}}
    vid = open(path, 'rb').read()
    req = urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status,localizations', data=json.dumps(meta).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(vid))})
    loc = urllib.request.urlopen(req, timeout=60).headers['Location']
    with urllib.request.urlopen(urllib.request.Request(loc, data=vid, method='PUT', headers={'Authorization': 'Bearer ' + at, 'Content-Type': 'video/mp4'}), timeout=600) as r:
        vid_id = json.loads(r.read())['id']
    try:  # full script, so the app can open it when the video is tapped
        txt = j.get('narration') or '\n\n'.join(x.get('text', '') for x in j.get('sections') or [])
        json.dump({'vid': vid_id, 'url': 'https://youtu.be/' + vid_id, 'title': T(code), 'lang': code, 'tag': tag, 'script': txt,
                   'story': os.environ.get('STORY_ID', ''), 'topic': (j.get('trend') or {}).get('title', ''), 'credits': j.get('credits') or [], 'time': time.strftime('%Y-%m-%d %H:%M', time.gmtime(time.time() + 19800))},
                  open('/tmp/script.json', 'w'), ensure_ascii=False)
    except Exception as e: print('script save skipped', e)
    return vid_id

def story():
    # the creator's own story / idea written in the Sai Agent app (stories/<id>.json on the state branch)
    f = os.environ.get('STORY_FILE')
    return json.load(open(f)) if f and os.path.exists(f) else None

def story_short(st, lang):
    text = re.sub(r'\s+', ' ', st.get('text', '')).strip(); words = text.split()
    if st.get('mode') == 'idea' or len(words) < 40:
        return script("The creator's own story idea (title: %s): %s. Turn this idea into a short spoken story. Keep the creator's idea, characters, place and ending exactly; do not change the story." % (st.get('title', ''), text), lang)
    if len(words) > 420:  # Shorts max ~3 min (fit_length trims more after voicing if needed)
        cut = ' '.join(words[:420]); m = re.search(r'^(.*[.!?\u0964])', cut, re.S); text = m.group(1) if m else cut
    p = ("This is the creator's own story, read exactly as the narration of a YouTube Short in %s:\n<<<%s>>>\nCreator title: %s\nReply ONLY JSON: {\"scenes\": [\"12 vivid English image prompts in story order, cinematic 3D animated movie style, each one moment of THIS story with a clear action, no text\"],"
         " \"motions\": [\"4 short English motion prompts, one per scene\"], \"hook\": \"2-4 BIG English words that make people stop scrolling\", \"titles\": {%s}, \"description\": \"3-4 lines in English, first person as the creator (I wrote this story...), no clickbait\","
         " \"tags\": [\"25 YouTube tags that match this story, English and %s\"], \"hashtags\": [\"8 hashtags without # that match this story\"]}" %
         (lang, text, st.get('title', ''), ', '.join('"%s": "the creator title in %s"' % (c, l) for c, l in LOC), lang))
    for _ in range(3):
        try:
            j = json.loads(re.search(r'\{.*\}', llm(p), re.S).group(0))
            if j.get('scenes'): j['narration'] = text; j['_own'] = text; return j
        except Exception as e: print('story meta retry', e)
    raise RuntimeError('story script failed')

def token():
    form = urllib.parse.urlencode({'client_id': os.environ['YT_CLIENT_ID'].strip(), 'client_secret': os.environ['YT_CLIENT_SECRET'].strip(),
                                   'refresh_token': os.environ['YT_REFRESH_TOKEN'].strip(), 'grant_type': 'refresh_token'}).encode()
    try: return heal.retry(lambda: json.loads(get('https://oauth2.googleapis.com/token', form))['access_token'], 3, what='youtube login')
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read() or b'{}')
        except Exception: err = {}
        heal.reason('auth', 'YouTube login failed: %s %s - refresh token expired or revoked: make a new YT_REFRESH_TOKEN (and publish the Google OAuth app so tokens stop expiring every 7 days)' % (err.get('error'), err.get('error_description', '')))
        raise SystemExit('YouTube login failed: %s %s' % (err.get('error'), err.get('error_description', '')))

def srt_time(t): return '%02d:%02d:%02d,%03d' % (t // 3600, t % 3600 // 60, int(t % 60), int(t * 1000) % 1000)

def captions(vid, text, total, src_lang, targets):
    """Subtitles in other languages, so each viewer can watch in the language they pick (free YouTube API)."""
    parts = [p.strip() for p in re.split(r'(?<=[.!?\u0964])\s+', text) if p.strip()]
    if not parts: return
    w = [max(len(p), 1) for p in parts]; s = sum(w); times = []; t = 0.0
    for x in w: d = total * x / s; times.append((t, t + d)); t += d
    at = token()
    def tr_chunk(ch, lname):
        for _ in range(3):
            try:
                out = llm('Translate each numbered line from %s to %s. Reply ONLY the same numbered lines (%d lines, format "N. text"), nothing else.\n%s' % (src_lang, lname, len(ch), '\n'.join('%d. %s' % (i + 1, p) for i, p in enumerate(ch))))
                got = {int(m.group(1)): m.group(2).strip() for m in re.finditer(r'^\s*(\d+)[.)]\s*(.+)$', out or '', re.M)}
                if len(got) >= len(ch) * 0.8: return [got.get(i + 1, ch[i]) for i in range(len(ch))]
            except Exception as e: print('caption translate retry', str(e)[:100])
        return None
    for code, lname in targets:
        if True:
            tr = []
            for k in range(0, len(parts), 15):
                c = tr_chunk(parts[k:k + 15], lname)
                if c is None: tr = None; break
                tr += c
        if not tr: print('caption skipped', code); continue
        srt = '\n'.join('%d\n%s --> %s\n%s\n' % (i + 1, srt_time(a), srt_time(b), str(x).strip()) for i, ((a, b), x) in enumerate(zip(times, tr)))
        meta = json.dumps({'snippet': {'videoId': vid, 'language': code, 'name': lname, 'isDraft': False}})
        bd = 'saiagent' + str(random.randint(10**8, 10**9))
        body = ('--%s\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n%s\r\n--%s\r\nContent-Type: application/octet-stream\r\n\r\n' % (bd, meta, bd)).encode() + srt.encode('utf-8') + ('\r\n--%s--' % bd).encode()
        try:
            get('https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart', body, {'Authorization': 'Bearer ' + at, 'Content-Type': 'multipart/related; boundary=' + bd}); print('subtitles', lname)
        except Exception as e: print('subtitle upload fail', code, getattr(e, 'read', lambda: b'')()[:200] or e)

if __name__ == '__main__':
    if os.environ.get('FILM') == 'pending':  # due.py: a finished video waited for the YouTube daily limit -> upload it now
        import pending; raise SystemExit(pending.main())
    import brain  # agent loop: every big step tries smart alternatives (LLM picks the next one) until one works
    token(); print('youtube login ok')  # fail fast before making the video
    slot, code, lang, voice, subj, tag = plan()
    print('slot', slot, lang, '|', subj)
    j = brain.run('script', lambda s: script(subj, lang)); print('narration:', j['narration'][:200])
    audio = brain.run('voice', lambda s: fit_length(j, voice, lang))  # 2:00 - 2:50
    need = need_imgs(audio); print('pictures needed:', need)
    tp = j.get('trend'); people = bool(tp and tp.get('person'))

    def card_imgs(n):
        cards = [c for c in (j.get('cards') or []) if c] or [(tp or {}).get('title') or str(tag)]
        cards += [x['title'] for x in (tp or {}).get('news', []) if x.get('title')][:6]
        cards += [str(x)[:90] for x in (j.get('scenes') or [])] if not tp else []
        return [heal.text_card([cards[k % len(cards)]], '/tmp/card%d.jpg' % k, 1080, 1920, code, k) for k in range(max(4, min(n, 12)))]

    def make_imgs(s):
        heal.CREDITS.clear()
        if tp:  # real people = their ORIGINAL photos only (Wikimedia, credited); AI pictures only for non-person scenes
            w = tp.get('wiki') or {}
            imgs = heal.real_photos(w.get('title') or tp['title'], min(8, need), 1080, 1920, '/tmp/real', w.get('image'),
                                    [(n.get('picture'), n.get('source')) for n in tp.get('news', []) if n.get('picture')] + ([(tp.get('picture'), tp.get('picture_source'))] if tp.get('picture') else []))
            if not tp.get('person'):
                imgs += pictures(lambda p, k: image(p + ', no people, no faces', 10 + k), expand(j.get('scenes', []), need - len(imgs)), need - len(imgs), 0)
            cards = [c for c in (j.get('cards') or []) if c] or [tp['title']]
            cards += [n['title'] for n in tp.get('news', []) if n.get('title')][:6]
            for k in range(max(0, min(need - len(imgs), len(cards), 12))): imgs.append(heal.text_card([cards[k]], '/tmp/card%d.jpg' % k, 1080, 1920, code, k))
            j['credits'] = list(heal.CREDITS)
        else:
            imgs = pictures(lambda p, k: image(p, k), expand(j['scenes'], need), need)
        if len(imgs) < 4: raise RuntimeError('images failed: only %d pictures' % len(imgs))
        return imgs

    def reuse():
        fs = brain.cached_pictures(people)
        if len(fs) < 4: raise RuntimeError('only %d cached pictures' % len(fs))
        return fs
    imgs = brain.run('images', make_imgs, people=people, alt={'reuse-cached': reuse, 'text-cards': lambda: card_imgs(need)})
    if tp: j['credits'] = list(heal.CREDITS)
    imgs = fill(imgs, need)
    mot = j.get('motions') or []
    ANIM = slot in (0, 4, 5)
    if ANIM: os.environ['LIPSYNC'] = '1'  # full animation only for Ramayanam, Mahabharatam, Gita (free GPU is limited); news/facts = still pictures

    def make_clips(s):
        clips = {}
        for i, f in enumerate(imgs[:4] if ANIM and not tp else []):  # real animation (first scenes) while free GPU quota lasts
            try: clips[i] = hf_clip(f, (mot[i] if i < len(mot) else j['scenes'][i % len(j['scenes'])]) + ', characters move naturally: walking, talking with lip movement, gestures, as the scene needs', i); print('animated scene', i)
            except Exception as e: print('animation skipped', i, e); break
        return clips
    clips = brain.run('animation', make_clips, optional=True) or {}
    try:  # big hook text on the first 2.5 seconds (Shorts feed shows the first frame)
        from thumb import make_hook_png
        os.environ['HOOK_PNG'] = make_hook_png(j.get('hook') or str(tag), re.sub(r'\s*#\w+', '', (j.get('titles') or {}).get(code, '')), code)
    except Exception as e: print('hook text skipped', e)

    def make_video(s):
        if s == 'simple-slideshow': path = heal.slideshow(imgs, audio, '/tmp/short.mp4', 1080, 1920, 30, VID_MAX)
        else: path = heal.video(lambda: animate(imgs, audio, clips), imgs, audio, '/tmp/short.mp4', 1080, 1920, 30, VID_MAX)
        print('video', dur(path), 's,', len(imgs), 'pictures,', len(clips), 'animated scenes')
        return heal.ensure_video(path, imgs, audio, 1080, 1920, 30, (tp or {}).get('title', ''), j.get('cards') or [], code, people,
                                 min_dur=SHORT_MIN, max_dur=VID_MAX + 3)  # never upload a black / too short / too long Short
    path = brain.run('render', make_video)
    path = heal.add_music(path, 'calm' if (slot in (0, 4, 5) or story()) else 'light', day_index() + slot)  # soft CC0 bed, ducked under the voice
    j['music'] = heal.MUSIC.get('credit', '')
    if os.environ.get('NO_UPLOAD'): raise SystemExit(0)
    vid = brain.run('upload', lambda s: heal.upload(upload, path, j, code, tag)); print('uploaded: https://youtube.com/shorts/' + vid)
    captions(vid, j['narration'], dur(audio), lang, [('en', 'English')] if code != 'en' else [('hi', 'Hindi')])  # 1 extra language per Short (free API daily limit)
