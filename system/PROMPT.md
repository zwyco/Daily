# 🤖 Daily Deep-Briefing Generation Prompt (`Daily · 每日早报 v2`)

Copy and paste the prompt below into Antigravity (or run `./system/run_news.sh daily`) to generate a high-signal, zero-fluff bilingual edition with full continuity tracking:

---

## 📋 Copy-Paste Prompt

```text
Follow the `daily-news` skill to generate today's Daily newspaper editions (`docs/YYYY-MM-DD-en.md` and `docs/YYYY-MM-DD-zh.md`) strictly using `system/templates/TEMPLATE-en.md` and `system/templates/TEMPLATE-zh.md`:

1. Continuity & Catch-Up Audit FIRST (Never Miss Post-Publish News!):
   - Read `docs/index.json` (`updated_at`), the last 2 published EN editions in `docs/`, and `system/active_threads.json`.
   - Identify every unresolved developing story AND scan the full rolling window from (last_published_at - 12h) to now so nothing published after yesterday's edition is missed.

2. Multi-Source Verified Collection:
   - Run `python3 system/collect_feeds.py daily` (now with macOS SSL fixed + Banking/Cyber/Thread radars).
   - Cross-check with targeted `search_web` queries for (a) every active thread in `system/active_threads.json`, (b) Malaysia breaking news, banking/cyber incidents, floods, courts & Bursa in the last 36–48h, and (c) World/Tech/Sports/Deals.
   - Run `python3 system/official_resources.py` for government portals.

3. Zero-Fluff Deep Writing Standard (Quality Over Empty Quantity):
   - Target ~30–38 genuinely explained stories total (NOT 4 explained + 60 empty 1-liners!).
   - Include Part 0 (Developing Stories & Yesterday's Catch-Up), Part 1 (4–5 Deep Features with `👤` dossier & `💡 What Most People Don't Know`), Part 2 (22–28 full 3–5 sentence mini-briefings across all 7 desks—every single story explains What Happened + Numbers + Why It Matters), and optional Part 3 (max 6–8 compact briefs with 2 full sentences each; ZERO bare headline-only link dumps).
   - Every news story MUST link to its real deep publisher article URL (NEVER substitute an unrelated gov/portal homepage for a news article).
   - Record accurate `published_at`, `coverage_window`, and honest `story_count` in frontmatter.
   - Update `system/active_threads.json` with new/updated/resolved multi-day threads.
   - Keep existing bans: no `"国行"` in `-zh.md` (write `国家银行（BNM）`), no inline code backticks in prose, no `wikipedia.org/wiki/` factual citations, no `.svg` charts.

4. Validate & Publish:
   - Run `python3 system/build_index.py --strict` until `"warnings": []`, then run `python3 system/push_github.py "publish(daily): YYYY-MM-DD Daily EN & ZH edition"`.
```
