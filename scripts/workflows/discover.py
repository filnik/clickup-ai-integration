#!/usr/bin/env python3
"""
discover.py — walk the ClickUp workspace so a human can pick a board by NAME.

Every other entrypoint needs a `team_board_id` — a number like 901524193362 that you can only
get by digging it out of a ClickUp URL. That is the single most hostile step of the setup, and
this script exists to remove it: give it a token and it prints what the token can see.

Needs ONLY the token (.claude/secrets/clickup-token). It never reads team_board_id, so it works
before the project is configured — which is exactly when /clickup:setup runs it.

Read-only: it performs GETs and writes nothing, to ClickUp or to disk.

Usage:
  clickup-discover                 # readable tree
  clickup-discover --json          # full tree as JSON
  clickup-discover --lists --json  # flat list of boards with their path + id (what setup uses)
  clickup-discover --members       # workspace members, to pick default_assignee_id
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <plugin>/scripts
from helpers import clickup  # noqa: E402


def print_tree(tree: list[dict]) -> None:
    if not tree:
        print("No workspace is visible with this token.", file=sys.stderr)
        return
    for workspace in tree:
        print(f"{workspace['name']}  (workspace {workspace['id']})")
        for space in workspace.get("spaces", []):
            print(f"  {space['name']}  (space {space['id']})")
            for lst in space.get("lists", []):
                print(f"    • {lst['name']}  → {lst['id']}")
            for folder in space.get("folders", []):
                print(f"    {folder['name']}/")
                for lst in folder.get("lists", []):
                    print(f"      • {lst['name']}  → {lst['id']}")
        print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true", help="print JSON instead of a readable tree")
    ap.add_argument("--lists", action="store_true",
                    help="flat list of boards (id + readable path) instead of the tree")
    ap.add_argument("--members", action="store_true",
                    help="workspace members (id, username, email) to pick default_assignee_id")
    args = ap.parse_args()

    if args.members:
        members = clickup.get_team_members()
        if args.json:
            print(json.dumps(members, ensure_ascii=False, indent=2))
        elif not members:
            print("No member found.", file=sys.stderr)
        else:
            for m in members:
                print(f"{m['username']}  <{m['email']}>  → {m['id']}")
        return

    tree = clickup.get_workspace_tree()

    if args.lists:
        flat = clickup.flatten_lists(tree)
        if args.json:
            print(json.dumps(flat, ensure_ascii=False, indent=2))
        elif not flat:
            print("No board found. Does the token have access to a space?", file=sys.stderr)
        else:
            for lst in flat:
                print(f"{lst['path']}  → {lst['id']}")
        return

    if args.json:
        print(json.dumps(tree, ensure_ascii=False, indent=2))
    else:
        print_tree(tree)


if __name__ == "__main__":
    main()
