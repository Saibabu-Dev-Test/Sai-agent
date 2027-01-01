"""Sai Agent TECH channel - daily Telugu tech news Shorts + one long roundup (all free).
08:00 Mobiles Short (Godavari) | 12:00 AI Short (Hyderabad) | 16:00 Cars/EV Short (Godavari) | 19:00 Tech-for-humans Short (Hyderabad,
rotates a-e: human-helping tech / miracle science / fitness & nutrition / remedies vs science / health tips for girls & boys) | 21:00 long roundup.
News: free RSS only (topics.py). FACTS ONLY from the fetched source text: any sentence with a number / price / spec / date / ancient-text name
the source lacks is deleted. Visuals: real copyright-free video clips (Pexels -> Pixabay -> Wikimedia Commons CC0/PD/CC BY), normal speed,
the WHOLE clip fitted inside the frame (never cropped, upscaled at most 1.5x) on plain black bars, plus 1-2 real still photos per story (Pexels -> Pixabay -> Commons; real people = Commons only, credited) held static 4 s,
fitted whole inside the frame on plain black bars (no crop, no blur); hard cuts, NO zoom / pan / Ken Burns, English product label per segment. Voice: per-sentence edge-tts te-IN, voiced per
segment; a Short is expanded until it is >= 120 s and never uploaded under 120 s.
  python tech.py short [--slot N] [--sub a-e] [--dialect hyderabad|godavari] [--no-upload] [--out file]
  python tech.py long  [--no-upload]
  python tech.py --selftest   (no network)"""
import os, re, sys, json, time, math, random, shutil, subprocess, html, urllib.parse, email.utils, datetime as dt
import xml.etree.ElementTree as ET
import heal
from topics import (TECH_ROTATION, FEEDS, GN, TOPICS, HUMANS, SEEDS, HUMAN_CLIPS, SLOTS, DIALECTS, TECH_KW, SKIP_KW, SAFE_REMEDIES,
                    DISCLAIMER_TE, SEVERE_TE, PREG_TE, DISCLAIMER_EN)

MOZ = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}
SHORT_MIN, SHORT_MAX, SHORT_GOAL = 120.0, 172.0, 140.0
LONG_MIN = 240.0
GAP = 0.45  # pause between segments
VOICES = {'godavari': 'te-IN-ShrutiNeural', 'hyderabad': 'te-IN-ShrutiNeural'}  # both: kid voice is made from Shruti (see KID_PITCH)
KID_PITCH = float(os.environ.get('KID_PITCH', '1.24'))  # user 2027-01-02: voice must sound like an 8-year-old kid explaining; 1.0 = off
def _lst(x):
    if not x: return []
    if isinstance(x, str): return [y.strip() for y in re.split(r'[,#\n]+', x) if y.strip()]
    return [str(y) for y in x if y]
USED_NEW = '/tmp/news_used_new.json'
SCRIPT_TXT = '/tmp/tech_script.txt'

def say(*a): print('[tech]', *a, flush=True)

def day_index():
    td = os.environ.get('TARGET_DAY', '').strip()
    base = time.mktime(time.strptime('2026-12-09', '%Y-%m-%d'))  # day 0 of the tech channel
    if re.match(r'\d{4}-\d{2}-\d{2}$', td): return int(round((time.mktime(time.strptime(td, '%Y-%m-%d')) - base) / 86400))
    return int((time.time() + 19800 - (base - time.timezone)) // 86400)

# ---------------- news (free RSS) ----------------
def strip_html(s):
    s = re.sub(r'(?is)<(script|style|figure|figcaption|noscript)[^>]*>.*?</\1>', ' ', s or '')
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()

def _t(el, *names):
    for c in el:
        if c.tag.split('}')[-1] in names:
            if c.tag.split('}')[-1] == 'link' and c.get('href'): return c.get('href')
            if (c.text or '').strip(): return c.text.strip()
    return ''

def _ts(s):
    if not s: return 0
    try: return email.utils.parsedate_to_datetime(s).timestamp()
    except Exception: pass
    try: return dt.datetime.fromisoformat(s.strip().replace('Z', '+00:00')).timestamp()
    except Exception: return 0

def parse_feed(xml, src):
    """RSS 2.0 and Atom -> [{title, link, text, ts, source}] (text = longest of description / content)."""
    try: root = ET.fromstring(xml.encode('utf-8') if isinstance(xml, str) else xml)
    except Exception as e: say('feed parse fail', src, str(e)[:80]); return []
    out = []
    for it in [x for x in root.iter() if x.tag.split('}')[-1] in ('item', 'entry')]:
        title = strip_html(_t(it, 'title')); link = _t(it, 'link') or _t(it, 'guid', 'id')
        texts = [strip_html(c.text or '') for c in it if c.tag.split('}')[-1] in ('description', 'encoded', 'content', 'summary')]
        source = _t(it, 'source') or src
        if src.startswith('gn'):  # Google News: "Headline - Publisher"
            m = re.match(r'(.*)\s+-\s+([^-]{2,60})$', title)
            if m: title, source = m.group(1).strip(), m.group(2).strip()
            texts = [title]
        if not title or not link: continue
        out.append({'title': title, 'link': link.strip(), 'text': max(texts or [''], key=len)[:6000], 'ts': _ts(_t(it, 'pubDate', 'published', 'updated', 'date')),
                    'source': NAMES.get(src, source)})
    return out

NAMES = {'verge': 'The Verge', 'verge-ai': 'The Verge', 'verge-tech': 'The Verge', 'verge-transport': 'The Verge', 'engadget': 'Engadget',
         'gadgets360': 'Gadgets 360', 'androidauthority': 'Android Authority', '9to5google': '9to5Google', '9to5mac': '9to5Mac', 'gizmochina': 'Gizmochina',
         'ars-gadgets': 'Ars Technica', 'electrek': 'Electrek', 'rushlane': 'RushLane', 'motorbeam': 'MotorBeam', 'techcrunch': 'TechCrunch',
         '91mobiles': '91mobiles', 'venturebeat': 'VentureBeat', 'gsmarena': 'GSMArena', 'sd-health': 'ScienceDaily', 'sd-science': 'ScienceDaily',
         'sd-fitness': 'ScienceDaily', 'sd-nutrition': 'ScienceDaily', 'medicalxpress': 'Medical Xpress', 'who': 'WHO'}

_FEED_CACHE = {}
def feed(name_or_url, src=None):
    url = FEEDS.get(name_or_url, name_or_url); src = src or name_or_url
    if url in _FEED_CACHE: return _FEED_CACHE[url]
    try: items = parse_feed(heal.http(url, headers=MOZ, timeout=25), src)
    except Exception as e: say('feed skip', src, heal.short_err(e)[:100]); items = []
    _FEED_CACHE[url] = items; return items

def gnews(q, days=2):
    return feed(GN + urllib.parse.quote('%s when:%dd' % (q, days)), 'gn:' + q)

def page_text(url, cap=5000):
    """Article / guide page body text (paragraphs + list items), for facts only."""
    try: h = heal.http(url, headers=MOZ, timeout=25)
    except Exception as e: say('page skip', url[:80], heal.short_err(e)[:80]); return ''
    h = re.sub(r'(?is)<(script|style|nav|footer|header|aside|form|noscript)[^>]*>.*?</\1>', ' ', h)
    parts = [strip_html(x) for x in re.findall(r'(?is)<(?:p|li|h2|h3)[^>]*>(.*?)</(?:p|li|h2|h3)>', h)]
    parts = [p for p in parts if len(p) > 25 and not re.search(r'cookie|subscribe|newsletter|sign up|javascript|all rights reserved', p, re.I)]
    return ' '.join(dict.fromkeys(parts))[:cap]

def norm_key(t): return ' '.join(re.findall(r'[a-z0-9]{3,}', (t or '').lower())[:8])

def load_used():
    f = os.environ.get('NEWS_USED_FILE')
    try:
        if f and os.path.exists(f): data = json.load(open(f))
        else: data = json.loads(subprocess.run(['git', 'show', 'origin/state:news_used.json'], capture_output=True, text=True, timeout=60).stdout or '[]')
    except Exception: data = []
    return {x.get('link') for x in data if isinstance(x, dict)} | {x.get('key') for x in data if isinstance(x, dict)}

def is_tech(text): return bool(re.search(TECH_KW, text or '', re.I))

def gather(feeds, queries, kw, used, hours=36, max_days=None, need=3, title_only=False):
    """Fresh items matching kw from the feeds + Google News searches; newest and richest first; deduped against used + each other."""
    now = time.time(); seen = set(); out = []; sims = []
    pool = []
    for f in feeds: pool += feed(f)
    for q in queries: pool += gnews(q, max(2, int(math.ceil(hours / 24))))
    for windows in ([hours] + ([max_days * 24] if max_days else [])):
        for it in pool:
            k = norm_key(it['title'])
            if it['link'] in used or k in used or k in seen or it['link'] in seen: continue
            if it['ts'] and now - it['ts'] > windows * 3600: continue
            blob = it['title'] + ('' if title_only else ' ' + it['text'][:600])
            if not re.search(kw, blob, re.I) or re.search(SKIP_KW, it['title'], re.I): continue
            ws = set(re.findall(r'[a-z0-9]{3,}', it['title'].lower()))
            if any(len(ws & o) / max(1, min(len(ws), len(o))) >= 0.5 for o in sims): continue  # same story from another outlet
            seen.add(k); seen.add(it['link']); out.append(it); sims.append(ws)
        if len(out) >= need: break
        if max_days and windows == hours and queries:  # nothing fresh enough: widen Google News too
            for q in queries: pool += gnews(q, max_days)
    out.sort(key=lambda x: (-min(len(x['text']), 1500) // 300, -x['ts']))
    return out

def original_article(title):
    """Google News links cannot be opened directly: find the same story's real article URL in Bing News RSS (free) by title overlap."""
    try: items = parse_feed(heal.http('https://www.bing.com/news/search?format=rss&q=' + urllib.parse.quote(title[:150]), headers=MOZ, timeout=25), 'bing')
    except Exception as e: say('bing rss fail', heal.short_err(e)[:80]); return None
    want = set(re.findall(r'[a-z0-9]{3,}', title.lower()))
    best = None
    for x in items:
        got = set(re.findall(r'[a-z0-9]{3,}', x['title'].lower())); ov = len(want & got) / max(1, len(want))
        u = urllib.parse.parse_qs(urllib.parse.urlparse(html.unescape(x['link'])).query).get('url', [x['link']])[0]
        if ov >= 0.6 and (not best or ov > best[0]): best = (ov, u)
    return best[1] if best else None

SITES = {'timesofindia.indiatimes.com': 'Times of India', 'ndtv.com': 'NDTV', 'thehindu.com': 'The Hindu', 'hindustantimes.com': 'Hindustan Times',
         'indianexpress.com': 'Indian Express', 'livemint.com': 'Mint', 'economictimes.indiatimes.com': 'Economic Times', 'reuters.com': 'Reuters', 'bbc.com': 'BBC',
         'wired.com': 'Wired', 'cnbc.com': 'CNBC', 'msn.com': 'MSN', 'theverge.com': 'The Verge', 'engadget.com': 'Engadget'}

def site_name(u):
    d = re.sub(r'^www\.', '', urllib.parse.urlparse(u).netloc.lower())
    return next((v for k, v in SITES.items() if d == k or d.endswith('.' + k)), d)

def enrich(it):
    """Make sure an item carries real source text: feed text, else the article page. Google News items: the original article is found
    via Bing News RSS and read; if it cannot be read, only the headline is a fact."""
    if len(it.get('text', '')) < 500 and 'news.google.com' in it['link']:
        u = original_article(it['title'])
        if u:
            t = page_text(u)
            if len(t) > 400:
                it['gn_link'] = it['link']; it['link'] = u; it['text'] = t; it['source'] = site_name(u)
                say('original article found for', it['title'][:60], '->', u[:90])
    if len(it.get('text', '')) < 500 and 'news.google.com' not in it['link']:
        t = page_text(it['link'])
        if len(t) > len(it.get('text', '')): it['text'] = t
    it['text'] = (it['title'] + '. ' + it.get('text', ''))[:5000]
    return it

# ---------------- reliable health / ancient sources ----------------
def wiki(title, focus=None, cap=4000):
    try:
        j = json.loads(heal.http('https://en.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&redirects=1&format=json&titles=' + urllib.parse.quote(title), timeout=30))
        p = next(iter(j['query']['pages'].values())); t = p.get('extract') or ''
    except Exception as e: say('wiki fail', title, heal.short_err(e)[:80]); return None
    if focus:  # paragraphs about traditional / ancient use first
        paras = [x for x in t.split('\n') if x.strip()]
        hit = [x for x in paras if re.search(focus, x, re.I)]
        t = '\n'.join(paras[:2] + hit)
    if len(t) < 200: return None
    return {'title': p.get('title', title), 'link': 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(p.get('title', title).replace(' ', '_')),
            'text': t[:cap], 'source': 'Wikipedia', 'ts': time.time()}

def pubmed(term, n=1):
    """Real PubMed studies (NCBI E-utilities, free, no key): title + abstract + link."""
    out = []
    try:
        ids = json.loads(heal.http('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&sort=relevance&retmax=%d&term=%s' %
                                   (n + 2, urllib.parse.quote(term + ' AND hasabstract')), timeout=30))['esearchresult']['idlist']
    except Exception as e: say('pubmed search fail', heal.short_err(e)[:80]); return out
    for pid in ids:
        if len(out) >= n: break
        try:
            t = heal.http('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&rettype=abstract&retmode=text&id=' + pid, timeout=30)
            t = re.sub(r'\s+', ' ', t).strip()
            if len(t) < 400: continue
            title = re.split(r'(?<=\.)\s', re.sub(r'^\d+\.\s*', '', t).split('. ', 1)[1] if '. ' in t else t)[0][:200]
            out.append({'title': title, 'link': 'https://pubmed.ncbi.nlm.nih.gov/%s/' % pid, 'text': t[:4500], 'source': 'PubMed (NIH)', 'ts': time.time()})
            time.sleep(0.4)
        except Exception as e: say('pubmed fetch fail', pid, heal.short_err(e)[:80])
    return out

# ---------------- script ----------------
STYLE = ('Write in Telugu script, simple spoken Telugu like a friend explaining over chai. Short sentences (5-12 words), one idea per sentence. '
         'Common English words people say in Telugu (phone, battery, camera, AI, app, charging, update, study) can stay, written in Telugu script. '
         'No bookish words, no lists, no headings, no emojis, no brackets, no stage directions. Must sound like a real person, not an AI. ')
FACTS = ('FACTS RULE (very strict): use ONLY facts written in the SOURCE TEXT. Do not add any number, price, spec, date, name, place, quote or claim that is not in it. '
         'Write every number with digits exactly as in the source (e.g. 5000 mAh, 2026, 12 GB). If the source says it is in trials, testing, a prototype, '
         'not yet available, or only in some countries, say that clearly. If something is not clear in the source, do not guess. ')
SAFE = ('HEALTH SAFETY (YouTube medical policy): never say "zero side effects", "100%%", "cure" or "cures all"; say "help chestundi" / "relief istundi" only '
        'as far as the source shows. Never tell people to stop or change medicine, never give medicine or supplement doses (no mg, no capsules). '
        'Say clearly what is proven and what is not proven. ')

def dialect_rules(d): return DIALECTS[d]['how'] + STYLE

def _source_block(it): return 'SOURCE (%s, %s):\n<<<%s>>>' % (it['source'], it['link'], it['text'][:4500])

ROLE = {
    'news': 'Explain this ONE news item: what it is, its key features, and the real benefits for normal people (only those the source states). '
            'Mention the source name once (e.g. "%s report prakaram").',
    'ancient': 'This is the TRADITION part about %s. Say what ancient texts / Ayurveda / Siddha / grandmother remedies say ONLY where the source says it; '
               'say "puratana granthallo ila rasaru" only if the source names an ancient text, and name the text (and chapter) only if the source gives it. '
               'If the source describes how it is traditionally prepared or used, explain those steps one by one exactly as the source says (ingredients, how it is made, how it is used) '
               'but WITHOUT any amounts or doses. If the source gives no preparation, do not invent one. Then say clearly this is tradition, and science is checked next. '
               'Only common kitchen / household remedies; nothing for serious diseases (cancer, diabetes, heart).',
    'study': 'This is the SCIENCE part: explain what this real study (PubMed) found, in simple words, e.g. "oka study lo ... relief ichindi". Say the kind of study and its limits '
             'if the abstract says them (small, more research needed). If it shows no clear benefit, say "idi tradition, science inka prove cheyyaledu". No doses.',
    'guide': 'Explain this health guidance for young people simply and respectfully (general audience, non-sexual): what it is, what helps, and when to see a doctor, '
             'only from the source.',
    'pregnancy': 'Explain this pregnancy comfort guidance ONLY with the general comfort measures the source gives (rest, posture, gentle approved exercise, hydration, '
                 'small meals, warm (not hot) compress). NEVER mention herbs, ayurveda, ancient remedies, supplements or medicines. Tell viewers to consult their gynecologist, '
                 'and list the red-flag symptoms from the source for which they must see a doctor immediately.',
}

def seg_prompt(it, dialect, words, role='news', topic=''):
    r = ROLE[role] % (it['source'],) if role == 'news' else ROLE[role] % (it.get('label') or topic,) if role == 'ancient' else ROLE[role]
    return ('You write one part of a Telugu YouTube video (%s).\n%s\n%s\n%s%s%s\nAbout %d words.\n'
            'Reply ONLY JSON: {"label": "English name of the product / tech / topic as in the source, max 4 words", '
            '"visual": "3 different English stock-video search terms (1-3 words each, generic scenes, no brand names, no logos), comma separated", '
            '"people": "full names of real, named people this story is about (as written in the source), comma separated, or empty", '
            '"text": "the spoken narration"}\nThis is a MIDDLE part: no greeting, no opening question hook, no like/subscribe line (the intro and the ending are separate). '
            'Use 3-5 of the dialect words above naturally in this part.\n'
            'FULL INFORMATION: cover every useful fact the source gives about this story - what it is, who made it / who is involved, where, how it works in simple words, '
            'key features or results, price/launch/availability (only if in the source), and why it matters to a normal Telugu viewer. Do not skip facts the source has; '
            'never add facts it does not have.' %
            (topic, _source_block(it), r, dialect_rules(dialect), FACTS, SAFE if it.get('health') else '', words))

NUM_RE = r'\d+(?:[.,]\d+)*'
TE_MONTHS = {'జనవరి': 'jan', 'ఫిబ్రవరి': 'feb', 'మార్చి': 'mar', 'ఏప్రిల్': 'apr', 'జూన్': 'jun', 'జూలై': 'jul', 'ఆగస్టు': 'aug', 'సెప్టెంబర్': 'sep',
             'అక్టోబర్': 'oct', 'నవంబర్': 'nov', 'డిసెంబర్': 'dec'}
BIG_WORDS = r'లక్ష(?:ల|\s|$|\.)|కోటి|కోట్ల|వేల(?:\s|$|\.)|వెయ్యి|శాతం|million|billion|crore|lakh|percent'  # not లక్ష్యం (goal)
ANCIENT = {'చరక': 'charaka', 'సుశ్రుత': 'sushruta', 'అష్టాంగ': 'ashtanga', 'సిద్ధ': 'siddha', 'ఆయుర్వేద': 'ayurved', 'పతంజలి': 'patanjali',
           'Charaka': 'charaka', 'Sushruta': 'sushruta', 'Ashtanga': 'ashtanga', 'Siddha': 'siddha', 'Ayurved': 'ayurved'}
BANNED = (r'zero side|no side effect|100\s*%|\bcures?\b|cure all|క్యూర్|నయం అవుతుంది|పూర్తిగా నయం|పూర్తిగా తగ్గిపోతుంది|సైడ్ ఎఫెక్ట్స్ (?:ఉండవు|లేవు|ఏమీ)|'
          r'మందులు? (?:ఆపే|మానే|ఆపండి|మానండి)|stop (?:your )?medic|ఎలాంటి ప్రమాదం లేదు|')
DOSE = r'\bmg\b|milligram|మిల్లీగ్రా|ఎంజీ|గ్రాము|గ్రాముల|capsule|క్యాప్సూల్|టాబ్లెట్|\bdose|డోస్|డోసు'
PREG_BAN = r'అల్లం|పసుపు|జీలకర్ర|వాము|మెంతి|తేనె|తులసి|అశ్వగంధ|త్రిఫల|ఆయుర్వేద|మూలిక|హెర్బ్|సప్లిమెంట్|ginger|turmeric|herb|ayurved|supplement|మందు'

def sentences(t): return [s.strip() for s in re.split(r'(?<=[.!?\u0964])\s+|\n+', t or '') if s.strip()]

TE_UNITS = {'ఒకటి': 1, 'రెండు': 2, 'మూడు': 3, 'నాలుగు': 4, 'ఐదు': 5, 'ఆరు': 6, 'ఏడు': 7, 'ఎనిమిది': 8, 'తొమ్మిది': 9, 'మూడో': 3, 'నాలుగో': 4, 'ఐదో': 5,
            'ఆరో': 6, 'ఏడో': 7, 'ఎనిమిదో': 8, 'తొమ్మిదో': 9, 'రెండో': 2}
TE_TEENS = {'పది': 10, 'పదకొండు': 11, 'పన్నెండు': 12, 'పదమూడు': 13, 'పద్నాలుగు': 14, 'పదిహేను': 15, 'పదహారు': 16, 'పదిహేడు': 17, 'పద్దెనిమిది': 18, 'పందొమ్మిది': 19}
TE_TENS = {'ఇరవై': 20, 'ముప్పై': 30, 'నలభై': 40, 'యాభై': 50, 'అరవై': 60, 'డెబ్బై': 70, 'ఎనభై': 80, 'తొంభై': 90}
EN_NUMS = dict(zip('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(), range(1, 20)))
EN_NUMS.update(dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(), range(20, 100, 10))))
EN_NUMS.update(dict(zip('first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth'.split(), range(1, 13))))

def te_numbers(s):
    """Numbers written as Telugu words (10 and up: పదకొండు, ఇరవై మూడో ...) -> ints, so spelled numbers are fact-checked too."""
    out = set()
    for m in re.finditer('(%s)(?:\\s*(%s))?' % ('|'.join(TE_TENS), '|'.join(TE_UNITS)), s): out.add(TE_TENS[m.group(1)] + (TE_UNITS.get(m.group(2)) or 0))
    for w, v in TE_TEENS.items():
        if w in s and not (w == 'పది' and re.search('పది(?:హే|హా|మూ|కొ|నా)', s)): out.add(v)
    return {str(x) for x in out}

def src_numbers(src):
    n = nums(src); low = (src or '').lower()
    for w, v in EN_NUMS.items():
        if re.search(r'\b%s\b' % w, low): n.add(str(v))
    for m in re.finditer(r'\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[- ](one|two|three|four|five|six|seven|eight|nine|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)', low):
        n.add(str(EN_NUMS[m.group(1)] + EN_NUMS[m.group(2)]))
    for m in re.finditer(r'\b(\d+)(?:st|nd|rd|th)\b', low): n.add(m.group(1))
    return n

def nums(s): return {x.replace(',', '').rstrip('.') for x in re.findall(NUM_RE, s or '')}

def fact_filter(text, src, health=False, pregnancy=False):
    """Delete every sentence whose numbers / dates / big-number words / ancient-text names are not in the source, and every
    unsafe health sentence. Returns (kept text, dropped sentences)."""
    sn = src_numbers(src); low = (src or '').lower(); keep, drop = [], []
    for s in sentences(text):
        bad = ''
        miss = [n for n in nums(s) | te_numbers(s) if n not in sn and n.split('.')[0] not in sn]
        if miss: bad = 'number not in source: ' + ','.join(miss)
        elif re.search(BIG_WORDS, s, re.I) and not nums(s): bad = 'big number word without a source number'
        elif any(m in s and k not in low for m, k in TE_MONTHS.items()): bad = 'month not in source'
        elif any(m in s and k not in low for m, k in ANCIENT.items()): bad = 'ancient text not in source'
        elif re.search(r'₹|\$|రూపాయ|డాలర్', s) and not nums(s): bad = 'price without a source number'
        elif health and re.search(BANNED.rstrip('|'), s, re.I): bad = 'unsafe health claim'
        elif health and re.search(DOSE, s, re.I): bad = 'dose'
        elif pregnancy and re.search(PREG_BAN, s, re.I): bad = 'pregnancy: herb / medicine'
        (drop if bad else keep).append((s, bad) if bad else s)
    for s, why in drop: say('fact filter dropped (%s): %s' % (why, s[:90]))
    return ' '.join(keep), drop

def llm_factcheck(parts):
    """One cheap LLM pass: sentences that claim something their source does not say are removed (never more than half)."""
    if os.environ.get('NO_FACTCHECK'): return
    lines, idx = [], []
    for pi, p in enumerate(parts):
        if not p.get('src'): continue
        for si, s in enumerate(sentences(p['text'])): lines.append('[%d.%d] %s' % (pi, si, s)); idx.append((pi, si))
    if not lines: return
    srcs = '\n'.join('SOURCE %d: %s' % (pi, p['src'][:2500]) for pi, p in enumerate(parts) if p.get('src'))
    pr = ('Fact-check a Telugu narration against its sources. Narration sentences:\n%s\n\n%s\n\nList the ids of sentences that state a fact, number, feature, date '
          'or claim that their own SOURCE (same first number) does NOT support. Opinions, greetings, questions and simple explanations are fine. '
          'Reply ONLY JSON: {"unsupported": ["0.3", ...]}' % ('\n'.join(lines), srcs))
    try: bad = set(str(x) for x in heal.text_json(pr).get('unsupported') or [])
    except Exception as e: say('llm fact-check skipped', str(e)[:100]); return
    if not bad or len(bad) > len(lines) / 2: say('llm fact-check: %d flagged (%s)' % (len(bad), 'ignored, too many' if bad else 'none')); return
    for pi, p in enumerate(parts):
        ss = sentences(p['text']); keep = [s for si, s in enumerate(ss) if '%d.%d' % (pi, si) not in bad]
        if len(keep) < len(ss): say('llm fact-check removed %d sentence(s) in part %d' % (len(ss) - len(keep), pi)); p['text'] = ' '.join(keep)

def make_part(it, dialect, words, role, topic):
    j = heal.text_json(seg_prompt(it, dialect, words, role, topic), ('text',))
    text = re.sub(r'[*#\[\]]', '', str(j['text'])).strip()
    try:
        import yt
        text = yt.clarity(text, 'Telugu', 'Keep the %s dialect words and tone. %s Keep only facts from this source:\n%s' % (DIALECTS[dialect]['name'], FACTS, it['text'][:2000]), 'Telugu tech news video')
    except Exception as e: say('clarity skipped', str(e)[:80])
    text, _ = fact_filter(text, it['text'], it.get('health'), it.get('pregnancy'))
    text = ' '.join(x for x in sentences(text) if not re.search(r'సబ్‌?స్క్రైబ్|subscribe|లైక్ చేయ', x, re.I))  # only the ending asks for that
    if len(text.split()) < 12: raise heal.BadReply('part too short after the fact filter')
    vis = [v.strip() for v in re.split(r'[,;]', str(j.get('visual') or '')) if v.strip()][:3]
    ppl = [v.strip() for v in re.split(r'[,;]', str(j.get('people') or '')) if len(v.strip().split()) >= 2 and v.strip().lower() in it['text'].lower()][:2]
    return {'kind': role, 'label': (str(j.get('label') or it.get('label') or it['title'])[:40]).strip(), 'visual': vis, 'people': ppl, 'text': text, 'src': it['text'],
            'source': it['source'], 'link': it['link'], 'gn_link': it.get('gn_link'), 'title': it['title'], 'health': it.get('health'), 'pregnancy': it.get('pregnancy')}

def frame(parts, dialect, kind, topic_name, health=False, pregnancy=False, youth=False):
    summ = '\n'.join('- %s: %s' % (p['label'], p['text'][:300]) for p in parts)
    pr = ('Telugu YouTube %s about %s. Its parts:\n%s\n%s%s\nWrite: "hook" = first 1-2 spoken lines (a surprising question or line from the parts, no new facts, no numbers), '
          '"outro" = 1-2 closing lines (one-line takeaway + a question to viewers + like and subscribe), "title_te" = honest Telugu title (max 55 chars, no clickbait, no ALL CAPS), '
          '"title_en" = honest English title (max 55 chars), "hook_words" = 2-4 English words for the first frame, "description" = 2-3 honest English lines (first person as the channel), '
          '"tags" = 15 YouTube tags, "hashtags" = 5 hashtags without #.\nReply ONLY JSON with those keys.' %
          ('Short' if kind == 'short' else 'video', topic_name, summ, dialect_rules(dialect), SAFE if health else ''))
    try: j = heal.text_json(pr, ('hook', 'outro', 'title_te', 'title_en'))
    except Exception as e:
        say('frame text failed, plain one used', str(e)[:100])
        j = {'hook': 'ఈ రోజు %s లో కొత్త విషయాలు చూద్దాం.' % topic_name, 'outro': 'మీకు ఏది నచ్చింది? కామెంట్ లో చెప్పండి. లైక్ చేసి సబ్స్క్రైబ్ చేయండి.',
             'title_te': '%s అప్డేట్స్' % topic_name, 'title_en': '%s update' % topic_name}
    allsrc = ' '.join(p['src'] for p in parts)
    j['hook'], _ = fact_filter(re.sub(r'[*#]', '', str(j['hook'])), allsrc, health, pregnancy)
    j['outro'], _ = fact_filter(re.sub(r'[*#]', '', str(j['outro'])), allsrc, health, pregnancy)
    extra = []
    if youth: extra.append(SEVERE_TE)
    if pregnancy: extra.append(PREG_TE)
    if health: extra.append(DISCLAIMER_TE)
    j['outro'] = ' '.join([j['outro']] + extra).strip()
    return j

# ---------------- what to make ----------------
def humans_sub(day=None):
    d = day_index() if day is None else day
    forced = os.environ.get('HUMANS_SUB', '').strip().lower()
    hid = forced or TECH_ROTATION[d % len(TECH_ROTATION)]
    return next((h for h in HUMANS if h['id'] == hid), HUMANS[0])

def short_sources(slot, used, day=None):
    """-> (topic_name, items, extra pool, sub, clip fallbacks). items carry 'role'."""
    d = day_index() if day is None else day
    topic, _ = SLOTS[slot]
    if topic != 'humans':
        t = TOPICS[topic]
        pool = gather(t['feeds'], t['gn'], t['kw'], used, 36, None, 6)
        if len(pool) < 3: pool += [x for x in gather(t['feeds'], t['gn'], t['kw'], used | {p['link'] for p in pool}, 72, None, 6)]
        return t['name'], [dict(x, role='news') for x in pool[:8]], t, None, t['clips']
    h = humans_sub(d); clips = HUMAN_CLIPS[h['id']]
    th_name, queries = h['themes'][(d // 2 if h['id'] == 'm' else d) % len(h['themes'])]  # medtech: new body area every time
    ft = os.environ.get('HUMANS_THEME', '').strip()  # manual run: force a theme of (a)
    if ft: th_name, queries = next((t for t in h['themes'] if t[0] == ft), (th_name, queries))
    say('19:00 subtopic (%s) %s | theme %s' % (h['id'], h['name'], th_name))
    if not h['health']:
        pool = gather(h['feeds'], queries, h['kw'], used, 36, 7, 3, True)
        if len(pool) < 3:  # theme quiet: other themes of this subtopic (fresh first)
            for _, q2 in h['themes']:
                if len(pool) >= 3: break
                pool += gather([], q2, h['kw'], used | {p['link'] for p in pool}, 36, 7, 2, True)
        if h['id'] == 'a': pool = [x for x in pool if is_tech(x['title'] + ' ' + x['text'][:300])]  # (a) must be technology that helps people
        return h['name'], [dict(x, role='news') for x in pool[:8]], h, h, clips
    # health subtopics: reliable seed pages + PubMed proof, plus a fresh reliable news item when there is one
    seeds = SEEDS[h['id']]; seed = seeds[d % len(seeds)]
    items = []
    preg = bool(seed.get('pregnancy'))
    if h['id'] == 'd' or (seed.get('remedy') and not preg):
        rem = seed if h['id'] == 'd' else next((s for s in SEEDS['d'] if s['label'] == seed['remedy']), None)
        if rem and re.search(SAFE_REMEDIES, rem['name'] + ' ' + rem['wiki'], re.I):
            w = wiki(rem['wiki'], r'ayurved|traditional|siddha|folk|unani|charaka|sushruta|india|remed|tea|decoction|paste|household')
            a = wiki(rem['ancient_wiki'], None, 1500)
            if w:
                if a: w['text'] = w['text'] + '\n' + a['text']; w['ancient_link'] = a['link']
                items.append(dict(w, role='ancient', label=rem['label']))
            for s in pubmed(rem['pubmed'], 1): items.append(dict(s, role='study', label=rem['label']))
    for pg in seed.get('pages', []):
        t = page_text(pg)
        if len(t) > 300: items.append({'title': seed['name'], 'link': pg, 'text': t, 'source': 'NHS' if 'nhs.uk' in pg else 'Wikipedia' if 'wikipedia' in pg else urllib.parse.urlparse(pg).netloc,
                                       'ts': time.time(), 'role': 'pregnancy' if preg else 'guide', 'label': seed['label']})
    if seed.get('pubmed') and h['id'] != 'd' and not preg:
        for s in pubmed(seed['pubmed'], 1): items.append(dict(s, role='study', label=seed['label']))
    if not preg:
        news = gather(h['feeds'], [q for _, qs in h['themes'] for q in qs][:3], h['kw'], used, 72, 7, 1)
        news = [n for n in news if h['id'] != 'd' or re.search(SAFE_REMEDIES, n['title'], re.I)]
        items += [dict(n, role='news') for n in news[:2]]
    for x in items: x['health'] = True; x['pregnancy'] = preg
    return h['name'] + ': ' + seed['name'], items, h, h, clips

# ---------------- voice ----------------
def voice_parts(parts, voice, tag='s'):
    import yt
    files = []
    for i, p in enumerate(parts):
        if p.get('audio') and os.path.exists(p['audio']) and p.get('voiced') == p['text']: files.append(p['audio']); continue
        f = '/tmp/tv_%s%d_%d.mp3' % (tag, i, int(time.time() * 1000) % 10**9)  # unique: parts can be inserted / removed between rounds
        yt.voice_mp3(p['text'], voice, f); p['audio'] = f; p['voiced'] = p['text']; p['dur'] = heal._dur(f)
        files.append(f)
    return sum(p['dur'] for p in parts) + GAP * (len(parts) - 1)

def join_voice(parts, out):
    g = '/tmp/tv_gap.wav'
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono', '-t', '%.3f' % GAP, g], check=True, capture_output=True)
    lst = '/tmp/tv_list.txt'; t = 0.0
    with open(lst, 'w') as fh:
        for i, p in enumerate(parts):
            w = '/tmp/tv_w%d.wav' % i
            af = ['-af', 'asetrate=44100*%.3f,aresample=44100,atempo=%.4f,equalizer=f=180:t=q:w=1:g=-4' % (KID_PITCH, 1 / KID_PITCH)] if KID_PITCH > 1.01 else []
            r = subprocess.run(['ffmpeg', '-y', '-i', p['audio']] + af + ['-ar', '44100', '-ac', '1', w], capture_output=True)
            if r.returncode: subprocess.run(['ffmpeg', '-y', '-i', p['audio'], '-ar', '44100', '-ac', '1', w], check=True, capture_output=True)
            d = heal._dur(w); p['start'] = t; p['dur'] = d; t += d
            fh.write("file '%s'\n" % w)
            if i < len(parts) - 1: fh.write("file '%s'\n" % g); t += GAP
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-ar', '44100', '-b:a', '192k', out], check=True, capture_output=True)
    return out

def fit_short(parts, spare, dialect, voice, topic, lo=SHORT_MIN, hi=SHORT_MAX):
    """Voice per segment; < lo -> add a news item / expand a segment from its own source (fact-filtered); > hi -> drop / trim. Max 5 rounds."""
    for rnd in range(5):
        total = voice_parts(parts, voice); say('round %d: voice %.1fs (%d parts)' % (rnd, total, len(parts)))
        if lo + 8 <= total <= hi: return total
        body = [p for p in parts if p.get('src')]
        if total < lo + 8:
            short_by = lo + 14 - total
            have = [set(re.findall(r'[a-z0-9]{3,}', (p.get('title') or '').lower())) for p in body]
            spare[:] = [x for x in spare if x and len(x.get('text', '')) >= 600 and not any(
                len(h & set(re.findall(r'[a-z0-9]{3,}', x['title'].lower()))) >= 3 for h in have)]  # rich, and not the same story again
            if spare and len(body) < 5:
                it = spare.pop(0)
                try:
                    p = make_part(it, dialect, max(60, int(short_by * 2.2)), it.get('role', 'news'), topic)
                    parts.insert(len(parts) - 1, p); say('added item:', p['label']); continue
                except Exception as e: say('extra item failed', str(e)[:100])
            p = min(body, key=lambda x: x['dur'])
            pr = ('Continue this Telugu narration part with %d more words of NEW details from the SAME source only (features, how it works, who it helps, what is '
                  'not known yet). Same dialect and tone; do not repeat sentences.\nPART SO FAR:\n<<<%s>>>\n%s\n%s%s%s\nReply ONLY JSON: {"more": "the new sentences only"}' %
                  (max(30, int(short_by * 2.2)), p['text'], _source_block({'source': p['source'], 'link': p['link'], 'text': p['src']}), dialect_rules(dialect), FACTS,
                   SAFE if p.get('health') else ''))
            try:
                more = re.sub(r'[*#]', '', str(heal.text_json(pr, ('more',))['more']))
                more, _ = fact_filter(more, p['src'], p.get('health'), p.get('pregnancy'))
                if len(more.split()) >= 5: p['text'] = p['text'] + ' ' + more; say('expanded', p['label'], '+%d words' % len(more.split()))
            except Exception as e: say('expand failed', str(e)[:100])
        else:
            over = total - (hi - 4)
            if len(body) > 2 and min(x['dur'] for x in body) <= over + 25:
                p = min(body, key=lambda x: x['dur']); parts.remove(p); say('dropped item to fit:', p['label']); continue
            p = max(body, key=lambda x: x['dur']); ss = sentences(p['text'])
            cut = max(1, int(len(ss) * over / max(p['dur'], 1)) + 1)
            p['text'] = ' '.join(ss[:-cut]) if len(ss) > cut + 2 else p['text']; say('trimmed', p['label'], cut, 'sentences')
    total = voice_parts(parts, voice)
    if total < lo: heal.reason('length', 'narration only %.0fs after expanding (Short needs >= %ds) - NOT uploaded' % (total, lo)); raise SystemExit(6)
    return total

# ---------------- copyright-free video clips ----------------
BAD_CLIP = r'talk\b|speech|speaking|vlog|tedx|testimon|explains|podcast|advert|commercial|trailer|teaser|promo|launch|keynote|unboxing|\blogo\b|youtube|music video|intro\b|announcement|presentation|webinar|lecture|interview|news report|press conference|animation'
OK_LIC = r'^(?:CC0|Public domain|PD\b|PD-|CC BY \d|CC-BY-\d|CC BY$|Attribution)'

MAX_UP_TECH = 1.5   # a clip / photo is never blown up more than 1.5x (a smaller sharp picture beats a big blurry one)
MIN_CLIP_SIDE = 640  # clips under 640 px on the short side are dropped
HI_CLIP_SIDE = 1280  # preferred: >= 1280 px on the long side

def res_rank(w, h):
    """Sort key for renditions of ONE clip: the sharpest up to 1080 p on the short side first (bigger than that only costs download time)."""
    m = min(w or 0, h or 0); return (-min(m, 1080), m)

def res_tier(w, h):
    """Sort key across clips: >=1280 px long side & >=720 short side, then >=1280 long side, then the rest (unknown size last)."""
    lo, hi = min(w or 0, h or 0), max(w or 0, h or 0)
    return 0 if hi >= HI_CLIP_SIDE and lo >= 720 else 1 if hi >= HI_CLIP_SIDE else 2 if lo >= MIN_CLIP_SIDE else 3

def fit_size(iw, ih, w, h, max_up=MAX_UP_TECH):
    """Size of the WHOLE source fitted inside w x h (aspect kept, nothing cut off), upscaled at most max_up. Even numbers."""
    s = min(w / iw, h / ih, max_up)
    return max(2, min(w, int(iw * s)) // 2 * 2), max(2, min(h, int(ih * s)) // 2 * 2)

def fit_filter(iw, ih, w, h, fps=None):
    """filter_complex head: [0:v] -> [v] = the WHOLE source fitted inside w x h (force_original_aspect_ratio=decrease, NO crop),
    centred, the empty space plain solid black (pad = letterbox / pillarbox). No blurred background."""
    fw, fh = fit_size(iw, ih, w, h)
    return ('[0:v]%sscale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1[v]'
            % ('fps=%d,' % fps if fps else '', fw, fh, w, h)), (fw, fh)

class Clips:
    def __init__(self, w, h):
        self.w, self.h = w, h; self.used = set(); self.credits = []; self.cache = {}; self.files = {}
        self.pexels, self.pixabay = heal.env('PEXELS_KEY', 'PEXELS_API_KEY'), heal.env('PIXABAY_KEY', 'PIXABAY_API_KEY')
        say('clip providers:', ', '.join(n for n, k in (('pexels', self.pexels), ('pixabay', self.pixabay)) if k) or 'no keys', '+ wikimedia commons',
            '| missing keys:', ', '.join(n for n, k in (('PEXELS_KEY', self.pexels), ('PIXABAY_KEY', self.pixabay)) if not k) or 'none')

    def _pexels(self, q):
        if not self.pexels or 'pexels' in heal.DEAD: return []
        try:
            j = json.loads(heal.http('https://api.pexels.com/videos/search?per_page=15&size=medium&orientation=%s&query=%s' % ('portrait' if self.h > self.w else 'landscape', urllib.parse.quote(q)),
                                     headers={'Authorization': self.pexels}, timeout=30))
        except Exception as e:
            say('pexels fail', heal.short_err(e))
            if heal.is_dead(e): heal.DEAD['pexels'] = 'dead'
            return []
        out = []
        for v in j.get('videos', []):
            fs = sorted([f for f in v.get('video_files', []) if f.get('file_type') == 'video/mp4' and min(f.get('width') or 0, f.get('height') or 0) >= MIN_CLIP_SIDE],
                        key=lambda f: res_rank(f['width'], f['height']))
            if fs: out.append({'id': 'pexels:%s' % v['id'], 'url': fs[0]['link'], 'dur': v.get('duration') or 10, 'w': fs[0]['width'], 'h': fs[0]['height'],
                               'credit': 'Video by %s on Pexels (%s)' % ((v.get('user') or {}).get('name', 'Pexels'), v.get('url', ''))})
        return out

    def _pixabay(self, q):
        if not self.pixabay or 'pixabay' in heal.DEAD: return []
        try: j = json.loads(heal.http('https://pixabay.com/api/videos/?safesearch=true&per_page=20&key=%s&q=%s' % (self.pixabay, urllib.parse.quote(q[:90])), timeout=30))
        except Exception as e:
            say('pixabay fail', heal.short_err(e))
            if heal.is_dead(e): heal.DEAD['pixabay'] = 'dead'
            return []
        out = []
        for v in j.get('hits', []):
            vs = v.get('videos') or {}  # large / medium only (>= 1280 px on the long side), best resolution first
            fs = sorted([f for k, f in vs.items() if k in ('large', 'medium') and (f or {}).get('url') and max(f.get('width') or 0, f.get('height') or 0) >= HI_CLIP_SIDE
                         and min(f.get('width') or 0, f.get('height') or 0) >= MIN_CLIP_SIDE], key=lambda f: res_rank(f['width'], f['height']))
            if fs:
                f = fs[0]
                out.append({'id': 'pixabay:%s' % v['id'], 'url': f['url'], 'dur': v.get('duration') or 10, 'w': f['width'], 'h': f['height'], 'credit': 'Video by %s on Pixabay (%s)' % (v.get('user', 'Pixabay'), v.get('pageURL', ''))})
        return out

    def _commons(self, q):
        if 'commons' in heal.DEAD: return []
        u = ('https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=40&prop=videoinfo'
             '&viprop=url|size|extmetadata|derivatives|mediatype&gsrsearch=' + urllib.parse.quote(q + ' filetype:video'))
        try: j = json.loads(heal.retry(lambda: heal.http(u, timeout=40), 3, base=8, what='commons search'))
        except Exception as e: say('commons fail', heal.short_err(e)); return []
        out = []
        for p in sorted((j.get('query') or {}).get('pages', {}).values(), key=lambda x: x.get('index', 99)):
            ii = (p.get('videoinfo') or [{}])[0]; md = ii.get('extmetadata') or {}
            lic = strip_html((md.get('LicenseShortName') or {}).get('value', ''))
            meta = ' '.join(strip_html((md.get(k) or {}).get('value', '')) for k in ('Artist', 'Credit', 'ImageDescription', 'ObjectName'))
            if not re.search(OK_LIC, lic, re.I) or re.search(r'\bSA\b|ShareAlike|NC|ND', lic) or re.search(BAD_CLIP, p['title'] + ' ' + meta, re.I): continue
            ders = [d for d in ii.get('derivatives', []) if 'webm' in d.get('type', '') and min(d.get('width') or 0, d.get('height') or 0) >= MIN_CLIP_SIDE]
            ders.sort(key=lambda d: res_rank(d.get('width') or 0, d.get('height') or 0))
            if ders: src, cw, ch = ders[0]['src'], ders[0].get('width'), ders[0].get('height')
            elif min(ii.get('width') or 0, ii.get('height') or 0) >= MIN_CLIP_SIDE and (ii.get('size') or 1e12) < 60e6: src, cw, ch = ii.get('url'), ii.get('width'), ii.get('height')
            else: continue  # under 640 px on the short side -> dropped (it would look soft)
            artist = strip_html((md.get('Artist') or {}).get('value', ''))[:60] or 'unknown author'
            out.append({'id': 'commons:' + p['title'], 'url': src, 'dur': float(md.get('Duration', {}).get('value', 0) or 0) or 10, 'w': cw, 'h': ch,
                        'credit': '"%s" by %s, %s, via Wikimedia Commons (%s)' % (re.sub(r'^File:|\.\w+$', '', p['title']), artist, lic, ii.get('descriptionurl', ''))})
        return out

    def search(self, q):
        if q in self.cache: return self.cache[q]
        r = []
        for fn in (self._pexels, self._pixabay, self._commons):
            r += fn(q)
            if len(r) >= 6: break
        r.sort(key=lambda c: res_tier(c.get('w'), c.get('h')))  # sharpest first (stable: keeps relevance order inside a tier)
        self.cache[q] = r; return r

    def download(self, c):
        if c['id'] in self.files: return self.files[c['id']]
        f = '/tmp/clip_%d%s' % (len(self.files), '.webm' if '.webm' in c['url'] else '.mp4')
        try:
            b = heal.retry(lambda: heal.http(c['url'], timeout=180, raw=True), 2, base=6, what='clip download')
            if len(b) < 50000 or len(b) > 120e6: return None
            open(f, 'wb').write(b)
            d = heal._dur(f)
            if d < 2.5: return None
            v = heal.probe(f)['video'] or {}
            if min(v.get('width') or 0, v.get('height') or 0) < MIN_CLIP_SIDE: say('clip too small, dropped', c['id'][:60], v.get('width'), v.get('height')); return None
            self.files[c['id']] = (f, d); return self.files[c['id']]
        except Exception as e: say('clip download fail', heal.short_err(e)[:100]); return None

    def pick(self, queries, n):
        """up to n downloaded clips for these queries (unused first; reuse allowed only when nothing new is found)."""
        got = []
        for q in queries:
            for c in self.search(q):
                if len(got) >= n: return got
                if c['id'] in self.used or c['id'] in [g[0]['id'] for g in got]: continue
                fd = self.download(c)
                if fd: got.append((c, fd[0], fd[1]))
            if len(got) >= n: break
        if not got:  # nothing new: reuse already used clips
            got = [(c, *self.files[c['id']]) for qs in queries for c in self.cache.get(qs, []) if c['id'] in self.files][:n]
        return got

# ---------------- copyright-free still photos (static, whole photo fitted on plain black bars, NO crop / zoom / pan) ----------------
BAD_PHOTO = (r'\blogos?\b|wordmark|screenshot|screen shot|screencap|\bads?\b|advert|billboard|banner|poster|flyer|brochure|commercial|promo|'
             r'watermark|copyright|\bicons?\b|clip ?art|vector|illustration|render(?:ing)?\b|mock-?up|infographic|meme|text overlay')
AI_PHOTO = r'\bai[- ]?(?:generated|art|image)|generative|midjourney|stable ?diffusion|dall-?e|\bgenerated\b|deepfake|neural art'
MIN_SIDE = 800

def photo_ok(meta, w, h, lic=None):
    """meta = title + tags/alt/description text. Small, logo / screenshot / ad, watermarked, AI-made or ShareAlike/NC/ND -> rejected."""
    if min(w or 0, h or 0) < MIN_SIDE: return False, 'small %sx%s' % (w, h)
    if re.search(BAD_PHOTO, meta or '', re.I): return False, 'logo/screenshot/ad/watermark'
    if re.search(AI_PHOTO, meta or '', re.I): return False, 'AI image'
    if lic is not None and (not re.search(OK_LIC, lic, re.I) or re.search(r'\bSA\b|ShareAlike|\bNC\b|\bND\b', lic)): return False, 'licence %s' % lic
    return True, ''

def commons_photos(j, people=None):
    """Commons imageinfo search JSON -> usable photos (CC0 / PD / CC BY only, no ShareAlike, credited).
    people: names that must appear in the file title (a real person's photo must really be that person)."""
    out = []
    for p in sorted((j.get('query') or {}).get('pages', {}).values(), key=lambda x: x.get('index', 99)):
        ii = (p.get('imageinfo') or [{}])[0]; md = ii.get('extmetadata') or {}
        if ii.get('mime') not in ('image/jpeg', 'image/png', 'image/webp'): continue  # no SVG (logos / diagrams), no GIF
        lic = strip_html((md.get('LicenseShortName') or {}).get('value', ''))
        meta = p.get('title', '') + ' ' + ' '.join(strip_html((md.get(k) or {}).get('value', '')) for k in ('ImageDescription', 'ObjectName', 'Categories', 'Restrictions'))
        ok, why = photo_ok(meta, ii.get('width'), ii.get('height'), lic)
        if not ok or re.search(r'trademark', meta, re.I): continue
        if people and not any(all(t.lower() in p['title'].lower() for t in n.split()[-1:]) for n in people): continue
        src = ii.get('thumburl') or ii.get('url')
        if not src: continue
        artist = strip_html((md.get('Artist') or {}).get('value', ''))[:60] or 'unknown author'
        out.append({'id': 'commons:' + p['title'], 'url': src, 'w': ii.get('width'), 'h': ii.get('height'),
                    'credit': '"%s" by %s, %s, via Wikimedia Commons (%s)' % (re.sub(r'^File:|\.\w+$', '', p['title']), artist, lic, ii.get('descriptionurl', ''))})
    return out

class Photos:
    """Pexels photos -> Pixabay images -> Wikimedia Commons. Real people: Commons only. Works with no keys (Commons only)."""
    def __init__(self, w, h):
        self.w, self.h = w, h; self.used = set(); self.credits = []; self.cache = {}; self.files = {}
        self.pexels, self.pixabay = heal.env('PEXELS_KEY', 'PEXELS_API_KEY'), heal.env('PIXABAY_KEY', 'PIXABAY_API_KEY')

    def _pexels(self, q):
        if not self.pexels or 'pexels' in heal.DEAD: return []
        try:
            j = json.loads(heal.http('https://api.pexels.com/v1/search?per_page=15&orientation=%s&query=%s' % ('portrait' if self.h > self.w else 'landscape', urllib.parse.quote(q)),
                                     headers={'Authorization': self.pexels}, timeout=30))
        except Exception as e:
            say('pexels photo fail', heal.short_err(e))
            if heal.is_dead(e): heal.DEAD['pexels'] = 'dead'
            return []
        out = []
        for v in j.get('photos', []):
            if not photo_ok(v.get('alt', '') + ' ' + v.get('url', ''), v.get('width'), v.get('height'))[0]: continue
            src = (v.get('src') or {}).get('large2x') or (v.get('src') or {}).get('original')
            if src: out.append({'id': 'pexels-photo:%s' % v['id'], 'url': src, 'w': v.get('width'), 'h': v.get('height'),
                                'credit': 'Photo by %s on Pexels (%s)' % (v.get('photographer', 'Pexels'), v.get('url', ''))})
        return out

    def _pixabay(self, q):
        if not self.pixabay or 'pixabay' in heal.DEAD: return []
        try: j = json.loads(heal.http('https://pixabay.com/api/?key=%s&image_type=photo&safesearch=true&per_page=20&orientation=%s&q=%s' % (
                self.pixabay, 'vertical' if self.h > self.w else 'horizontal', urllib.parse.quote(q[:90])), timeout=30))
        except Exception as e:
            say('pixabay photo fail', heal.short_err(e))
            if heal.is_dead(e): heal.DEAD['pixabay'] = 'dead'
            return []
        out = []
        for v in j.get('hits', []):
            if v.get('type', 'photo') != 'photo' or not photo_ok(v.get('tags', '') + ' ' + v.get('pageURL', ''), v.get('imageWidth'), v.get('imageHeight'))[0]: continue
            if v.get('largeImageURL'): out.append({'id': 'pixabay-photo:%s' % v['id'], 'url': v['largeImageURL'], 'w': v.get('imageWidth'), 'h': v.get('imageHeight'),
                                                   'credit': 'Photo by %s on Pixabay (%s)' % (v.get('user', 'Pixabay'), v.get('pageURL', ''))})
        return out

    def _commons(self, q, people=None):
        if 'commons' in heal.DEAD: return []
        u = ('https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=30&prop=imageinfo'
             '&iiprop=url|size|mime|extmetadata&iiurlwidth=%d&gsrsearch=%s' % (1600 if self.w > self.h else 1200, urllib.parse.quote(q + ' filetype:bitmap')))
        try: j = json.loads(heal.retry(lambda: heal.http(u, timeout=40), 3, base=8, what='commons photo search'))
        except Exception as e: say('commons photo fail', heal.short_err(e)); return []
        return commons_photos(j, people)

    def search(self, q, person=False):
        k = (q, person)
        if k in self.cache: return self.cache[k]
        r = self._commons(q, [q]) if person else []  # a real person: Wikimedia Commons only, never stock / AI
        if not person:
            for fn in (self._pexels, self._pixabay, self._commons):
                r += fn(q)
                if len(r) >= 4: break
        self.cache[k] = r; return r

    def download(self, c):
        if c['id'] in self.files: return self.files[c['id']]
        f = '/tmp/photo_%d.jpg' % len(self.files)
        try:
            b = heal.retry(lambda: heal.http(c['url'], timeout=90, raw=True), 2, base=6, what='photo download')
            if len(b) < 30000 or len(b) > 40e6: return None
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(b)); im = im.convert('RGB')
            if min(im.size) < MIN_SIDE: say('photo too small after download', c['id'][:60], im.size); return None
            im.save(f, quality=95); self.files[c['id']] = f; return f
        except Exception as e: say('photo download fail', heal.short_err(e)[:100]); return None

    def pick(self, part, n):
        """up to n downloaded, unused photos for this story (people first via Commons, then the scene terms)."""
        qs = [(x, True) for x in part.get('people') or [] if x] + [(x, False) for x in part.get('visual') or [] if x]
        if part.get('label') and not part.get('people'): qs.append((part['label'], False))
        got = []
        for q, person in qs:
            for c in self.search(q, person):
                if len(got) >= n: return got
                if c['id'] in self.used or c['id'] in [g[0]['id'] for g in got]: continue
                f = self.download(c)
                if f: got.append((c, f))
        return got

def still(img, frames, label, w, h, out, fps=30):
    """One photo, held STATIC: the whole photo fitted inside the frame (never cropped, never blown up more than 1.5x) on plain black bars (pad).
    Fixed geometry for every frame: no scale animation, no moving crop, no zoom filter."""
    from PIL import Image
    iw, ih = Image.open(img).size
    fc, FIT[out] = fit_filter(iw, ih, w, h); fc += ';[v][1:v]overlay=0:0,fps=%d,format=yuv420p[o]' % fps
    subprocess.run(['ffmpeg', '-y', '-loop', '1', '-framerate', str(fps), '-i', img, '-loop', '1', '-i', label, '-filter_complex', fc, '-map', '[o]',
                    '-frames:v', str(frames), '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', str(fps), out],
                   check=True, capture_output=True, timeout=300)
    return out

def frame_motion(path, a=0.2, b=None):
    """Mean absolute pixel difference between an early and a late frame (0 = identical; a zoom / pan gives a large value)."""
    from PIL import Image, ImageChops, ImageStat
    b = b if b is not None else max(a, heal._dur(path) - 0.2); fs = []
    for t, f in ((a, '/tmp/fm_a.png'), (b, '/tmp/fm_b.png')):
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '%.2f' % t, '-i', path, '-frames:v', '1', f], check=True, capture_output=True); fs.append(Image.open(f).convert('L'))
    return ImageStat.Stat(ImageChops.difference(*fs)).mean[0]

def slots(nf, fps, piece_len, n_photos, photo_s=4.0):
    """Frame plan for one part: clips of ~piece_len s with n_photos photo slots (3-5 s each) placed between clips; hard cuts."""
    pf = int(round(photo_s * fps))
    while n_photos and nf - n_photos * pf < int(2.5 * fps) * (n_photos + 1): n_photos -= 1  # each photo needs real clips around it
    rem = nf - n_photos * pf; m = max(n_photos + 1, int(round(rem / (piece_len * fps))))
    cl = [rem * (j + 1) // m - rem * j // m for j in range(m)]
    at = {round((k + 1) * m / (n_photos + 1)) - 1 for k in range(n_photos)}  # photo after these clip indexes
    plan = []
    for j, c in enumerate(cl):
        plan.append(('clip', c))
        if j in at: plan.append(('photo', pf))
    return plan

def label_png(text, sub, w, h, f):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    big = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', int(min(w, h) * (0.055 if h > w else 0.045)))
    small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', int(min(w, h) * (0.028 if h > w else 0.024)))
    text = re.sub(r'[^\x20-\x7e]', '', text or '').strip()[:34]; sub = re.sub(r'[^\x20-\x7e]', '', sub or '').strip()[:50]
    if not text: im.save(f); return f
    tw = d.textlength(text, font=big); sw = d.textlength(sub, font=small) if sub else 0
    bw = int(max(tw, sw) + 60); bh = int(big.size * 1.5 + (small.size * 1.5 if sub else 0))
    x = (w - bw) // 2 if h > w else int(w * 0.04); y = int(h * 0.70) if h > w else int(h * 0.78)
    d.rounded_rectangle((x, y, x + bw, y + bh), radius=18, fill=(10, 10, 10, 175))
    d.text((x + 30, y + int(big.size * 0.2)), text, font=big, fill=(255, 255, 255, 255))
    if sub: d.text((x + 30, y + int(big.size * 1.35)), sub, font=small, fill=(255, 210, 90, 255))
    im.save(f); return f

FIT = {}  # rendered piece -> (w, h) of the picture inside the black bars

def yavg(f):
    """Mean brightness of the PICTURE only (the black bars are left out, so a letterboxed clip is not called dark)."""
    fw, fh = FIT.get(f) or (0, 0)
    cr = 'crop=%d:%d,' % (fw, fh) if fw and fh else ''
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', 'fps=2,' + cr + 'scale=96:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-', '-an', '-f', 'null', '-'],
                       capture_output=True, text=True, timeout=120)
    ys = [float(x) for x in re.findall(r'YAVG=([\d.]+)', r.stdout)]
    return sum(ys) / len(ys) if ys else 0

def piece(src, off, frames, label, w, h, out, fps=30):
    """One clip piece: normal speed, the WHOLE clip frame fitted inside (never cropped, upscaled at most 1.5x) on plain black bars,
    fixed geometry (no zoom / pan), label on top, exact frame count."""
    v = heal.probe(src)['video'] or {}
    iw, ih = int(v.get('width') or w), int(v.get('height') or h)
    if str((v.get('tags') or {}).get('rotate', '0')) in ('90', '270', '-90'): iw, ih = ih, iw
    fc, FIT[out] = fit_filter(iw, ih, w, h, fps); fc += ';[v][1:v]overlay=0:0,format=yuv420p[o]'
    subprocess.run(['ffmpeg', '-y', '-ss', '%.2f' % off, '-i', src, '-loop', '1', '-i', label, '-filter_complex', fc, '-map', '[o]', '-frames:v', str(frames), '-an',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', str(fps), out], check=True, capture_output=True, timeout=600)
    return out

def build_visuals(parts, clips, fallback_q, total, w, h, fps=30, piece_len=4.5, prefix='/tmp/tp', photos=None):
    """Every part gets clips for its whole time; each story part also gets 1-2 static real photos (3-5 s each) between its clips.
    Cumulative frame boundaries -> no drift against the voice. Hard cuts only."""
    lst, k = [], 0; F = int(round(total * fps)); np_ = 0
    for i, p in enumerate(parts):
        a = int(round(p['start'] * fps)); b = F if i == len(parts) - 1 else int(round((p['start'] + p['dur'] + GAP) * fps))
        nf = b - a
        q = [x for x in p.get('visual') or [] if x] + ([p['label']] if p.get('label') and not re.search(r'like|subscribe', p['label'], re.I) else []) + list(fallback_q)
        pics = []
        if photos is not None and p.get('link') and nf >= 12 * fps:
            try: pics = photos.pick(p, 1 if nf < 24 * fps else 2)
            except Exception as e: say('photos skipped for part', i, str(e)[:120])
        plan = slots(nf, fps, piece_len, len(pics))
        pics = pics[:sum(1 for t, _ in plan if t == 'photo')]
        n = sum(1 for t, _ in plan if t == 'clip')
        got = clips.pick(q, n + 2)
        if not got: raise RuntimeError('no copyright-free clips found for part %d (%s)' % (i, ', '.join(q[:4])))
        lab = label_png(p.get('label', ''), ('Source: ' + p['source']) if p.get('source') else '', w, h, '%s_lab%d.png' % (prefix, i))
        ci = pi = 0; carry = 0
        for j, (typ, fr) in enumerate(plan):
            out = '%s_%d_%d.mp4' % (prefix, i, j)
            if typ == 'photo':
                c, f = pics[pi]; pi += 1
                try:
                    still(f, fr, lab, w, h, out, fps)
                    if yavg(out) < 22: raise RuntimeError('dark photo')
                    lst.append(out); photos.used.add(c['id']); np_ += 1
                    if c['credit'] not in photos.credits: photos.credits.append(c['credit'])
                    continue
                except Exception as e: say('photo piece fail -> clip instead', c['id'][:60], str(getattr(e, 'stderr', b'')[-160:] or e)[:160])
            L = fr / fps; done = False
            for _ in range(len(got)):
                c, f, d = got[ci % len(got)]; ci += 1
                lo_off = 3.0 if d > L + 6 else 0.3  # skip the first seconds (title cards / intros of Commons clips)
                off = random.uniform(lo_off, max(lo_off, d - L - 1.0)) if d > L + 1.3 else 0.0
                if d < L: off = 0.0
                try:
                    piece(f, off, fr, lab, w, h, out, fps)
                    if yavg(out) < 22: say('dark piece skipped', c['id'][:60]); continue
                    if abs(heal._dur(out) - L) > 0.2 and d < L: say('clip too short for piece, next one'); continue
                    lst.append(out); clips.used.add(c['id']); done = True
                    if c['credit'] not in clips.credits: clips.credits.append(c['credit'])
                    break
                except Exception as e: say('piece fail', c['id'][:60], str(getattr(e, 'stderr', b'')[-200:] or e)[:200])
            if not done: raise RuntimeError('could not cut a usable clip for part %d' % i)
            k += 1
    say('visuals: %d clip pieces + %d photos' % (k, np_))
    lf = prefix + '_list.txt'
    open(lf, 'w').write(''.join("file '%s'\n" % x for x in lst))
    vo = prefix + '_video.mp4'
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', lf, '-c', 'copy', vo], check=True, capture_output=True)
    return vo, len(lst)

def final_mux(video, voice, out, total, w, h, fps=30, hook=None):
    args = ['ffmpeg', '-y', '-i', video, '-i', voice]
    fc = '[0:v]setsar=1,format=yuv420p[b]'; last = 'b'
    if hook and os.path.exists(hook):
        args += ['-loop', '1', '-i', hook]; fc += ";[2:v]scale=%d:%d,format=rgba[hk0];[b][hk0]overlay=0:0:enable='lt(t,2.5)':shortest=1[hk]" % (w, h); last = 'hk'
    fc += ';[%s]format=yuv420p[fin]' % last
    subprocess.run(args + ['-filter_complex', fc, '-map', '[fin]', '-map', '1:a', '-af', 'apad'] + heal.enc(fps) + heal.AENC +
                   ['-t', '%.3f' % total, '-movflags', '+faststart', out], check=True, capture_output=True, timeout=3000)
    return out

def black_frames(path, samples=24):
    """Share of sampled frames with NO bright pixel at all (letterbox bars alone never count as a black frame)."""
    d = heal._dur(path)
    if d <= 0: return 1.0
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', 'fps=%.4f,scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YHIGH:file=-' % (samples / d),
                        '-an', '-f', 'null', '-'], capture_output=True, text=True, timeout=600)
    ys = [float(x) for x in re.findall(r'YHIGH=([\d.]+)', r.stdout)]
    return sum(1 for y in ys if y < 40) / len(ys) if ys else 1.0

def check_video(path, w, h, lo, hi):
    ok, why = heal.video_ok(path, lo, hi, (w, h))
    if not ok and why.startswith('pix_fmt'): heal.to_420(path); ok, why = heal.video_ok(path, lo, hi, (w, h))
    if not ok and 'frames are black' in why:  # whole-frame average counts the black bars; judge the picture instead
        br = black_frames(path); ok, why = (br <= 0.4), ('ok (letterboxed, %d%% black frames)' % int(br * 100) if br <= 0.4 else '%d%% of frames are black' % int(br * 100))
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', path, '-vf', 'blackdetect=d=1.0:pix_th=0.10', '-an', '-f', 'null', '-'], capture_output=True, text=True, timeout=900)
    blacks = re.findall(r'black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)', r.stderr)
    if blacks: say('blackdetect:', blacks[:5])
    if sum(float(x[2]) for x in blacks) > 3: ok, why = False, 'black stretches %s' % blacks[:3]
    say('video check:', why)
    if not ok:
        heal.reason('black' if 'black' in why else 'length', 'tech video failed the check (%s) - NOT uploaded' % why); raise SystemExit(5)
    return path

# ---------------- describe + upload ----------------
def description(j, parts, clips, kind, health, chapters=None, photos=None):
    src = []
    for p in parts:
        if p.get('link') and p['link'] not in [x[1] for x in src]: src.append((p['source'], p['link'], p.get('title', '')))
    lines = [j.get('description', '').strip(), 'Telugu narration in %s style.' % j.get('_dialect', ''), '']
    if chapters: lines += ['Chapters:'] + chapters + ['']
    lines += ['Sources (all facts in this video come only from these):'] + ['- %s: %s' % (s, l) for s, l, _ in src]
    if health: lines += ['', 'Disclaimer: ' + DISCLAIMER_EN]
    lines += ['', 'Voice: AI text-to-speech (Microsoft edge-tts, Telugu, pitched up to a kid voice). Video clips and photos are free stock (Pexels / Pixabay) or Wikimedia Commons, '
              'not from the companies in the news. Photos of real people are real Wikimedia Commons photos (credited below), never AI-made.']
    if clips.credits: lines += ['', 'Video clip credits:'] + ['- ' + c for c in clips.credits[:25]]
    if photos is not None and photos.credits: lines += ['', 'Photo credits:'] + ['- ' + c for c in photos.credits[:25]]
    return '\n'.join(lines)

def titles(j, dialect, kind):
    tag = DIALECTS[dialect]['tag']; sx = 7 if kind == 'short' else 0  # room for ' #Shorts'
    te, en = str(j.get('title_te') or '').strip(), str(j.get('title_en') or '').strip()
    both = ('%s | %s %s' % (te, en, tag)).strip()
    if len(both) > 100 - sx: both = ('%s | %s' % (te, en))[:100 - sx]  # Telugu + English first; the dialect tag only when it fits (it is also in tags + description)
    return {'te': both, 'en': ('%s %s' % (en, tag))[:100 - sx]}

def save_used(parts):
    rec = [{'link': l, 'key': norm_key(p.get('title', '')), 'title': p.get('title', '')[:120], 'ts': int(time.time())}
           for p in parts for l in (p.get('link'), p.get('gn_link')) if l]
    json.dump(rec, open(USED_NEW, 'w'), ensure_ascii=False)

def write_script(parts, j, path=SCRIPT_TXT):
    txt = 'TITLE: %s\n\n' % j.get('_title', '') + '\n\n'.join('[%s | %s | %s]\n%s' % (p.get('label', ''), p.get('source', ''), p.get('link', ''), p['text']) for p in parts)
    open(path, 'w').write(txt); return txt

def make(kind='short', slot=None, dialect=None, upload=True, out=None):
    import yt, brain
    used = load_used(); day = day_index()
    if upload: yt.token(); say('youtube login ok')
    if kind == 'short':
        slot = int(os.environ.get('SLOT') or 0) if slot is None else slot
        if slot not in SLOTS: heal.reason('disabled', 'slot %s is not a tech slot - nothing non-tech is made' % slot); raise SystemExit(2)
        topic, dl = SLOTS[slot]; dialect = dialect or dl; W, H = 1080, 1920
        tname, items, cfg, sub, fallback_q = short_sources(slot, used, day)
        health = bool(sub and sub.get('health')); youth = bool(sub and sub.get('youth')); preg = any(x.get('pregnancy') for x in items)
        if not items: heal.reason('provider', 'no fresh tech news found for %s' % tname); raise SystemExit(8)
        if health: first, spare = items[:3], items[3:]
        else: first, spare = items[:3], items[3:8]
        per = 95 if len(first) >= 3 else 130
    else:
        cfg = None; W, H = 1920, 1080; dialect = dialect or ('godavari' if day % 2 == 0 else 'hyderabad'); tname = 'Tech roundup'
        first, spare = [], []
        for t in ('mobiles', 'ai', 'cars'):
            c = TOPICS[t]; got = gather(c['feeds'], c['gn'], c['kw'], used | {x['link'] for x in first}, 36, None, 4)
            first += [dict(x, role='news') for x in got[:2]]; spare += [dict(x, role='news') for x in got[2:4]]
        ha = HUMANS[0]; th = ha['themes'][(day * 5) % len(ha['themes'])][1]  # HUMANS[0] = medtech
        got = gather(ha['feeds'], th, ha['kw'], used | {x['link'] for x in first}, 36, 7, 2)
        first += [dict(x, role='news') for x in got[:2]]
        health = youth = preg = False; fallback_q = TOPICS['ai']['clips'] + TOPICS['mobiles']['clips']; per = 120
        if len(first) < 3: heal.reason('provider', 'not enough fresh tech news for the roundup'); raise SystemExit(8)
    for it in first + spare: enrich(it)
    if kind == 'short' and not health:  # thin items (headline only) go to the back
        allx = sorted(first + spare, key=lambda x: (len(x['text']) < 600, -x.get('ts', 0))); first, spare = allx[:3], allx[3:]
    say('making %s | %s | %s dialect | %d items: %s' % (kind, tname, dialect, len(first), ' / '.join(x['title'][:50] for x in first)))

    def do_script(s):
        ps = []
        for it in list(first):
            try: ps.append(make_part(it, dialect, per, it.get('role', 'news'), tname))
            except Exception as e: say('part failed, item skipped:', it['title'][:60], str(e)[:120])
        if len(ps) < (1 if health else 2): raise RuntimeError('script failed: only %d parts' % len(ps))
        llm_factcheck(ps)
        ps = [p for p in ps if len(p['text'].split()) >= 12]
        j = frame(ps, dialect, kind, tname, health, preg, youth)
        return ps, j
    cache = '/tmp/tech_parts_%s.json' % kind
    if os.environ.get('TECH_REUSE_SCRIPT') and os.path.exists(cache): parts, j = json.load(open(cache)); say('script reused from', cache)
    else:
        parts, j = brain.run('script', do_script)
        json.dump([parts, j], open(cache, 'w'), ensure_ascii=False)  # a restarted run (doctor / manual) can reuse it
    hook = {'kind': 'hook', 'label': j.get('hook_words') or tname, 'text': j['hook'], 'visual': parts[0].get('visual', [])}
    outro = {'kind': 'outro', 'label': '', 'text': j['outro'], 'visual': parts[-1].get('visual', [])}
    parts = [hook] + parts + [outro]
    voice = VOICES[dialect]
    out_voice = '/tmp/tech_voice.mp3'
    if kind == 'short':
        total = brain.run('voice', lambda s: fit_short(parts, spare, dialect, voice, tname))
    else:
        total = brain.run('voice', lambda s: voice_parts(parts, voice, 'l'))
        if total < LONG_MIN:
            for it in spare[:4]:
                try: parts.insert(len(parts) - 1, make_part(it, dialect, per, 'news', tname))
                except Exception as e: say('extra item failed', str(e)[:80])
            total = voice_parts(parts, voice, 'l')
        if total < LONG_MIN: heal.reason('length', 'roundup only %.0fs' % total); raise SystemExit(6)
    join_voice(parts, out_voice)
    total = heal._dur(out_voice) + 0.8
    j['_title'] = titles(j, dialect, kind)['te']; j['_dialect'] = DIALECTS[dialect]['name']
    write_script(parts, j)
    say('voice %.1fs, %d parts' % (total, len(parts)))
    clips = Clips(W, H); photos = Photos(W, H)
    vid_path = '/tmp/short.mp4' if kind == 'short' else '/tmp/long.mp4'

    def do_render(s):
        if s == 'fast-encode': heal.PRESET = 'veryfast'
        vo, n = build_visuals(parts, clips, fallback_q, total, W, H, 30, 4.5 if kind == 'short' else 6.0, '/tmp/tp' if kind == 'short' else '/tmp/tl', photos)
        hk = None
        if kind == 'short' and s != 'no-hook':
            try:
                from thumb import make_hook_png
                hk = make_hook_png(str(j.get('hook_words') or tname), '', 'te')
            except Exception as e: say('hook text skipped', str(e)[:80])
        final_mux(vo, out_voice, vid_path, total, W, H, 30, hk)
        say('rendered %.1fs from %d pieces (clips + photos) | credits: %d clips, %d photos' % (heal._dur(vid_path), n, len(clips.credits), len(photos.credits)))
        return check_video(vid_path, W, H, SHORT_MIN if kind == 'short' else LONG_MIN, (SHORT_MAX + 4) if kind == 'short' else 0)
    path = brain.run('render', do_render, ['default', 'fast-encode', 'no-hook'])
    path = heal.add_music(path, 'light', day + (slot or 0))  # CC0 bed ~25 dB under the voice
    chapters = None
    if kind == 'long':
        chapters = []
        for p in parts:
            if p['kind'] == 'outro': continue
            t = int(p['start']); chapters.append('%d:%02d %s' % (t // 60, t % 60, 'Intro' if p['kind'] == 'hook' else p['label']))
    narration = '\n\n'.join(p['text'] for p in parts)
    tt = titles(j, dialect, kind)
    meta = {'tech': True, 'titles': tt, 'narration': narration, 'description': description(j, parts, clips, kind, health, chapters, photos),
            'tags': _lst(j.get('tags')) + _lst((cfg or {}).get('tags')) + ['telugu tech', 'technology', DIALECTS[dialect]['name'] + ' slang'],
            'hashtags': _lst(j.get('hashtags')) + ['TeluguTech'], 'credits': clips.credits + photos.credits, 'music': heal.MUSIC.get('credit', ''),
            'sources': list(dict.fromkeys(p['source'] for p in parts if p.get('source'))), 'topic': tname}
    save_used(parts)
    say('title:', tt['te'])
    if out: shutil.copy(path, out); say('saved', out)
    if not upload: return path, meta
    tag = 'Tech ' + (TOPICS.get(SLOTS.get(slot, ('',))[0], {}).get('name', '') if kind == 'short' else 'Roundup')
    if kind == 'long': os.environ['LONG'] = '1'
    vid = brain.run('upload', lambda s: heal.upload(yt.upload, path, meta, 'te', tag))
    print('uploaded: ' + ('https://youtube.com/shorts/' if kind == 'short' else 'https://youtu.be/') + vid, flush=True)
    try: yt.captions(vid, narration, heal._dur(out_voice), 'Telugu', [('en', 'English')])
    except Exception as e: say('captions skipped', str(e)[:100])
    return path, meta

# ---------------- self-test (no network) ----------------
def selftest():
    from PIL import Image
    rss = ('<rss><channel><item><title>Pixel 11 gets 5000 mAh battery</title><link>https://ex.com/a</link><pubDate>%s</pubDate>'
           '<description>&lt;p&gt;Google Pixel 11 has a 5000 mAh battery and 12 GB RAM.&lt;/p&gt;</description></item></channel></rss>') % email.utils.formatdate(time.time() - 3600)
    it = parse_feed(rss, 'verge')[0]; assert it['source'] == 'The Verge' and '5000' in it['text'], it
    atom = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>AI glasses help blind people</title><link href="https://ex.com/b"/>'
            '<updated>%s</updated><content type="html">&lt;p&gt;In trials.&lt;/p&gt;</content></entry></feed>') % dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    assert parse_feed(atom, 'verge')[0]['link'] == 'https://ex.com/b'
    t, d = fact_filter('ఈ ఫోన్ లో 5000 mAh బ్యాటరీ ఉంది. దీని ధర ₹49999. ఇది డిసెంబర్ లో వస్తుంది. చాలా బాగుంది అన్నా.', it['text'])
    assert '5000' in t and '49999' not in t and 'డిసెంబర్' not in t and 'బాగుంది' in t, (t, d)
    t, d = fact_filter('అల్లం టీ రిలీఫ్ ఇస్తుంది. ఇది పూర్తిగా నయం అవుతుంది. 500 mg తీసుకోండి. చరక సంహితలో రాశారు.', 'ginger tea relief 500 study', health=True)
    assert 'రిలీఫ్' in t and 'నయం' not in t and 'mg' not in t and 'చరక' not in t, (t, d)
    assert fact_filter('పదకొండు సంస్థలు చేరాయి. బిల్లీ ఇరవై మూడో పేషెంట్.', 'eleven institutions joined; Billy, the twenty-third patient')[1] == []
    assert fact_filter('ఇరవై ఐదు సంస్థలు చేరాయి.', 'eleven institutions')[1], 'spelled number not checked'
    assert fact_filter('దీని లక్ష్యం మంచిది. లక్షల మంది వాడతారు.', 'goal')[0] == 'దీని లక్ష్యం మంచిది.'
    t, d = fact_filter('కొంచెం రెస్ట్ తీసుకోండి. అల్లం టీ తాగండి.', 'rest posture', health=True, pregnancy=True); assert 'అల్లం' not in t and 'రెస్ట్' in t
    assert heal.json_reply('```json\n{"a": "x\ny", "b": [1,2,],}\n```')['b'] == [1, 2]
    try: heal.json_reply('sorry I cannot'); raise AssertionError('bad reply accepted')
    except heal.BadReply: pass
    assert {humans_sub(d)['id'] for d in range(4)} == {'m', 'a', 'b'}, 'rotation must cover m, a, b'
    tt = titles({'title_te': 'కొత్త ఫోన్', 'title_en': 'New phone'}, 'hyderabad', 'short'); assert '(Hyderabad style)' in tt['te'] and len(tt['te']) <= 93
    assert re.search(OK_LIC, 'CC BY 4.0') and re.search(OK_LIC, 'CC0') and not re.search(OK_LIC, 'GFDL')
    # clip pipeline: test clip -> piece must keep the frame fixed (scale+crop, no zoom filter / no moving crop)
    src = '/tmp/st_clip.mp4'
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=4', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', src], check=True, capture_output=True)
    lab = label_png('Pixel 11', 'Source: The Verge', 360, 640, '/tmp/st_lab.png')
    p = piece(src, 0.5, 60, lab, 360, 640, '/tmp/st_piece.mp4'); pr = heal.probe(p)['video']
    assert (pr['width'], pr['height']) == (360, 640) and abs(heal._dur(p) - 2.0) < 0.1, pr
    # NO crop, NO blur: a 16:9 clip in a 1080x1920 Short keeps its FULL width, upscale capped at 1.5x, black bars around it
    assert fit_size(1280, 720, 1080, 1920) == (1080, 606) and fit_size(640, 360, 1080, 1920) == (960, 540) and fit_size(3840, 2160, 1080, 1920) == (1080, 606)
    assert fit_size(720, 1280, 1080, 1920) == (1080, 1920) and fit_size(1280, 720, 1920, 1080) == (1920, 1080) and fit_size(480, 640, 1920, 1080) == (720, 960)
    fs, _ = fit_filter(1280, 720, 1080, 1920, 30)
    assert 'crop' not in fs and 'blur' not in fs and 'force_original_aspect_ratio=decrease' in fs and 'pad=1080:1920' in fs and 'color=black' in fs, fs
    src16 = '/tmp/st_clip169.mp4'  # 1280x720: white, 24 px red bars at the far left + right edges, 24 px green bars top + bottom
    subprocess.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'color=c=white:s=1280x720:r=30:d=2', '-vf',
                    'drawbox=x=0:y=0:w=24:h=720:color=red:t=fill,drawbox=x=1256:y=0:w=24:h=720:color=red:t=fill,'
                    'drawbox=x=0:y=0:w=1280:h=24:color=lime:t=fill,drawbox=x=0:y=696:w=1280:h=24:color=lime:t=fill',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', src16], check=True, capture_output=True)
    lab0 = label_png('', '', 1080, 1920, '/tmp/st_lab0.png')
    p16 = piece(src16, 0.0, 30, lab0, 1080, 1920, '/tmp/st_piece169.mp4'); assert FIT[p16] == (1080, 606)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '0.5', '-i', p16, '-frames:v', '1', '/tmp/st_169.png'], check=True, capture_output=True)
    fr = Image.open('/tmp/st_169.png').convert('RGB'); assert fr.size == (1080, 1920)
    red = lambda px: px[0] > 180 and px[1] < 90 and px[2] < 90
    assert red(fr.getpixel((4, 960))) and red(fr.getpixel((1075, 960))), 'left/right edge of the clip cut off (crop / zoom)'
    rows = [y for y in range(1920) if sum(fr.getpixel((540, y))) > 150]  # the picture region at the centre column
    assert abs((rows[-1] - rows[0] + 1) - 606) <= 4 and abs(rows[0] - 657) <= 4, (rows[0], rows[-1])  # full height, centred
    assert max(fr.getpixel((540, 200))) < 20 and max(fr.getpixel((540, 1700))) < 20, 'bars must be plain black (no blurred copy)'
    assert yavg(p16) > 150, 'brightness must be measured on the picture, not the black bars'
    # photo path (no keys -> Commons only): filters, Commons parsing, static still (every frame identical), frame plan
    assert not photo_ok('city street', 640, 900)[0] and not photo_ok('Apple logo', 2000, 1500)[0] and not photo_ok('phone ad screenshot', 2000, 1500)[0]
    assert not photo_ok('photo with watermark', 2000, 1500)[0] and not photo_ok('ai generated robot', 2000, 1500)[0]
    assert not photo_ok('robot arm', 2000, 1500, 'CC BY-SA 4.0')[0] and photo_ok('robot arm', 2000, 1500, 'CC BY 4.0')[0] and photo_ok('robot arm', 2000, 1500, 'Public domain')[0]
    ph = Photos(360, 640); ph.pexels = ph.pixabay = None
    assert ph._pexels('robot') == [] and ph._pixabay('robot') == []
    md = lambda lic: {'LicenseShortName': {'value': lic}, 'Artist': {'value': '<a>Jane Doe</a>'}}
    cj = {'query': {'pages': {
        '1': {'index': 1, 'title': 'File:Sundar Pichai 2023.jpg', 'imageinfo': [{'mime': 'image/jpeg', 'width': 2000, 'height': 3000, 'thumburl': 'https://u/1.jpg', 'descriptionurl': 'https://c/1', 'extmetadata': md('CC BY 4.0')}]},
        '2': {'index': 2, 'title': 'File:Google logo.svg', 'imageinfo': [{'mime': 'image/svg+xml', 'width': 2000, 'height': 2000, 'url': 'https://u/2.svg', 'extmetadata': md('Public domain')}]},
        '3': {'index': 3, 'title': 'File:Pichai talk.jpg', 'imageinfo': [{'mime': 'image/jpeg', 'width': 2000, 'height': 1500, 'thumburl': 'https://u/3.jpg', 'extmetadata': md('CC BY-SA 4.0')}]},
        '4': {'index': 4, 'title': 'File:Pichai small.jpg', 'imageinfo': [{'mime': 'image/jpeg', 'width': 600, 'height': 400, 'thumburl': 'https://u/4.jpg', 'extmetadata': md('CC0')}]},
        '5': {'index': 5, 'title': 'File:Data centre.jpg', 'imageinfo': [{'mime': 'image/jpeg', 'width': 3000, 'height': 2000, 'thumburl': 'https://u/5.jpg', 'extmetadata': md('CC0')}]}}}}
    cp = commons_photos(cj); assert [x['id'] for x in cp] == ['commons:File:Sundar Pichai 2023.jpg', 'commons:File:Data centre.jpg'], cp
    assert 'Jane Doe' in cp[0]['credit'] and 'CC BY 4.0' in cp[0]['credit'] and 'Wikimedia Commons' in cp[0]['credit']
    assert [x['id'] for x in commons_photos(cj, ['Sundar Pichai'])] == ['commons:File:Sundar Pichai 2023.jpg']
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (1200, 800), (40, 90, 160)); ImageDraw.Draw(im).rectangle((300, 200, 900, 600), fill=(240, 200, 60)); im.save('/tmp/st_photo.jpg')
    sp = still('/tmp/st_photo.jpg', 60, lab, 360, 640, '/tmp/st_still.mp4'); pr = heal.probe(sp)['video']
    assert (pr['width'], pr['height']) == (360, 640) and abs(heal._dur(sp) - 2.0) < 0.1, pr
    assert frame_motion(sp) < 1.5, 'photo must be static (no zoom / pan)'
    fr = Image.open('/tmp/fm_a.png').convert('RGB'); assert max(fr.getpixel((180, 40))) < 20 and max(fr.getpixel((180, 600))) < 20, 'photo bars must be plain black'
    pl = slots(int(20 * 30), 30, 4.5, 2); assert sum(f for _, f in pl) == 600 and [t for t, _ in pl].count('photo') == 2 and pl[0][0] == 'clip' and pl[-1][0] == 'clip'
    assert all(90 <= f <= 150 for t, f in pl if t == 'photo'), pl
    assert [t for t, _ in slots(200, 30, 4.5, 2)].count('photo') <= 1
    code = open(__file__).read(); assert ('zoom' + 'pan') not in code and ('Ken' + 'Burns(') not in code
    print('tech selftest ok'); return True

if __name__ == '__main__':
    a = sys.argv[1:]
    if '--selftest' in a: selftest(); raise SystemExit(0)
    kind = 'long' if 'long' in a else 'short'
    opt = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    if opt('--sub'): os.environ['HUMANS_SUB'] = opt('--sub')
    make(kind, int(opt('--slot')) if opt('--slot') else None, opt('--dialect'), '--no-upload' not in a and not os.environ.get('NO_UPLOAD'), opt('--out'))
