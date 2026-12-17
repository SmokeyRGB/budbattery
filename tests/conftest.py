"""Shared fixtures. The `qapp` fixture is not autouse, so Qt-free tests stay Qt-free."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    """One `QApplication` per test process (a `QApplication` is also a `QGuiApplication`)."""
    from PySide6.QtWidgets import QApplication

    from budbattery.ui.theme import pin_controls_style

    app = QApplication.instance() or QApplication([])
    pin_controls_style()  # the app's Controls style (change 11, design D13), before any QML
    return app
