# 📘 Complete Open-Source Blueprint: How `Daily` Is Built, Configured & Automated (`deep-v2`)

Welcome! This guide explains **every part of the `Daily` Malaysia & World newspaper system** — our 1×/day zero-gap continuity architecture, 95+ feed collector with crisis radar & token-compact digest, `deep-v2` editorial standard, zero-backend PWA (`https://news.zwyco.com`), and hands-free Ubuntu server cron automation.

---

## 1. Clean 2-Folder Repository Layout

```text
Daily/
├── README.md                        # Front-page portal & auto-updated daily archive
├── README.zh.md                     # Chinese front-page portal & archive
├── LICENSE                          # Dual License: MIT (code) + CC BY-NC 4.0 (editorial)
├── .agents/skills/daily-news/       # Embedded v2 Agent Skill (auto-synced on git clone/pull)
├── docs/                            # 🌐 Everything served live at https://news.zwyco.com
│   ├── YYYY-MM-DD-en.md             # Daily English newspaper edition (`deep-v2`)
│   ├── YYYY-MM-DD-zh.md             # Daily Chinese newspaper edition (`deep-v2`)
│   ├── index.json                   # Auto-generated catalog & sync timestamp for the PWA
│   ├── CNAME                        # Custom domain binding (`news.zwyco.com`)
│   ├── index.html / style.css       # Responsive iPhone / Android / Desktop PWA shell
│   ├── markdown.js / app.js / sw.js # Zero-backend renderer, Part 0–3 nav & offline sync
│   └── icons/                       # Home-screen PWA icons
└── system/                          # ⚙️ Complete Open-Source Generator Engine & Templates
    ├── GUIDE.md                     # This complete architecture & Ubuntu deployment guide
    ├── PROMPT.md                    # Copy-paste `deep-v2` prompt (used by `run_news.sh`)
    ├── DISCLAIMER.md                # Copyright Act 1987 s.13(2)(a) & non-advisory notice
    ├── config.json                  # Desks, rolling window bounds & market tickers
    ├── active_threads.json          # Multi-day developing story ledger (5–10 active threads)
    ├── requirements.txt             # `lxml` + `certifi` (CA certs for macOS & Linux)
    ├── run_news.sh                  # Bulletproof 1x/day runner (flock + rebase + auto-heal + push)
    ├── templates/                   # Fixed `deep-v2` Markdown templates (EN & ZH)
    │   ├── TEMPLATE-en.md
    │   └── TEMPLATE-zh.md
    ├── sources_catalog.py           # 95+ feeds across 7 desks + Banking/Cyber crisis radars
    ├── official_resources.py        # Official Malaysian & global primary portals
    ├── collect_feeds.py             # Parallel collector + crisis scoring + `cache/brief_digest.md`
    ├── story_ledger.py              # Rolling window, published-URL dedup & crisis spotlight
    ├── wikimedia_lookup.py          # Legal Creative Commons portrait & landmark photo finder
    ├── paper_lookup.py              # OpenAlex, Hugging Face & arXiv academic verifier
    ├── build_index.py               # Strict `deep-v2` quality gate + index.json & README builder
    ├── push_github.py               # Sandbox-safe GitHub API publisher
    └── generate_audio.py            # Optional neural MP3 broadcast generator
```

---

## 2. Why a Single 1×/Day Run Never Misses Breaking News

A common flaw in daily news scripts is scanning only "today's top links" or dropping anything fetched earlier. `Daily` eliminates missed post-publish stories (e.g., a bank cyberattack or Cabinet reshuffle dropping 1 hour after publication) with **4 interlocked safeguards**:

1. **Dynamic Rolling Window (`last_published_at` + 12h Overlap Buffer):** `collect_feeds.py` reads the exact ISO `+08:00` timestamp of the previous edition from `docs/index.json` / frontmatter and automatically scans from `(last_published_at - 12h)` to `now` (42–72h floor/ceiling). Even if a server misses a day, the next run stretches up to 72h automatically.
2. **Post-Publish & Crisis Spotlight:** Every article published *strictly after* `last_published_at` is tagged `NEW-AFTER-LAST-EDITION` (+3.5 rank boost), and high-severity events (`cyberattack`, `outage`, `Maybank`, `Cabinet reshuffle`, `flood`, `BNM`, `网络攻击`, `瘫痪`, `内阁改组`, `水灾`, etc.) get a +4.0 crisis boost and surface at the very top of **`cache/brief_digest.md`**.
3. **Published-URL-Only Deduplication:** Only exact URLs that were *actually published* in the last 3 days' `docs/*.md` files are skipped — unpublished stories are never silently discarded.
4. **Multi-Day Active Thread Ledger (`system/active_threads.json`):** Ongoing stories (5–10 active threads) automatically inject dedicated EN + ZH follow-up RSS feeds every morning and appear in **Part 0 (`Previously → What Changed Now → What to Watch`)** until marked `resolved`.

---

## 3. Token-Optimized 1×/Day Pipeline (`deep-v2`)

1. **Collect & Pre-Rank (`0 AI tokens`, ~10–15s):**
   ```bash
   python3 system/collect_feeds.py daily
   ```
   Fetches 95+ feeds + Yahoo Finance + Hacker News + Hugging Face/arXiv + active thread radars, writes raw `cache/latest_collected.json`, and generates a compact **~25–35 KB `cache/brief_digest.md`** (cutting AI input tokens by ~60%).
2. **Synthesize `deep-v2` EN + ZH Editions:**
   - **30–38 substantial stories total** (zero bare 1-liner Fast-Wire dumps): Part 0 Catch-Up, Part 1 (4–5 Deep Features), Part 2 (22–28 full 3–5 sentence stories across Desks 1–7), optional Part 3 (max 6–8 two-sentence briefs).
   - Direct publisher URLs only (verified via `search_web` whenever a feed item uses a Google News redirect).
3. **Strict Quality Gate + Auto-Heal (`0 AI tokens`):**
   ```bash
   python3 system/build_index.py --strict
   ```
   Enforces `deep-v2` depth (`>= 160` chars EN / `>= 65` chars ZH per story), `>= 28` unique deep URLs, honest `story_count`, Part 0 presence, zero bare multi-link dumps, zero `"国行"` in ZH, zero prose backticks, and zero Wikipedia factual links. On Ubuntu cron, `run_news.sh` runs 1 automatic self-heal pass if any warning occurs.
4. **Deploy to GitHub Pages (`https://news.zwyco.com`):**
   `run_news.sh daily --push` commits `docs/`, `README.md`, `README.zh.md`, and `system/active_threads.json`, rebases cleanly against `origin/main`, and pushes live.

---

## 4. 24/7 Hands-Free Ubuntu Server Deployment (1×/Day Cron)

```bash
# 1. Clone once on Ubuntu
git clone https://github.com/zwyco/Daily.git ~/DailyNews
cd ~/DailyNews
python3 -m pip install -r system/requirements.txt

# 2. Verify headless collection works (~12 seconds)
./system/run_news.sh daily --collect

# 3. Install 1x/day 07:30 AM Malaysia Time cron job (`crontab -e`)
# Pin the exact model with DAILY_AGY_MODEL (`gemini-4-neon-high` or `gemini-4-neon-medium`):
TZ=Asia/Kuala_Lumpur
DAILY_AGY_MODEL=gemini-4-neon-high
30 7 * * * /home/YOUR_USER/DailyNews/system/run_news.sh daily --push >> /home/YOUR_USER/DailyNews/cache/cron.log 2>&1
```

*(Note: replace `YOUR_USER` with your actual Ubuntu username in `crontab -e`, since cron does not expand `$USER` automatically. Run `agy models` on Ubuntu anytime to confirm available model IDs.)*
