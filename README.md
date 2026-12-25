# 🇲🇾 MalaysianNews — All-Field Deep Intelligence & Ground Reality

> **Beyond Official Press Releases:** Weekly (and on-demand Daily) Malaysia-centric intelligence reports published separately in **English (`en.md`)** and **Chinese (`zh.md`)** — combining trilingual media comparison (BM / 中文 / EN), real Malaysian on-the-ground practice, open academic research verification, and *"What Most People Don't Know"* curiosity interludes.

---

## ✨ What Makes This Project Different?

1. **All-Field Malaysia Coverage (全域视角):** Covers Economy & SMEs, Law/Tax/Parliament, State Corridors (Penang, Johor/JS-SEZ, Sarawak, Sabah, Klang Valley), Healthcare & Education, Tech/AI/Cybersecurity, and ASEAN/Global Spillover.
2. **Ground Reality vs. Press Release (真实落地现状):** Explains how policies, taxes (e.g., e-Invoicing / SST), subsidies, supply chains, and businesses *actually* operate on the ground in Malaysia—not just repeating ministerial announcements.
3. **Trilingual Bubble Breaker (三语舆论破壁):** Compares how Malay mainstream (*Utusan, BH, Sinar*), Chinese newspapers (*星洲, 南洋, 东方, 访问*), English business press (*The Edge, FMT*), investigative outlets (*CodeBlue, Macaranga*), and grassroots practitioners (*r/MalaysianPF, Lowyat*) frame the exact same issue.
4. **Anti-Boredom Curiosity Interludes (`💡 What Most People Don't Know` / `💡 多数人不知道的冷知识与潜规则`):** Short, fascinating hidden mechanics, surprising numbers, and counter-intuitive Malaysian facts woven between heavy sections so reading never feels dry.
5. **Verified Data & Academic Papers (零幻觉学术查证):** Grounds major claims in official data (BNM, OpenDOSM) and real open-access research queried live from **OpenAlex** (250M+ works) and **arXiv** — zero API keys required.
6. **Separate Native EN & ZH Reports + PWA-Ready Feed:** Clean standalone Markdown (`en.md` and `zh.md`) indexed automatically into [`reports/index.json`](reports/index.json) so a future Web / PWA app can render issues and push auto-update notifications directly from GitHub.

---

## 📂 Repository Structure

```text
MalaysianNews/
├── config.json               # 1-stop control panel (weekly vs daily windows, tickers, story counts)
├── run_news.sh               # Unified runner for Mac & Ubuntu (./run_news.sh [weekly|daily] [--push])
├── ARCHITECTURE.md           # Step-by-step self-learning guide on how every piece works
├── DISCLAIMER.md             # Legal, Fair-Dealing, Non-Advisory & AI-Synthesis Disclaimers
├── LICENSE                   # Dual License: MIT (Code/Setup) + CC BY-NC 4.0 (Written Reports)
│
├── scripts/
│   ├── sources_catalog.py    # 65+ free RSS/Atom endpoints across 11 Malaysian & global domains
│   ├── collect_feeds.py      # Parallel RSS + Yahoo Finance (1d & 7d%) + HN + full-text collector
│   ├── story_ledger.py       # Multilingual CJK+Latin event clustering & Git-native issue memory
│   ├── paper_lookup.py       # Zero-key OpenAlex, arXiv & HuggingFace academic paper verifier
│   └── build_index.py        # Validates EN/ZH reports & builds reports/index.json for PWA updates
│
└── reports/
    ├── index.json            # Auto-generated JSON feed manifest (PWA notification & reader ready)
    ├── weekly/
    │   └── YYYY-WXX/
    │       ├── en.md         # Standalone Deep English Weekly Report
    │       ├── zh.md         # Standalone Deep Chinese Weekly Report
    │       └── meta.json     # Structured metadata, tags & covered topics
    └── daily/                # On-demand Daily Flash editions
```

---

## 🚀 Quickstart (Mac or Ubuntu)

```bash
# 1. Clone from GitHub (works identically on Mac or Ubuntu)
git clone https://github.com/zwyco/MalaysianNews.git
cd MalaysianNews

# 2. (Optional) Install lxml for clean full-article body extraction
pip3 install -r requirements.txt

# 3. Collect the week's live feeds, markets & academic preprints
python3 scripts/collect_feeds.py weekly
# (Or run 'python3 scripts/collect_feeds.py daily' for a 36-hour daily snapshot)

# 4. Look up real academic papers on any topic (zero API keys needed)
python3 scripts/paper_lookup.py "Malaysia semiconductor value chain" "electronic invoicing tax compliance"

# 5. Validate generated Markdown reports & rebuild the PWA index manifest
python3 scripts/build_index.py
```

Want to learn how every Python script works under the hood and how to automate it on Ubuntu? Read **[`ARCHITECTURE.md`](ARCHITECTURE.md)**.

---

## ⚖️ License & Legal Disclaimer Summary

- **Open-Source Setup & Code (`scripts/`, `config.json`, `run_news.sh`):** Licensed under the **[MIT License](LICENSE)** — feel free to fork, study, and build your own intelligence pipeline!
- **Editorial Reports (`reports/`):** Licensed under **[CC BY-NC 4.0](LICENSE)** (free to share and adapt with attribution for non-commercial purposes).
- **Important Disclaimer:** All reports are **AI-assisted, educational & informational syntheses** of publicly available news feeds, open government statistics, and open-access academic research with direct links back to original publishers under fair dealing (*Copyright Act 1987 Malaysia, s. 13(2)(a)*). Nothing in this repository constitutes financial, investment, tax, accounting, legal, or medical advice, nor official statements of any cited entity. Provided **"AS IS"** without warranty. Read the full **[`DISCLAIMER.md`](DISCLAIMER.md)**.
