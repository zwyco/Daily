#!/usr/bin/env bash
# Daily — Unified Newspaper Runner (Mac Interactive + Ubuntu 24/7 Cron Ready)
# Usage:
#   ./system/run_news.sh daily             # Collect feeds + synthesize via low-token template + validate
#   ./system/run_news.sh daily --collect   # Step 1 only -> cache/latest_collected.json
#   ./system/run_news.sh daily --push      # Full pipeline + auto-update README.md & index.json + git push
set -euo pipefail

MODE="${1:-daily}"
FLAG="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
cd "${ROOT_DIR}"

# Sync latest remote commits (e.g. GitHub Actions index sync or updates from Mac)
if [[ "${FLAG}" == "--push" ]] && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git pull --rebase --autostash origin main || echo "WARN: git pull --rebase skipped (offline or dirty)"
fi

echo "============================================================"
echo " Daily Newspaper Engine | Mode: ${MODE}"
echo "============================================================"

echo "[1/4] Collecting 7-desk Malaysia & World feeds, markets & papers..."
python3 system/collect_feeds.py "${MODE}"

if [[ "${FLAG}" == "--collect" ]]; then
  echo "Collection complete -> cache/latest_collected.json"
  exit 0
fi

TODAY="$(TZ=Asia/Kuala_Lumpur date +%Y-%m-%d)"
EN_PATH="docs/${TODAY}-en.md"
ZH_PATH="docs/${TODAY}-zh.md"

echo "[2/4] Synthesizing ${EN_PATH} & ${ZH_PATH} using low-token templates..."
if command -v agy >/dev/null 2>&1; then
  PROMPT_TEXT="$(cat system/PROMPT.md)"
  agy --dangerously-skip-permissions -p "Target date: ${TODAY}. Output files: ${EN_PATH} and ${ZH_PATH}. ${PROMPT_TEXT}"
else
  echo "NOTE: Headless 'agy' CLI not found on PATH."
  echo "Open this folder in Antigravity and say: 'Follow system/PROMPT.md to generate today's Daily news.'"
fi

echo "[3/4] Running strict quality checks & updating docs/index.json + README.md..."
python3 system/build_index.py --strict

if [[ "${FLAG}" == "--push" ]]; then
  echo "[4/4] Committing & pushing docs/ + README + active_threads.json to GitHub..."
  git add docs/ README.md README.zh.md system/active_threads.json
  if ! git diff --cached --quiet; then
    git commit -m "publish(${MODE}): ${TODAY} Daily EN + ZH edition"
    git push origin main
  else
    echo "No new changes to push."
  fi
else
  echo "[4/4] Done! Run 'git status' to review before pushing."
fi
