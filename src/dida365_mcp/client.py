"""Async HTTP client for Dida365 Open API v1."""

from __future__ import annotations

from typing import Optional

import httpx

from .auth import SERVICE_CONFIG
from .models import (
    Project,
    ProjectCreate,
    ProjectData,
    ProjectUpdate,
    Task,
    TaskCreate,
    TaskUpdate,
)


class Dida365Client:
    """Thin async wrapper around the Dida365/TickTick REST API."""

    def __init__(
        self,
        access_token: str,
        service_type: str = "dida365",
    ) -> None:
        config = SERVICE_CONFIG[service_type]
        self._base = config["api_base"]
        self._http = httpx.AsyncClient(
            base_url=self._base,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    async def close(self) -> None:
        await self._http.aclose()

    # ------------------------------------------------------------------ #
    #  Projects
    # ------------------------------------------------------------------ #

    async def get_projects(self) -> list[Project]:
        resp = await self._http.get("/project")
        resp.raise_for_status()
        return [Project.model_validate(p) for p in resp.json()]

    async def get_project(self, project_id: str) -> Project:
        resp = await self._http.get(f"/project/{project_id}")
        resp.raise_for_status()
        return Project.model_validate(resp.json())

    async def get_project_with_data(self, project_id: str) -> ProjectData:
        resp = await self._http.get(f"/project/{project_id}/data")
        resp.raise_for_status()
        data = resp.json()
        return ProjectData(
            project=Project.model_validate(data.get("project", data)),
            tasks=[Task.model_validate(t) for t in data.get("tasks", [])],
            columns=data.get("columns", []),
        )

    async def create_project(self, project: ProjectCreate) -> Project:
        resp = await self._http.post(
            "/project",
            json=project.model_dump(by_alias=True, exclude_none=True),
        )
        resp.raise_for_status()
        return Project.model_validate(resp.json())

    async def update_project(self, project: ProjectUpdate) -> Project:
        resp = await self._http.post(
            f"/project/{project.id}",
            json=project.model_dump(by_alias=True, exclude_none=True),
        )
        resp.raise_for_status()
        return Project.model_validate(resp.json())

    async def delete_project(self, project_id: str) -> None:
        resp = await self._http.delete(f"/project/{project_id}")
        resp.raise_for_status()

    # ------------------------------------------------------------------ #
    #  Tasks
    # ------------------------------------------------------------------ #

    async def get_task(self, project_id: str, task_id: str) -> Task:
        resp = await self._http.get(f"/project/{project_id}/task/{task_id}")
        resp.raise_for_status()
        return Task.model_validate(resp.json())

    async def create_task(self, task: TaskCreate) -> Task:
        resp = await self._http.post(
            "/task",
            json=task.model_dump(by_alias=True, exclude_none=True),
        )
        resp.raise_for_status()
        return Task.model_validate(resp.json())

    async def update_task(self, task: TaskUpdate) -> Task:
        resp = await self._http.post(
            f"/task/{task.id}",
            json=task.model_dump(by_alias=True, exclude_none=True),
        )
        resp.raise_for_status()
        return Task.model_validate(resp.json())

    async def complete_task(self, project_id: str, task_id: str) -> None:
        resp = await self._http.post(
            f"/project/{project_id}/task/{task_id}/complete",
        )
        resp.raise_for_status()

    async def delete_task(self, project_id: str, task_id: str) -> None:
        resp = await self._http.delete(
            f"/project/{project_id}/task/{task_id}",
        )
        resp.raise_for_status()
