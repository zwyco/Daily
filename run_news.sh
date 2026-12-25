#!/usr/bin/env bash
# MalaysianNews Unified Runner (Mac Interactive + Ubuntu 24/7 Cron Ready)
# Usage:
#   ./run_news.sh weekly              # Default: collect + synthesize EN & ZH weekly reports + build PWA index
#   ./run_news.sh daily               # On-demand: rapid 36h daily edition (EN & ZH)
#   ./run_news.sh weekly --collect    # Step 1 only (collect raw feeds & markets into cache/latest_collected.json)
#   ./run_news.sh weekly --push       # Full pipeline + auto-commit & git push to GitHub (ideal for Ubuntu cron)
set -euo pipefail

MODE="${1:-weekly}"
FLAG="${2:-}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"
cd "${ROOT_DIR}"

echo "============================================================"
echo " MalaysianNews V3 | Mode: ${MODE}"
echo "============================================================"

echo "[1/4] Collecting 11-domain Malaysia all-field news, markets & preprints..."
python3 scripts/collect_feeds.py "${MODE}"

if [[ "${FLAG}" == "--collect" ]]; then
  echo "Collection complete -> cache/latest_collected.json"
  exit 0
fi

ISSUE_ID="$(python3 -c 'import json; print(json.load(open("cache/latest_collected.json"))["issue_id"])')"
TARGET_DIR="reports/${MODE}/${ISSUE_ID}"
mkdir -p "${TARGET_DIR}"

echo "[2/4] Synthesizing separate English (${TARGET_DIR}/en.md) & Chinese (${TARGET_DIR}/zh.md) reports..."
if command -v agy >/dev/null 2>&1; then
  agy --dangerously-skip-permissions -p "Read config.json, DISCLAIMER.md, and cache/latest_collected.json. Run 'python3 scripts/paper_lookup.py <topic1> <topic2> ...' to retrieve verified OpenAlex/arXiv papers for the lead stories. Then write TWO standalone, deeply researched reports in ${TARGET_DIR}/en.md (native journalistic English) and ${TARGET_DIR}/zh.md (native Malaysian/business Chinese, not literal translation) with YAML frontmatter, Market & Malaysia Pulse table, Lead Deep-Dives (including What Happened, Real Malaysia Ground Reality, Trilingual Media & Grassroots Split, Academic/Data Reality Check, Who Wins/Watch Next), engaging '💡 What Most People Don't Know' / '💡 多数人不知道的冷知识与潜规则' curiosity interludes between sections, All-Field Malaysia Radar, Paper Explainer, and the mandatory legal/fair-dealing disclaimer footer."
else
  echo "NOTE: Headless 'agy' CLI not found on PATH. Open this repo in Antigravity IDE and ask the agent to generate ${TARGET_DIR}/en.md and ${TARGET_DIR}/zh.md from cache/latest_collected.json."
fi

echo "[3/4] Validating reports & rebuilding PWA manifest (reports/index.json)..."
python3 scripts/build_index.py

if [[ "${FLAG}" == "--push" ]]; then
  echo "[4/4] Committing & pushing published reports to GitHub..."
  git add reports/
  if ! git diff --cached --quiet; then
    git commit -m "publish(${MODE}): ${ISSUE_ID} EN + ZH intelligence reports"
    git push
  else
    echo "No new changes in reports/ to push."
  fi
else
  echo "[4/4] Ready! Run 'git status' to review before pushing to GitHub."
fi
