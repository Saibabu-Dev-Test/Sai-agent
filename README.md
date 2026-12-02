# 🤖 Sai Agent – nee own free AI agent (phone lo matrame setup)

Termux ledu, server ledu, dabbulu levu. Chrome lo open chesi "Add to Home screen" cheste app laaga pani chestundi.
Free AI keys (Groq, Gemini) tho chat, memory, reminders, images, voice – anni phone lo ne.

---

## 📱 Setup (anni phone lo, Chrome lo, anni free)

**1) GitHub account**
- Chrome lo https://github.com/signup open cheyyi → email, password, username pettu → verify cheyyi.
- Nee **username** gurthu pettuko (link lo vasthundi).

**2) Kotha repo "sai-agent"**
- github.com lo **+** (pina) → **New repository**.
- Name: `sai-agent` → **Public** select cheyyi → **Create repository**.

**3) Files upload**
- `sai-agent-pwa.zip` ni phone lo download chesko.
- **Files** app (Files by Google) → zip mida tap → **Extract** → oka folder vasthundi.
- github.com lo nee `sai-agent` repo open cheyyi → **Add file → Upload files** → **choose your files**.
- Folder lopala unna **anni files** select cheyyi (index.html, app.js, sw.js, manifest.json, version.json, icon-192.png, icon-512.png, README.md).
  ⚠️ Files repo **root** lo undali (folder lopala kaadu).
- Kinda **Commit changes** nokku.

**4) GitHub Pages on cheyyi**
- Repo lo **Settings → Pages**.
- Source: **Deploy from a branch** → Branch: **main**, folder: **/ (root)** → **Save**.
- 1–2 nimishalu wait cheyyi.

**5) App open & install**
- Chrome lo open: `https://<nee-username>.github.io/sai-agent/`
- **⋮ (3 dots) → Add to Home screen / Install app** → Install.
- Ippudu home screen lo **Sai Agent** icon vasthundi 🎉

**6) Free AI keys pettu**
- **Groq (main, fast):** https://console.groq.com/keys → login → **Create API Key** → copy.
- **Gemini (backup):** https://aistudio.google.com/apikey → **Create API key** → copy.
- App open cheyyi → first time Settings screen vasthundi (leda ⚙️) → keys paste → **Save** → **🧪 Test AI**.
- (Optional) OpenRouter key: https://openrouter.ai/keys – `:free` models matrame.

🔒 **Privacy:** Nee keys, chat, memory anni **ee phone lo ne** (browser localStorage) untayi. Keys **AI provider ki tappa ekkadiki vellavu** (Groq / Google / OpenRouter). GitHub ki kuda vellavu. Export file lo keys untayi – aa file evvariki pampakandi.

---

## 💬 Ela vaadali

- Tenglish, Telugu, English – edaina type cheyyi, ade style lo reply vasthundi.
- 🎤 mic – Settings lo Telugu (te-IN) / English (en-IN) select cheyyi. 🔊 TTS on cheste reply chaduvutundi.
- "Naa favourite food biryani" → 🧠 Memory lo save. 🧠 button lo chudochu / delete cheyyochu.
- "Repu 7am ki gym reminder pettu" → ✅ To-do + ⏰ reminder. Settings lo 🔔 notifications allow cheyyi.
  (Reminder ravalante app open ga leda recent ga background lo undali – idi web app limit.)
- "Oka cat bike nadupthunna photo create cheyyi" leda `/img cat riding a bike` → 🎨 image.
- Code vasthe **Copy** button untundi. Reply aapali ante ■ (stop).
- ⚙️ Settings → Export / Import JSON = full backup.

**Commands:** `/help` `/img <prompt>` `/upgrade <em maarchali>` `/rollback` `/clear` `/export` `/health`

---

## 🩺 Self-heal (auto ga fix chesukuntundi)

- Groq lo oka model limit (429) aithe next model ki maaruthundi → Gemini → OpenRouter → Pollinations (no key).
  Fail ayina provider ni 10 min skip chestundi. 20 sec lo reply raakapothe next ki veltundi.
- Errors anni 🩺 **Health** lo log avthayi. Data corrupt aithe backup teesi reset chestundi.
- Kotha app.js rendu sarlu load avvakapothe, paatha working version (**last-known-good**) automatic ga load chesi pina banner chupistundi.
- Emaina problem aithe 🩺 → **🔧 Fix it** (cache clear + service worker reset + reload). Chat/keys safe.

## 🔄 Auto update

- App open chesinappudu + prathi 6 gantalaki `version.json` check chestundi.
- Kotha version unte download chesi, paatha app.js ni safe copy ga petti, reload chestundi: **"Kotha version vachindi, update ayyindi"** 🎉
- Nuvvu GitHub lo files maarchi `version.json` lo version penchithe (ex: `1.0.0` → `1.0.1`), phone lo auto update avthundi.

---

## 🛠️ Self-improve (optional) – `/upgrade`

App ni chat nunchi ne improve cheyyochu. Example: `/upgrade header lo current time chupinchu`

**Setup:**
1. https://github.com/settings/personal-access-tokens/new (Fine-grained token).
2. Name: `sai-agent-app`, Expiration: 90 days (leda nee ishtam).
3. **Repository access → Only select repositories → `sai-agent` matrame** select cheyyi.
4. **Permissions → Repository permissions → Contents → Read and write**. Inka emi ivvaku.
5. **Generate token** → copy → app ⚙️ Settings → *Self-improve* lo token, owner (nee username), repo `sai-agent` pettu → Save.

⚠️ **WARNING:** Token ki **sai-agent repo ki matrame** access ivvu. "All repositories" select cheyyaku. Token evvariki share cheyyaku. Token ee phone localStorage lo matrame untundi.

**Ela pani chestundi:**
- `/upgrade <change>` → GitHub nunchi app.js testundi → AI changes suggest chestundi → syntax check (`new Function`) → fail aithe refuse.
- **👀 Preview** = changes (red/green) + kotha version live test (data save avvadu).
- **✅ Apply** nokkithe ne commit: app.js + version.json (version +1). GitHub Pages 1–2 min lo deploy → phone auto update.
- Problem vasthe `/rollback` → mundu commit lo unna app.js ni malli pettestundi (Apply nokkali).
- Tip: `/upgrade` ki **Gemini key** best (pedda file ki Groq free limit chaaladu).

---

## ❓ Problems

| Problem | Fix |
|---|---|
| 404 page | Pages on chesava? 2 min wait. Files root lo unnaya? Link lo username correct aa? |
| "Anni AI providers fail" | Keys correct ga copy chesava? 🩺 Health chudu. Groq daily limit aithe Gemini pani chestundi. |
| Pollinations slow / weird reply | Adi key-less backup – 45 sec ki 1 reply matrame. Groq key pettu. |
| Mic pani cheyyatledu | Chrome ki mic permission ivvu (site settings). |
| Reminder notification raaledu | Settings lo 🔔 on, Android lo Chrome notifications allow. App poorthi ga close aithe raadu. |
| App blank / old | 🩺 → 🔧 Fix it. Leda Chrome lo site data clear (data poyuddi – mundu Export cheyyi). |

Files: `index.html` (UI + boot watchdog), `app.js` (agent), `sw.js` (offline + updates), `manifest.json`, `version.json`, icons.
Vanilla JS, libraries levu, build step ledu. First load tarvatha offline lo kuda open avthundi (AI ki internet kavali).
