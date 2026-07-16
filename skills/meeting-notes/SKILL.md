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
- **`clickup.playbook`** → if it points at an existing file, **read it**: it holds the extra steps
  and board conventions specific to this project (e.g. verifications against a data source,
  proposals for product docs). Apply it where the playbook itself says to.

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

The playbook may require **additional artefacts** (e.g. proposals for product docs): if so, write them
here, in the format it specifies.

The `.md` and the `.tickets.json` describe the **same** operations: keep them in sync.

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
