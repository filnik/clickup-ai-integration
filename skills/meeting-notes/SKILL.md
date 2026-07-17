---
name: meeting-notes
description: Transcribes a call/recording (video or audio), cleans it up, splits it by speaker, extracts the key points and proposes the ClickUp tickets to open/update (cross-referenced with the board). On confirmation, applies the changes to ClickUp. Use for "transcribe the call", "meeting minutes", "take the meeting notes", "extract the tickets from the call", "meeting-notes <file>".
model: inherit
---

# Meeting Notes — from a call to ClickUp tickets

Pipeline: **transcription** (whisper.cpp turbo, fast+accurate) → **cleanup** → **speaker split**
→ **key points** → **proposed ClickUp tickets** (cross-referenced with the board) → **confirmation**
→ **apply**.

The entrypoints (`clickup-transcribe`, `clickup-tasks`, `clickup-apply-meeting-tickets`) are on the
PATH: invoke them by bare name, **never** with a path.

## Step 0 — Load the project configuration

Read `.claude/config/project.json`:

- **`meeting_notes.known_speakers`** → use it for the speaker split (Step 3). If absent, label
  speakers `SPEAKER 1/2/…` and do not invent names.
- **`knowledge_base`** → if present, the call must also feed a knowledge base (Step 5b). If absent,
  skip Step 5b entirely.
- **`locale`** → the language to write the artefacts in. Absent = English.
- **`clickup.playbook`** → if it points at an existing file, **read it**: it holds the extra steps
  and board conventions specific to this project (e.g. verifications against a data source, the
  project's own rules for the knowledge base). Where the playbook and this skill both speak, **the
  playbook wins**.

## Usage

```
/clickup:meeting-notes "path/to/video.mp4"      # or .mov/.m4a/.mp3/.wav
/clickup:meeting-notes                          # asks for the file if not passed
```

## Workflow

### Step 1 — Get the media and transcribe

If the path is not in the arguments, ask for it. Then transcribe (the model auto-downloads on first use):

```bash
clickup-transcribe "<media>" --lang <lang> --json
```

**Execution**: direct, `timeout: 1200000` (long calls). Returns JSON with the `txt`/`srt`/`json` paths.
Transcribing ~72 min takes ~8 min on an M1 Pro — warn the user that this is normal. If the file has
already been transcribed (a `.txt/.srt` sits next to the media), **skip** this step and reuse them.

### Step 2 — Read the transcript

Open the **`.srt`** (or the `.json`) to get the **timestamps** (needed for the speaker split) and the
`.txt` for the full content. For long calls, read in chunks.

### Step 3 — Clean up + split by speaker + key points

Produce the content of `meeting-<date>.md` (date = today, e.g. `2026-07-15`), next to the media:

- **Cleanup**: drop fillers, repetitions, false starts; **do not** alter the meaning or invent anything.
- **Speaker split**: the cleaned transcript labelled by speaker per turn (use the timestamps for the
  turn changes). Attribute speakers from roles and content ("I did X", who asks vs who answers),
  using the `known_speakers` from Step 0. If unidentifiable voices appear, or >3 ambiguous speakers,
  label them honestly as `SPEAKER 1/2/…` (**do not invent names**).
- **Key points**: `## Key points` — decisions, problems, action items, open questions (bullets).

### Step 4 — Cross-reference with ClickUp

Fetch the active tasks and map the call's action items onto them:

```bash
clickup-tasks --json
```

For each action item decided in the call:
- **Does a relevant ticket already exist** (match by area/theme)? → op **`update`** (append what came
  up) or **`comment`** (a lighter note). Use the real `task_id` from the list.
- **Does it not exist**? → op **`create`**, following the board's convention (see the playbook; absent
  that, infer it from the existing titles in the list).

### Step 4b — Project-specific extra steps

If the playbook from Step 0 defines extra steps for meeting notes (e.g. verifying a claim live
against an external data source before writing it into a ticket), **run them here**.

### Step 5 — Write the artefacts

Next to the media, write:

1. **`meeting-<date>.md`** (for humans): `# Minutes — <title> (<date>)`, `## Key points`,
   `## Transcript by speaker`, `## Proposed ClickUp tickets` (table: op | area | title | notes).
2. **`meeting-<date>.tickets.json`** (for machines, the *plan*):

```json
{
  "meeting": {"title": "Call with …", "date": "2026-07-15", "source": "<media>"},
  "tickets": [
    {"op": "create", "title": "PERF-2: dashboard slow on reload", "description": "## Problem\n…",
     "tags": ["bug", "p2", "performance"], "priority": "P2", "status": "to do"},
    {"op": "update", "task_id": "86cah9tp6", "description": "In the call: confirmed it depends on the syncs…"},
    {"op": "comment", "task_id": "86cah9t1a", "comment": "Note from the call on 2026-07-15: …"}
  ]
}
```

The playbook may require **further artefacts** beyond these two and the knowledge-base one below: if
so, write them here, in the format it specifies.

The `.md` and the `.tickets.json` describe the **same** operations: keep them in sync.

### Step 5b — Feed the knowledge base (only if `knowledge_base` is configured)

Skip this step entirely when the config has no `knowledge_base` block.

A call does not only produce tasks: it makes the **product's truth** evolve. This step turns what was
decided into changes to the knowledge base — always through a written proposal the user can read,
**never as a silent edit**.

**Why a proposal and not a direct edit**: the knowledge base is what you and the user will trust
later. Writing an unreviewed call straight into it propagates confident errors — and a stale or wrong
knowledge base is worse than none, because it gets believed.

**1. Find the target document.** Read the index (`knowledge_base.index`, default
`<root>/INDEX.md`) and **search it** for the keywords of the topic. Open what matches. If nothing
matches, the topic isn't covered yet → the proposal is a **new document**, and a new index row.

**2. Classify each indication by impact.** This is what tells the user where to actually look:

| | Meaning | Consequence |
|---|---|---|
| 🔴 | **Contradicts** something already written | Needs an explicit decision from the user — never resolve it yourself |
| 🟡 | **New** rule, not yet written anywhere | Add it |
| 🟢 | **Enriches** something already written | Detail it |

**3. Write one entry per indication**, in `meeting-<date>.product-updates.md` next to the media:

- the **target** document (and the specific rule/section, if it exists);
- **what** to add or change, concretely;
- **why** — the decision-maker's **literal words**, with who said them and when. Do not paraphrase:
  without code to check against, those words are the only evidence there is;
- **what it affects** in the real world.

Then a **summary table** (`document | rule | impact`) so a whole call can be reviewed at a glance,
and — if the call left something genuinely unresolved — say so explicitly and **mark it as open**.
Do not close an ambiguity by writing a decision the user never made. "The two statements conflict,
this needs your call" is a valid, and often the correct, entry.

**4. Then, according to `knowledge_base.mode`:**

- **`propose`** (default, and the mode when unset) → **stop here**. The proposals file is the
  deliverable; the knowledge base itself is **not touched**. Under version control this is almost
  always right: the document should change alongside whatever it describes.
- **`apply`** → show the proposals, then ask with `AskUserQuestion` (Apply all / Only the 🟡🟢, I'll
  decide the 🔴 later / Cancel). **Only after an explicit yes**, edit the knowledge base: apply the
  changes, update `knowledge_base.freshness_field` (default `last_validated`) to today's date on each
  document you touched, and add or update its row in the index. On silence, **do not apply** — stop
  and wait. Leave the proposals file as the record of what was decided and why.

Write in the project's `locale`.

### Step 6 — Present and ask for confirmation (DO NOT write first)

Show the user the **summary of the proposed tickets** (how many create/update/comment, with
titles/ids) and a **`--dry-run`**:

```bash
clickup-apply-meeting-tickets "meeting-<date>.tickets.json" --dry-run
```

Then ask for confirmation with `AskUserQuestion` (e.g. "Apply to ClickUp?" · Apply all / Edit the plan /
Cancel). **If the user does not answer, DO NOT apply**: stop and wait for the next interaction (never
use best judgment on a missing confirmation). If they ask for changes, update the `.json` (and the
`.md`) and show the dry-run again.

### Step 7 — Apply (only after an explicit "yes")

```bash
clickup-apply-meeting-tickets "meeting-<date>.tickets.json"
```

Report the outcome: tickets created (with URLs), updated, commented, skipped/failed. If something
fails, say so with the error — do not report a partial success as a full one.

## Notes

- **Idempotency**: `create` ops whose title matches an existing task are skipped. Re-running the apply
  does not duplicate.
- **Non-destructive**: `update` **appends** a dated section, it does not overwrite; `comment` adds a
  comment. No op deletes or rewrites existing content.
- **Whisper model**: defaults to `large-v3-turbo-q5_0` (as fast as small/medium, nearly as accurate as
  large-v3). Override with `--model`. Do not use the Python `whisper` binary (CPU, slow).
- **Prerequisites**: `ffmpeg` and `whisper-cli` on the PATH (`brew install ffmpeg whisper-cpp`).
