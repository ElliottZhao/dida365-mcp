"""FastMCP server exposing Dida365/TickTick task management to LLMs.

Deployed as an HTTP server (Streamable HTTP transport) for remote access.
Designed for Docker deployment on HuggingFace Spaces.
"""

from __future__ import annotations

import os
import sys
from typing import Optional

from dotenv import load_dotenv
from fastmcp import Context, FastMCP
from fastmcp.server.lifespan import lifespan
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse

from .auth import authenticate, load_token
from .client import Dida365Client
from .models import (
    ProjectCreate,
    ProjectUpdate,
    TaskCreate,
    TaskUpdate,
)

load_dotenv()

# --------------------------------------------------------------------------- #
#  Lifespan — initialise the Dida365 API client
# --------------------------------------------------------------------------- #


@lifespan
async def dida365_lifespan(server: FastMCP):  # type: ignore[no-untyped-def]
    """Set up the Dida365 API client on server start, tear down on stop."""
    service_type = os.getenv("DIDA365_SERVICE_TYPE", "dida365")
    access_token = os.getenv("DIDA365_ACCESS_TOKEN") or load_token()

    if not access_token:
        client_id = os.getenv("DIDA365_CLIENT_ID", "")
        client_secret = os.getenv("DIDA365_CLIENT_SECRET", "")
        redirect_uri = os.getenv(
            "DIDA365_REDIRECT_URI", "http://localhost:8080/callback"
        )

        if not client_id or not client_secret:
            print(
                "ERROR: Set DIDA365_CLIENT_ID and DIDA365_CLIENT_SECRET "
                "(or provide DIDA365_ACCESS_TOKEN).",
                file=sys.stderr,
            )
            sys.exit(1)

        access_token = await authenticate(
            client_id=client_id,
            client_secret=client_secret,
            service_type=service_type,
            redirect_uri=redirect_uri,
        )

    api = Dida365Client(access_token=access_token, service_type=service_type)
    try:
        yield {"api": api}
    finally:
        await api.close()


# --------------------------------------------------------------------------- #
#  FastMCP server
# --------------------------------------------------------------------------- #

mcp = FastMCP(
    "Dida365",
    instructions=(
        "MCP server for Dida365 (TickTick). "
        "Provides tools to manage projects and tasks: "
        "create, read, update, delete, and complete tasks. "
        "Use get_projects first to discover available project IDs, "
        "then use those IDs for task operations."
    ),
    lifespan=dida365_lifespan,
)


def _get_api(ctx: Context) -> Dida365Client:
    """Extract the Dida365Client from the lifespan context."""
    return ctx.lifespan_context["api"]


# --------------------------------------------------------------------------- #
#  Health / info routes (required by HuggingFace Spaces)
# --------------------------------------------------------------------------- #


@mcp.custom_route("/", methods=["GET"])
async def index(request: Request) -> PlainTextResponse:
    """Root page — points users to the MCP endpoint."""
    return PlainTextResponse(
        "Dida365 MCP Server — connect your MCP client to /mcp"
    )


@mcp.custom_route("/health", methods=["GET"])
async def health(request: Request) -> JSONResponse:
    """Health-check endpoint for load balancers / HF Spaces."""
    return JSONResponse({"status": "ok", "service": "dida365-mcp"})


# --------------------------------------------------------------------------- #
#  Project tools
# --------------------------------------------------------------------------- #


@mcp.tool
async def get_projects(ctx: Context) -> str:
    """List all projects (lists) in the user's Dida365 account."""
    api = _get_api(ctx)
    projects = await api.get_projects()
    lines = [f"- **{p.name}** (id: `{p.id}`)" for p in projects]
    return "\n".join(lines) if lines else "No projects found."


@mcp.tool
async def get_project(ctx: Context, project_id: str) -> str:
    """Get details of a single project by ID."""
    api = _get_api(ctx)
    p = await api.get_project(project_id)
    return p.model_dump_json(indent=2, by_alias=True)


@mcp.tool
async def get_project_with_tasks(ctx: Context, project_id: str) -> str:
    """Get a project and all its incomplete tasks.

    Note: Only incomplete tasks are returned by the API.
    """
    api = _get_api(ctx)
    data = await api.get_project_with_data(project_id)

    parts = [f"## {data.project.name}\n"]
    if data.tasks:
        for t in data.tasks:
            prio = {0: "", 1: "[Low] ", 3: "[Med] ", 5: "[High] "}.get(
                t.priority, ""
            )
            due = f" (due: {t.due_date})" if t.due_date else ""
            parts.append(f"- {prio}**{t.title}**{due}  (id: `{t.id}`)")
    else:
        parts.append("_No incomplete tasks._")
    return "\n".join(parts)


@mcp.tool
async def create_project(
    ctx: Context,
    name: str,
    color: Optional[str] = None,
    view_mode: Optional[str] = None,
    kind: Optional[str] = None,
) -> str:
    """Create a new project (list).

    Args:
        name: Project name (required).
        color: Hex color code, e.g. "#FF0000". Use "#transparent" for no color.
        view_mode: "list", "kanban", or "timeline".
        kind: "TASK" or "NOTE".
    """
    api = _get_api(ctx)
    p = await api.create_project(
        ProjectCreate(name=name, color=color, viewMode=view_mode, kind=kind)
    )
    return f"Created project **{p.name}** (id: `{p.id}`)"


@mcp.tool
async def update_project(
    ctx: Context,
    project_id: str,
    name: Optional[str] = None,
    color: Optional[str] = None,
    view_mode: Optional[str] = None,
    kind: Optional[str] = None,
) -> str:
    """Update an existing project.

    Args:
        project_id: ID of the project to update (required).
        name: New project name.
        color: New hex color code.
        view_mode: "list", "kanban", or "timeline".
        kind: "TASK" or "NOTE".
    """
    api = _get_api(ctx)
    p = await api.update_project(
        ProjectUpdate(
            id=project_id, name=name, color=color, viewMode=view_mode, kind=kind
        )
    )
    return f"Updated project **{p.name}** (id: `{p.id}`)"


@mcp.tool
async def delete_project(ctx: Context, project_id: str) -> str:
    """Delete a project by ID. This is irreversible."""
    api = _get_api(ctx)
    await api.delete_project(project_id)
    return f"Deleted project `{project_id}`."


# --------------------------------------------------------------------------- #
#  Task tools
# --------------------------------------------------------------------------- #


@mcp.tool
async def get_task(ctx: Context, project_id: str, task_id: str) -> str:
    """Get a single task by its project ID and task ID."""
    api = _get_api(ctx)
    t = await api.get_task(project_id, task_id)
    return t.model_dump_json(indent=2, by_alias=True)


@mcp.tool
async def create_task(
    ctx: Context,
    title: str,
    project_id: str = "",
    content: Optional[str] = None,
    desc: Optional[str] = None,
    priority: int = 0,
    due_date: Optional[str] = None,
    start_date: Optional[str] = None,
    is_all_day: Optional[bool] = None,
    time_zone: Optional[str] = None,
) -> str:
    """Create a new task.

    Args:
        title: Task title (required).
        project_id: Project ID. Use "" (empty string) for Inbox.
        content: Task body / notes.
        desc: Description for checklist.
        priority: 0=None, 1=Low, 3=Medium, 5=High.
        due_date: Due date in ISO format, e.g. "2024-01-15T17:00:00+0000".
        start_date: Start date in ISO format.
        is_all_day: Whether this is an all-day task.
        time_zone: Time zone string, e.g. "Asia/Shanghai".
    """
    api = _get_api(ctx)
    t = await api.create_task(
        TaskCreate(
            title=title,
            projectId=project_id,
            content=content,
            desc=desc,
            priority=priority,
            dueDate=due_date,
            startDate=start_date,
            isAllDay=is_all_day,
            timeZone=time_zone,
        )
    )
    return f"Created task **{t.title}** (id: `{t.id}`, project: `{t.project_id}`)"


@mcp.tool
async def update_task(
    ctx: Context,
    task_id: str,
    project_id: str,
    title: Optional[str] = None,
    content: Optional[str] = None,
    desc: Optional[str] = None,
    priority: Optional[int] = None,
    due_date: Optional[str] = None,
    start_date: Optional[str] = None,
    is_all_day: Optional[bool] = None,
    time_zone: Optional[str] = None,
) -> str:
    """Update an existing task.

    Args:
        task_id: Task ID (required).
        project_id: Project ID the task belongs to (required).
        title: New task title.
        content: New task body / notes.
        desc: New description.
        priority: 0=None, 1=Low, 3=Medium, 5=High.
        due_date: New due date in ISO format.
        start_date: New start date in ISO format.
        is_all_day: Whether this is an all-day task.
        time_zone: Time zone string.
    """
    api = _get_api(ctx)
    t = await api.update_task(
        TaskUpdate(
            id=task_id,
            projectId=project_id,
            title=title,
            content=content,
            desc=desc,
            priority=priority,
            dueDate=due_date,
            startDate=start_date,
            isAllDay=is_all_day,
            timeZone=time_zone,
        )
    )
    return f"Updated task **{t.title}** (id: `{t.id}`)"


@mcp.tool
async def complete_task(ctx: Context, project_id: str, task_id: str) -> str:
    """Mark a task as completed.

    Args:
        project_id: Project ID the task belongs to.
        task_id: Task ID to complete.
    """
    api = _get_api(ctx)
    await api.complete_task(project_id, task_id)
    return f"Completed task `{task_id}`."


@mcp.tool
async def delete_task(ctx: Context, project_id: str, task_id: str) -> str:
    """Delete a task. This is irreversible.

    Args:
        project_id: Project ID the task belongs to.
        task_id: Task ID to delete.
    """
    api = _get_api(ctx)
    await api.delete_task(project_id, task_id)
    return f"Deleted task `{task_id}`."


# --------------------------------------------------------------------------- #
#  ASGI app (for uvicorn in Docker)
# --------------------------------------------------------------------------- #

app = mcp.http_app(
    path="/mcp",
    stateless_http=True,
    middleware=[
        Middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
            allow_headers=[
                "mcp-protocol-version",
                "mcp-session-id",
                "Authorization",
                "Content-Type",
            ],
            expose_headers=["mcp-session-id"],
        )
    ],
)

# --------------------------------------------------------------------------- #
#  Entry point
# --------------------------------------------------------------------------- #


def main() -> None:
    """Run the Dida365 MCP server over HTTP."""
    port = int(os.getenv("PORT", "7860"))
    mcp.run(transport="http", host="0.0.0.0", port=port, path="/mcp")


if __name__ == "__main__":
    main()
