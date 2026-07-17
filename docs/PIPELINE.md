# The meeting → ticket pipeline (reference)

How `/clickup:meeting-notes` turns a recording into a write-up and ClickUp tickets, and why it is
built this way. Read this before changing the whisper model, the audio pipeline, the **plan JSON**
format, or the ClickUp write contract. Otherwise go back to your task.

## Why `large-v3-turbo`

The recurring question is *"something as fast as whisper small but as accurate as medium?"*. The
answer is better than that: **`large-v3-turbo`** has the **full large-v3 encoder** with a decoder
slimmed to **4 layers** (from 32) — roughly **8× faster than large-v3**, in practice **as fast as
small/medium**, with accuracy close to large-v3 and clearly above medium. We default to the
quantized **`q5_0`** variant (~566 MB instead of ~1.6 GB): indistinguishable by ear, lighter, faster.

**Do NOT** use the Python `whisper` binary (`openai-whisper`): it runs on CPU and is far slower. Use
**`whisper-cli`** (whisper.cpp ≥ 1.8), which uses **Metal + BLAS** on Apple Silicon.

Measured baseline on an M1 Pro, a **72-minute** call with `large-v3-turbo-q5_0`: **~7.6 min**, about
**9.5× realtime**. By speed: tiny > base > small > **turbo** ≳ medium > large-v3. By accuracy:
large-v3 ≳ **turbo** > medium > small > base > tiny. `turbo` is the knee of the curve.

## Mental model — three blocks

```
              clickup-transcribe                    /clickup:meeting-notes (LLM, in-context)      clickup-apply-meeting-tickets
video/audio ──► ffmpeg → WAV 16k mono ──► whisper-cli ──► clean · speaker-split · key points ──► meeting-<date>.md
                (RULE 1)                  turbo (RULE 2)  · cross-ref ClickUp (RULE 3)            + <date>.tickets.json (plan)
                                                          · project extra steps (playbook)        + <date>.product-updates.md (RULE 7)
                                                             ▼                                          │  (only after CONFIRMATION, RULE 4)
                                                    txt · srt · json (timestamps)                       ▼
                                                                                          ClickUp: create / update-append / comment
                                                                                          (RULE 5 non-destructive, RULE 6 dry-run)
```

The three blocks are separated **on purpose**: transcription is deterministic and reusable (a
script), the smart part (cleanup, speakers, summary, mapping to tickets) is **the model in-context**,
and the write to ClickUp is again a script, gated by human confirmation. Anything that can be wrong
in an interesting way is behind a human yes.

## RULE 1 — Audio extraction: always WAV 16 kHz mono PCM

whisper.cpp requires **16-bit PCM, 16 kHz, mono**. `transcribe_media.py` runs
`ffmpeg -i <media> -vn -ac 1 -ar 16000 -c:a pcm_s16le <tmp>.wav`. The WAV lives in **temp** and is
deleted at the end of the run (72 min ≈ 138 MB) — no clutter next to the video (`--keep-wav` keeps it).

**Why:** an input at a different sample rate or channel count degrades or slows whisper.cpp; the temp
file avoids polluting the user's folder with a file they did not ask for.
**How to verify:** `ffprobe` the WAV → `sample_rate=16000, channels=1, codec=pcm_s16le`.

## RULE 2 — whisper-cli + the turbo model; the model auto-downloads atomically

`transcribe_media.py` calls `whisper-cli` with `-m <turbo-q5_0> -l <lang> -oj -otxt -osrt`. The model
lives in **`~/.cache/whisper.cpp/models/`**; if missing it is fetched from the official
`huggingface.co/ggerganov/whisper.cpp` repo into a `.part` file and then **renamed atomically**.

**Why:** the atomic rename makes the script re-runnable without ever leaving a **truncated `.bin`**
in the cache — a corrupted model fails in confusing ways much later. `-oj` produces the JSON with
per-segment **timestamps**, which RULE 3 depends on.
**How to verify:** `clickup-transcribe <media> --json` prints
`{"success": true, "txt":…, "srt":…, "json":…}` and the files exist.

## RULE 3 — Speaker split is LLM-based from the transcript, not a diarization model

We do **not** install pyannote/whisperx/torch (heavy setup, HF token, gated models). For calls with a
few known people, speaker attribution is done **by the model** reading the transcript with the
**timestamps** (`.srt`/`.json`): question/answer turns, "I did X", known roles from
`meeting_notes.known_speakers`. Same for the cleanup and the key points.

**Why:** zero heavy dependencies keeps the skill portable; with 2–3 known speakers, context-based
attribution is as reliable as a diarizer — and cleanup/summary need a model anyway.
**How to verify:** `meeting-<date>.md` has consistent speaker labels and a key-points section. With
more than ~3 unidentifiable speakers they must be labelled `SPEAKER 1/2/…` **honestly**, never guessed.
**If true diarization is ever needed:** whisperx/pyannote can be added as an optional step. It is not
a requirement.

## RULE 4 — The plan JSON is the machine truth; the `.md` is the human view; writes need confirmation

The skill produces, next to the media:

- `meeting-<date>.md` — **human**: key points, decisions, cleaned per-speaker transcript, and the
  proposed tickets, readable.
- `meeting-<date>.tickets.json` — **machine**: the **plan** `apply_meeting_tickets.py` consumes.
- `meeting-<date>.product-updates.md` — **proposals** for a knowledge base (RULE 7), when configured.

The `.md` and the `.json` describe the **same** operations; the model generates them together. The
apply reads **only the JSON**.

**Why:** separating the human view from the machine payload means the apply parses `json.load` instead
of a fragile markdown parser, and makes it testable. The confirmation gate is what keeps an unwanted
call from cluttering a shared board.
**How to verify:** both files exist; the apply runs only after an explicit user "yes".

## RULE 5 — ClickUp ops: `create`, `update` = dated APPEND, `comment` — never overwrite

`apply_meeting_tickets.py` supports three ops:

- `create` — new ticket (`title`, `description`, `tags`, `priority` P0..P4, `status`).
- `update` — **appends** a dated section to the existing description (fetch → append → PUT). It
  **never** overwrites: the original description survives intact. The header is localizable
  (`meeting.update_header`, see the language section of the README).
- `comment` — adds a comment: the lighter, least invasive way to record a call.

`create` ops whose **title matches** an existing task are **skipped** (best-effort idempotency;
`--allow-dup` forces). `update`/`comment` need an explicit **`task_id`** (a ClickUp URL is accepted —
the id is extracted).

**Why:** overwriting a description would destroy information someone wrote by hand. Append and
comment are honest and visibly reversible.
**How to verify:** `tests/test_apply_plan.py` covers plan validation and the non-destructive append
(`build_update_body`); after an `update` the description contains **both** the old text and the new
dated section.

## RULE 6 — `--dry-run` before writing; an invalid plan ⇒ nothing is applied

`validate_plan` normalizes and validates the plan (valid ops, required fields per op, priority, tags,
date). If it returns **errors**, the apply **exits 2 without writing anything**. Before the real
apply, the skill shows a **`--dry-run`** (reads only: title dedup + fetch of the target tasks).

**Why:** a malformed plan must never produce **partial** writes — half a call applied to a board is
worse than none, because nobody can tell which half. The dry-run is the last net before touching
shared state.
**How to verify:** `--dry-run` prints would-create/would-update/would-comment and writes nothing; a
broken plan exits non-zero listing the errors.

## RULE 7 — Product indications become PROPOSALS, never direct edits

When `knowledge_base` is configured, the call also makes the product's truth evolve. The skill writes
`meeting-<date>.product-updates.md`: per indication, the target document, WHAT to change, the **why**
in the decision-maker's literal words, and what it affects. Each entry is classified **🔴 semantic
change** (contradicts something already written), **🟡 new rule**, **🟢 enrichment**.

With `mode: propose` (default) the knowledge base is **not touched**. With `mode: apply` it is
updated **only after an explicit confirmation**, bumping the freshness field.

**Why:** a knowledge base is what gets trusted later. Applying an unreviewed call straight into it
propagates **confident errors** — and a wrong knowledge base is worse than no knowledge base, because
it gets believed. Separating "proposal" from "application" keeps it reliable and leaves the gate with
the human.
**How to verify:** the proposals file exists with target+change+why entries and the 🔴 highlighted;
under `propose`, the knowledge base is byte-identical afterwards.

## RULE 8 — A project's own extra steps live in its playbook, not here

A project can define steps this pipeline knows nothing about — verifying a claim against a live data
source before writing it into a ticket, extra artefacts, board naming conventions. Those go in the
file `clickup.playbook` points at, and the skill runs them at Step 4b / Step 5.

**Why:** it is what keeps this plugin generic. The moment a project's specifics leak into a skill,
every other project inherits them and the plugin has to be forked.
**How to verify:** grep the skills for a project name, a domain object, or a data source: there
should be none.

## Quick use (CLI)

```bash
# 1. Transcribe (ffmpeg + turbo, model auto-downloads). Output: txt/srt/json next to the media.
clickup-transcribe "video.mp4" --lang it --json

# 2. /clickup:meeting-notes generates meeting-<date>.md + .tickets.json (+ .product-updates.md)

# 3. Preview, then apply after human confirmation
clickup-apply-meeting-tickets "meeting-<date>.tickets.json" --dry-run
clickup-apply-meeting-tickets "meeting-<date>.tickets.json"
```

Models accepted by `--model`: `tiny|base|small|medium|large-v3|large-v3-turbo|large-v3-turbo-q5_0|
large-v3-turbo-q8_0` (default `large-v3-turbo-q5_0`).

## Tests

- `tests/test_apply_plan.py` — pure logic of `apply_meeting_tickets.py` (plan validation +
  non-destructive append) → covers **RULE 5** and **RULE 6**.
- `tests/test_strings.py` — locale/override resolution, including the `update_header` of RULE 5.
