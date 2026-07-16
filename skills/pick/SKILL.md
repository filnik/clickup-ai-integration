---
name: pick
description: Picks up a ClickUp task (by ID/URL or from a bug/todo/backlog list), assigns it, creates the branch and starts. Use for "pick task", "work on the bug", "take the todo", "pick 86c7...", "pick <ClickUp url>".
model: inherit
---

# Pick — take a ClickUp task and start

Takes a ClickUp task by ID/URL or picks one from a list, assigns it, creates the branch and
downloads the attachments; then enters plan mode to propose a plan.

## Usage

```
/clickup:pick                       # interactive: asks bug or todo
/clickup:pick bug                   # first task tagged "bug"
/clickup:pick todo                  # first task with an opening status
/clickup:pick bug 2                 # second bug
/clickup:pick todo last             # last todo
/clickup:pick backlog               # from the backlog list
/clickup:pick 86c7xxxx              # specific task by ID
/clickup:pick https://app.clickup.com/t/86c7xxxx   # by URL
```

## Workflow

### Step 1: Interpret the arguments → flags

- `bug` → `--bugs --position first` · `todo` → `--todo --position first`
- `backlog` → `--todo --backlog --position first`
- `bug N` / `todo N` / `... last` → `--position N|last`
- URL or ID (8+ alphanumerics) → pass it as the positional argument

### Step 2: Run the entrypoint

`clickup-pick` is on the PATH (the plugin ships `bin/`): invoke it by bare name, **never** with a path.

**Do not pass the assignee by hand**: the script defaults to `clickup.default_assignee_id` from
`.claude/config/project.json`. Pass `--user-id` only when the user explicitly asks to assign it to
someone else.

```bash
clickup-pick [task] [flags] --yes --json
```

| Request | Command |
|---|---|
| `/clickup:pick bug` | `clickup-pick --bugs --position first --yes --json` |
| `/clickup:pick todo` | `clickup-pick --todo --position first --yes --json` |
| `/clickup:pick backlog` | `clickup-pick --todo --backlog --position first --yes --json` |
| `/clickup:pick 86c7xxxx` | `clickup-pick 86c7xxxx --yes --json` |
| `/clickup:pick` (no args) | ask first with `AskUserQuestion` (bug/todo), then run the command |

The script assigns the task, moves it to "in progress", creates the `feature/<slug>-CU-<id>` branch
and downloads attachments into `.claude/attachments/<id>/`.

### Step 3: Review the attachments (if any)

- **Images**: open them with `Read`.
- **Video** (.mp4/.mov): extract frames with ffmpeg and open them with `Read`:
  ```bash
  ffmpeg -i ".claude/attachments/{id}/video.mp4" -vf "fps=0.5" -q:v 2 ".claude/attachments/{id}/frame_%03d.jpg"
  ```

### Step 4: Analyse and enter plan mode

Read the task `description` (from the JSON output).

**Load the project's conventions before designing anything**: if `.claude/config/project.json` →
`clickup.playbook` points at an existing file, **read it and follow it** — it holds the documentation
guardrails and board conventions specific to this project. If it does not exist, fall back to the
repo's own conventions (`CLAUDE.md`, `CONTRIBUTING.md`).

Then use `EnterPlanMode` to propose a plan consistent with those constraints.
