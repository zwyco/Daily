#!/usr/bin/env python3
"""Broadcasts the latest published Daily edition via Cloudflare Worker Web Push (`push.zwyco.com`).

Reads `PUSH_ADMIN_SECRET` from environment OR `~/.daily_push_secret` (mode 0600, never stored in git).
Reads `PUSH_API_BASE` from environment (default: `https://push.zwyco.com`).

Usage:
  python3 system/send_push.py              # Broadcasts latest edition in docs/index.json
  python3 system/send_push.py --dry-run    # Prints payload without sending
"""
import json
import os
import pathlib
import ssl
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX_PATH = ROOT / "docs" / "index.json"


def _ssl_ctx() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    for ca in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if os.path.exists(ca):
            return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def load_secret() -> str:
    env_sec = (os.environ.get("PUSH_ADMIN_SECRET") or "").strip()
    if env_sec:
        return env_sec
    sec_file = pathlib.Path.home() / ".daily_push_secret"
    if sec_file.exists():
        return sec_file.read_text(encoding="utf-8").strip()
    return ""


def main() -> None:
    dry_run = "--dry-run" in sys.argv
    if not INDEX_PATH.exists():
        print("docs/index.json not found; skipping push.", file=sys.stderr)
        sys.exit(0)

    idx = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    articles = idx.get("articles") or []
    if not articles:
        print("No articles in docs/index.json; skipping push.", file=sys.stderr)
        sys.exit(0)

    latest = articles[0]
    date = str(latest.get("date") or "Today")
    title_en = f"Daily ({latest.get('short_badge', date)}) · {latest.get('title_en', 'Morning Briefing')}"
    body_en = str(latest.get("summary_en") or "Today's Malaysia & World briefing is ready.")[:180]
    title_zh = f"Daily 每日早报（{date}）· {latest.get('title_zh', '今日焦点')}"
    body_zh = str(latest.get("summary_zh") or "今日马来西亚与国际深度早报已更新，点击阅读。")[:140]

    payload = {
        "date": date,
        "title_en": title_en,
        "body_en": body_en,
        "title_zh": title_zh,
        "body_zh": body_zh,
        "url_en": f"https://news.zwyco.com/#{date}-en",
        "url_zh": f"https://news.zwyco.com/#{date}-zh",
    }

    if dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    secret = load_secret()
    if not secret:
        print("PUSH_ADMIN_SECRET not set (and ~/.daily_push_secret not found); skipping push broadcast.")
        return

    api_base = (os.environ.get("PUSH_API_BASE") or "https://push.zwyco.com").rstrip("/")
    req = urllib.request.Request(
        f"{api_base}/broadcast",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {secret}",
            "User-Agent": "DailyNewsBroadcaster/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=25, context=_ssl_ctx()) as resp:
        body = resp.read().decode("utf-8", "replace")
        print(f"Push broadcast response ({resp.status}): {body}")


if __name__ == "__main__":
    main()
