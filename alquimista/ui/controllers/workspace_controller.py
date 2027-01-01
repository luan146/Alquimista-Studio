"""Workspace persistence and routing helpers extracted from MainWindow."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ...models import ProjectConfig
from ...storage import confined_path

LAST_PROJECT_KEY = "workspace/last_project_path"


class WorkspaceController:
    """Manages last-opened project persistence, output paths, and smart post-load routing."""

    def __init__(self, settings: Any | None = None) -> None:
        self.settings = settings

    def last_project_path(self) -> Path | None:
        if self.settings is None:
            return None
        raw = str(self.settings.value(LAST_PROJECT_KEY, "") or "").strip()
        if not raw:
            return None
        candidate = Path(raw)
        return candidate if candidate.is_file() else None

    def remember_project_path(self, path: Path | None) -> None:
        if self.settings is None or path is None:
            return
        self.settings.setValue(LAST_PROJECT_KEY, str(path.resolve()))
        self.settings.sync()

    @staticmethod
    def resolve_base_output_dir(project: ProjectConfig, project_dir: Path) -> Path:
        output_dir = Path(project.output_dir)
        return (
            output_dir if output_dir.is_absolute() else project_dir / output_dir
        ).resolve()

    @classmethod
    def resolve_packages_dir(cls, project: ProjectConfig, project_dir: Path) -> Path:
        base_dir = cls.resolve_base_output_dir(project, project_dir)
        return confined_path(base_dir, project.consolidation.output_subdir)

    @staticmethod
    def default_page_for_project(project: ProjectConfig) -> str:
        """Route configured projects directly to Sync Hub; empty projects to Dashboard."""
        return "sync" if project.sources else "dashboard"


__all__ = ["LAST_PROJECT_KEY", "WorkspaceController"]
