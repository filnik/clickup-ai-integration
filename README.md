# ClickUp Integration

Reusable ClickUp API integration for Claude Code projects.

## Setup

1. Copy `config/project.json.example` to your project as `.claude/config/project.json`
2. Fill in your workspace IDs
3. Store your API token at `.claude/secrets/clickup-token`
4. Copy the `helpers/` directory to your project's `.claude/scripts/helpers/`

## Usage

```python
from helpers.clickup import get_task_dict, create_task, get_active_tasks

# Get a task
task = get_task_dict("abc123")

# Create a task
result = create_task("Fix login bug", "Description", "todo", priority=2)

# Get all active tasks
active = get_active_tasks()
```

## Documentation

See [docs/CLICKUP.md](docs/CLICKUP.md) for the full API reference and best practices.
