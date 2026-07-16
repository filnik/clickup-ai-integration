"""
Localizable strings — the text that LEAVES the plugin.

Two kinds live here, and only these two:
  - content written INTO ClickUp (ticket sections, description labels);
  - markers used to PARSE a project's own markdown (e.g. docs/backlog.md headings).

Developer-facing text (CLI messages, --help, comments) is always English and is NOT here:
localizing it would only make the code harder to read for no user benefit.

English is the default. A project whose board/docs are in another language sets a top-level
`locale` in .claude/config/project.json; unknown locales and missing keys fall back to English,
so a typo degrades to English instead of crashing.

A project can also override single keys without inventing a locale, via top-level `strings`:

    { "locale": "it", "strings": { "backlog.estimate": "**Effort:**" } }
"""

from .common import load_project_config

DEFAULT_LOCALE = "en"

CATALOG = {
    "en": {
        # meeting-notes: header of the dated section an `update` op appends to a ticket
        "meeting.update_header": "### Update — call {date}",
        # push-backlog: headings it looks for in the project's docs/backlog.md
        "backlog.table_heading": "## Table",
        "backlog.detail_heading": "## Item detail",
        # push-backlog: labels written into the ClickUp description
        "backlog.requirement": "**Requirement**",
        "backlog.estimate": "**Estimate:**",
        "backlog.priority": "**Priority:**",
    },
    "it": {
        "meeting.update_header": "### Aggiornamento — call {date}",
        "backlog.table_heading": "## Tabella",
        "backlog.detail_heading": "## Dettaglio item",
        "backlog.requirement": "**Requisito**",
        "backlog.estimate": "**Stima:**",
        "backlog.priority": "**Priorità:**",
    },
}


def get_locale() -> str:
    """Locale from project config (top-level `locale`). Defaults to English."""
    return str(load_project_config().get("locale") or DEFAULT_LOCALE).strip().lower()


def get_string_overrides() -> dict:
    """Per-key overrides from project config (top-level `strings`). They win over the catalog."""
    overrides = load_project_config().get("strings")
    return overrides if isinstance(overrides, dict) else {}


def t(key: str) -> str:
    """Resolve a localizable string: per-key override → locale catalog → English.

    Raises KeyError on an unknown key: that is a bug in the plugin, not a config mistake, and
    failing loudly beats silently writing an empty label into someone's ticket.
    """
    override = get_string_overrides().get(key)
    if isinstance(override, str) and override:
        return override
    localized = CATALOG.get(get_locale(), {}).get(key)
    if localized:
        return localized
    return CATALOG[DEFAULT_LOCALE][key]
