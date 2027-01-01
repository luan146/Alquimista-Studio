from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_BUILD_TEST_FILES = {
    "test_distribution_scripts.py",
    "test_build_documentation.py",
}
_UI_FORCE_FILES = {
    "test_i18n.py",
}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Auto-classify tests into unit / ui / build / ocr layers for versatile runs."""
    for item in items:
        filename = Path(str(item.path)).name
        fixturenames = set(getattr(item, "fixturenames", ()))
        is_build = filename in _BUILD_TEST_FILES or item.get_closest_marker("build") is not None
        is_ocr = filename == "test_ai_ready_output.py" and "tesseract" in item.name.lower()
        is_ui = (
            "qtbot" in fixturenames
            or "qapp" in fixturenames
            or filename in _UI_FORCE_FILES
            or item.get_closest_marker("ui") is not None
        )

        if is_build and item.get_closest_marker("build") is None:
            item.add_marker(pytest.mark.build)
        if is_ocr and item.get_closest_marker("ocr") is None:
            item.add_marker(pytest.mark.ocr)
        if is_ui and item.get_closest_marker("ui") is None:
            item.add_marker(pytest.mark.ui)

        if not (
            is_ui
            or is_build
            or is_ocr
            or item.get_closest_marker("integration") is not None
            or item.get_closest_marker("real_confluence") is not None
        ):
            item.add_marker(pytest.mark.unit)


@pytest.fixture(autouse=True)
def no_installed_tesseract(monkeypatch: pytest.MonkeyPatch) -> None:
    """Extraction tests must not download images just because Tesseract is installed."""
    from alquimista import image_text

    monkeypatch.setattr(image_text, "tesseract_path", lambda: None)


@pytest.fixture(autouse=True)
def silence_windows_notifications(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Unattended-sync tests must not pop real Windows notifications."""
    from alquimista import scheduler

    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(scheduler, "notify", lambda title, text: shown.append((title, text)))
    return shown


@pytest.fixture(autouse=True)
def isolate_ui_environment(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Isolate MainWindow default paths and QSettings for Qt tests only.

    Avoids touching user settings/Windows Registry in unit tests, prevents xdist workers
    from contending on a shared settings.ini on Linux, keeps default UI language at pt-BR
    regardless of runner locale (e.g. en_US on Ubuntu CI), and prevents MainWindow from
    reading any real ALQuimista_Base/manifesto_alquimista.json on disk.
    """
    if request.node.get_closest_marker("ui") is None:
        return

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from alquimista.ui import i18n as i18n_mod
    from alquimista.ui import main_window as main_window_mod

    isolated_dir = tmp_path_factory.mktemp("ui_env")
    settings_file = str(isolated_dir / "settings.ini")

    def _isolated_settings() -> QSettings:
        return QSettings(settings_file, QSettings.Format.IniFormat)

    def _isolated_project_dir(path: Path | None) -> Path:
        return path.parent.resolve() if path is not None else isolated_dir

    monkeypatch.setattr(i18n_mod, "create_settings", _isolated_settings)
    monkeypatch.setattr(main_window_mod, "create_settings", _isolated_settings)
    monkeypatch.setattr(main_window_mod, "resolve_project_dir", _isolated_project_dir)
    monkeypatch.setattr(
        main_window_mod, "default_log_path", lambda: isolated_dir / "alquimista_test.log"
    )

    settings = _isolated_settings()
    settings.setValue("preferences/language", "pt-BR")
    settings.sync()
    app = QApplication.instance()
    if app is not None:
        # A test that switched languages must not leak it into the next one.
        app.setProperty("_alquimista_language", "pt-BR")


@pytest.fixture(autouse=True)
def cleanup_main_windows(request: pytest.FixtureRequest) -> Any:
    """Release MainWindow widget trees after each Qt test."""
    yield

    if request.node.get_closest_marker("ui") is None:
        return

    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        return
    for widget in list(app.topLevelWidgets()):
        if (
            widget.__class__.__name__ != "MainWindow"
            or widget.__class__.__module__ != "alquimista.ui.main_window"
        ):
            continue
        widget.dirty = False
        widget.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        widget.close()
        widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
