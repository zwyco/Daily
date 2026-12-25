# 🧠 Self-Learning Guide: How `MalaysianNews` Works Step-by-Step

You built this system with a clear philosophy: **master the content engine and base architecture first, keep everything backed up cleanly in GitHub, and build the PWA app on top later.**

This guide explains every layer in plain language so you can modify, debug, or move the project between any computer (**Mac** or **Ubuntu**) with total confidence.

---

## 1. Why Local Folders Are Disposable & GitHub Is the Truth

Right now on your Mac, this repo sits in `~/Downloads/newsproject` (or wherever you clone it).
- **Tracked in GitHub (Permanent):** `scripts/`, `config.json`, `reports/` (`en.md`, `zh.md`, `meta.json`, `index.json`), `README.md`, `LICENSE`, `DISCLAIMER.md`.
- **Ignored by `.gitignore` (Temporary Scratch):** `cache/latest_collected.json` and `cache/seen_local.db`.

**Why this solves syncing forever:**
1. Suppose you delete `~/Downloads/newsproject` tomorrow on your Mac. Nothing is lost once pushed—running `git clone https://github.com/zwyco/MalaysianNews.git` brings back 100% of your code AND every published report.
2. Why don't we need to sync a database file between Mac and Ubuntu? Look inside `scripts/story_ledger.py` -> `load_git_published_history()`. Instead of relying on a local database to remember past weeks' stories, Python reads `reports/*/*/meta.json` **directly from Git**! Any computer that runs `git pull` immediately knows everything covered in prior issues.

---

## 2. How the 4-Stage Pipeline Works

```text
[1. Configure]        [2. Collect & Cluster]         [3. Verify & Write]          [4. Index & Publish]
 config.json    ───►  scripts/collect_feeds.py  ───►  paper_lookup.py + AI  ───►  build_index.py + git push
 (weekly/daily)       • 11 domains (65+ feeds)        • Real OpenAlex/arXiv       • Checks quality & disclaimer
                      • Yahoo Finance (1d & 7d%)      • Writes separate           • Updates reports/index.json
                      • CJK + EN deduplication          en.md and zh.md             (ready for future PWA!)
```

### File-by-File Breakdown (What to edit when you want to tweak things)

1. **`config.json` — Your Control Knob**
   - Want more or fewer stories per week? Change `lead_deep_dives`, `all_field_radar_items`, or `curiosity_interludes`.
   - Want to track Gold, Palm Oil Futures (`FCPO`), or a specific stock? Add `[ "Label", "YahooSymbol" ]` to `market_tickers`.

2. **`scripts/sources_catalog.py` — Where News Comes From**
   - Organizes 65+ free RSS feeds across **11 domains** (`my_zh`, `my_en`, `my_bm`, `my_gov_law`, `my_states_infra`, `my_health_edu_soc`, `my_grassroots`, `asean_cn`, `global_macro`, `tech_ai_cyber`, `papers_sci`).
   - Notice `gnews("site:theedgemalaysia.com when:7d")`: sites that block or hide RSS feeds can still be queried cleanly via Google News RSS search filtered by `site:` and `when:7d` (`weekly`) or `when:2d` (`daily`)!

3. **`scripts/story_ledger.py` — How Duplicate News Is Merged**
   - **The CJK Bigram Trick (`tokenize_multilingual`):** English headlines split cleanly by spaces (`"JS-SEZ"`, `"semiconductor"`), while Chinese has no spaces between words. Splitting Chinese runs into overlapping 2-character bigrams (`"新柔"`, `"柔特"`, `"特区"`) lets us calculate **Jaccard similarity** (`|A ∩ B| / |A ∪ B|`) cleanly across both English and Chinese!
   - When 4 newspapers report the same event, they merge into 1 cluster with `multi_source_count = 4` and `alt_headlines`, boosting its `rank_score` so major national stories bubble to the top automatically.

4. **`scripts/paper_lookup.py` — How We Prevent Fake AI Citations**
   - LLMs often hallucinate paper titles if asked from memory. Running `python3 scripts/paper_lookup.py "query"` hits **OpenAlex** (`api.openalex.org/works`) and **arXiv** (`export.arxiv.org/api/query`) live, returning real DOIs, publication years, citation counts, and reconstructed abstracts.

5. **`scripts/build_index.py` — Your Future PWA Backend (Zero Server Needed!)**
   - Every time you add a new report folder (`reports/weekly/2026-W52/en.md` & `zh.md`), `build_index.py` checks that both files exist, contain curiosity interludes, ground-reality analysis, clickable links, and legal disclaimers, and writes `reports/index.json`.
   - **How your future PWA will work:** Your PWA frontend will simply fetch `reports/index.json` from GitHub Pages / raw GitHub. When `latest_weekly.issue_id` is newer than `localStorage.lastSeenIssue`, the PWA triggers an update notification and renders `en.md` or `zh.md`!

---

## 3. Daily Workflow Commands You Should Know

### A. On Your Mac (Right Now — Interactive Learning & Generation)
- **Generate the Weekly Report:** Open this folder in Antigravity and say *"Generate this week's MalaysianNews report"*, or run:
  ```bash
  python3 scripts/collect_feeds.py weekly
  ```
- **Generate an On-Demand Daily Report anytime breaking news happens:**
  Ask Antigravity *"Help me generate today's daily MalaysianNews edition"*, which runs:
  ```bash
  python3 scripts/collect_feeds.py daily
  ```
- **Push your new reports to GitHub:**
  ```bash
  python3 scripts/build_index.py
  git add .
  git commit -m "publish(weekly): 2026-W52 EN and ZH reports"
  git push
  ```

### B. Moving Automation to Your Always-On Ubuntu Desktop Later
Whenever you're ready for hands-free weekly runs on Ubuntu:
```bash
# 1. Clone once on Ubuntu
git clone https://github.com/zwyco/MalaysianNews.git ~/MalaysianNews
cd ~/MalaysianNews && pip3 install -r requirements.txt

# 2. Schedule Sunday 8:00 AM MYT automatic run + GitHub push via cron (crontab -e):
0 8 * * 0 cd $HOME/MalaysianNews && git pull --rebase && ./run_news.sh weekly --push >> $HOME/MalaysianNews/cache/cron.log 2>&1
```
