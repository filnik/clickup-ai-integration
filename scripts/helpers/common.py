"""
Common utilities and constants for ClickUp integration.
"""

import json
import subprocess
import sys
from pathlib import Path


# === PROJECT CONFIG ===

def get_project_root() -> Path:
    """Find project root containing .claude/"""
    current = Path.cwd()
    while current != current.parent:
        if (current / ".claude").is_dir():
            return current
        current = current.parent
    return Path.cwd()


def load_project_config() -> dict:
    """Load config from .claude/config/project.json"""
    config_path = get_project_root() / ".claude" / "config" / "project.json"
    if config_path.exists():
        return json.loads(config_path.read_text())
    return {}


def get_clickup_config() -> dict:
    """Get ClickUp configuration from project config."""
    return load_project_config().get("clickup", {})


# === CONFIGURATION ===
CLICKUP_BASE_URL = get_clickup_config().get("base_url", "https://api.clickup.com/api/v2")
CLICKUP_TOKEN_PATH = get_project_root() / get_clickup_config().get("token_path", ".claude/secrets/clickup-token")


def get_team_board_id() -> str:
    """Get team board ID from config."""
    return get_clickup_config().get("team_board_id", "")


def get_backlog_id() -> str:
    """Get backlog ID from config."""
    return get_clickup_config().get("backlog_id", "")


def get_workspace_id() -> str:
    """Get workspace ID from config."""
    return get_clickup_config().get("workspace_id", "")


def get_default_assignee_id() -> str:
    """Get the default assignee (ClickUp user ID) from config. Empty = don't assign."""
    return str(get_clickup_config().get("default_assignee_id", ""))


def get_playbook_path() -> Path | None:
    """Resolve the project playbook (project-specific conventions), if configured and present."""
    configured = get_clickup_config().get("playbook", "")
    if not configured:
        return None
    path = get_project_root() / configured
    return path if path.exists() else None


def get_clickup_token() -> str:
    """Read ClickUp token from secrets file."""
    if not CLICKUP_TOKEN_PATH.exists():
        print(f"ERROR: ClickUp token not found at {CLICKUP_TOKEN_PATH}", file=sys.stderr)
        sys.exit(1)
    return CLICKUP_TOKEN_PATH.read_text().strip()


def run_command(cmd: list[str], capture: bool = True) -> subprocess.CompletedProcess:
    """Run a shell command and return the result."""
    return subprocess.run(cmd, capture_output=capture, text=True)
