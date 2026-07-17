"""
ClickUp API operations.
"""

import json
import mimetypes
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Optional
from urllib.parse import quote

from .common import (
    CLICKUP_BASE_URL,
    get_clickup_token,
    get_team_board_id,
    run_command,
)


def _api_request(
    method: str,
    url: str,
    payload: Optional[dict] = None,
) -> tuple[bool, dict | list | str]:
    """Make a ClickUp API request using urllib."""
    headers = {"Authorization": get_clickup_token()}

    data_bytes = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(payload).encode("utf-8")

    try:
        request = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=30) as response:
            response_data = response.read().decode("utf-8")
            return True, json.loads(response_data)
    except urllib.error.HTTPError as e:
        try:
            error_body = e.read().decode("utf-8")
            return True, json.loads(error_body)
        except (json.JSONDecodeError, Exception):
            return False, f"HTTP {e.code}: {e.reason}"
    except urllib.error.URLError as e:
        return False, str(e.reason)
    except json.JSONDecodeError:
        return False, "Invalid JSON response"
    except Exception as e:
        return False, str(e)

# =============================================================================
# Internal functions
# =============================================================================

def _get_task(task_id: str) -> Optional[dict]:
    """Get task details as dict."""
    url = f"{CLICKUP_BASE_URL}/task/{task_id}?include_markdown_description=true"

    success, data = _api_request("GET", url)

    if not success or not isinstance(data, dict) or "err" in data:
        return None

    attachments = []
    for att in data.get("attachments", []):
        attachments.append({
            "id": att.get("id", ""),
            "title": att.get("title", ""),
            "extension": att.get("extension", ""),
            "mimetype": att.get("mimetype", ""),
            "url": att.get("url", ""),
            "size": att.get("size", 0),
        })

    tags = [tag.get("name", "") for tag in data.get("tags", []) if tag.get("name")]

    return {
        "id": task_id,
        "name": data.get("name", ""),
        "status": data.get("status", {}).get("status", ""),
        "description": data.get("markdown_description", "") or data.get("description", "") or data.get("text_content", "") or "",
        "assignees": [a.get("username", "") for a in data.get("assignees", [])],
        "url": data.get("url", ""),
        "priority": data.get("priority", {}).get("priority", "none") if data.get("priority") else "none",
        "tags": tags,
        "attachments": attachments,
    }


def _update_task_description(task_id: str, description: str) -> bool:
    """Update task description."""
    url = f"{CLICKUP_BASE_URL}/task/{task_id}"
    success, _ = _api_request("PUT", url, {"markdown_description": description})
    return success


def _get_tasks_list(status: str, list_id: Optional[str] = None) -> list[dict]:
    """Fetch tasks by status from a list."""
    list_id = list_id or get_team_board_id()
    encoded_status = quote(status, safe="")
    url = f"{CLICKUP_BASE_URL}/list/{list_id}/task?statuses%5B%5D={encoded_status}&include_closed=false"

    success, data = _api_request("GET", url)

    if not success or not isinstance(data, dict):
        return []

    task_list = data.get("tasks", [])
    formatted = []

    for t in task_list:
        task_id = t.get("id", "")
        priority = t.get("priority", {})
        priority_name = priority.get("priority", "none") if priority else "none"
        assignees = t.get("assignees", [])
        assignee_names = [a.get("username", "") for a in assignees]

        tags = [tag.get("name", "") for tag in t.get("tags", []) if tag.get("name")]

        formatted.append({
            "id": task_id,
            "name": t.get("name", ""),
            "priority": priority_name,
            "assignees": assignee_names,
            "tags": tags,
            "url": t.get("url", ""),
        })

    return formatted


def _update_task_status(task_id: str, status: str) -> bool:
    """Update task status."""
    url = f"{CLICKUP_BASE_URL}/task/{task_id}"
    success, data = _api_request("PUT", url, {"status": status})
    return success and isinstance(data, dict) and "err" not in data


def _assign_task(task_id: str, user_id: Optional[str], status: str) -> dict:
    """Assign task and update status."""
    url = f"{CLICKUP_BASE_URL}/task/{task_id}"

    payload_dict: dict = {"status": status}
    if user_id and user_id.strip():
        payload_dict["assignees"] = {"add": [int(user_id)]}

    success, data = _api_request("PUT", url, payload_dict)

    if not success:
        return {"success": False, "error": str(data)}

    if isinstance(data, dict) and "err" in data:
        return {"success": False, "error": data.get("err")}

    return {"success": True}


def _add_tag(task_id: str, tag_name: str) -> bool:
    """Add a tag to a task."""
    encoded_tag = quote(tag_name, safe="")
    url = f"{CLICKUP_BASE_URL}/task/{task_id}/tag/{encoded_tag}"
    success, data = _api_request("POST", url)
    return success and not (isinstance(data, dict) and "err" in data)


def _remove_tag(task_id: str, tag_name: str) -> bool:
    """Remove a tag from a task."""
    encoded_tag = quote(tag_name, safe="")
    url = f"{CLICKUP_BASE_URL}/task/{task_id}/tag/{encoded_tag}"
    success, data = _api_request("DELETE", url)
    return success and not (isinstance(data, dict) and "err" in data)


def _link_tasks(task_id: str, links_to: str) -> bool:
    """Link two tasks together."""
    url = f"{CLICKUP_BASE_URL}/task/{task_id}/link/{links_to}"
    success, data = _api_request("POST", url)
    return success and not (isinstance(data, dict) and "err" in data)


def _add_comment(task_id: str, comment_text: str, notify_all: bool = False) -> bool:
    """Add a comment to a task (non-destructive way to log an update)."""
    url = f"{CLICKUP_BASE_URL}/task/{task_id}/comment"
    payload = {"comment_text": comment_text, "notify_all": notify_all}
    success, data = _api_request("POST", url, payload)
    return success and not (isinstance(data, dict) and "err" in data)


def _create_task(name: str, description: str, status: str, list_id: Optional[str] = None, tags: Optional[list[str]] = None, priority: Optional[int] = None, parent: Optional[str] = None) -> dict:
    """Create a new task. Priority: 1=urgent, 2=high, 3=normal, 4=low. Parent: task ID to create as subtask."""
    list_id = list_id or get_team_board_id()
    url = f"{CLICKUP_BASE_URL}/list/{list_id}/task"

    payload = {
        "name": name,
        "markdown_description": description,
        "status": status,
        "custom_item_id": 0,  # Force default task type to avoid Free plan "custom task types" limit
    }
    if tags:
        payload["tags"] = tags
    if priority is not None:
        payload["priority"] = priority
    if parent:
        payload["parent"] = parent

    success, data = _api_request("POST", url, payload)

    if not success:
        return {"success": False, "error": str(data)}

    if not isinstance(data, dict) or "err" in data:
        return {"success": False, "error": data.get("err") if isinstance(data, dict) else "Invalid response"}

    return {
        "success": True,
        "id": data.get("id", ""),
        "url": data.get("url", ""),
        "name": data.get("name", ""),
    }


def _get_team_members() -> list[dict]:
    """Get team members."""
    url = f"{CLICKUP_BASE_URL}/team"

    success, data = _api_request("GET", url)

    if not success or not isinstance(data, dict):
        return []

    teams = data.get("teams", [])
    members = []

    for t in teams:
        for member in t.get("members", []):
            user = member.get("user", {})
            members.append({
                "id": str(user.get("id", "")),
                "username": user.get("username", ""),
                "email": user.get("email", ""),
            })

    return members


# =============================================================================
# Workspace discovery
#
# Everything else in this module takes a list_id you must already know — which
# means reading it out of a ClickUp URL. These walk the hierarchy instead, so a
# setup flow can show names and let the user pick one.
# =============================================================================

def _get_workspaces() -> list[dict]:
    """Workspaces (ClickUp calls them 'teams') the token can see."""
    success, data = _api_request("GET", f"{CLICKUP_BASE_URL}/team")
    if not success or not isinstance(data, dict):
        return []
    return [{"id": str(t.get("id", "")), "name": t.get("name", "")}
            for t in data.get("teams", [])]


def _get_spaces(workspace_id: str) -> list[dict]:
    """Non-archived spaces of a workspace."""
    url = f"{CLICKUP_BASE_URL}/team/{workspace_id}/space?archived=false"
    success, data = _api_request("GET", url)
    if not success or not isinstance(data, dict):
        return []
    return [{"id": str(s.get("id", "")), "name": s.get("name", "")}
            for s in data.get("spaces", [])]


def _get_folders(space_id: str) -> list[dict]:
    """Non-archived folders of a space. ClickUp embeds each folder's lists in the response."""
    url = f"{CLICKUP_BASE_URL}/space/{space_id}/folder?archived=false"
    success, data = _api_request("GET", url)
    if not success or not isinstance(data, dict):
        return []
    folders = []
    for f in data.get("folders", []):
        folders.append({
            "id": str(f.get("id", "")),
            "name": f.get("name", ""),
            "lists": [{"id": str(x.get("id", "")), "name": x.get("name", "")}
                      for x in f.get("lists", [])],
        })
    return folders


def _get_folderless_lists(space_id: str) -> list[dict]:
    """Lists that sit directly in a space, outside any folder.

    These are easy to forget: a board created straight in a space never shows up under
    /space/{id}/folder, so a discovery that only walks folders would silently miss it.
    """
    url = f"{CLICKUP_BASE_URL}/space/{space_id}/list?archived=false"
    success, data = _api_request("GET", url)
    if not success or not isinstance(data, dict):
        return []
    return [{"id": str(x.get("id", "")), "name": x.get("name", "")}
            for x in data.get("lists", [])]


# =============================================================================
# Public dict-returning functions (for workflow scripts)
# =============================================================================

def get_task_dict(task_id: str) -> Optional[dict]:
    """Get task info as dict."""
    return _get_task(task_id)


def download_attachments(attachments: list[dict], output_dir: str) -> list[str]:
    """Download attachments to output_dir."""
    import os
    from pathlib import Path

    if not attachments:
        return []

    Path(output_dir).mkdir(parents=True, exist_ok=True)

    downloaded = []
    token = get_clickup_token()

    for att in attachments:
        url = att.get("url", "")
        title = att.get("title", "attachment")
        if not url:
            continue

        safe_title = re.sub(r'[^\w\-_\. ]', '_', title)
        output_path = os.path.join(output_dir, safe_title)

        try:
            req = urllib.request.Request(url, headers={"Authorization": token})
            with urllib.request.urlopen(req, timeout=60) as response:
                with open(output_path, "wb") as f:
                    f.write(response.read())
            downloaded.append(output_path)
        except Exception as e:
            print(f"Failed to download {title}: {e}", file=sys.stderr)

    return downloaded


def upload_attachment(task_id: str, file_path: str) -> dict:
    """Upload a file attachment to a task. Returns {'success': bool, 'url': str}."""
    from pathlib import Path

    path = Path(file_path)
    if not path.exists():
        return {"success": False, "error": f"File not found: {file_path}"}

    url = f"{CLICKUP_BASE_URL}/task/{task_id}/attachment"
    boundary = f"----ClickUpBoundary{uuid.uuid4().hex}"
    mime_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"

    body = bytearray()
    body.extend(f"--{boundary}\r\n".encode())
    safe_name = path.name.replace('"', '_')
    body.extend(f'Content-Disposition: form-data; name="attachment"; filename="{safe_name}"\r\n'.encode())
    body.extend(f"Content-Type: {mime_type}\r\n\r\n".encode())
    body.extend(path.read_bytes())
    body.extend(f"\r\n--{boundary}--\r\n".encode())

    headers = {
        "Authorization": get_clickup_token(),
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }

    try:
        request = urllib.request.Request(url, data=bytes(body), headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))
            attachment_url = data.get("url", "") if isinstance(data, dict) else ""
            return {"success": True, "url": attachment_url}
    except urllib.error.HTTPError as e:
        try:
            error_body = e.read().decode("utf-8")
            return {"success": False, "error": f"HTTP {e.code}: {error_body[:200]}"}
        except Exception:
            return {"success": False, "error": f"HTTP {e.code}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def update_task_description(task_id: str, description: str) -> bool:
    """Update task description."""
    return _update_task_description(task_id, description)


def update_task_status(task_id: str, status: str) -> bool:
    """Update task status."""
    return _update_task_status(task_id, status)


def get_tasks_list(status: str, list_id: Optional[str] = None) -> list[dict]:
    """Get tasks list."""
    return _get_tasks_list(status, list_id)


def assign_task(task_id: str, user_id: Optional[str], status: str) -> dict:
    """Assign task."""
    return _assign_task(task_id, user_id, status)


def create_task(name: str, description: str, status: str, list_id: Optional[str] = None, tags: Optional[list[str]] = None, priority: Optional[int] = None, parent: Optional[str] = None) -> dict:
    """Create a task. Pass parent=task_id to create as subtask."""
    return _create_task(name, description, status, list_id, tags, priority, parent)


def link_tasks(task_id: str, links_to: str) -> bool:
    """Link two tasks together."""
    return _link_tasks(task_id, links_to)


def add_comment(task_id: str, comment_text: str, notify_all: bool = False) -> bool:
    """Add a comment to a task (non-destructive update)."""
    return _add_comment(task_id, comment_text, notify_all)


def add_tag(task_id: str, tag_name: str) -> bool:
    """Add a tag to a task."""
    return _add_tag(task_id, tag_name)


def remove_tag(task_id: str, tag_name: str) -> bool:
    """Remove a tag from a task."""
    return _remove_tag(task_id, tag_name)


def get_all_tasks(list_id: Optional[str] = None, include_closed: bool = True) -> list[dict]:
    """Get ALL tasks from a list (all statuses, paginated)."""
    list_id = list_id or get_team_board_id()
    all_tasks = []
    page = 0

    while True:
        closed_param = "true" if include_closed else "false"
        url = (
            f"{CLICKUP_BASE_URL}/list/{list_id}/task"
            f"?subtasks=true&include_closed={closed_param}&page={page}"
        )

        success, data = _api_request("GET", url)

        if not success or not isinstance(data, dict):
            break

        tasks_page = data.get("tasks", [])
        if not tasks_page:
            break

        for t in tasks_page:
            priority = t.get("priority", {})
            priority_name = priority.get("priority", "none") if priority else "none"
            assignees = t.get("assignees", [])
            assignee_names = [a.get("username", "") for a in assignees]

            tags = [tag.get("name", "") for tag in t.get("tags", []) if tag.get("name")]

            all_tasks.append({
                "id": t.get("id", ""),
                "name": t.get("name", ""),
                "status": t.get("status", {}).get("status", "unknown"),
                "priority": priority_name,
                "assignees": assignee_names,
                "tags": tags,
                "url": t.get("url", ""),
                "description": t.get("description", "") or t.get("text_content", "") or "",
            })

        if data.get("last_page", True):
            break
        page += 1

    return all_tasks


ACTIVE_STATUSES = ("todo", "to do", "backlog", "in progress")


def get_active_tasks(list_id: Optional[str] = None) -> list[dict]:
    """Get tasks in active statuses (todo, backlog, in progress) from the team board."""
    tasks = get_all_tasks(list_id=list_id, include_closed=False)
    return [t for t in tasks if t.get("status", "").lower() in ACTIVE_STATUSES]


def get_team_members() -> list[dict]:
    """Get team members."""
    return _get_team_members()


def get_workspace_tree() -> list[dict]:
    """Walk workspaces → spaces → folders → lists, so a caller can pick a list by NAME.

    Shape:
        [{id, name, spaces: [{id, name, folders: [{id, name, lists: [...]}], lists: [...]}]}]
    where a space's own `lists` are the folderless ones. Needs only the token.
    """
    tree = []
    for workspace in _get_workspaces():
        spaces = []
        for space in _get_spaces(workspace["id"]):
            spaces.append({
                "id": space["id"],
                "name": space["name"],
                "folders": _get_folders(space["id"]),
                "lists": _get_folderless_lists(space["id"]),
            })
        tree.append({"id": workspace["id"], "name": workspace["name"], "spaces": spaces})
    return tree


def flatten_lists(tree: list[dict]) -> list[dict]:
    """Every list in the tree, with a readable path — the form a setup flow actually needs.

    Shape: [{id, name, path: "Workspace / Space / Folder / List"}]
    """
    flat = []
    for workspace in tree:
        for space in workspace.get("spaces", []):
            prefix = f"{workspace['name']} / {space['name']}"
            for lst in space.get("lists", []):
                flat.append({"id": lst["id"], "name": lst["name"],
                             "path": f"{prefix} / {lst['name']}"})
            for folder in space.get("folders", []):
                for lst in folder.get("lists", []):
                    flat.append({"id": lst["id"], "name": lst["name"],
                                 "path": f"{prefix} / {folder['name']} / {lst['name']}"})
    return flat


# =============================================================================
# CLI functions (print output)
# =============================================================================

def tasks(status: str, list_id: Optional[str] = None) -> None:
    """Fetch tasks by status from a list."""
    task_list = _get_tasks_list(status, list_id)

    if not task_list:
        print(f"No tasks found with status '{status}'")
        return

    print(f"Found {len(task_list)} task(s) with status '{status}':\n")
    for i, t in enumerate(task_list, 1):
        assignee_names = ", ".join(t["assignees"]) or "unassigned"
        print(f"{i}. [{t['id']}] {t['name']}")
        print(f"   Priority: {t['priority']} | Assignees: {assignee_names}")


def task(task_id: str) -> None:
    """Get task details by ID."""
    url = f"{CLICKUP_BASE_URL}/task/{task_id}"

    success, data = _api_request("GET", url)

    if not success:
        print(f"ERROR: {data}", file=sys.stderr)
        sys.exit(1)

    if not isinstance(data, dict) or "err" in data:
        print(f"ERROR: {data.get('err') if isinstance(data, dict) else 'Invalid response'}", file=sys.stderr)
        sys.exit(1)

    name = data.get("name", "")
    status = data.get("status", {}).get("status", "")
    description = data.get("description", "") or data.get("text_content", "") or "(no description)"
    assignees = data.get("assignees", [])
    assignee_names = ", ".join(a.get("username", "") for a in assignees) or "unassigned"
    task_url = data.get("url", "")

    print(f"Task: {name}")
    print(f"ID: {task_id}")
    print(f"Status: {status}")
    print(f"Assignees: {assignee_names}")
    print(f"URL: {task_url}")
    print(f"\nDescription:\n{description[:500]}{'...' if len(description) > 500 else ''}")


def create(name: str, description: str, status: str, list_id: Optional[str] = None) -> None:
    """Create a new task."""
    result = _create_task(name, description, status, list_id)

    if not result.get("success"):
        print(f"ERROR: {result.get('error')}", file=sys.stderr)
        sys.exit(1)

    print("Task created successfully!")
    print(f"ID: {result['id']}")
    print(f"URL: {result['url']}")


def assign(task_id: str, user_id: str, status: str) -> None:
    """Assign a task to a user and update status."""
    result = _assign_task(task_id, user_id if user_id and user_id.strip() else None, status)

    if not result.get("success"):
        print(f"ERROR: {result.get('error')}", file=sys.stderr)
        sys.exit(1)

    print(f"Task {task_id} updated successfully!")
    print(f"Status: {status}")
    if user_id and user_id.strip():
        print(f"Assigned to user ID: {user_id}")


def team() -> None:
    """Get team members."""
    members = _get_team_members()

    if not members:
        print("ERROR: Failed to fetch team members or no members found", file=sys.stderr)
        sys.exit(1)

    print("Team Members:\n")
    for m in members:
        print(f"{m['id']}: {m['username']} ({m['email']})")
