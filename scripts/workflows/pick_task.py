#!/usr/bin/env python3
"""
pick_task.py — take over a ClickUp task: assign it, change its status, create the branch,
download the attachments. Used by the /pick skill. The analysis (plan mode) stays with the model.

Usage:
  clickup-pick 86c7xxxx --yes
  clickup-pick --todo --position first --yes
  clickup-pick --bugs --position 2 --yes
  clickup-pick --backlog --todo --yes
Flags:
  [task]                   task ID or URL (if omitted, pick one from the list)
  --bugs | --todo          pick from the tasks tagged 'bug' or from those in an open status
  --backlog                use the backlog list from config
  --position first|N|last  position in the list (default first)
  --user-id ID             assignee (default: clickup.default_assignee_id from
                           .claude/config/project.json; if absent, no assignment)
  --status "in progress"   target status (default in progress)
  --no-branch --no-attachments --yes --json
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import clickup  # noqa: E402
from helpers.common import (  # noqa: E402
    get_team_board_id,
    get_backlog_id,
    get_default_assignee_id,
    get_project_root,
)
import _util  # noqa: E402

CLOSED = ("complete", "closed", "done")
OPEN_STATUSES = ("to do", "todo", "backlog")


def pick_from_list(list_id, bugs, todo, position):
    active = [t for t in clickup.get_all_tasks(list_id=list_id, include_closed=False)
              if t.get("status", "").lower() not in CLOSED]
    if bugs:
        cands = [t for t in active if any(tg.lower() == "bug" for tg in t.get("tags", []))]
    elif todo:
        cands = [t for t in active if t.get("status", "").lower() in OPEN_STATUSES]
    else:
        cands = active
    if not cands:
        return None
    pos = (position or "first").lower()
    if pos == "first":
        return cands[0]
    if pos == "last":
        return cands[-1]
    try:
        i = int(pos)
        return cands[i - 1] if 1 <= i <= len(cands) else None
    except ValueError:
        return cands[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task", nargs="?", default=None)
    ap.add_argument("--bugs", action="store_true")
    ap.add_argument("--todo", action="store_true")
    ap.add_argument("--backlog", action="store_true")
    ap.add_argument("--position", default="first")
    ap.add_argument("--user-id", default=None)
    ap.add_argument("--status", default="in progress")
    ap.add_argument("--no-branch", action="store_true")
    ap.add_argument("--no-attachments", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    # the assignee is a project choice, not a skill one: default comes from config.
    assignee_id = args.user_id or get_default_assignee_id() or None

    list_id = get_backlog_id() if args.backlog else get_team_board_id()

    if args.task:
        task_id = _util.parse_task_id(args.task)
    else:
        picked = pick_from_list(list_id, args.bugs, args.todo, args.position)
        if not picked:
            msg = "No task matches the criteria."
            print(json.dumps({"success": False, "error": msg}) if args.json else msg, file=sys.stderr)
            sys.exit(1)
        task_id = picked["id"]

    task = clickup.get_task_dict(task_id)
    if not task:
        msg = f"Task {task_id} not found."
        print(json.dumps({"success": False, "error": msg}) if args.json else msg, file=sys.stderr)
        sys.exit(1)

    # assign + status
    assign_res = clickup.assign_task(task_id, assignee_id, args.status)

    # attachments
    downloaded = []
    if not args.no_attachments and task.get("attachments"):
        out_dir = str(get_project_root() / ".claude" / "attachments" / task_id)
        downloaded = clickup.download_attachments(task["attachments"], out_dir)

    # branch
    branch = None
    if not args.no_branch:
        b = _util.create_branch(task_id, task["name"])
        branch = b["branch"] if b["success"] else None
        if not b["success"]:
            print(f"WARN: branch not created: {b['error']}", file=sys.stderr)

    result = {
        "success": True,
        "id": task_id,
        "name": task["name"],
        "url": task.get("url"),
        "status": args.status,
        "assigned": bool(assign_res.get("success")),
        "branch": branch,
        "attachments": downloaded,
        "description": task.get("description", ""),
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Picked up: [{task_id}] {task['name']}")
        print(f"  URL:    {task.get('url')}")
        print(f"  status: {args.status} · assigned: {'yes' if result['assigned'] else 'no'}")
        if branch:
            print(f"  branch: {branch}")
        if downloaded:
            print(f"  attachments ({len(downloaded)}): " + ", ".join(downloaded))
        if task.get("description"):
            print("\n--- Description ---\n" + task["description"][:1500])


if __name__ == "__main__":
    main()
