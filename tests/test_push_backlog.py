#!/usr/bin/env python3
"""
Tests for the PURE logic of push_backlog.py (parse_backlog + build_description + build_tags).

Does not touch ClickUp: writes a synthetic backlog to a temp file and parses it. The project config
is monkeypatched, so the result does not depend on the cwd.
Run with `python3 tests/test_push_backlog.py` (exit 0 = green).

Rules covered:
  - R-locale-parse: the section headings parse_backlog looks for follow `locale` — an Italian
    backlog parses under locale 'it' and NOT under the English default.
  - R-locale-labels: the labels written into the ClickUp description follow `locale`.
  - R-idempotency-shape: the item name/description shape the importer relies on.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "workflows"))
from helpers import strings  # noqa: E402
import push_backlog  # noqa: E402

FAILS = []


def check(name, cond):
    if cond:
        print(f"  ok  {name}")
    else:
        print(f"  FAIL {name}")
        FAILS.append(name)


def with_config(config: dict):
    """Monkeypatch the config strings.py reads, so tests are cwd-independent."""
    strings.load_project_config = lambda: config


BACKLOG_IT = """# Backlog

## Tabella

| ID | Pri | Tipo | Stima | Task | Requisito |
|---|---|---|---|---|---|
| SYNC-1 | P0 | bug | M | Il sync si ferma | requirements/sync |
| PERF-2 | P2 | feature | S | Dashboard lenta | requirements/performance |

## Dettaglio item

- **SYNC-1** — Il cron muore senza log.
- **PERF-2** — Il reload rifà tutte le query.

## Altro
"""

BACKLOG_EN = BACKLOG_IT.replace("## Tabella", "## Table").replace("## Dettaglio item", "## Item detail")


def parse(text: str):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
        fh.write(text)
        path = Path(fh.name)
    try:
        return push_backlog.parse_backlog(path)
    finally:
        path.unlink()


def test_italian_backlog_under_it_locale():
    with_config({"locale": "it"})
    items = parse(BACKLOG_IT)
    check("it: 2 items parsed", len(items) == 2)
    check("it: order preserved", [i["id"] for i in items] == ["SYNC-1", "PERF-2"])
    check("it: table cells mapped", items[0]["pri"] == "P0" and items[0]["type"] == "bug")
    check("it: task text", items[0]["task"] == "Il sync si ferma")
    check("it: requirement", items[0]["requirement"] == "requirements/sync")
    check("it: detail attached", items[0]["detail"] == "Il cron muore senza log.")
    check("it: section after detail stops the scan", items[1]["detail"] == "Il reload rifà tutte le query.")


def test_italian_backlog_under_default_locale_finds_nothing():
    """The heading is what drives the scan: an Italian doc must NOT parse as English."""
    with_config({})
    items = parse(BACKLOG_IT)
    check("en default: Italian headings not matched → 0 items", items == [])


def test_english_backlog_under_default_locale():
    with_config({})
    items = parse(BACKLOG_EN)
    check("en: 2 items parsed", len(items) == 2)
    check("en: detail attached", items[0]["detail"] == "Il cron muore senza log.")


def test_build_description_follows_locale():
    item = {"detail": "dettaglio", "task": "t", "requirement": "requirements/sync",
            "effort": "M", "pri": "P1"}
    with_config({"locale": "it"})
    desc_it = push_backlog.build_description(item)
    check("it: Italian labels", "**Requisito**" in desc_it and "**Stima:**" in desc_it
          and "**Priorità:**" in desc_it)
    check("it: no English leak", "**Requirement**" not in desc_it)

    with_config({})
    desc_en = push_backlog.build_description(item)
    check("en: English labels", "**Requirement**" in desc_en and "**Estimate:**" in desc_en
          and "**Priority:**" in desc_en)
    check("en: requirement path preserved", "`docs/requirements/sync.md`" in desc_en)


def test_build_description_without_requirement():
    with_config({})
    item = {"detail": "d", "task": "t", "requirement": "—", "effort": "S", "pri": "P3"}
    desc = push_backlog.build_description(item)
    check("no requirement → no requirement line", "**Requirement**" not in desc)
    check("no requirement → still has estimate", "**Estimate:** S" in desc)


def test_build_tags():
    item = {"type": "Bug", "pri": "P0", "requirement": "requirements/revenue"}
    check("tags lowercased + area from requirement",
          push_backlog.build_tags(item) == ["bug", "P0", "revenue"])
    check("no area when requirement has no path",
          push_backlog.build_tags({"type": "feature", "pri": "P2", "requirement": "—"})
          == ["feature", "P2"])


def main():
    for fn in [
        test_italian_backlog_under_it_locale, test_italian_backlog_under_default_locale_finds_nothing,
        test_english_backlog_under_default_locale, test_build_description_follows_locale,
        test_build_description_without_requirement, test_build_tags,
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
