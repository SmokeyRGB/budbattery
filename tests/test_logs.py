"""Logging set-up and the conflict-warning de-duplication (change 04, spec app-runtime)."""

import logging
import sys
import threading
from datetime import UTC, datetime

import pytest
from PySide6.QtCore import qInstallMessageHandler

from budbattery import logs
from budbattery.backend.cfgmgr import CfgmgrBackend, Node

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def clean_logging(monkeypatch):
    """Restore the global hooks and handlers that `setup_logging` touches."""
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    yield
    logs.teardown_logging()
    qInstallMessageHandler(None)


def _read(path):
    for handler in logging.getLogger().handlers:
        handler.flush()
    return path.read_text(encoding="utf-8")


def test_log_folder_is_created(tmp_path, clean_logging):
    path = tmp_path / "missing" / "logs" / "budbattery.log"
    logs.setup_logging(path, debug=False)
    logging.getLogger("budbattery.test").info("hello")
    assert "hello" in _read(path)


def test_info_by_default_and_debug_only_with_the_flag(tmp_path, clean_logging):
    path = tmp_path / "a.log"
    logs.setup_logging(path, debug=False)
    log = logging.getLogger("budbattery.test")
    log.debug("quiet")
    log.info("shown")
    text = _read(path)
    assert "shown" in text and "quiet" not in text
    path2 = tmp_path / "b.log"
    logs.setup_logging(path2, debug=True)
    log.debug("now visible")
    assert "now visible" in _read(path2)


def test_calling_setup_twice_does_not_stack_handlers(tmp_path, clean_logging):
    logs.setup_logging(tmp_path / "a.log", debug=False)
    count = len(logging.getLogger().handlers)
    logs.setup_logging(tmp_path / "a.log", debug=False)
    assert len(logging.getLogger().handlers) == count
    path = tmp_path / "a.log"
    logging.getLogger("budbattery.test").info("once")
    assert _read(path).count("once") == 1


def test_format_has_thread_and_logger_name(tmp_path, clean_logging):
    path = tmp_path / "a.log"
    logs.setup_logging(path, debug=False)
    logging.getLogger("budbattery.test").warning("x")
    line = _read(path).strip().splitlines()[-1]
    assert "WARNING [" in line and "] budbattery.test: x" in line


def test_uncaught_thread_exception_is_logged_with_traceback(tmp_path, clean_logging):
    path = tmp_path / "a.log"
    logs.setup_logging(path, debug=False)

    def boom():
        raise RuntimeError("thread failure")

    thread = threading.Thread(target=boom, name="worker-1")
    thread.start()
    thread.join(timeout=5)
    text = _read(path)
    assert "Uncaught exception in thread worker-1" in text
    assert "Traceback" in text and "RuntimeError: thread failure" in text


def test_uncaught_main_thread_exception_is_logged(tmp_path, clean_logging):
    path = tmp_path / "a.log"
    logs.setup_logging(path, debug=False)
    try:
        raise ValueError("main failure")
    except ValueError:
        sys.excepthook(*sys.exc_info())
    text = _read(path)
    assert "Traceback" in text and "ValueError: main failure" in text


def test_qt_messages_go_to_the_qt_logger(tmp_path, clean_logging):
    from PySide6.QtCore import qWarning

    path = tmp_path / "a.log"
    logs.setup_logging(path, debug=False)
    qWarning("from qt")
    assert "WARNING [" in _read(path) and "qt: from qt" in _read(path)


def test_no_stderr_handler_without_stderr(tmp_path, clean_logging, monkeypatch):
    monkeypatch.setattr(sys, "stderr", None)
    logs.setup_logging(tmp_path / "a.log", debug=False)
    kinds = {type(h) for h in logging.getLogger().handlers}
    assert logging.StreamHandler not in kinds


def test_default_log_path_honours_localappdata(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert logs.default_log_path() == tmp_path / "budbattery" / "logs" / "budbattery.log"


def test_default_log_path_falls_back_to_the_profile(monkeypatch, tmp_path):
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    expected = tmp_path / "AppData" / "Local" / "budbattery" / "logs" / "budbattery.log"
    assert logs.default_log_path() == expected


# -- conflict de-duplication, through the real backend -------------------------------------------


def _dev(n, token="8&AAAA0001"):
    return rf"BTHENUM\DEV_0200000000{n:02d}\{token}&0&BLUETOOTHDEVICE_0200000000{n:02d}"


def _hf(n, token="8&AAAA0001", suffix="C00000000"):
    return (
        r"BTHENUM\{0000111E-0000-1000-8000-00805F9B34FB}_VID&0001FFFF_PID&0001"
        rf"\{token}&0&0200000000{n:02d}_{suffix}"
    )


def _conflict_nodes(a, b):
    return [
        Node(_dev(1), True, connected_value=True),
        Node(_hf(1), True, battery_value=a),
        Node(_hf(1, suffix="C00000001"), True, battery_value=b),
    ]


def _backend(nodes):
    return CfgmgrBackend(read_nodes=lambda: nodes, clock=lambda: NOW, settle_s=0)


def _conflict_warnings(caplog):
    return [
        r for r in caplog.records if r.levelno == logging.WARNING and r.name == logs.CFGMGR_LOGGER
    ]


def test_same_conflict_on_every_scan_is_logged_once(tmp_path, clean_logging, caplog):
    logs.setup_logging(tmp_path / "a.log", debug=False)
    backend = _backend(_conflict_nodes(90, 80))
    for _ in range(10):
        backend.read()
    assert len(_conflict_warnings(caplog)) == 1


def test_changed_conflict_values_are_logged_again(tmp_path, clean_logging, caplog):
    logs.setup_logging(tmp_path / "a.log", debug=False)
    _backend(_conflict_nodes(90, 80)).read()
    _backend(_conflict_nodes(90, 80)).read()
    _backend(_conflict_nodes(70, 60)).read()
    messages = [r.getMessage() for r in _conflict_warnings(caplog)]
    assert len(messages) == 2 and messages[0] != messages[1]


def test_other_warnings_from_the_backend_logger_always_pass(tmp_path, clean_logging, caplog):
    logs.setup_logging(tmp_path / "a.log", debug=False)
    log = logging.getLogger(logs.CFGMGR_LOGGER)
    for _ in range(3):
        log.warning("something else")
    assert len(_conflict_warnings(caplog)) == 3


def test_filter_is_removed_by_teardown(tmp_path, clean_logging):
    logs.setup_logging(tmp_path / "a.log", debug=False)
    logs.teardown_logging()
    assert not any(
        isinstance(f, logs.ConflictDedupFilter)
        for f in logging.getLogger(logs.CFGMGR_LOGGER).filters
    )
