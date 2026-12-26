# ⚙️ MalaysianNews — Pipeline Setup & CLI Reference

> Looking to read the daily news instead? Return to **[`README.md`](README.md)** or open **[`docs/`](docs/)**.

---

## 📂 Coded Architecture

- **`docs/`** — All published English & Chinese daily newspaper editions (`docs/YYYY-MM-DD-en.md`, `docs/YYYY-MM-DD-zh.md`), Retina `.png` infographics (`docs/assets/*.png`), and the auto-generated PWA manifest (`docs/index.json`).
- **`README.md`** — Clean, auto-updated single-line daily archive grouped by Year and Month.
- **`config.json`** — Controls the 6 newspaper desks, daily/weekly parameters, and market tickers.
- **`scripts/`** — Zero-API-key Python newspaper engine:
  - `sources_catalog.py` — **82 coded RSS/Atom endpoints** across all 6 desks (Malaysia National, States/Local, Business/Wallet, International/World, Global Tech/AI/Science, and Health/Education/Sports).
  - `official_resources.py` — **Coded directory of 24 official Malaysian & international primary portals** and citizen verification tools (BNM, Bursa, LHDN/MyTax, PTPTN, MMC `MeRITS`, JPS `InfoBanjir`, PDRM `SemakMule`, EPF `i-Lindung`, Parliament, MACC, World Bank, IMF, ASEAN, BWF, Premier League) — replacing Wikipedia reliance.
  - `render_charts.py` — Renders responsive HTML/CSS cards via Headless Chrome + Pillow into **2x Retina `.png` infographics** (`docs/assets/*.png`) so text never clips or overlaps.
  - `collect_feeds.py` — Parallel 6-desk RSS + Yahoo Finance + Hacker News + full-text collector.
  - `wikimedia_lookup.py` — Finds legal Creative Commons / Public Domain photo URLs on Wikimedia Commons.
  - `paper_lookup.py` — Live OpenAlex, arXiv & HuggingFace academic paper verifier.
  - `build_index.py` — Enforces short titles, zero Wikipedia factual links, zero raw `.svg` clipping, 25+ coded links, and disclaimers; updates `docs/index.json` & `README.md`.

---

## 🚀 Commands (Mac or Ubuntu)

```bash
# 1. Install dependencies (lxml + Pillow for Retina PNG chart auto-cropping)
pip3 install -r requirements.txt

# 2. Collect today's 6-desk Malaysia & World feeds
python3 scripts/collect_feeds.py daily

# 3. Query coded official government, regulator & citizen action portals
python3 scripts/official_resources.py "PTPTN" "MeRITS" "LHDN"

# 4. Render pixel-perfect 2x Retina PNG charts into docs/assets/
python3 scripts/render_charts.py

# 5. Validate articles, rebuild docs/index.json & update single-line README.md archive
python3 scripts/build_index.py --strict
```
