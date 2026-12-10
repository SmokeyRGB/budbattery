"""Shared fixtures. The `qapp` fixture is not autouse, so Qt-free tests stay Qt-free."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    """One `QApplication` per test process (a `QApplication` is also a `QGuiApplication`)."""
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
