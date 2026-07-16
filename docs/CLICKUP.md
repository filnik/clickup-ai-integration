# ClickUp Integration Guide

Guide for using Claude Code with ClickUp to manage tasks and tickets via Direct API.

---

## Quick Reference

| Operation | Method | Endpoint |
|-----------|--------|----------|
| Get task | GET | `/task/{task_id}` |
| Update task | PUT | `/task/{task_id}` |
| Create task | POST | `/list/{list_id}/task` |
| Create subtask | POST | `/list/{list_id}/task` (with `parent` field) |
| Get comments | GET | `/task/{task_id}/comment` |
| Get team members | GET | `/team` |
| Get tasks from list | GET | `/list/{list_id}/task?statuses[]=...` |
| Get all tasks (paginated) | GET | `/list/{list_id}/task?page=0` |
| Add tag | POST | `/task/{task_id}/tag/{tag_name}` |
| Remove tag | DELETE | `/task/{task_id}/tag/{tag_name}` |
| Link tasks | POST | `/task/{task_id}/link/{links_to}` |
| Upload attachment | POST | `/task/{task_id}/attachment` |

---

## Configuration

This integration is config-driven via `.claude/config/project.json`:

```json
{
  "clickup": {
    "workspace_id": "YOUR_WORKSPACE_ID",
    "team_board_id": "YOUR_TEAM_BOARD_LIST_ID",
    "backlog_id": "YOUR_BACKLOG_LIST_ID",
    "base_url": "https://api.clickup.com/api/v2",
    "token_path": ".claude/secrets/clickup-token"
  }
}
```

See `config/project.json.example` for a template.

### Getting Credentials

1. **API Key**: ClickUp Settings → Apps → Generate API Key
2. **Workspace ID**: Found in workspace URL: `app.clickup.com/{WORKSPACE_ID}/...`
3. **List IDs**: Found in list URL or via API: `GET /team/{team_id}/space`

Store the token at the path specified in `token_path` (default: `.claude/secrets/clickup-token`).

---

## Python Helper Functions

The `scripts/helpers/clickup.py` module provides both dict-returning functions (for scripting) and CLI functions (for terminal use).

### Core Operations

| Function | Description | Returns |
|----------|-------------|---------|
| `get_task_dict(task_id)` | Get full task details | `dict` or `None` |
| `create_task(name, desc, status, ...)` | Create a task | `{"success": bool, "id": str, "url": str}` |
| `update_task_status(task_id, status)` | Change task status | `bool` |
| `update_task_description(task_id, desc)` | Update description (markdown) | `bool` |
| `assign_task(task_id, user_id, status)` | Assign and set status | `{"success": bool}` |
| `get_tasks_list(status, list_id?)` | Get tasks by status | `list[dict]` |
| `get_team_members()` | List workspace members | `list[dict]` |

### Tag Management

| Function | Description | Returns |
|----------|-------------|---------|
| `add_tag(task_id, tag_name)` | Add a tag to a task | `bool` |
| `remove_tag(task_id, tag_name)` | Remove a tag from a task | `bool` |

Tags are space-level in ClickUp. Adding a tag that doesn't exist in the space will create it.

### Task Linking

| Function | Description | Returns |
|----------|-------------|---------|
| `link_tasks(task_id, links_to)` | Create a relationship between two tasks | `bool` |

### Subtasks

Create a subtask by passing `parent=task_id` to `create_task()`:

```python
from helpers.clickup import create_task

result = create_task(
    name="Subtask title",
    description="Details",
    status="todo",
    parent="abc123"  # Parent task ID
)
```

### Attachments

| Function | Description | Returns |
|----------|-------------|---------|
| `upload_attachment(task_id, file_path)` | Upload file to task | `{"success": bool, "url": str}` |
| `download_attachments(attachments, dir)` | Download task attachments | `list[str]` (paths) |

### Bulk / Paginated Operations

| Function | Description | Returns |
|----------|-------------|---------|
| `get_all_tasks(list_id?, include_closed?)` | Get ALL tasks, paginated | `list[dict]` |
| `get_active_tasks(list_id?)` | Tasks in active statuses only | `list[dict]` |

`get_active_tasks` filters for: `todo`, `to do`, `backlog`, `in progress`.

---

## Priority Values

ClickUp uses numeric priorities:

| Value | Level | When to use |
|-------|-------|-------------|
| `1` | Urgent | Blocks release or other tasks |
| `2` | High | Main feature of the sprint |
| `3` | Normal | Standard task |
| `4` | Low | Nice-to-have, backlog |

Pass as integer to `create_task(priority=3)`.

---

## Common Operations (curl)

**Get task details:**
```bash
curl -s 'https://api.clickup.com/api/v2/task/{task_id}' \
  -H "Authorization: $(cat .claude/secrets/clickup-token)"
```

**Get tasks from list (filtered by status):**
```bash
curl -s 'https://api.clickup.com/api/v2/list/{list_id}/task?statuses%5B%5D=todo&include_closed=false' \
  -H "Authorization: $(cat .claude/secrets/clickup-token)"
```

**Update task (assign and change status):**
```bash
curl -X PUT 'https://api.clickup.com/api/v2/task/{task_id}' \
  -H "Authorization: $(cat .claude/secrets/clickup-token)" \
  -H 'Content-Type: application/json' \
  -d '{"status": "in progress", "assignees": {"add": [USER_ID]}}'
```

**Create task:**
```bash
curl -X POST 'https://api.clickup.com/api/v2/list/{list_id}/task' \
  -H "Authorization: $(cat .claude/secrets/clickup-token)" \
  -H 'Content-Type: application/json' \
  -d '{"name": "Task title", "markdown_description": "Description here", "status": "todo"}'
```

**Get team members:**
```bash
curl -s 'https://api.clickup.com/api/v2/team' \
  -H "Authorization: $(cat .claude/secrets/clickup-token)"
```

---

## Best Practices for Tickets

### Description Structure

```markdown
**Related task:** https://app.clickup.com/t/XXXXXX - [Parent task title]

## Figma
- Screen 1: [figma link]
- Screen 2: [figma link]

## Description
Clear description of what needs to be done.

### Sub-task 1
- Detail 1
- Detail 2

### Sub-task 2
- Detail 1

## Files to modify
- `path/to/file1`
- `path/to/file2`

## Acceptance Criteria
- [ ] Criterion 1
- [ ] Criterion 2
- [ ] Criterion 3
```

### Naming Conventions

| Type | Format | Example |
|------|--------|---------|
| Feature | Action description | `Add spinner to "In review" label` |
| Bug fix | `Fix` + description | `Fix crash on profile screen` |
| Refactor | `Refactor` + area | `Refactor navigation logic` |
| UI update | `Update` + component | `Update review status screens` |

### Recommended Tags

- `Android` / `iOS` / `Backend` / `Frontend` - Platform
- `bug` / `feature` / `improvement` - Type
- `urgent` / `blocked` - Special status

---

## Limitations

### Rate Limiting

ClickUp has rate limits. If you receive 429 errors:
- Wait a few seconds between calls
- Don't make too many parallel calls

### Markdown Rendering

ClickUp converts markdown but with some differences:
- Double line breaks (`\n\n`) may become single
- Nested lists might not render perfectly
- Prefer flat structure when possible

### Free Plan Limits

- Custom task types may be limited — the helper uses `custom_item_id: 0` to force the default type
- Some features (time tracking, custom fields) may not be available

---

## Troubleshooting

### "Authentication failed"

Verify that the token file at `token_path` contains a valid API key.

### "Rate limit exceeded"

Wait 1-2 minutes and retry. Reduce parallel calls.

### "Task not found"

- Verify the task ID format (alphanumeric, e.g., `86c7927w4`)
- Check that the token has access to the workspace containing the task

### Import errors

Make sure your project has a `.claude/config/project.json` with the `clickup` section configured. See `config/project.json.example`.

---

## Resources

- [ClickUp API Docs](https://clickup.com/api) - Official API documentation
