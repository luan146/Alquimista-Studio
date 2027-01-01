"""Versatile test runner for ALQuimista Studio.

Usage:
    python tools/run_tests.py fast [--check] [pytest args...]
    python tools/run_tests.py ui [--check] [pytest args...]
    python tools/run_tests.py build [pytest args...]
    python tools/run_tests.py changed [--check] [pytest args...]
    python tools/run_tests.py all [--check] [--serial] [--workers N] [pytest args...]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTEST_INI = ROOT / "config" / "pytest.ini"
PYPROJECT_TOML = ROOT / "config" / "pyproject.toml"
BASETEMP = ROOT / ".pytest_tmp"

# Map changed source prefixes to targeted test files/markers for `changed` mode.
_SOURCE_TEST_MAP: list[tuple[str, list[str]]] = [
    ("alquimista/services/destinations/", ["tests/test_google_drive_publish.py"]),
    ("alquimista/services/consolidation.py", ["tests/test_services.py", "tests/test_ai_ready_output.py"]),
    ("alquimista/services/extraction.py", ["tests/test_services.py", "tests/test_extraction_goldens.py", "tests/test_extraction_resume.py"]),
    ("alquimista/services/sync.py", ["tests/test_incremental_sync.py", "tests/test_scheduled_sync.py", "tests/test_sync_dialog.py"]),
    ("alquimista/services/", ["tests/test_services.py", "tests/test_incremental_sync.py"]),
    ("alquimista/connectors/", ["tests/test_connectors.py", "tests/test_connector_failures.py", "tests/contracts/test_connector_contract.py"]),
    ("alquimista/markdown/", ["tests/test_markdown.py", "tests/test_markdown_goldens.py"]),
    ("alquimista/discovery/", ["tests/test_source_discovery.py", "tests/test_crawler.py"]),
    ("alquimista/document_processing/", ["tests/test_document_processors.py", "tests/test_local_files.py"]),
    ("alquimista/browser/", ["tests/test_browser_cache.py", "tests/test_ui_browser_cache_integration.py"]),
    ("alquimista/auth.py", ["tests/test_auth.py", "tests/test_session_store.py"]),
    ("alquimista/session_store.py", ["tests/test_session_store.py"]),
    ("alquimista/scheduler.py", ["tests/test_scheduled_sync.py"]),
    ("alquimista/image_text.py", ["tests/test_ai_ready_output.py"]),
    ("alquimista/ui/dialogs/drive_publish_dialog.py", ["tests/test_google_drive_publish.py"]),
    ("alquimista/ui/dialogs/sync_dialog.py", ["tests/test_sync_dialog.py"]),
    ("alquimista/ui/i18n.py", ["tests/test_i18n.py"]),
    ("alquimista/ui/", ["tests/test_ui.py", "tests/test_ui_controllers.py", "tests/test_workflow_ui.py", "tests/test_visual_redesign.py"]),
    ("packaging/", ["tests/test_distribution_scripts.py", "tests/test_build_documentation.py"]),
    ("tools/build/", ["tests/test_distribution_scripts.py", "tests/test_build_documentation.py"]),
    (".github/workflows/", ["tests/test_distribution_scripts.py"]),
]


def _run(cmd: list[str], *, env: dict[str, str] | None = None) -> int:
    print(f"\n> {' '.join(cmd)}", flush=True)
    started = time.perf_counter()
    completed = subprocess.run(cmd, cwd=ROOT, env=env)
    elapsed = time.perf_counter() - started
    print(f"  -> exit={completed.returncode} ({elapsed:.2f}s)", flush=True)
    return completed.returncode


def _git_changed_files() -> list[str]:
    files: set[str] = set()
    for args in (
        ["git", "diff", "--name-only", "HEAD"],
        ["git", "ls-files", "--others", "--exclude-standard"],
    ):
        proc = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                cleaned = line.strip().replace("\\", "/")
                if cleaned:
                    files.add(cleaned)
    return sorted(files)


def _resolve_changed_targets() -> tuple[list[str], str | None]:
    changed = _git_changed_files()
    if not changed:
        return [], "unit"

    targets: set[str] = set()
    for rel in changed:
        if rel.startswith("tests/") and rel.endswith(".py") and (ROOT / rel).is_file():
            if Path(rel).name == "conftest.py":
                return [], None
            targets.add(rel)
            continue
        for prefix, mapped in _SOURCE_TEST_MAP:
            if rel.startswith(prefix):
                for test_path in mapped:
                    if (ROOT / test_path).exists():
                        targets.add(test_path)
                break

    if not targets:
        return [], "unit"
    return sorted(targets), None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fast & versatile test runner for ALQuimista Studio")
    parser.add_argument(
        "mode",
        nargs="?",
        default="fast",
        choices=["fast", "ui", "build", "changed", "all"],
        help="Test slice to execute (default: fast = unit tests in parallel).",
    )
    parser.add_argument("--check", action="store_true", help="Run ruff + mypy before pytest.")
    parser.add_argument("--serial", action="store_true", help="Disable pytest-xdist parallel workers.")
    parser.add_argument("--workers", default="auto", help="Worker count for pytest-xdist (default: auto).")
    args, extra = parser.parse_known_args(argv)

    py = sys.executable
    env = os.environ.copy()
    env.setdefault("QT_QPA_PLATFORM", "offscreen")

    if args.check:
        rc = _run([py, "-m", "ruff", "check", "--config", str(PYPROJECT_TOML), "."], env=env)
        if rc != 0:
            return rc
        rc = _run([py, "-m", "mypy", "--config-file", str(PYPROJECT_TOML)], env=env)
        if rc != 0:
            return rc

    cmd = [py, "-m", "pytest", "-c", str(PYTEST_INI), f"--basetemp={BASETEMP}"]
    targets: list[str] = []
    marker: str | None = None
    dist_mode = "worksteal"

    if args.mode == "fast":
        marker = "unit"
        cmd.extend(["-p", "no:pytestqt"])
    elif args.mode == "ui":
        marker = "ui"
    elif args.mode == "build":
        marker = "build"
        cmd.extend(["-p", "no:pytestqt"])
    elif args.mode == "changed":
        targets, marker = _resolve_changed_targets()
        print(
            f"Changed mode -> targets={targets or 'all'} marker={marker or 'none'}",
            flush=True,
        )
    elif args.mode == "all":
        pass

    if marker:
        cmd.extend(["-m", marker])
    if not args.serial and args.mode != "build":
        cmd.extend(["-n", str(args.workers), "--dist", dist_mode])
    cmd.extend(targets)
    cmd.extend(extra)

    return _run(cmd, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
