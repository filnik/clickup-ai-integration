#!/usr/bin/env python3
"""
create_ticket.py — create a ClickUp ticket and (optionally) create the git branch.

Used by the /ticket skill. The skill generates title + description (markdown), then calls
this script; the analysis/plan mode and the implementation stay with the model.

Usage:
  python3 .claude/scripts/workflows/create_ticket.py --title "..." --description "..." \
      --bug --priority P1 --tags bug,revenue --start
Flags:
  --title (req) --description (req)
  --bug | --task           type tag (bug/feature)
  --priority P0..P4|1..4|urgent..low
  --tags a,b,c             extra tags
  --status "to do"         initial status (default to do)
  --start                  also create the git branch (default: create branch)
  --no-branch              do not create the branch
  --list-id / --json / --yes
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import clickup  # noqa: E402
from helpers.common import get_team_board_id  # noqa: E402
import _util  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--description", default="")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--bug", action="store_true")
    g.add_argument("--task", action="store_true")
    ap.add_argument("--priority", default=None)
    ap.add_argument("--tags", default="", help="extra tags, comma-separated")
    ap.add_argument("--status", default="to do")
    ap.add_argument("--list-id", default=None)
    ap.add_argument("--start", action="store_true", help="create the git branch after the ticket")
    ap.add_argument("--no-branch", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    list_id = args.list_id or get_team_board_id()
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    if args.bug and "bug" not in tags:
        tags.insert(0, "bug")
    if args.task and "feature" not in tags:
        tags.insert(0, "feature")
    priority = _util.parse_priority(args.priority)

    res = clickup.create_task(
        name=args.title, description=args.description, status=args.status,
        list_id=list_id, tags=tags or None, priority=priority,
    )
    if not res.get("success"):
        out = {"success": False, "error": res.get("error")}
        print(json.dumps(out) if args.json else f"ERROR: {res.get('error')}", file=sys.stderr)
        sys.exit(1)

    task_id, url = res["id"], res["url"]
    branch = None
    if not args.no_branch and (args.start or args.yes):
        b = _util.create_branch(task_id, args.title)
        branch = b["branch"] if b["success"] else None
        if not b["success"]:
            print(f"WARN: branch not created: {b['error']}", file=sys.stderr)

    if args.json:
        print(json.dumps({"success": True, "id": task_id, "url": url, "branch": branch}, ensure_ascii=False))
    else:
        print("Ticket created:")
        print(f"  ID:     {task_id}")
        print(f"  URL:    {url}")
        print(f"  status: {args.status} · priority: {args.priority or '—'} · tags: {tags or '—'}")
        if branch:
            print(f"  branch: {branch}")


if __name__ == "__main__":
    main()
