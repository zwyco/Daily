# ⚙️ MalaysianNews — Pipeline Setup & CLI Reference

> Looking to read the news articles instead? Go back to the **[Article Directory (`README.md`)](README.md)** or browse **[`docs/`](docs/)**.

---

## 📂 Where Everything Lives

- **`docs/`** — **All published English & Chinese articles** (`docs/001-2026-12-26-en.md`, `docs/001-2026-12-26-zh.md`), custom SVG charts (`docs/assets/`), and the auto-generated PWA feed manifest (`docs/index.json`).
- **`README.md`** — Auto-updated `ruanyf/weekly`-style article directory grouped by Year and Month.
- **`config.json`** — Controls `daily` (default 20+ story comprehensive edition) and optional `weekly` mode parameters & market tickers.
- **`scripts/`** — Zero-API-key Python toolkit:
  - `sources_catalog.py` — 67 RSS/Atom endpoints across 11 Malaysian, grassroots, investigative & global domains.
  - `collect_feeds.py` — Parallel feed + Yahoo Finance + Hacker News + full-article collector.
  - `wikimedia_lookup.py` — Legal Wikimedia Commons / Wikipedia portrait, landmark photo & "Who's Who" bio lookup.
  - `paper_lookup.py` — Live OpenAlex, arXiv & HuggingFace academic paper verifier.
  - `story_ledger.py` — CJK+Latin deduplication & Git-native sequential `#NNN` tracker.
  - `build_index.py` — Quality/disclaimer validator, `docs/index.json` builder & `README.md` auto-updater.

---

## 🚀 Commands (Mac or Ubuntu)

```bash
# 1. Optional HTML body extractor
pip3 install -r requirements.txt

# 2. Collect today's comprehensive Malaysia feeds & markets (default: daily)
python3 scripts/collect_feeds.py daily

# 3. Look up verified Wikimedia portraits & 'Who & Background' bios for people/institutions
python3 scripts/wikimedia_lookup.py "Anwar Ibrahim" "Bank Negara Malaysia" "Abang Johari Openg"

# 4. Look up real peer-reviewed academic papers (OpenAlex + arXiv)
python3 scripts/paper_lookup.py "Malaysia medical insurance inflation" "VAT electronic invoicing compliance"

# 5. Validate articles in docs/, update docs/index.json (for future PWA) & auto-rebuild README.md list
python3 scripts/build_index.py --strict

# 6. Full automated runner (ideal for 24/7 Ubuntu cron when 'agy' CLI is installed)
./run_news.sh daily --push
```

For a detailed beginner-friendly walkthrough of how every Python module works under the hood, read **[`ARCHITECTURE.md`](ARCHITECTURE.md)**.
