---
name: ticket
description: Investigates an issue, creates a ClickUp ticket with the analysis and starts working on it. Use when the user wants to create a ClickUp ticket/task, open a bug, "create a ticket for X", "open a task", "file a ticket".
model: inherit
---

# Ticket — create a ClickUp ticket and start

Investigate → create the ClickUp ticket (with the analysis) → create the branch → start implementing.

## Workflow

### Step 1: Check for work in progress

```bash
git status --porcelain
```

If there are uncommitted changes, use `AskUserQuestion`:
- **Create a ticket from the changes** (recommended): analyse the `git diff` for title and description.
- **New investigation**: describe a new problem to look into.

### Step 2: Get the problem (if a new investigation)

If the user has not said it already, ask: "Which problem/task do you want to investigate?".

### Step 3: Analyse (plan mode)

**Load the project's conventions first**: if `.claude/config/project.json` → `clickup.playbook`
points at an existing file, read it — it holds this project's documentation guardrails and the
board's title/tag conventions. If it does not exist, fall back to the repo's conventions
(`CLAUDE.md`, `CONTRIBUTING.md`).

Then use `EnterPlanMode` to:
1. Explore the relevant code and the guardrails the playbook points to.
2. Understand existing patterns and constraints (do not break already-documented requirements).
3. Design the approach and write a plan.

### Step 4: Draft the ticket content

- **Title**: concise and actionable (e.g. "Fix: revenue source toggle does not switch"). If the
  playbook mandates a title convention (e.g. `AREA-N: …`), **follow it**.
- **Type**: `--bug` (fix) or `--task` (feature/improvement).
- **Priority**: `P0`..`P4` (P0=urgent … P4=low) based on impact.
- **Tags**: area/type (e.g. `revenue`, `sync`) on top of bug/feature.
- **Description** (markdown): `## Problem/Goal`, `## Analysis` (with `file:line`), `## Plan`,
  `## Acceptance criteria`.

### Step 5: Create the ticket + branch

`clickup-ticket` is on the PATH (the plugin ships `bin/`): invoke it by bare name, **never** with a path.

```bash
clickup-ticket --yes --start \
  --bug --priority P1 --tags revenue \
  --title "..." \
  --description "..."
```

Use `--task` instead of `--bug` for features; `--no-branch` to skip branch creation.
The script creates the ticket and (with `--start`) the `feature/<slug>-CU-<taskId>` branch.

### Step 6: Start

- **If created from existing changes**: the implementation is already there — offer to run the
  project's tests.
- **If a new investigation**: implement following the plan, respecting the project's invariants
  (see the playbook / `CLAUDE.md`).
