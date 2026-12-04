# Sai Agent browser robot - runs on GitHub Actions (free, unlimited for public repos).
# Everything private is encrypted: the phone encrypts the task to this run's one-time RSA key,
# and all progress/results are AES-GCM encrypted with the task key. Nothing readable is logged.
import os, sys, json, time, base64, re, urllib.request, urllib.error
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from playwright.sync_api import sync_playwright

REPO = os.environ['GITHUB_REPOSITORY']; TOK = os.environ['GITHUB_TOKEN']; BR = 'robot'
API = 'https://api.github.com/repos/' + REPO + '/contents/'
def gh(method, path, body=None):
    req = urllib.request.Request(API + path + ('' if method == 'PUT' else '?ref=' + BR), method=method, data=json.dumps(body).encode() if body else None,
        headers={'Authorization': 'Bearer ' + TOK, 'Accept': 'application/vnd.github+json', 'User-Agent': 'sai-robot'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise
def get(path):
    j = gh('GET', path)
    return (json.loads(base64.b64decode(j['content'])), j['sha']) if j and 'content' in j else (None, j and j.get('sha'))
def put(path, obj):
    for _ in range(4):
        _, sha = get(path)
        b = {'message': 'robot', 'branch': BR, 'content': base64.b64encode(json.dumps(obj).encode()).decode()}
        if sha: b['sha'] = sha
        try: return gh('PUT', path, b)
        except urllib.error.HTTPError as e:
            if e.code not in (409, 422): raise
            time.sleep(1.5)

def b64(x): return base64.b64encode(x).decode()
def ub64(x): return base64.b64decode(x)

def llm(keys, messages, shot=None):
    provs = []
    if keys.get('gemini'): provs.append(('https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', keys['gemini'], 'gemini-2.5-flash', True))
    if keys.get('groq'): provs.append(('https://api.groq.com/openai/v1/chat/completions', keys['groq'], 'meta-llama/llama-4-scout-17b-16e-instruct', True))
    if keys.get('groq'): provs += [('https://api.groq.com/openai/v1/chat/completions', keys['groq'], m, False) for m in ('openai/gpt-oss-120b', 'llama-3.3-70b-versatile', 'openai/gpt-oss-20b')]
    if keys.get('openrouter'): provs.append(('https://openrouter.ai/api/v1/chat/completions', keys['openrouter'], 'openai/gpt-oss-20b:free', False))
    last = ''
    for url, key, model, vis in provs:
        try:
            msgs = messages
            if vis and shot:
                last = messages[-1]
                msgs = messages[:-1] + [{'role': 'user', 'content': [{'type': 'text', 'text': last['content']}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + shot}}]}]
            h = {'Content-Type': 'application/json', 'User-Agent': 'sai-robot'}
            if key: h['Authorization'] = 'Bearer ' + key
            req = urllib.request.Request(url, data=json.dumps({'model': model, 'messages': msgs, 'temperature': 0.1, 'max_tokens': 1500}).encode(), headers=h)
            with urllib.request.urlopen(req, timeout=90) as r: j = json.loads(r.read())
            t = j['choices'][0]['message'].get('content') or ''
            if t.strip(): return t, model
        except Exception as e: last = str(e)[:120]
    raise RuntimeError(('All AI failed: ' + last) if last else 'AI key ledu – Settings lo free Groq leda Gemini key pettandi')

SNAP_JS = r"""() => {
  const out = []; let i = 0;
  document.querySelectorAll('[data-sai]').forEach(e => e.removeAttribute('data-sai'));
  const els = document.querySelectorAll('a,button,input,textarea,select,[role=button],[role=link],[role=tab],[role=menuitem],[role=checkbox],[role=option],[contenteditable=true],[onclick],summary,label');
  for (const e of els) {
    const r = e.getBoundingClientRect(); const st = getComputedStyle(e);
    if (r.width < 2 || r.height < 2 || st.visibility === 'hidden' || st.display === 'none' || r.bottom < 0 || r.top > innerHeight * 2.5) continue;
    e.setAttribute('data-sai', i);
    const txt = (e.innerText || e.value || e.getAttribute('aria-label') || e.getAttribute('placeholder') || e.getAttribute('title') || e.getAttribute('alt') || e.name || '').trim().replace(/\s+/g, ' ').slice(0, 80);
    let d = '[' + i + '] ' + e.tagName.toLowerCase() + (e.type && e.tagName !== 'BUTTON' ? ':' + e.type : '') + ' "' + (e.type === 'password' && e.value ? '***' : txt) + '"';
    if (e.tagName === 'INPUT' && e.placeholder) d += ' ph="' + e.placeholder.slice(0, 40) + '"';
    if (e.tagName === 'A' && e.href) d += ' -> ' + e.href.slice(0, 80);
    if (e.tagName === 'SELECT') d += ' options=' + Array.from(e.options).slice(0, 15).map(o => o.text.trim()).join('|');
    if (e.checked) d += ' (checked)';
    out.push(d); i++; if (i >= 160) break;
  }
  return { url: location.href, title: document.title, els: out.join('\n'), text: (document.body ? document.body.innerText : '').replace(/\n{2,}/g, '\n').slice(0, 3500) };
}"""

SYS = """You are Sai Agent's browser robot. You control a real Chrome browser to finish the user's task fully, like a careful human assistant.
Each turn you get the page (url, title, visible text, numbered interactive elements). Reply with ONE JSON object only:
{"thought":"short","action":"goto|click|type|press|select|scroll|back|wait|ask|done|fail","i":<element number>,"text":"...","url":"...","secret":false}
- goto: open url. click: click element i. type: type text into element i (clears first; add "enter":true to press Enter). press: key in text (e.g. Enter). select: choose option text in select i. scroll: text "down" or "up". wait: 2 seconds.
- ask: ask the user something you truly need (a login, password, OTP code, which option, approval to pay/submit/send). Put the question in text (simple Tenglish). Set "secret":true for passwords/OTP.
- Before any payment, purchase, booking, sending a message/email, posting, or deleting: ALWAYS ask for approval first with the exact details and price.
- done: task finished; text = clear report for the user in simple Tenglish of exactly what you did and what you saw (numbers, names, links). Only claim what you actually saw on the page.
- fail: cannot finish; text = honest reason in Tenglish and what the user can do.
- Before done: look again at the current page (and the screenshot) and make sure the result is really there. If not, keep working.
- If something is blocked (captcha, 'unusual traffic', login wall), try another site or way first; ask the user only when only they can help.
Start by going to the most direct site/URL for the task. Use search engines (https://duckduckgo.com/?q=...) when you don't know the site. Close cookie/popups. Never invent results."""

def main():
    tid = sys.argv[1]
    old, _ = get('robot/out/' + tid + '.json')
    if old and old.get('state') != 'queued': return
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = priv.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    put('robot/out/' + tid + '.json', {'state': 'ready', 'pub': pub, 't': time.time()})
    payload = None
    for _ in range(90):  # wait up to ~3 min for the phone to send the encrypted task
        p, _ = get('robot/msg/' + tid + '.task.json')
        if p: payload = p; break
        time.sleep(2)
    if not payload: put('robot/out/' + tid + '.json', {'state': 'expired'}); return
    k = priv.decrypt(ub64(payload['k']), padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    aes = AESGCM(k)
    task = json.loads(aes.decrypt(ub64(payload['iv']), ub64(payload['c']), None))
    def enc(obj):
        iv = os.urandom(12); return {'iv': b64(iv), 'c': b64(aes.encrypt(iv, json.dumps(obj).encode(), None))}
    log = []
    def status(state, extra=None):
        o = {'state': state, 'log': log[-25:]}; o.update(extra or {})
        put('robot/out/' + tid + '.json', {'state': state, 't': time.time(), 'e': enc(o)})
    keys = task.get('keys', {})
    vault_key = ub64(task['vault']) if task.get('vault') else None
    state_file = None
    if vault_key:  # restore saved logins (cookies) from earlier runs
        s, _ = get('robot/vault/state.json')
        if s:
            try:
                st = AESGCM(vault_key).decrypt(ub64(s['iv']), ub64(s['c']), None)
                state_file = '/tmp/state.json'; open(state_file, 'wb').write(st)
            except Exception: log.append('Old login data open kaaledu, kotha ga start.')
    ans_n = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel=os.environ.get('ROBOT_CHANNEL', 'chrome') or None, headless=os.environ.get('DISPLAY') is None, args=['--disable-blink-features=AutomationControlled'])
        ctx = br.new_context(storage_state=state_file, viewport={'width': 1280, 'height': 900}, locale='en-IN', timezone_id='Asia/Kolkata',
                             user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
        ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});window.chrome=window.chrome||{runtime:{}};Object.defineProperty(navigator,'languages',{get:()=>['en-IN','en','te']});")
        page = ctx.new_page()
        ctx.on('page', lambda p: None)
        hist = [{'role': 'system', 'content': SYS}, {'role': 'user', 'content': 'TASK: ' + task['task'] + '\nNow: ' + time.strftime('%Y-%m-%d %H:%M') + ' IST'}]
        result = None
        for step in range(1, 46):
            try:
                if len(ctx.pages) > 1 and ctx.pages[-1] != page: page = ctx.pages[-1]
                page.wait_for_load_state('domcontentloaded', timeout=8000)
            except Exception: pass
            try: snap = page.evaluate(SNAP_JS)
            except Exception: snap = {'url': page.url, 'title': '', 'els': '', 'text': ''}
            obs = 'STEP ' + str(step) + '\nURL: ' + snap['url'] + '\nTITLE: ' + snap['title'] + '\nTEXT:\n' + snap['text'] + '\nELEMENTS:\n' + snap['els']
            msgs = hist + [{'role': 'user', 'content': obs}]
            try: cur = b64(page.screenshot(type='jpeg', quality=45))
            except Exception: cur = None
            try: out, model = llm(keys, msgs, cur)
            except Exception as e: result = {'ok': False, 'text': 'AI pani cheyyaledu: ' + str(e)[:150]}; break
            m = re.search(r'\{[\s\S]*\}', out)
            try: a = json.loads(m.group(0)) if m else {}
            except Exception: a = {}
            act = a.get('action', '')
            hist.append({'role': 'user', 'content': 'STEP ' + str(step) + ' at ' + snap['url'] + ' (' + snap['title'][:60] + ')'})
            hist.append({'role': 'assistant', 'content': json.dumps({k: ('***' if a.get('secret') and k == 'text' else v) for k, v in a.items()})})
            if len(hist) > 40: hist = hist[:2] + hist[-36:]
            log.append(str(step) + '. ' + (a.get('thought') or act)[:120])
            try:
                el = (lambda: page.locator('[data-sai="%s"]' % a.get('i')).first)
                if act == 'goto': page.goto(a.get('url') or a.get('text'), timeout=30000)
                elif act == 'click': el().click(timeout=8000)
                elif act == 'type':
                    el().fill(str(a.get('text', '')), timeout=8000)
                    if a.get('enter'): page.keyboard.press('Enter')
                elif act == 'press': page.keyboard.press(a.get('text') or 'Enter')
                elif act == 'select': el().select_option(label=a.get('text'), timeout=8000)
                elif act == 'scroll': page.mouse.wheel(0, -800 if a.get('text') == 'up' else 800)
                elif act == 'back': page.go_back()
                elif act == 'wait': time.sleep(2)
                elif act == 'ask':
                    ans_n += 1
                    shot = b64(page.screenshot(type='jpeg', quality=35))
                    status('ask', {'q': a.get('text', ''), 'secret': bool(a.get('secret')), 'n': ans_n, 'shot': shot})
                    reply = None
                    for _ in range(300):  # up to 10 min
                        r, _ = get('robot/msg/' + tid + '.a' + str(ans_n) + '.json')
                        if r: reply = json.loads(aes.decrypt(ub64(r['iv']), ub64(r['c']), None)).get('a'); break
                        time.sleep(2)
                    if reply is None: result = {'ok': False, 'text': 'Meeru 10 min lo answer ivvaledu, aapesa.'}; break
                    secret_val = reply if a.get('secret') else None
                    hist.append({'role': 'user', 'content': 'USER ANSWER: ' + ('(secret value given; to enter it, use action "type" with text "{{SECRET}}")' if secret_val else reply)})
                    if secret_val: task['_secret'] = secret_val
                    status('running')
                elif act == 'done': result = {'ok': True, 'text': a.get('text', 'Ayyindi.')}; break
                elif act == 'fail': result = {'ok': False, 'text': a.get('text', 'Kudaraledu.')}; break
                else: hist.append({'role': 'user', 'content': 'Invalid reply. Reply with one JSON object.'})
                if act == 'type' and '{{SECRET}}' in str(a.get('text')) and task.get('_secret'):
                    el().fill(task['_secret'], timeout=8000)
                    if a.get('enter'): page.keyboard.press('Enter')
                time.sleep(1.2)
            except Exception as e:
                hist.append({'role': 'user', 'content': 'ACTION ERROR: ' + str(e).split('\n')[0][:200]})
            if step % 3 == 0: status('running')
        if result is None: result = {'ok': False, 'text': '45 steps lo poorthi avvaledu. Task ni chinna parts ga cheppandi.'}
        if not result.get('ok') and not task.get('_retried') and 'answer ivvaledu' not in result.get('text', '') and 'AI pani' not in result.get('text', ''):
            task['_retried'] = True; log.append('Modati daari fail: ' + result['text'][:100] + ' – vere daarilo malli try chestunna.')
            status('running')
            hist = hist[:2] + [{'role': 'user', 'content': 'Your first attempt failed: ' + result['text'] + '. Try a DIFFERENT approach/site now. Do not repeat the same steps.'}]
            result = None
            for step in range(46, 76):
                try: snap = page.evaluate(SNAP_JS)
                except Exception: snap = {'url': page.url, 'title': '', 'els': '', 'text': ''}
                try: cur = b64(page.screenshot(type='jpeg', quality=45))
                except Exception: cur = None
                obs = 'STEP ' + str(step) + '\nURL: ' + snap['url'] + '\nTITLE: ' + snap['title'] + '\nTEXT:\n' + snap['text'] + '\nELEMENTS:\n' + snap['els']
                try: out, model = llm(keys, hist + [{'role': 'user', 'content': obs}], cur)
                except Exception as e: result = {'ok': False, 'text': 'AI pani cheyyaledu: ' + str(e)[:150]}; break
                m = re.search(r'\{[\s\S]*\}', out)
                try: a = json.loads(m.group(0)) if m else {}
                except Exception: a = {}
                act = a.get('action', ''); log.append(str(step) + '. ' + (a.get('thought') or act)[:120])
                hist.append({'role': 'user', 'content': 'STEP ' + str(step) + ' at ' + snap['url']}); hist.append({'role': 'assistant', 'content': json.dumps(a)})
                if len(hist) > 40: hist = hist[:3] + hist[-36:]
                try:
                    el = page.locator('[data-sai="%s"]' % a.get('i')).first
                    if act == 'goto': page.goto(a.get('url') or a.get('text'), timeout=30000)
                    elif act == 'click': el.click(timeout=8000)
                    elif act == 'type':
                        el.fill(str(a.get('text', '')).replace('{{SECRET}}', task.get('_secret', '')), timeout=8000)
                        if a.get('enter'): page.keyboard.press('Enter')
                    elif act == 'press': page.keyboard.press(a.get('text') or 'Enter')
                    elif act == 'select': el.select_option(label=a.get('text'), timeout=8000)
                    elif act == 'scroll': page.mouse.wheel(0, -800 if a.get('text') == 'up' else 800)
                    elif act == 'back': page.go_back()
                    elif act in ('done', 'fail', 'ask'):
                        result = {'ok': act == 'done', 'text': a.get('text', '') if act != 'ask' else 'Rendo daarilo mee help kavali: ' + a.get('text', '') + ' – malli task ivvandi, answer tho.'}; break
                    time.sleep(1.2)
                except Exception as e: hist.append({'role': 'user', 'content': 'ACTION ERROR: ' + str(e).split('\n')[0][:200]})
                if step % 3 == 0: status('running')
            if result is None: result = {'ok': False, 'text': 'Rendu daarullo kuda poorthi avvaledu. Task ni chinna parts ga cheppandi.'}
        try: shot = b64(page.screenshot(type='jpeg', quality=40))
        except Exception: shot = ''
        if vault_key:
            try:
                ctx.storage_state(path='/tmp/state.json'); iv = os.urandom(12)
                put('robot/vault/state.json', {'iv': b64(iv), 'c': b64(AESGCM(vault_key).encrypt(iv, open('/tmp/state.json', 'rb').read(), None))})
            except Exception: pass
        result['url'] = page.url
        status('done', {'result': result, 'shot': shot})
        br.close()

if __name__ == '__main__':
    try: main()
    except Exception as e:
        print('robot error (details hidden)'); sys.exit(1)
