---
name: daily-news
description: >-
  Generate, update, validate, and deploy high-depth bilingual English and Chinese
  Malaysia & World daily newspaper editions for the user's `Daily` project
  (`https://github.com/zwyco/Daily`, live PWA at `https://news.zwyco.com`) with
  continuous multi-day story tracking and zero-gap post-publish catch-up. Activate
  whenever the user asks to generate today's or this week's news, add a same-day
  breaking update, update `zwyco/Daily`, or publish a new `Daily` edition.
---

# `Daily` Advanced Newspaper Generation, Continuity & Deployment Runbook (v2)

This runbook enforces two non-negotiable principles:
1. **Zero Missed News (Continuous Rolling Coverage):** Never generate an edition in isolation. Always anchor coverage to the exact timestamp of the previous edition (`last_published_at` with a 12-hour overlap buffer) and explicitly follow up on every ongoing multi-day story so breaking events that drop 1 hour after publication (e.g., bank cyberattacks, outages, cabinet shifts, floods) are **always** caught.
2. **Zero Empty 1-Liners (Depth Over Fake Volume):** Readers learn nothing from 60 bare headline links. Publish **28–38 substantial, self-contained stories** where **every single story** explains what happened, key numbers, and why it matters—backed by real, verified deep article URLs.

---

## 1. Locate Checkout & Run Mandatory Continuity Audit (BEFORE Searching)

- **Default Mac checkout:** `/Users/metapro/Downloads/newsproject` (git remote `https://github.com/zwyco/Daily.git`).
- If working on another machine without that folder, check the current workspace root or clone via `gh repo clone zwyco/Daily`.
- **Read these 4 files FIRST every single run:**
  1. `docs/index.json` — note `updated_at` and the latest edition's `published_at` timestamp (MYT `+08:00`).
  2. The **last 2 published English editions** in `docs/` (`YYYY-MM-DD-en.md`) — note major stories already covered (avoid stale copy-paste) AND any unresolved cliffhangers or breaking incidents that need follow-up.
  3. `system/active_threads.json` — list every `"status": "active"` multi-day thread that **MUST** be checked for new developments today.
  4. `system/templates/TEMPLATE-en.md` and `system/templates/TEMPLATE-zh.md`.

Compute the exact rolling coverage window:
- **Start:** `last_published_at` minus a **6–12 hour overlap buffer** (or at least 42 hours back if no timestamp exists).
- **End:** Current Malaysia Time (`MYT`, `UTC+8`).

---

## 2. Gather Verified News (90+ Live Feeds + Targeted Catch-Up Search)

### Step 2A — Run the Live Multi-Desk Collector
Run inside `/Users/metapro/Downloads/newsproject`:

```bash
python3 system/collect_feeds.py daily
```

- `collect_feeds.py` automatically resolves macOS/Linux CA certificates, computes the dynamic rolling window from `docs/index.json`, deduplicates **only against URLs actually published in the last 3 days** (never silently dropping unpublished stories), pulls 90+ Malaysian & World RSS feeds (including dedicated **Malaysia Banking/Payments/Outage**, **MyCERT/Cyber**, and **Active Thread Follow-Up** feeds), and writes `cache/latest_collected.json`.
- Inspect `cache/latest_collected.json` (`stats`, `continuity`, `markets`, `domains.desk0_developing_threads`, and `domains.desk1..desk7`).

### Step 2B — Mandatory Parallel Cross-Check & Catch-Up Searches (`search_web`)
Even when `collect_feeds.py` succeeds (and **especially** if sandbox network limits block some feeds), ALWAYS run parallel `search_web` verification calls covering these 3 blind-spot layers:
1. **Active Thread & Post-Publish Catch-Up Queries:** One targeted query per active thread in `system/active_threads.json` + any unresolved story from the last 2 editions (e.g., `"Maybank cyberattack OR outage latest"`, `"Malaysia Cabinet reshuffle latest"`, `"Malaysia flood evacuees latest"`).
2. **Malaysia Critical Crisis & Breaking Radar (Last 24–48h):** Explicitly check Malaysia breaking news across English & Chinese press (The Star, The Edge, FMT, NST, Bernama, Malaysiakini, Sin Chew, China Press, Oriental Daily, eNanyang, Soyacincau, Lowyat) for:
   - Banking/payment/telco/airport/immigration outages, cyberattacks, data breaches, or major scams
   - Politics, Istana Negara, Cabinet, Parliament, Courts & MACC (`SPRM`)
   - States (Penang, Johor, Sarawak, Sabah, Klang Valley, East Coast), floods & transport
   - Bursa (`FBM KLCI`), BNM Ringgit rates, LHDN/taxes, fuel, SMEs & cost of living
3. **World, Tech/AI, Health/Sports & Worthwhile Deals:** Major international events (+ concrete Malaysia impact), AI/chips/cybersecurity, MOH/education/badminton/football, and verified Malaysian rebates/tax deadlines (only keep active deadlines; drop expired promos).

Also run `python3 system/official_resources.py` when linking official Malaysian/global portals (BNM, Bursa, LHDN, PTPTN, MeRITS, InfoBanjir, SemakMule, KWSP i-Lindung) and `python3 system/wikimedia_lookup.py` if you need a legal Wikimedia Commons photo URL.

---

## 3. Write Both Editions Under the `deep-v2` Quality Standard

Create `docs/YYYY-MM-DD-en.md` and `docs/YYYY-MM-DD-zh.md` strictly following `system/templates/TEMPLATE-en.md` and `system/templates/TEMPLATE-zh.md` with `edition_format: "deep-v2"`.

### Structure & Depth Budget (~28–38 Substantive Stories Total)
- **Frontmatter (Mandatory):**
  - `edition_format: "deep-v2"`
  - `published_at: "YYYY-MM-DDTHH:MM:00+08:00"` (exact MYT generation time)
  - `coverage_window: "YYYY-MM-DD HH:MM MYT to YYYY-MM-DD HH:MM MYT"`
  - `story_count`: **honest count** of actual stories across Part 0 + Part 1 + Part 2 + Part 3 (enforced within `±6` by validator)
  - `title`: punchy hook (`<= 52` chars EN, `<= 26` chars ZH)
- **🔄 Part 0: Since Yesterday's Edition & Developing Threads (2–5 items):**
  - Covers (a) major breaking news that happened *after* yesterday's publication hour, and (b) verified updates on active threads from `system/active_threads.json`.
  - Format every item as **Previously → What Changed Now → What to Do / Watch Next** (mark concluded threads `[RESOLVED]` / `【已结案】`).
- **🔥 Part 1: Front-Page Deep Features (4–5 major stories, 180–300 words each):**
  - Full self-contained narrative: what happened, exact numbers/dates, **Real Malaysian Ground Impact**, at least 1 `👤` background dossier, and `💡 What Most People Don't Know / 多数人不知道的冷知识`.
- **🗞 Part 2: Complete 7-Desk Explained Briefing (22–28 full stories — ZERO 1-liners!):**
  - Every numbered item across Desks 1–7 MUST be **3–5 complete sentences** (`>= 160` chars EN / `>= 65` chars ZH): **Core Fact & Numbers + Context/Reason + Why It Matters to You**.
  - Desk 4 (World) stories MUST end with explicit **Malaysia Impact / 大马影响**.
  - Desk 7 (Deals) MUST include expiry date & eligibility; do NOT copy-paste unchanged deals every day unless entering the final 72-hour countdown.
- **⚡ Part 3: Compact Verified Briefs (Optional, max 6–8 items):**
  - Each item MUST have **2 full explanatory sentences**.
  - **STRICTLY BANNED:** Bare multi-link Fast-Wire dumps (`[headline](url) · [headline](url) · [headline](url)`) and static portal-directory filler links!

### Source Authenticity & Mandatory Editorial Bans (Enforced by `build_index.py --strict`)
- **Real Deep Article URLs Only:** Every numbered news story MUST link to its actual publisher article URL (`>= 28` unique deep URLs total). **NEVER** substitute an unrelated government or media homepage (`mof.gov.my`, `mti.gov.sg`, `mycert.org.my`, `techcrunch.com/`, `imf.org/...`) as a fake news citation! Official government portals belong in the `🛠 Practical Portals` callout or as a *secondary* action link beside the real news article link.
- **Fact-check current Malaysian Cabinet portfolios** (e.g., verify PM, DPM, Finance Minister, Home Minister, and any reshuffle updates live—never guess outdated titles).
- **Banned in `-zh.md`:** Never write `"国行"` (ambiguous with Mainland China); always write **`国家银行（BNM）`**.
- **Banned in all `.md` prose:** Never use inline code backticks `` `...` `` (readers mistake grey pills for broken buttons), never cite `wikipedia.org/wiki/` for facts (Wikimedia Commons photo URLs are fine), and never use raw `.svg` charts (use Markdown tables and GitHub `[!TIP]`/`[!NOTE]`/`[!IMPORTANT]` callouts).
- Include cover photo + at least 1 inline image, `👤` dossier, `💡` curiosity callout, `🎁` deals desk, and the legal disclaimer footer linking to `../system/DISCLAIMER.md` and `../LICENSE`.

---

## 4. Same-Day Breaking Update Mode (When News Breaks Hours After Publishing)

If `docs/YYYY-MM-DD-en.md` and `docs/YYYY-MM-DD-zh.md` **already exist for today** and the user asks to refresh/add breaking news that happened later today:
1. Read today's existing `-en.md` and `-zh.md`—do **not** wipe out valid stories already published today.
2. Add a prominent timestamped **`🔴 Breaking Update (HH:MM MYT)`** numbered entry at the very top of **Part 0** (and promote to Part 1 if it is a major national/global crisis) in both EN and ZH editions.
3. Update `published_at`, `coverage_window`, `story_count`, and `summary` in frontmatter, plus `system/active_threads.json`.
4. Re-run validation and deploy—the PWA (`https://news.zwyco.com`) automatically detects the updated `docs/index.json` `updated_at` timestamp and alerts readers!

---

## 5. Update `system/active_threads.json` (Close the Memory Loop!)

Before validating, ALWAYS update `/Users/metapro/Downloads/newsproject/system/active_threads.json`:
- Update `updated_at` (ISO `+08:00`).
- For each existing active thread: update `last_covered_date` and `last_status`, or set `"status": "resolved"` once the event is over.
- Add newly broken multi-day stories (keep **5–10 active threads max** so feeds stay sharp and focused).

---

## 6. Validate Strictly & Deploy Live to `https://news.zwyco.com`

Run the strict validator and publisher in one step:

```bash
cd /Users/metapro/Downloads/newsproject && python3 system/build_index.py --strict && python3 system/push_github.py "publish(daily): YYYY-MM-DD Daily EN & ZH edition"
```

- `build_index.py --strict` MUST return `"warnings": []` (it enforces depth per story, honest `story_count`, unique deep article URLs, zero bare Fast-Wire dumps, Part 0 catch-up presence, and updates `docs/index.json`, `README.md`, and `README.zh.md`).
- `push_github.py` preserves `docs/CNAME` (`news.zwyco.com`) and deploys directly to `https://github.com/zwyco/Daily` (`main`), updating **`https://news.zwyco.com`** within ~20 seconds.
