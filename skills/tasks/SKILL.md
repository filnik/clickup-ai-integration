---
name: tasks
description: Lists the active ClickUp tasks on the project's board. Use when the user wants to see the tickets / "show me the tasks" / "what's to do" / "list ClickUp tickets" / "tasks in progress".
model: inherit
---

# Tasks — list ClickUp tickets

Shows the tasks of the ClickUp board configured for the current project
(`.claude/config/project.json` → `clickup.team_board_id`).

## Usage

```
/clickup:tasks                     # all active (not 'complete')
/clickup:tasks in progress         # only status "in progress"
/clickup:tasks backlog             # from the backlog list in config
/clickup:tasks all                 # including completed ones
```

## Workflow

### Step 1: Run the entrypoint

`clickup-tasks` is on the PATH (the plugin ships `bin/`): invoke it by bare name, **never** with a path.

Interpret the natural-language argument and pick the flags:

| Request | Command |
|---|---|
| `/clickup:tasks` | `clickup-tasks` |
| `/clickup:tasks in progress` | `clickup-tasks --status "in progress"` |
| `/clickup:tasks in review` | `clickup-tasks --status "in review"` |
| `/clickup:tasks all` | `clickup-tasks --all` |
| `/clickup:tasks backlog` | `clickup-tasks --backlog` |

**Execution**: direct, `timeout: 60000`.

### Step 2: Present the list

Show the tasks readably (id, name, status, priority, assignee, tags). If the user asks to work on
one of them, suggest `/clickup:pick <id>`.
