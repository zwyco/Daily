---
name: daily-news
description: >-
  Generate, validate, and deploy bilingual English and Chinese Malaysia & World
  daily newspaper editions for the user's `Daily` project (`https://github.com/zwyco/Daily`,
  live PWA at `https://news.zwyco.com`). Activate whenever the user asks to generate
  today's or this week's news, update `zwyco/Daily`, or publish a new `Daily` edition.
---

# `Daily` Newspaper Generation & Deployment Runbook

## 1. Locate & Sync the Working Checkout

- **Default Mac checkout:** `/Users/metapro/Downloads/newsproject` (git remote `https://github.com/zwyco/Daily.git`).
- If working on Ubuntu or another machine where `/Users/metapro/Downloads/newsproject` does not exist, check the current workspace root or clone `zwyco/Daily` via the `github` skill's `gh repo clone zwyco/Daily`.
- Read `system/PROMPT.md`, `system/templates/TEMPLATE-en.md`, and `system/templates/TEMPLATE-zh.md` before writing.

## 2. Gather Verified News Across All 7 Desks

1. Try running `python3 system/collect_feeds.py daily` inside the repo.
2. **Mac Sandbox Note:** If Python DNS resolution is blocked inside the command sandbox (`[Errno 8]`), immediately gather ~75–85 verified last-24h/36h stories across all 7 desks using parallel `search_web` calls (requesting exact deep publisher article `https://` URLs in plain text):
   - Desk 1: Malaysia National, Politics, Cabinet, Parliament, Courts & MACC (`SPRM`)
   - Desk 2: Malaysian States (Penang, Johor, Sarawak, Sabah, Klang Valley, East Coast), Weather/Floods & Transport
   - Desk 3: Malaysia Business, Bursa (`FBM KLCI`), Ringgit, SMEs, Taxes & Personal Finance
   - Desk 4: International & World News (+ Malaysian spillover)
   - Desk 5: Global Tech, AI, Semiconductors, Science & Open Tools
   - Desk 6: Healthcare, Education, Sports (Badminton, Football) & Showbiz
   - Desk 7: Worthwhile Malaysian Deals, Rebates, Subsidies & Tax Deadlines
3. Run `python3 system/official_resources.py` locally to pull coded official Malaysian/global government portals (BNM, Bursa, LHDN, PTPTN, MeRITS, InfoBanjir, SemakMule, KWSP i-Lindung).

## 3. Write Both Editions Using the Low-Token Templates

Create `docs/YYYY-MM-DD-en.md` and `docs/YYYY-MM-DD-zh.md` strictly following `system/templates/TEMPLATE-en.md` and `system/templates/TEMPLATE-zh.md`.

**Mandatory Quality Rules (enforced by `system/build_index.py --strict`):**
- Frontmatter `title`: concise hook (`<= 52` chars EN, `<= 26` chars ZH).
- **Fact-check current Malaysian Cabinet titles** (e.g., post-Dec 2026 reshuffle: PM & Home Minister Datuk Seri Anwar Ibrahim; Finance Minister Tan Sri Johan Mahmood Merican—always verify any newer changes).
- **Banned in `-zh.md`:** Never write `"国行"` (confused with Mainland China); always write **`国家银行（BNM）`**.
- **Banned in all `.md` prose:** Never use inline code backticks `` `...` `` (renders confusing unclickable grey pills), never cite `wikipedia.org/wiki/` for facts (Wikimedia Commons photo URLs are fine), and never use raw `.svg` charts (use Markdown tables and GitHub `[!TIP]`/`[!NOTE]`/`[!IMPORTANT]` callouts).
- Link density: `>= 55` total links and `>= 45` deep article/resource URLs (no bare homepages), plus `👤` background dossier, `💡 What Most People Don't Know / 多数人不知道的冷知识`, `🎁 Deals / 省钱与好康`, and the legal disclaimer footer linking to `../system/DISCLAIMER.md` and `../LICENSE`.

## 4. Validate & Deploy Live to `https://news.zwyco.com`

Run the strict validator and the sandbox-safe GitHub publisher in one step:

```bash
cd /Users/metapro/Downloads/newsproject && python3 system/build_index.py --strict && python3 system/push_github.py "publish(daily): YYYY-MM-DD Daily EN & ZH edition"
```

- `build_index.py --strict` must return `"warnings": []` (it automatically updates `docs/index.json` and `README.md`).
- `push_github.py` preserves `docs/CNAME` (`news.zwyco.com`) and deploys directly to `https://github.com/zwyco/Daily` (`main`), updating **`https://news.zwyco.com`** within ~20 seconds.
