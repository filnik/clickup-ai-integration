"""Shared utilities for the ClickUp orchestrators (slug, id, priority, git branch)."""
import re
import subprocess
from typing import Optional

PRIORITY_NAMES = {"urgent": 1, "high": 2, "normal": 3, "low": 4}
PRI_LABEL = {"P0": 1, "P1": 2, "P2": 3, "P3": 3, "P4": 4}


def slugify(text: str, max_len: int = 40) -> str:
    s = re.sub(r"[^\w\s-]", "", text.lower())
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return s[:max_len].strip("-") or "task"


def parse_task_id(s: str) -> str:
    """Extract the task ID from a ClickUp URL, or return the string as-is (already an ID)."""
    if not s:
        return ""
    m = re.search(r"/t/([A-Za-z0-9]+)", s)
    if m:
        return m.group(1)
    return s.strip()


def parse_priority(s: Optional[str]) -> Optional[int]:
    if s is None:
        return None
    s = str(s).strip().lower()
    if s in ("", "none", "-"):
        return None
    if s.upper() in PRI_LABEL:
        return PRI_LABEL[s.upper()]
    if s in PRIORITY_NAMES:
        return PRIORITY_NAMES[s]
    if s in ("1", "2", "3", "4"):
        return int(s)
    return None


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def create_branch(task_id: str, title: str, kind: str = "feature") -> dict:
    """Create (or check out, if it already exists) a feature/<slug>-CU-<taskId> branch."""
    branch = f"{kind}/{slugify(title)}-CU-{task_id}"
    # already there?
    exists = _run(["git", "rev-parse", "--verify", "--quiet", branch]).returncode == 0
    if exists:
        r = _run(["git", "checkout", branch])
    else:
        r = _run(["git", "checkout", "-b", branch])
    ok = r.returncode == 0
    return {"success": ok, "branch": branch, "existed": exists, "error": (r.stderr or "").strip() if not ok else ""}
