#!/usr/bin/env bash
# Daily — Unified 1x/Day Newspaper Runner (Mac Interactive + Ubuntu 24/7 Cron Ready)
# Usage:
#   ./system/run_news.sh daily             # Collect feeds + synthesize deep-v2 EN & ZH + validate
#   ./system/run_news.sh daily --collect   # Step 1 only -> cache/brief_digest.md & cache/latest_collected.json
#   ./system/run_news.sh daily --push      # Full 1x/day pipeline + auto-heal + git push to zwyco/Daily
set -euo pipefail

MODE="${1:-daily}"
FLAG="${2:-}"
DAILY_AGY_MODEL="${DAILY_AGY_MODEL:-gemini-4-neon-high}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
export TZ="Asia/Kuala_Lumpur"
cd "${ROOT_DIR}"

mkdir -p "${ROOT_DIR}/cache"

# Prevent overlapping cron runs on Linux/Ubuntu
if command -v flock >/dev/null 2>&1; then
  exec 9>"${ROOT_DIR}/cache/.run_news.lock"
  if ! flock -n 9; then
    echo "Another run_news.sh instance is already running. Exiting cleanly."
    exit 0
  fi
fi

# Sync latest remote commits (e.g. GitHub Actions index sync or edits from Mac)
if [[ "${FLAG}" == "--push" ]] && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git pull --rebase --autostash origin main || echo "WARN: git pull --rebase skipped (offline or dirty)"
fi

echo "============================================================"
echo " Daily Newspaper Engine (deep-v2) | Mode: ${MODE} | $(date '+%Y-%m-%d %H:%M %Z')"
echo "============================================================"

echo "[1/4] Collecting 95+ feeds, crisis radar, active threads & token-compact digest..."
python3 system/collect_feeds.py "${MODE}"

if [[ "${FLAG}" == "--collect" ]]; then
  echo "Collection complete -> cache/brief_digest.md & cache/latest_collected.json"
  exit 0
fi

TODAY="$(date +%Y-%m-%d)"
EN_PATH="docs/${TODAY}-en.md"
ZH_PATH="docs/${TODAY}-zh.md"

echo "[2/4] Synthesizing ${EN_PATH} & ${ZH_PATH} via deep-v2 skill (model: ${DAILY_AGY_MODEL})..."
if command -v agy >/dev/null 2>&1; then
  PROMPT_TEXT="$(cat system/PROMPT.md)"
  agy --model "${DAILY_AGY_MODEL}" --dangerously-skip-permissions -p "Target date: ${TODAY}. Output files: ${EN_PATH} and ${ZH_PATH}. Read cache/brief_digest.md first (compact pre-ranked feed digest) instead of the raw JSON. ${PROMPT_TEXT}"
else
  echo "NOTE: Headless 'agy' CLI not found on PATH."
  echo "Open this folder in Antigravity and say: 'Follow daily-news skill to generate today's Daily news.'"
fi

echo "[3/4] Running strict quality gate & updating docs/index.json + README..."
if ! VALIDATION_OUT="$(python3 system/build_index.py --strict 2>&1)"; then
  echo "Strict validator flagged issues on first pass:"
  echo "${VALIDATION_OUT}"
  if command -v agy >/dev/null 2>&1; then
    echo "Running 1 automatic self-heal pass via agy (model: ${DAILY_AGY_MODEL})..."
    agy --model "${DAILY_AGY_MODEL}" --dangerously-skip-permissions -p "Fix EVERY warning below in ${EN_PATH}, ${ZH_PATH}, and system/active_threads.json without deleting valid stories, then ensure python3 system/build_index.py --strict passes with 0 warnings: ${VALIDATION_OUT}"
    python3 system/build_index.py --strict
  else
    exit 1
  fi
else
  echo "${VALIDATION_OUT}"
fi

if [[ "${FLAG}" == "--push" ]]; then
  echo "[4/4] Committing & pushing docs/ + README + active_threads.json to GitHub..."
  git add docs/ README.md README.zh.md system/active_threads.json
  if ! git diff --cached --quiet; then
    git commit -m "publish(${MODE}): ${TODAY} Daily EN & ZH edition"
    git pull --rebase --autostash origin main || true
    git push origin main
    echo "Published live -> https://news.zwyco.com"
    echo "[Push] Waiting 15s for GitHub Pages sync, then broadcasting Cloudflare Web Push..."
    sleep 15
    python3 system/send_push.py || echo "WARN: Push broadcast skipped or failed (article still published)"
  else
    echo "No new changes to push."
  fi
else
  echo "[4/4] Done! Run 'git status' to review before pushing."
fi
