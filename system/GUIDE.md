# 📘 Complete Open-Source Blueprint: How `Daily` Is Built, Configured & Automated

Welcome! This single guide explains **every part of the `Daily` Malaysia & World newspaper system** in plain, beginner-friendly language — including our folder layout, news-gathering scripts, low-token AI prompt & templates, zero-backend PWA app, Cloudflare custom domain setup, and 24/7 Ubuntu automation.

---

## 1. Clean 2-Folder Repository Layout

To keep the GitHub front page clean and easy to browse (inspired by [`ruanyf/weekly`](https://github.com/ruanyf/weekly)), the entire repository is organized into just **two main folders**:

```text
Daily/
├── README.md                  # Front-page portal: 3 ways to read + auto-updated daily archive
├── LICENSE                    # Dual License: MIT (code) + CC BY-NC 4.0 (editorial articles)
├── docs/                      # 🌐 Everything served live at https://news.zwyco.com
│   ├── YYYY-MM-DD-en.md       # Daily English newspaper edition
│   ├── YYYY-MM-DD-zh.md       # Daily Chinese newspaper edition
│   ├── index.json             # Auto-generated catalog & sync timestamp for the PWA
│   ├── CNAME                  # Custom domain binding (news.zwyco.com)
│   ├── index.html             # Responsive iPhone / Android / Desktop PWA shell
│   ├── style.css              # System-adaptive Light/Dark newspaper layout
│   ├── markdown.js            # Dependency-free Markdown-to-HTML renderer
│   ├── app.js                 # Live sync verifier, Yu-shu/device audio reader & Settings
│   ├── sw.js                  # Offline Service Worker + live network probe bypass
│   ├── manifest.json          # Installable Home-Screen PWA metadata
│   └── icons/                 # Custom rising-sun newspaper app icons
└── system/                    # ⚙️ Complete Open-Source Generator Engine & Templates
    ├── GUIDE.md               # This complete beginner-to-pro documentation
    ├── PROMPT.md              # Exact copy-paste low-token AI prompt for daily runs
    ├── DISCLAIMER.md          # Full Malaysian Copyright Act 1987 s.13(2)(a) & non-advisory notice
    ├── config.json            # Newspaper desks, market tickers & window settings
    ├── requirements.txt       # Optional Python lxml dependency
    ├── run_news.sh            # 1-command daily runner (Mac interactive or Ubuntu cron)
    ├── templates/             # Fixed low-token Markdown templates (EN & ZH)
    │   ├── TEMPLATE-en.md
    │   └── TEMPLATE-zh.md
    ├── sources_catalog.py     # 90 RSS/Atom feeds across 7 Malaysia & World desks
    ├── official_resources.py  # 24 coded official Malaysian & global primary portals
    ├── collect_feeds.py       # Parallel RSS + Yahoo Finance + Hacker News collector
    ├── story_ledger.py        # Multilingual EN + Chinese bigram story deduplicator
    ├── wikimedia_lookup.py    # Legal Creative Commons portrait & landmark photo finder
    ├── paper_lookup.py        # OpenAlex & arXiv academic paper verifier
    ├── build_index.py         # Strict quality linter + index.json & README builder
    └── generate_audio.py      # Optional neural MP3 broadcast generator (7-day rolling cap)
```

---

## 2. How Daily News Generation Works (Low-Token Template Workflow)

Because the design, CSS, PWA, and Markdown templates are already built, **generating tomorrow's newspaper takes minimal AI tokens**:

1. **Collect Raw Feeds (`0 AI tokens`):**
   ```bash
   python3 system/collect_feeds.py daily
   ```
   Pulls 90 RSS/Atom feeds across 7 desks (Malaysia National, States, Business/SMEs, World News, Tech/AI, Health/Edu/Sports/Showbiz, and Worthwhile Malaysia Deals), deduplicates stories using bilingual Jaccard clustering, fetches Yahoo Finance market quotes, and writes `cache/latest_collected.json`.
2. **Fill the Fixed Templates (`Low AI tokens`):**
   Feed [`system/PROMPT.md`](PROMPT.md) + [`system/templates/`](templates/) to your AI coding agent (Antigravity, Claude, or Gemini). Because the AI simply fills a proven template rather than inventing HTML/SVG layouts, token usage stays low and formatting never breaks.
3. **Strict Quality Gate (`0 AI tokens`):**
   ```bash
   python3 system/build_index.py --strict
   ```
   Automatically checks that:
   - Titles are concise (`<= 52` chars EN, `<= 26` chars ZH).
   - Zero `wikipedia.org` links, zero broken `.svg` charts, zero inline prose `` `backticks` ``, and zero ambiguous `"国行"` terms exist.
   - At least 55 total links and 45 deep article/official portal URLs are cited.
   - Rebuilds `docs/index.json` and inserts the new date at the top of `README.md`.
4. **Push to GitHub (`Auto-updates Website & App in ~15s`):**
   ```bash
   git add docs/ README.md && git commit -m "publish: YYYY-MM-DD Daily" && git push
   ```

---

## 3. Key App Defaults & Design Choices Explained

| Feature | Default Setting | Why We Configured It This Way |
| :--- | :--- | :--- |
| **Theme (`🎨 Appearance`)** | **`Auto (Follow Device)`** | Uses `prefers-color-scheme: dark` with a real-time listener. If your iPhone or Mac is in Dark Mode, the app opens in Dark Mode automatically (can still be overridden manually in `⚙️`). |
| **Audio (`🎧 Listen`)** | **`Online Device Voice` (`Yu-shu` preferred for Chinese)** | Zero extra MB downloaded, zero GitHub repo storage bloat, highlights each paragraph live while speaking, and automatically picks Apple's natural **`Yu-shu` (`雨舒`)** Mandarin voice (or Siri/Natural voices) when available—while letting users pick any voice style in `⚙️`. |
| **iPhone & Mobile View** | **Single-Row Slim Bar + Auto-Hide on Scroll** | Fits all controls cleanly on one 48px bar without wrapping, respects iPhone notch/Dynamic Island safe areas, uses `16px` form controls so iOS Safari never zoom-jumps, and hides gently while scrolling down so 100% of the screen is for reading. |
| **Honest Sync Verification** | **`?live=1` Uncached Server Probe** | Standard PWAs often mask Wi-Fi failures with old cache. Our top status dot probes GitHub live with a 6.5s timeout: **🟢 Green** means confirmed up-to-date with GitHub; **🟠 Amber** warns immediately if Wi-Fi failed and an offline cached copy is shown. |

---

## 4. Custom Domain (`news.zwyco.com`) & Cloudflare Settings

1. **Cloudflare DNS Record:**
   - **Type:** `CNAME`
   - **Name:** `news`
   - **Target:** `zwyco.github.io` *(Note: pointing multiple future subdomains like `blog.zwyco.com` or `tools.zwyco.com` to `zwyco.github.io` will NEVER conflict—GitHub routes each subdomain using the `docs/CNAME` file inside each repository!)*
2. **Cloudflare Proxy & SSL Mode:**
   - Set **Proxy status** to **DNS Only (Grey Cloud)** for the first 3 minutes while adding `news.zwyco.com` in **GitHub → Settings → Pages → Custom domain**, wait for `"DNS check successful"`, and tick **✅ Enforce HTTPS**.
   - In Cloudflare **SSL/TLS → Overview**, set encryption mode to **`Full (strict)`** (never `Flexible`, which causes redirect loops). After `Enforce HTTPS` is active on GitHub, you can either keep Grey Cloud or switch Orange Cloud (`Proxied`) back ON.

---

## 5. Moving to 24/7 Hands-Free Automation on Ubuntu Later

Because GitHub stores 100% of your articles and `docs/index.json` tracks history in Git, you can switch between your Mac and your always-on Ubuntu desktop anytime with zero sync headaches:

```bash
# 1. Clone once on Ubuntu
git clone https://github.com/zwyco/Daily.git ~/DailyNews
cd ~/DailyNews && pip3 install -r system/requirements.txt

# 2. Optional daily 7:30 AM MYT cron job (crontab -e)
30 7 * * * cd $HOME/DailyNews && git pull --rebase && ./system/run_news.sh daily --push >> $HOME/DailyNews/cache/cron.log 2>&1
```
