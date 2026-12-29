# 🤖 Daily Deep-Briefing Generation Prompt (`Daily · 每日早报 v2`)

Copy and paste the prompt below into Antigravity (or run `./system/run_news.sh daily --push` once per day on Ubuntu cron) to generate a rock-solid, zero-gap bilingual edition:

---

## 📋 Copy-Paste Prompt

```text
Follow the `daily-news` skill to generate today's Daily newspaper editions (`docs/YYYY-MM-DD-en.md` and `docs/YYYY-MM-DD-zh.md`) strictly using `system/templates/TEMPLATE-en.md` and `system/templates/TEMPLATE-zh.md`:

1. Pre-Flight Continuity & Compact Digest FIRST (Zero Missed Post-Publish News + Low Tokens):
   - Run `python3 system/collect_feeds.py daily` (generates token-compact `cache/brief_digest.md` + `cache/latest_collected.json`).
   - Read `cache/brief_digest.md` FIRST (do NOT dump the raw 250KB+ JSON into context unless you need one extra URL).
   - Pay special attention to `🚨 Post-Publish Breaking & Crisis Spotlight`, `🔄 Active Multi-Day Threads`, and `🗂 Recently Published Headlines` so every major story that broke AFTER yesterday's edition is guaranteed to appear in Part 0 / Part 1 without repeating unchanged news.

2. Targeted Verification (`search_web`):
   - Run parallel `search_web` checks to (a) resolve any `[GNews redirect]` items you select into their REAL direct publisher URLs, (b) verify latest updates on active threads in `system/active_threads.json`, and (c) double-check Malaysia breaking news (banks/cyber/outages, Cabinet/courts, floods, Bursa/Ringgit) in the last 36–48h.
   - Run `python3 system/official_resources.py` when linking official Malaysian/global portals.

3. Zero-Fluff `deep-v2` Writing Standard (Quality Over Empty Quantity):
   - Publish ~30–38 genuinely explained stories total (NOT 4 explained + 60 bare 1-liners!).
   - Include Part 0 (`🔄 Since Yesterday's Edition & Developing Threads` — Previously → What Changed Now → What to Watch), Part 1 (4–5 Deep Features with `👤` dossier & `💡 What Most People Don't Know`), Part 2 (22–28 full 3–5 sentence mini-briefings across Desks 1–7 — every story explains What Happened + Numbers + Why It Matters), and optional Part 3 (max 6–8 compact briefs with 2 full sentences each; ZERO bare headline-only Fast-Wire link dumps).
   - Every news story MUST link to its real deep publisher article URL (NEVER copy `news.google.com/rss/...` redirects and NEVER substitute an unrelated gov/media homepage for a news article).
   - Record accurate `edition_format: "deep-v2"`, `published_at`, `coverage_window`, and honest `story_count` in frontmatter.
   - Update `system/active_threads.json` with new/updated/resolved multi-day threads (keep 5–10 active threads max).
   - Keep all editorial bans: no `"国行"` in `-zh.md` (always write `国家银行（BNM）`), no inline code backticks in prose, no `wikipedia.org/wiki/` factual links, no `.svg` charts.

4. Validate & Publish:
   - Run `python3 system/build_index.py --strict` until `"warnings": []`, then deploy to `zwyco/Daily` (`main`) preserving `docs/CNAME`.
```
