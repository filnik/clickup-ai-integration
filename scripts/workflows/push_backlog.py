#!/usr/bin/env python3
"""
push_backlog.py — bulk-creates ClickUp tickets from docs/backlog.md.

Idempotent: skips tasks whose name starts with an ID (e.g. "SYNC-1:") already present
in the list. Use --dry-run to preview what it would create without writing.

Usage:
  python3 .claude/scripts/workflows/push_backlog.py --dry-run
  python3 .claude/scripts/workflows/push_backlog.py            # actually creates
  python3 .claude/scripts/workflows/push_backlog.py --limit 2  # only the first 2 (test)
  python3 .claude/scripts/workflows/push_backlog.py --no-tags  # without tags
"""
import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # <plugin>/scripts
from helpers import clickup  # noqa: E402
from helpers.common import get_project_root, get_team_board_id  # noqa: E402
from helpers.strings import t  # noqa: E402

# ClickUp priority: 1=urgent, 2=high, 3=normal, 4=low
PRIORITY_MAP = {"P0": 1, "P1": 2, "P2": 3, "P3": 3, "P4": 4}
DEFAULT_STATUS = "to do"

ROW_RE = re.compile(r"^\|\s*([A-Z]+-\d+)\s*\|(.+)\|\s*$")
DETAIL_START_RE = re.compile(r"^\s*-\s+\*\*([A-Z]+-\d+)\*\*\s*[—-]\s*(.*)$")


def parse_backlog(md_path: Path):
    """Returns a list of dicts {id, pri, type, effort, task, requirement, detail}.

    The section headings it looks for are localizable: the backlog doc belongs to the project,
    so its headings are in the project's language (see helpers/strings.py, `locale`).
    """
    table_heading = t("backlog.table_heading")
    detail_heading = t("backlog.detail_heading")

    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # --- 1) summary table (rows | ID | Pri | Type | Effort | Task | Requirement |) ---
    items = {}
    order = []
    in_table = False
    for line in lines:
        if line.startswith(table_heading):
            in_table = True
            continue
        if in_table and line.startswith("## "):
            break
        if not in_table:
            continue
        m = ROW_RE.match(line)
        if not m:
            continue
        item_id = m.group(1).strip()
        cells = [c.strip() for c in m.group(2).split("|")]
        if len(cells) < 5:
            continue
        pri, typ, effort, task, requirement = cells[0], cells[1], cells[2], cells[3], cells[4]
        items[item_id] = {
            "id": item_id, "pri": pri, "type": typ, "effort": effort,
            "task": task, "requirement": requirement, "detail": "",
        }
        order.append(item_id)

    # --- 2) item-detail block: bullet - **ID** — text (multi-line wrap) ---
    in_detail_section = False
    cur_id = None
    buf = []

    def flush():
        nonlocal cur_id, buf
        if cur_id and cur_id in items:
            items[cur_id]["detail"] = " ".join(x.strip() for x in buf).strip()
        cur_id, buf = None, []

    for line in lines:
        if line.startswith(detail_heading):
            in_detail_section = True
            continue
        if in_detail_section and line.startswith("## "):
            flush()
            break
        if not in_detail_section:
            continue
        m = DETAIL_START_RE.match(line)
        if m:
            flush()
            cur_id = m.group(1).strip()
            buf = [m.group(2)]
            continue
        # continuation or end
        if cur_id:
            if line.strip() == "" or line.startswith("#") or line.lstrip().startswith("- **"):
                flush()
            else:
                buf.append(line)
    flush()

    return [items[i] for i in order]


def build_description(item):
    """Body written into the ClickUp description. Labels are localizable (see helpers/strings.py)."""
    detail = item["detail"] or item["task"]
    req = item["requirement"].strip()
    req_line = f"{t('backlog.requirement')}: `docs/{req}.md`" if req and req.lower() != "—" else ""
    parts = [
        detail,
        "",
        req_line,
        f"{t('backlog.estimate')} {item['effort']} · {t('backlog.priority')} {item['pri']}",
    ]
    return "\n".join(p for p in parts if p)


def build_tags(item):
    area = item["requirement"].split("/")[-1].strip().lower() if "/" in item["requirement"] else ""
    tags = [item["type"].strip().lower(), item["pri"].strip()]
    if area:
        tags.append(area)
    return [t for t in tags if t]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="do not write, only show the mapping")
    ap.add_argument("--limit", type=int, default=0, help="create only the first N (0 = all)")
    ap.add_argument("--no-tags", action="store_true", help="do not apply tags")
    ap.add_argument("--list-id", default=None, help="override list id (default: config)")
    ap.add_argument("--status", default=DEFAULT_STATUS, help="status of the new tickets")
    ap.add_argument("--sleep", type=float, default=0.6, help="pause between creates (rate limit)")
    args = ap.parse_args()

    list_id = args.list_id or get_team_board_id()
    md_path = get_project_root() / "docs" / "backlog.md"
    if not md_path.exists():
        print(f"ERROR: {md_path} not found", file=sys.stderr)
        sys.exit(1)

    items = parse_backlog(md_path)
    if args.limit:
        items = items[: args.limit]
    print(f"Found {len(items)} items in the backlog. Destination list: {list_id}\n")

    # idempotency: collect the IDs already present (prefix "ID:").
    # Fetch in dry-run too: otherwise the preview shows already existing items
    # as "to create" (a lying dry-run → false duplicate alarm).
    existing_prefixes = set()
    for t in clickup.get_all_tasks(list_id=list_id):
        m = re.match(r"^([A-Z]+-\d+):", t.get("name", ""))
        if m:
            existing_prefixes.add(m.group(1))
    if existing_prefixes:
        print(f"Already on ClickUp: {len(existing_prefixes)} items (they will be skipped)\n")

    created, skipped, failed = 0, 0, 0
    for it in items:
        name = f"{it['id']}: {it['task']}"
        priority = PRIORITY_MAP.get(it["pri"], 3)
        tags = None if args.no_tags else build_tags(it)
        desc = build_description(it)

        if it["id"] in existing_prefixes:
            print(f"  SKIP  {it['id']} (already present)")
            skipped += 1
            continue

        if args.dry_run:
            print(f"  CREATE {name}")
            print(f"         priority={priority} status='{args.status}' tags={tags}")
            print(f"         requirement={it['requirement']}  detail={'yes' if it['detail'] else 'NO (uses task)'}")
            created += 1
            continue

        res = clickup.create_task(
            name=name, description=desc, status=args.status,
            list_id=list_id, tags=tags, priority=priority,
        )
        if res.get("success"):
            print(f"  OK    {it['id']} -> {res['url']}")
            created += 1
        else:
            print(f"  FAIL  {it['id']}: {res.get('error')}", file=sys.stderr)
            failed += 1
        time.sleep(args.sleep)

    verb = "to create" if args.dry_run else "created"
    print(f"\nSummary: {created} {verb}, {skipped} skipped, {failed} failed.")
    if args.dry_run:
        print("(dry-run: nothing written. Re-run without --dry-run to create.)")


if __name__ == "__main__":
    main()
