#!/usr/bin/env python3
"""
Tests for the PURE logic of apply_meeting_tickets.py (validate_plan + build_update_body).

Does not touch ClickUp: only validates plan shape/normalization and the non-destructive append.
Run with `python3 tests/test_apply_plan.py` (exit 0 = green).

Rules covered:
  - R-apply: valid ops create/update/comment; per-op required fields; invalid plan → DO NOT apply.
  - R-nondestructive: update = dated APPEND, never an overwrite of the existing description.
"""
import sys
from pathlib import Path

# makes the workflow script importable (plugin repo: <root>/scripts/workflows)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "workflows"))
from apply_meeting_tickets import validate_plan, build_update_body  # noqa: E402

FAILS = []


def check(name, cond):
    if cond:
        print(f"  ok  {name}")
    else:
        print(f"  FAIL {name}")
        FAILS.append(name)


def test_create_normalizes():
    plan = {"meeting": {"date": "2026-07-15"}, "tickets": [
        {"op": "create", "title": "PERF-1: slow dashboard", "description": "x",
         "tags": ["Bug", " performance "], "priority": "P1"},
    ]}
    ops, errors = validate_plan(plan, default_date="2026-07-15")
    check("create: no errors", errors == [])
    check("create: 1 op", len(ops) == 1)
    check("create: priority P1 → 2", ops[0]["priority"] == 2)
    check("create: tags trimmed", ops[0]["tags"] == ["Bug", "performance"])
    check("create: default status 'to do'", ops[0]["status"] == "to do")


def test_create_requires_title():
    ops, errors = validate_plan({"tickets": [{"op": "create", "description": "x"}]}, "2026-07-15")
    check("create without title → error", any("title" in e for e in errors))
    check("create without title → 0 ops", ops == [])


def test_update_and_comment_need_task_id():
    plan = {"tickets": [
        {"op": "update", "description": "missing id"},
        {"op": "comment", "comment": "missing id"},
    ]}
    ops, errors = validate_plan(plan, "2026-07-15")
    check("update/comment without task_id → 2 errors", len(errors) == 2)
    check("update/comment without task_id → 0 ops", ops == [])


def test_task_id_from_url():
    plan = {"tickets": [
        {"op": "comment", "task_id": "https://app.clickup.com/t/86c7abcd", "comment": "hello"},
    ]}
    ops, errors = validate_plan(plan, "2026-07-15")
    check("comment: url → id extracted", errors == [] and ops[0]["task_id"] == "86c7abcd")


def test_invalid_op():
    ops, errors = validate_plan({"tickets": [{"op": "delete", "task_id": "x"}]}, "2026-07-15")
    check("invalid op → error", any("is invalid" in e for e in errors))


def test_empty_tickets():
    ops, errors = validate_plan({"tickets": []}, "2026-07-15")
    check("empty tickets → error", errors != [] and ops == [])


def test_build_update_body_appends():
    existing = "## Problem\nThe dashboard is slow."
    out = build_update_body(existing, "Confirmed in call: cache skipped on reload.", "2026-07-15")
    check("update: preserves the existing description", existing in out)
    check("update: adds the --- separator", "\n---\n" in out)
    check("update: dated section", "### Update — call 2026-07-15" in out)
    check("update: contains the new text", "cache skipped" in out)


def test_build_update_body_empty_existing():
    out = build_update_body("", "first update", "2026-07-15")
    check("update: empty description → no leading separator", not out.startswith("---"))
    check("update: empty description → contains the section", out.startswith("### Update"))


def test_build_update_body_custom_header():
    """A project whose board is not in English overrides meeting_notes.update_header."""
    out = build_update_body("", "prima nota", "2026-07-15", "### Aggiornamento — call {date}")
    check("custom header: template applied", out.startswith("### Aggiornamento — call 2026-07-15"))
    check("custom header: default not used", "### Update" not in out)
    check("custom header: body preserved", "prima nota" in out)


def main():
    for fn in [
        test_create_normalizes, test_create_requires_title, test_update_and_comment_need_task_id,
        test_task_id_from_url, test_invalid_op, test_empty_tickets,
        test_build_update_body_appends, test_build_update_body_empty_existing,
        test_build_update_body_custom_header,
    ]:
        print(f"\n{fn.__name__}:")
        fn()
    print()
    if FAILS:
        print(f"❌ {len(FAILS)} checks failed: {FAILS}")
        sys.exit(1)
    print("✅ all checks green")


if __name__ == "__main__":
    main()
