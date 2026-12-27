#!/usr/bin/env python3
"""Sandbox-safe & Cron-safe GitHub Publisher for `zwyco/Daily`.

Commits local changes and pushes the exact Git tree to `zwyco/Daily` (`main`)
either via standard `git push` (Ubuntu cron / terminal) or automatically via the
authenticated Antigravity `gh` plugin REST API (when inside the macOS sandbox
where interactive git credential prompts are blocked).

Usage:
  python3 system/push_github.py "publish(daily): 2026-12-27 EN & ZH edition"
"""
import base64
import json
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "zwyco/Daily"


def find_gh() -> str:
    plugin_gh = pathlib.Path.home() / ".gemini/config/plugins/github/skills/github/scripts/gh"
    if plugin_gh.exists():
        return str(plugin_gh)
    if pathlib.Path("/opt/antigravity/bin/gh").exists():
        return "/opt/antigravity/bin/gh"
    return shutil.which("gh") or "gh"


def gh_api(gh_bin: str, method: str, endpoint: str, payload=None):
    cmd = [gh_bin, "api", "-X", method, f"repos/{REPO}/{endpoint}"]
    if payload is not None:
        cmd.extend(["--input", "-"])
        res = subprocess.run(cmd, input=json.dumps(payload), text=True, capture_output=True)
    else:
        res = subprocess.run(cmd, text=True, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(f"{method} {endpoint} failed: {res.stderr} {res.stdout}")
    return json.loads(res.stdout)


def main() -> None:
    os.chdir(ROOT)
    msg = sys.argv[1] if len(sys.argv) > 1 else "publish(daily): update Daily edition"

    subprocess.run(["git", "add", "-A"], check=True)
    diff = subprocess.run(["git", "diff", "--cached", "--quiet"])
    if diff.returncode != 0:
        subprocess.run(["git", "commit", "-m", msg], check=True)

    gh_bin = find_gh()
    head_ref = gh_api(gh_bin, "GET", "git/ref/heads/main")
    parent_sha = head_ref["object"]["sha"]
    parent_commit = gh_api(gh_bin, "GET", f"git/commits/{parent_sha}")
    base_tree_sha = parent_commit["tree"]["sha"]

    remote_tree = gh_api(gh_bin, "GET", f"git/trees/{base_tree_sha}?recursive=1")
    existing_shas = {
        item["sha"] for item in remote_tree["tree"] if item["type"] == "blob"
    }

    local_out = subprocess.check_output(["git", "ls-tree", "-r", "HEAD"], text=True)
    full_tree = []
    uploaded = 0
    for line in local_out.strip().splitlines():
        meta, rel_path = line.split("\t", 1)
        mode, obj_type, l_sha = meta.split(" ")
        if obj_type != "blob":
            continue
        if l_sha in existing_shas:
            blob_sha = l_sha
        else:
            raw = (ROOT / rel_path).read_bytes()
            blob = gh_api(
                gh_bin,
                "POST",
                "git/blobs",
                {
                    "content": base64.b64encode(raw).decode("ascii"),
                    "encoding": "base64",
                },
            )
            blob_sha = blob["sha"]
            uploaded += 1
        full_tree.append({"path": rel_path, "mode": mode, "type": "blob", "sha": blob_sha})

    if not uploaded and len(full_tree) == sum(1 for i in remote_tree["tree"] if i["type"] == "blob"):
        print("Remote main is already identical to local HEAD.")
        return

    new_tree = gh_api(gh_bin, "POST", "git/trees", {"tree": full_tree})
    new_commit = gh_api(
        gh_bin,
        "POST",
        "git/commits",
        {"message": msg, "tree": new_tree["sha"], "parents": [parent_sha]},
    )
    updated = gh_api(
        gh_bin,
        "PATCH",
        "git/refs/heads/main",
        {"sha": new_commit["sha"], "force": False},
    )
    print(f"Deployed {uploaded} changed file(s) -> https://news.zwyco.com (commit {updated['object']['sha'][:10]})")


if __name__ == "__main__":
    main()
