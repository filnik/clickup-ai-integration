#!/usr/bin/env python3
"""
Tests for helpers/strings.py — the locale/override resolution.

Does not touch ClickUp or the filesystem: `load_project_config` is monkeypatched, so the result
does not depend on the cwd or on any project's real config.
Run with `python3 tests/test_strings.py` (exit 0 = green).

Rules covered:
  - R-default-en: no locale → English.
  - R-locale: a known locale → that catalog.
  - R-fallback: unknown locale, or a key missing from a locale → English (never empty, never a crash).
  - R-override: a per-key `strings` override wins over the locale catalog.
  - R-parity: every locale defines exactly the English key set (a missing key would silently
    fall back and go unnoticed).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from helpers import strings  # noqa: E402

FAILS = []


def check(name, cond):
    if cond:
        print(f"  ok  {name}")
    else:
        print(f"  FAIL {name}")
        FAILS.append(name)


def with_config(config: dict):
    """Monkeypatch the project config strings.py reads, so tests are cwd-independent."""
    strings.load_project_config = lambda: config


def test_default_is_english():
    with_config({})
    check("no locale → English header", strings.t("meeting.update_header") == "### Update — call {date}")
    check("no locale → English label", strings.t("backlog.requirement") == "**Requirement**")


def test_locale_it():
    with_config({"locale": "it"})
    check("locale it → Italian header", strings.t("meeting.update_header") == "### Aggiornamento — call {date}")
    check("locale it → Italian heading", strings.t("backlog.table_heading") == "## Tabella")
    check("locale it → Italian label", strings.t("backlog.priority") == "**Priorità:**")


def test_locale_is_normalized():
    with_config({"locale": "  IT  "})
    check("locale trimmed + lowercased", strings.t("backlog.table_heading") == "## Tabella")


def test_unknown_locale_falls_back():
    with_config({"locale": "de"})
    check("unknown locale → English, no crash", strings.t("backlog.estimate") == "**Estimate:**")


def test_override_wins():
    with_config({"locale": "it", "strings": {"backlog.estimate": "**Effort:**"}})
    check("override wins over locale", strings.t("backlog.estimate") == "**Effort:**")
    check("override does not leak to other keys", strings.t("backlog.priority") == "**Priorità:**")


def test_malformed_override_ignored():
    with_config({"strings": "not-a-dict"})
    check("non-dict strings ignored", strings.t("backlog.requirement") == "**Requirement**")
    with_config({"strings": {"backlog.requirement": ""}})
    check("empty override ignored", strings.t("backlog.requirement") == "**Requirement**")


def test_unknown_key_raises():
    with_config({})
    try:
        strings.t("nope.not.a.key")
        check("unknown key → KeyError", False)
    except KeyError:
        check("unknown key → KeyError", True)


def test_locales_have_same_keys():
    english = set(strings.CATALOG["en"])
    for locale, catalog in strings.CATALOG.items():
        check(f"locale '{locale}' defines every English key", set(catalog) == english)


def main():
    for fn in [
        test_default_is_english, test_locale_it, test_locale_is_normalized,
        test_unknown_locale_falls_back, test_override_wins, test_malformed_override_ignored,
        test_unknown_key_raises, test_locales_have_same_keys,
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
