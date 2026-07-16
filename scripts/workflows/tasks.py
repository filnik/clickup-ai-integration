#!/usr/bin/env python3
"""
tasks.py — list the active tasks of a ClickUp list (default: config team_board_id).

Usage:
  python3 .claude/scripts/workflows/tasks.py                 # active (not 'complete')
  python3 .claude/scripts/workflows/tasks.py --status "in progress"
  python3 .claude/scripts/workflows/tasks.py --all           # closed ones included
  python3 .claude/scripts/workflows/tasks.py --json
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import clickup  # noqa: E402
from helpers.common import get_team_board_id, get_backlog_id  # noqa: E402

CLOSED = ("complete", "closed", "done")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-id", default=None)
    ap.add_argument("--backlog", action="store_true", help="use the backlog list from config")
    ap.add_argument("--status", default=None, help="filter by a single status")
    ap.add_argument("--all", action="store_true", help="include closed tasks")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    list_id = args.list_id or (get_backlog_id() if args.backlog else get_team_board_id())
    tasks = clickup.get_all_tasks(list_id=list_id, include_closed=args.all)

    if args.status:
        tasks = [t for t in tasks if t.get("status", "").lower() == args.status.lower()]
    elif not args.all:
        tasks = [t for t in tasks if t.get("status", "").lower() not in CLOSED]

    if args.json:
        print(json.dumps(tasks, ensure_ascii=False, indent=2))
        return

    if not tasks:
        print("No tasks.")
        return
    print(f"{len(tasks)} task(s) in list {list_id}:\n")
    for t in tasks:
        assignees = ", ".join(a for a in t.get("assignees", []) if a) or "—"
        tags = " ".join(f"#{x}" for x in t.get("tags", []))
        print(f"[{t['id']}] {t['name']}")
        print(f"   status: {t.get('status')} · priority: {t.get('priority')} · assignee: {assignees} {tags}")


if __name__ == "__main__":
    main()
