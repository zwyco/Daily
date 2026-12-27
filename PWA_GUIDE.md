# 📱 Complete Beginner Guide: How Your Newspaper PWA Works & How to Connect `news.zwyco.com`

This guide explains **every single piece** of the Progressive Web App (PWA) inside `docs/` from scratch—assuming zero prior frontend framework experience—and walks you click-by-click through linking your custom domain **`news.zwyco.com`**.

---

## Part 1: The Big Idea (Why You Need Zero Backend Server)

Traditional news apps rent a monthly cloud server + MySQL database. Your app works smarter:
1. **GitHub Pages** turns your `docs/` folder into a free global website automatically.
2. Whenever you (or your Ubuntu cron job) generate tomorrow's news (`docs/2026-12-27-en.md` and `docs/2026-12-27-zh.md`), `python3 scripts/build_index.py` updates **`docs/index.json`**.
3. When any phone opens your app, JavaScript reads `index.json`, sees `"2026-12-27"`, fetches the `.md` text file, and draws the entire newspaper screen on the fly!

---

## Part 2: Every File We Built Inside `docs/` (Plain-English Tour)

Open `docs/` and you will see **6 tiny building blocks**:

| File | Size | Plain-English Job |
| :--- | :--- | :--- |
| **`docs/.nojekyll`** | 0 KB | **The GitHub Pages Switch.** By default, GitHub tries to process `.md` files with an old blog tool called Jekyll. Putting an empty `.nojekyll` file tells GitHub: *"Leave our raw `.md` files untouched so our JavaScript app can read them directly!"* |
| **`docs/index.html`** | ~4 KB | **The Skeleton.** Holds the top navigation bar (`中文 | EN` switch, date dropdown, search box, `A-/A+` font buttons, `🌙/☀️` theme button, `📲 App` install button) and an empty `<div id="article-body">` where today's news gets poured in. |
| **`docs/style.css`** | ~8 KB | **The Paint & Layout.** Defines CSS color variables (`--bg`, `--surface`, `--ink`) for both **Light Mode** (warm paper `#f8f7f3`) and **Dark Mode** (deep slate `#0b1120`), responsive mobile cards, and horizontally scrollable tables. |
| **`docs/markdown.js`** | ~7 KB | **The Translator (Markdown -> HTML).** Reads raw Markdown symbols (`## Heading`, `**bold**`, `| table |`, `[title](url)`, and `> [!TIP]` callout boxes) and converts them into clean HTML tags + extracts section headings for the sticky Desk Jump Bar. |
| **`docs/app.js`** | ~8 KB | **The Brain.** Fetches `./index.json`, remembers your chosen language/theme/font-size in `localStorage`, compares the newest date against `last_seen_date` to pop up the **"🔴 New Edition Out"** alert, runs instant keyword highlighting, and registers `sw.js`. |
| **`docs/manifest.json` + `docs/sw.js` + `docs/icons/`** | ~15 KB | **What Turns a Website Into an Installable Phone App (PWA).** `manifest.json` gives iOS/Android your app name (`MYNews`), full-screen standalone mode, and gold `MN DAILY` icons. `sw.js` (Service Worker) caches the app shell + opened articles on the phone so you can still read offline on a flight or MRT! |

---

## Part 3: How to Test the App Locally on Your Mac Anytime

Want to tweak `docs/style.css` or `docs/app.js` on your Mac and see changes instantly before pushing to GitHub?
1. Open **Terminal** on your Mac and run:
   ```bash
   cd ~/Downloads/newsproject/docs
   python3 -m http.server 8000
   ```
2. Open your browser to **`http://localhost:8000`** — that's your full PWA running locally! Press `Ctrl + C` in Terminal when finished.

---

## Part 4: Step-by-Step Beginner Guide to Link `news.zwyco.com`

Right now, GitHub Pages hosts your app for free at **`https://zwyco.github.io/MalaysianNews/`**.  
Because you own **`zwyco.com`**, linking **`news.zwyco.com`** takes **5 minutes** and costs **RM 0** (including free automatic `https://` SSL certificate!).

### Step 1: Add One `CNAME` Record Where You Manage `zwyco.com` DNS
Log in to where your domain `zwyco.com` DNS is managed (for example **Cloudflare**, **Namecheap**, **GoDaddy**, **Porkbun**, or **Squarespace Domains**):

1. Go to **DNS Settings / Manage DNS** for `zwyco.com`.
2. Click **Add Record** and fill in these exact 3 boxes:
   - **Type:** `CNAME`
   - **Name (or Host / Subdomain):** `news` *(do NOT type the whole `news.zwyco.com` unless your registrar asks for it—most auto-append `.zwyco.com`)*
   - **Target (or Points to / Value):** `zwyco.github.io` *(note: `zwyco.github.io` ONLY—do NOT put `/MalaysianNews` or `https://` here!)*
   - **Cloudflare Proxy Tip (Grey Cloud vs Orange Cloud):**
     - Start with **DNS Only (Grey Cloud)** for the first **2–5 minutes** while completing Step 2 below so GitHub's certificate bot can directly verify `zwyco.github.io` and unlock **Enforce HTTPS**.
     - Once GitHub shows **"DNS check successful"** and **Enforce HTTPS** is ticked: if you want Cloudflare's proxy/analytics (**Orange Cloud**), first go to Cloudflare **SSL/TLS → Overview** and set encryption mode to **`Full (strict)`** (never `Flexible`, which causes an infinite redirect loop!), then you can safely turn **Orange Cloud** back ON—or leave it **Grey Cloud** (GitHub Pages already includes Fastly global CDN & free SSL).
3. Click **Save**.

### Step 2: Tell GitHub Pages to Use `news.zwyco.com`
1. Open **https://github.com/zwyco/MalaysianNews/settings/pages** in your browser.
2. Scroll down to **Custom domain**.
3. Type **`news.zwyco.com`** and click **Save**.
   *(Behind the scenes, GitHub automatically creates a tiny file named `docs/CNAME` containing `news.zwyco.com` in your repo! Remember to run `git pull` on your Mac/Ubuntu afterwards so your local copy gets `docs/CNAME` too.)*
4. Wait **2 to 10 minutes** for `"DNS check successful"` to turn green, then tick the checkbox **✅ Enforce HTTPS**.

### Step 3: Install It & Customize Voice / Notifications Inside `⚙️ Settings`!
Open **`https://news.zwyco.com`** on your phone or computer and tap **`⚙️`** in the top-right corner:
- **Audio & Voice Style:** Switch anytime between **🎙 Studio MP3** (human-grade cloud neural news anchor) and **🗣 Online Voice** (zero data usage + pick your favorite Siri/Enhanced/Male/Female voice style).
- **Update Notifications (`🔔`):** Separated cleanly from App Install so you can enable or test alerts independently.
- **Device-Aware App Install (`📲`):** Automatically detects whether you are on **iPhone Safari**, **Android**, or **Desktop** and shows the exact install steps or 1-click button for that screen.

Done! Every time a new daily `.md` edition is pushed to GitHub, **`https://news.zwyco.com`** updates automatically within ~20 seconds!
