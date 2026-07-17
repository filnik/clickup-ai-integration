---
name: setup
description: Sets this folder up to use the ClickUp plugin: checks the prerequisites, asks for the ClickUp token, lets you pick your board by name, and writes the config for you. Use for "set up ClickUp", "configure the plugin", "first time setup", "it says token not found", "clickup setup".
model: inherit
---

# Setup — configure this folder, by talking

The person running this **may never have opened a terminal**. They cannot write JSON, they do not
know what a "list id" is, and they should never be asked to find one.

So: **you** run the commands, **you** write the files, they only answer questions. Never tell them
to edit `project.json` by hand — if you are about to, you are doing this skill wrong.

Speak the user's language. Keep it plain: "board", not "list_id"; "the folder you're in", not "the
project root".

## Step 1 — Prerequisites

```bash
command -v python3 ffmpeg whisper-cli
```

- **`python3` missing** → on macOS it arrives with the Xcode Command Line Tools:
  `xcode-select --install`. It opens a dialog; it takes a few minutes.
- **`ffmpeg` / `whisper-cli` missing** → they are only needed for `/clickup:meeting-notes`
  (transcribing recordings). Install: `brew install ffmpeg whisper-cpp`. **Offer to run it for
  them** — you have Bash — and say it takes a few minutes.
- **`brew` itself missing** → say so plainly and **do not try to install it**: Homebrew wants
  administrator rights and a terminal, and doing it behind someone's back is not okay. Give them
  the line from [brew.sh](https://brew.sh) and suggest that if they would rather not, a colleague
  can do this one step once, in ten minutes.

Missing `ffmpeg`/`whisper-cli` is **not** a blocker for tickets — only for transcription. Say that,
and offer to carry on.

> Warn them once: the first transcription downloads a ~550 MB model. It is normal, it happens once.

## Step 2 — The ClickUp token

Ask for it, with the recipe:

> In ClickUp: your avatar (bottom-left) → **Settings** → **Apps** → **API Token** → *Generate*.
> Copy the string starting with `pk_` and paste it here.

Then write it, and lock it down:

```bash
mkdir -p .claude/secrets .claude/config
printf '%s' 'pk_THE_TOKEN' > .claude/secrets/clickup-token
chmod 600 .claude/secrets/clickup-token
```

If the folder is a git repository, make sure `.claude/secrets/` is gitignored — **check, don't
assume**; a token in a commit is the one mistake here that is expensive and hard to undo:

```bash
git rev-parse --git-dir >/dev/null 2>&1 && git check-ignore -q .claude/secrets/clickup-token \
  && echo "secrets ignored" || echo "NOT ignored"
```

If it is not ignored, add `.claude/secrets/` to `.gitignore` and tell them why.

## Step 3 — Pick the board **by name**

```bash
clickup-discover --lists
```

`clickup-discover` is on the PATH (the plugin ships `bin/`) and needs **only the token** — it works
before anything is configured. It prints every board the token can see, as a readable path:

```
Cognitive's Workspace / Sales Cockpit / List  → 901524193362
```

Show the user the **names**, never the numbers, and ask which one is theirs (`AskUserQuestion` when
there are a handful; if there are many, ask them to name it and match). **You** map the name to the
id. They must never see, type, or hunt for that number.

If it prints nothing: the token is wrong, or it has no access to any space. Say which, don't guess.

Then the assignee — who tasks get assigned to when they use `/clickup:pick`:

```bash
clickup-discover --members
```

Ask which one is them, take the id. If unsure, skip it: assignment is optional.

## Step 4 — The knowledge base (optional)

Ask whether they also want one, in their words — something like: *"Besides the tickets, do you want
me to keep a knowledge base about your product up to date from these calls? Every call, I read what
was decided and propose the updates."*

If **no**, skip: omit the `knowledge_base` block entirely and everything works exactly as before.

If **yes**, ask two things:

1. **The folder name** (e.g. `knowledge/`). You create it.
2. **Who applies the changes** — do not use the words `propose`/`apply`, ask the real question:
   - *"I write you a list of proposed changes and you apply them"* → `"mode": "propose"`
   - *"I update the knowledge base myself, after you say yes each time"* → `"mode": "apply"`

   `apply` still asks every time. `propose` is the safer default and the right answer for a folder
   under version control, where docs should change alongside the thing they describe.

Then create the skeleton — an `INDEX.md` that works as a **router**, not a table of contents:

```markdown
# Knowledge base — <product>

How to use this file: **search it** for the words of your question. Every row says which file to
open. If nothing matches, the topic isn't written down yet.

## If you're looking for… → search for

| If you're looking for… | Search for |
|---|---|
| _(add a row every time a search of yours comes up empty)_ | |

## Documents

| File | It's about | Read it when | Last checked |
|---|---|---|---|
```

The left column of that glossary holds **the words the user would actually say** — complaints and
symptoms, not tidy keywords. It is the part that makes the rest findable, and it is meant to grow:
every failed search becomes a row.

## Step 5 — Write the config

```json
{
  "locale": "en",
  "clickup": {
    "workspace_id": "...",
    "team_board_id": "...",
    "backlog_id": "...",
    "base_url": "https://api.clickup.com/api/v2",
    "token_path": ".claude/secrets/clickup-token",
    "default_assignee_id": "..."
  },
  "meeting_notes": {
    "known_speakers": [{ "name": "..." }]
  }
}
```

- **`locale`** — the language of what gets written **into ClickUp**. Set it to the language of their
  board, not of this conversation. `en` and `it` exist.
- **`backlog_id`** — same as `team_board_id` unless they have a separate backlog board.
- **`known_speakers`** — ask who is usually on these calls. It is what lets the transcript say
  "Anna" instead of "SPEAKER 2". Optional, and worth thirty seconds.

Write it to `.claude/config/project.json`.

## Step 6 — Prove it works (do not skip)

Configuration that is merely written is not configuration that works:

```bash
clickup-tasks
```

This must print **their real board**. If it does, say so and show them what to do next: drop an
`mp3`/`mp4` in the folder and ask for the meeting notes.

If it fails, the setup is **not** done — read the error and fix it. Do not report success on a
command you did not see succeed.

## Notes

- **Never invent an id.** If `clickup-discover` didn't return it, you don't have it.
- **Never print the token back** in your replies, and don't paste it into a command that gets echoed.
- Re-running this skill on a configured folder is fine: read the existing config, show what's there,
  and change only what they ask. Don't wipe a working setup to rebuild it from scratch.
