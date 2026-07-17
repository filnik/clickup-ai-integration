# ClickUp Workflows — a Claude Code plugin

Reusable ClickUp skills, shared across projects as a **Claude Code plugin** (`clickup@filnik-tools`).
ClickUp API v2 over `urllib` — **zero dependencies**.

> **Not a developer?** Read **[GETTING-STARTED.md](GETTING-STARTED.md)** instead — recording in,
> tickets out, no JSON to edit.

| Skill | What it does |
|---|---|
| `/clickup:setup` | Configures a folder by asking questions: prerequisites, token, pick the board **by name**, writes the config. |
| `/clickup:tasks` | Lists the board's active tasks. |
| `/clickup:ticket` | Investigates → creates the ticket with the analysis → creates the branch → starts. |
| `/clickup:pick` | Picks a task by ID/URL or from a list (bug/todo/backlog) → assigns, status, branch, attachments → plan mode. |
| `/clickup:meeting-notes` | Recording → transcript (whisper.cpp) → speaker split → key points → proposed tickets → confirm → apply. How and why: **[docs/PIPELINE.md](docs/PIPELINE.md)**. |

## Installing it in a project

Add this to the project's `.claude/settings.json` (commit it: anyone who clones gets the plugin
installed automatically when they trust the workspace):

```json
{
  "extraKnownMarketplaces": {
    "filnik-tools": {
      "source": { "source": "github", "repo": "filnik/clickup-ai-integration" }
    }
  },
  "enabledPlugins": { "clickup@filnik-tools": true }
}
```

Then, **in the consuming project**:

1. Copy `config/project.json.example` to `.claude/config/project.json` and fill in the IDs.
2. Write the token to `.claude/secrets/clickup-token` (raw `pk_...`). **Gitignore it.**
3. Optional: write a project playbook (see below).

Requirements: Python 3.10+. For `/clickup:meeting-notes` also `ffmpeg` and `whisper-cli`
(`brew install ffmpeg whisper-cpp`).

## How it stays generic: config + playbook

The plugin knows nothing about the project using it. Everything project-specific lives in the
**consuming project**, and the plugin discovers it from the config:

| Key in `.claude/config/project.json` | What it is for |
|---|---|
| `locale` | Language of what the plugin **writes into ClickUp** and of the headings it looks for in your docs. Default `en`; `it` also shipped. See below. |
| `strings` | Optional per-key overrides, when you want different wording without a new locale. |
| `clickup.workspace_id` / `team_board_id` / `backlog_id` | This project's board. |
| `clickup.token_path` | Where the token lives (default `.claude/secrets/clickup-token`). |
| `clickup.default_assignee_id` | Assignee used by `/clickup:pick`. Omit = do not assign. |
| `clickup.playbook` | Path to a markdown file holding the **project's conventions**. Skills read it if it exists. |
| `meeting_notes.known_speakers` | Recurring participants, for the speaker split. Absent = `SPEAKER 1/2/…`. |
| `knowledge_base` | Optional. Present = every call also proposes updates to a knowledge base. Absent = the skill behaves exactly as before. See below. |

The **playbook** is the extension point: board title/tag conventions, documentation guardrails, extra
steps ("before writing a ticket about X, verify X against the data source"). It exists so that a
project needing something extra **does not have to fork the skills**.

The code resolves config and secrets from the **cwd** (`get_project_root()` walks up looking for
`.claude/`), not from where the plugin is installed: the same entrypoints serve N projects with N
different configs.

## Knowledge base (optional)

Beyond tickets, a call makes the product's truth evolve. Configure `knowledge_base` and
`/clickup:meeting-notes` gains a step: find the affected document via the index, classify each
indication **🔴 contradicts / 🟡 new / 🟢 enriches**, and write `meeting-<date>.product-updates.md`
with what to change, and the decision-maker's literal words as the reason.

```json
"knowledge_base": { "root": "knowledge/", "mode": "propose" }
```

- **`propose`** (default) — the proposals file is the deliverable; the knowledge base is never
  touched. Right under version control, where a doc should change together with what it describes.
- **`apply`** — after an **explicit** confirmation, applies the changes and bumps the freshness
  field. Silence never applies anything.

Omit the block and nothing changes: no proposals, no new behaviour.

This step is **entirely prose + config** — there is no code behind it, by design. Transcription and
the ClickUp write are deterministic (scripts); reading a call and deciding what it means is the
model's job, gated by a human.

> The failure mode is not technical: a knowledge base dies from nobody feeding it. There is no
> `git diff` here to force a doc to change when reality does — the cadence of the meetings *is* the
> maintenance, and `freshness_field` is what lets you ask "what hasn't been confirmed in six months?"

## Language

The plugin is **English by default**. Two kinds of text are localizable — and only these two:

- content written **into ClickUp** (the dated section `/clickup:meeting-notes` appends, the labels
  `clickup-push-backlog` writes into a description);
- the **headings it parses** in your own markdown (`docs/backlog.md`), which are in your language.

Developer-facing output (CLI messages, `--help`, comments) is **always English**: localizing it would
make the code harder to read for no user benefit.

A project whose board is not in English sets a top-level `locale`:

```json
{ "locale": "it" }
```

`en` and `it` ship in `scripts/helpers/strings.py`. An unknown locale or a key missing from a
catalog **falls back to English** — a typo degrades, it does not crash. To add a language, add a
catalog there; `tests/test_strings.py` asserts every locale defines the full English key set.

To change a single string without inventing a locale:

```json
{ "locale": "it", "strings": { "backlog.estimate": "**Effort:**" } }
```

## Entrypoints (direct use)

`bin/` lands on the Bash tool's PATH automatically → call them **by bare name**:

```bash
clickup-discover --lists            # every board the token can see, as "path → id" (needs ONLY the token)
clickup-tasks --json
clickup-ticket --yes --start --bug --priority P1 --tags area --title "..." --description "..."
clickup-pick 86c7xxxx --yes
clickup-push-backlog --dry-run
clickup-transcribe "call.mp4" --lang en --json
clickup-apply-meeting-tickets "meeting-<date>.tickets.json" --dry-run
```

> **Why `bin/` and not `${CLAUDE_PLUGIN_ROOT}`**: that variable is expanded in **hooks** and
> **commands**, but is **not** present in the Bash tool's environment — a SKILL.md pointing at it gets
> an empty path. Plugin `bin/` directories, on the other hand, are already on the PATH. Verified, not
> assumed.

## Layout

```
.claude-plugin/{plugin,marketplace}.json   manifests
bin/                                       entrypoints (→ PATH)
skills/<name>/SKILL.md                     the skills
scripts/helpers/{clickup,common}.py        API + config (import: from helpers.clickup import …)
scripts/helpers/strings.py                 localizable strings (locale catalogs + overrides)
scripts/workflows/*.py                     the logic behind the entrypoints
tests/test_apply_plan.py                   pure logic of apply_meeting_tickets
tests/test_strings.py                      locale/override resolution
config/project.json.example                config template for the consumer
docs/PIPELINE.md                           how meeting-notes works, and why (RULE 1-8)
docs/CLICKUP.md                            API reference
```

`scripts/helpers` and `scripts/workflows` must stay **siblings**: the workflows do
`sys.path.insert(0, parents[1])` and then `from helpers.clickup import …`.

## Development

```bash
claude plugin validate .                       # validate the manifests
python3 tests/test_apply_plan.py               # pure-logic tests (exit 0 = green)
python3 tests/test_strings.py                  # locale/override tests
claude plugin marketplace add ./               # try it locally, without going through GitHub
```

## Using it as a plain library (no plugin)

```python
from helpers.clickup import get_task_dict, create_task, get_active_tasks

task   = get_task_dict("abc123")
result = create_task("Fix login bug", "Description", "todo", priority=2)
active = get_active_tasks()
```

Full API reference: [docs/CLICKUP.md](docs/CLICKUP.md).
