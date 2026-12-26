#!/usr/bin/env bash
# MalaysianNews Unified Daily/Weekly Runner (Mac Interactive + Ubuntu 24/7 Cron Ready)
# Usage:
#   ./run_news.sh daily               # Default: collect + synthesize 20+ story EN & ZH daily article (#NNN)
#   ./run_news.sh weekly              # Optional: weekly synthesis edition
#   ./run_news.sh daily --collect     # Step 1 only -> cache/latest_collected.json
#   ./run_news.sh daily --push        # Full pipeline + auto-update README.md + commit & git push
set -euo pipefail

MODE="${1:-daily}"
FLAG="${2:-}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"
cd "${ROOT_DIR}"

echo "============================================================"
echo " MalaysianNews V3.1 | Mode: ${MODE}"
echo "============================================================"

echo "[1/4] Collecting 11-domain Malaysia all-field news, markets & preprints..."
python3 scripts/collect_feeds.py "${MODE}"

if [[ "${FLAG}" == "--collect" ]]; then
  echo "Collection complete -> cache/latest_collected.json"
  exit 0
fi

EN_PATH="$(python3 -c 'import json; print(json.load(open("cache/latest_collected.json"))["target_en_path"])')"
ZH_PATH="$(python3 -c 'import json; print(json.load(open("cache/latest_collected.json"))["target_zh_path"])')"
ISSUE_ID="$(python3 -c 'import json; print(json.load(open("cache/latest_collected.json"))["issue_id"])')"
mkdir -p docs/assets

echo "[2/4] Synthesizing visual 20+ story articles (${EN_PATH} & ${ZH_PATH})..."
if command -v agy >/dev/null 2>&1; then
  agy --dangerously-skip-permissions -p "Read config.json, DISCLAIMER.md, and cache/latest_collected.json. Run 'python3 scripts/wikimedia_lookup.py <people/institutions>' for legal Wikimedia Commons portraits & '👤 Who & Background' cards, and 'python3 scripts/paper_lookup.py <topics>' for verified OpenAlex/arXiv citations. Write TWO comprehensive 20+ story standalone editions at ${EN_PATH} (English) and ${ZH_PATH} (Malaysian/business Chinese) featuring: Cover Photo, Market Scoreboard, 3–4 Visual Deep-Dives with inline photos + '👤 Who & Background' cards + Ground Reality + Trilingual Split + Academic Check, 3 '💡 What Most People Don't Know' interludes, an 18+ item All-Malaysia Full Roundup across every sector, 1 Research Explainer, and the legal disclaimer footer."
else
  echo "NOTE: Headless 'agy' CLI not found on PATH. Open this repo in Antigravity IDE and ask the agent to generate ${EN_PATH} and ${ZH_PATH}."
fi

echo "[3/4] Validating articles, updating docs/index.json & rebuilding README.md directory..."
python3 scripts/build_index.py --strict

if [[ "${FLAG}" == "--push" ]]; then
  echo "[4/4] Committing & pushing docs/ + README.md to GitHub..."
  git add docs/ README.md
  if ! git diff --cached --quiet; then
    git commit -m "publish(${MODE}): ${ISSUE_ID} EN + ZH comprehensive edition"
    git push
  else
    echo "No new changes to push."
  fi
else
  echo "[4/4] Ready! Run 'git status' to review before pushing to GitHub."
fi
