"""Reminders window: the rule rows and checks (pure) and the controller that bridges it to QML
(change 09, design D3, D4).

The window is a QML `Window` created on the first `open()` in the app's engine, like the reminder
dialog. The controller keeps the last snapshot and holds the editor state, so it can be
unit-tested without QML. Edits leave as `editRequested(mac, RuleEdit)`; the list updates from the
snapshot that follows.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import shiboken6
from PySide6.QtCore import Property, QCoreApplication, QObject, QRect, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

from budbattery.reminders import Action, Rule, RuleEdit
from budbattery.service import Snapshot
from budbattery.ui import tokens
from budbattery.ui.custom_tones import ToneUploader, rejection_text
from budbattery.ui.text import fill
from budbattery.ui.theme import assets_dir
from budbattery.ui.tones import (
    CUSTOM_PREFIX,
    DEFAULT_TONE,
    SHIPPED,
    TonePlayer,
    display_name,
    list_custom,
)

log = logging.getLogger(__name__)

QML_FILE = Path(__file__).resolve().parent / "qml" / "RemindersWindow.qml"
NEW = "new"
ACTION_ORDER = (Action.TONE, Action.DIALOG, Action.TOAST)
UPLOAD_IDLE = "idle"
UPLOAD_COPYING = "copying"  # derived from `ToneUploader.busy`, never stored
UPLOAD_REJECTED = "rejected"
_DIGITS = re.compile(r"[0-9]{1,3}")


def _action_text(action: Action) -> str:
    if action is Action.TONE:
        return QCoreApplication.translate("RemindersWindow", "Tone")
    if action is Action.DIALOG:
        return QCoreApplication.translate("RemindersWindow", "Dialog")
    return QCoreApplication.translate("RemindersWindow", "Toast")


def rule_rows(rules: Iterable[Rule], custom_dir: Path) -> list[dict[str, Any]]:
    """One dict per rule for QML, highest level first (design D4)."""
    rows = []
    for rule in sorted(rules, key=lambda r: r.level, reverse=True):
        actions = " · ".join(_action_text(a) for a in ACTION_ORDER if a in rule.actions)
        if Action.TONE in rule.actions:
            tone_name, missing = display_name(rule.tone, custom_dir)
        else:
            tone_name = QCoreApplication.translate("RemindersWindow", "No tone")
            missing = False
        rows.append(
            {
                "level": rule.level,
                "status": tokens.level_status(rule.level, True).value,
                "actionsText": actions,
                "toneName": tone_name,
                "toneMissing": missing,
            }
        )
    return rows


def parse_level(level_text: str) -> int | None:
    """The level typed in the editor, or None when it is not a whole number from 1 to 99."""
    if not _DIGITS.fullmatch(level_text):
        return None
    level = int(level_text)
    return level if 1 <= level <= 99 else None


def check_rule(
    level_text: str, actions: Iterable[Action], other_levels: Iterable[int]
) -> str | None:
    """The first failing check as the text to show, or None (order: level, duplicate, actions)."""
    level = parse_level(level_text)
    if level is None:
        return QCoreApplication.translate(
            "RemindersWindow", "Battery level must be between 1% and 99%."
        )
    if level in set(other_levels):
        return fill(
            QCoreApplication.translate(
                "RemindersWindow", "A rule at %1% already exists for this device."
            ),
            str(level),
        )
    if not any(True for _ in actions):
        return QCoreApplication.translate(
            "RemindersWindow", "Keep at least one action selected (Tone, Dialog, or Toast)."
        )
    return None


def _effective(tone: str | None) -> str:
    return tone if tone is not None else DEFAULT_TONE


class RemindersWindowController(QObject):
    """Owns the Reminders window and the state of its one rule editor.

    `engine` is the app's QML engine, or a zero-argument callable that returns it. The window is
    created on the first `open`. `uploader` defaults to a `ToneUploader` for `custom_dir`.
    """

    contentChanged = Signal()
    rowLevelsChanged = Signal()  # only when the set of levels changes, not the row contents
    editorChanged = Signal()
    tonesChanged = Signal()
    uploadChanged = Signal()
    noteChanged = Signal()
    editRequested = Signal(str, object)  # (mac, RuleEdit)

    def __init__(
        self,
        engine: QQmlEngine | Callable[[], QQmlEngine],
        player: TonePlayer,
        custom_dir: Path,
        uploader: ToneUploader | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._engine = engine
        self._player = player
        self._custom_dir = custom_dir
        self._uploader = uploader if uploader is not None else ToneUploader(custom_dir, parent=self)
        self._uploader.started.connect(self._on_upload_started)
        self._uploader.accepted.connect(self._on_upload_accepted)
        self._uploader.rejected.connect(self._on_upload_rejected)
        self._uploader.deleted.connect(self._on_tone_deleted)
        self._uploader.deleteFailed.connect(self._on_delete_failed)
        self._window: QObject | None = None
        self._component: QQmlComponent | None = None
        self._closed = False
        self._centred = False
        self._snapshot: Snapshot | None = None
        self._mac: str | None = None
        self._name = ""
        self._rules: tuple[Rule, ...] = ()
        self._rows: list[dict[str, Any]] = []
        # editor state
        self._editing: str | int | None = None
        self._serial = 0  # one per opened editor: a late upload result of an older one is ignored
        self._level_text = ""
        self._flags: set[Action] = set()
        self._tone: str | None = None
        self._original_tone: str | None = None
        self._tone_entries: list[dict[str, Any]] = []
        self._upload_state = UPLOAD_IDLE
        self._copy_file = ""  # the file being copied while the uploader is busy with it
        self._upload_title = ""
        self._upload_message = ""
        self._upload_serial = -1
        self._delete_serial = -1
        self._note = ""  # "your change was not saved": shown above the rules (review finding 4)

    # --- properties for QML ---

    def _get_device_name(self) -> str:
        return self._name

    def _get_rows(self) -> list[dict[str, Any]]:
        return self._rows

    def _get_row_levels(self) -> list[int]:
        return [row["level"] for row in self._rows]

    def _get_empty(self) -> bool:
        return not self._rows

    def _get_editing(self) -> object:
        return self._editing

    def _get_editor_open(self) -> bool:
        return self._editing is not None

    def _get_level_text(self) -> str:
        return self._level_text

    def _get_level_badge(self) -> str:
        return fill(QCoreApplication.translate("RemindersWindow", "%1%"), self._level_text or "—")

    def _get_level_status(self) -> str:
        digits = _DIGITS.fullmatch(self._level_text)
        level = min(99, max(1, int(self._level_text))) if digits else 1
        return tokens.level_status(level, True).value

    def _get_tone_action(self) -> bool:
        return Action.TONE in self._flags

    def _get_dialog_action(self) -> bool:
        return Action.DIALOG in self._flags

    def _get_toast_action(self) -> bool:
        return Action.TOAST in self._flags

    def _get_tone(self) -> object:
        return self._tone

    def _get_tone_entries(self) -> list[dict[str, Any]]:
        return self._tone_entries

    def _get_error(self) -> str:
        return self._error() or ""

    def _get_can_save(self) -> bool:
        return self._editing is not None and self._error() is None and not self._copying()

    def _copying(self) -> bool:
        """An upload is copying: the uploader says so, whichever editor started it."""
        return bool(self._copy_file) and self._uploader.busy

    def _get_note(self) -> str:
        return self._note

    def _get_upload_state(self) -> str:
        if self._editing is not None and self._copying():
            return UPLOAD_COPYING
        return self._upload_state

    def _get_upload_file_name(self) -> str:
        return self._copy_file

    def _get_upload_title(self) -> str:
        return self._upload_title

    def _get_upload_message(self) -> str:
        return self._upload_message

    deviceName = Property(str, _get_device_name, notify=contentChanged)  # noqa: N815 (QML name)
    rows = Property("QVariantList", _get_rows, notify=contentChanged)
    rowLevels = Property("QVariantList", _get_row_levels, notify=rowLevelsChanged)  # noqa: N815
    empty = Property(bool, _get_empty, notify=contentChanged)
    editing = Property("QVariant", _get_editing, notify=editorChanged)  # None, "new" or a level
    editorOpen = Property(bool, _get_editor_open, notify=editorChanged)  # noqa: N815
    levelText = Property(str, _get_level_text, notify=editorChanged)  # noqa: N815
    levelBadge = Property(str, _get_level_badge, notify=editorChanged)  # noqa: N815
    levelStatus = Property(str, _get_level_status, notify=editorChanged)  # noqa: N815
    toneAction = Property(bool, _get_tone_action, notify=editorChanged)  # noqa: N815
    dialogAction = Property(bool, _get_dialog_action, notify=editorChanged)  # noqa: N815
    toastAction = Property(bool, _get_toast_action, notify=editorChanged)  # noqa: N815
    tone = Property("QVariant", _get_tone, notify=tonesChanged)
    toneEntries = Property("QVariantList", _get_tone_entries, notify=tonesChanged)  # noqa: N815
    error = Property(str, _get_error, notify=editorChanged)
    canSave = Property(bool, _get_can_save, notify=editorChanged)  # noqa: N815
    note = Property(str, _get_note, notify=noteChanged)
    uploadState = Property(str, _get_upload_state, notify=uploadChanged)  # noqa: N815
    uploadFileName = Property(str, _get_upload_file_name, notify=uploadChanged)  # noqa: N815
    uploadTitle = Property(str, _get_upload_title, notify=uploadChanged)  # noqa: N815
    uploadMessage = Property(str, _get_upload_message, notify=uploadChanged)  # noqa: N815

    # --- inputs ---

    @Slot(object)
    def on_snapshot(self, snapshot: Snapshot) -> None:
        self._snapshot = snapshot
        mac = next(iter(snapshot.tracked_macs), None)
        if mac is None:
            self._mac = None
            self._set_note("")
            self._close_editor()
            self._set_content("", ())
            window = self._window
            if window is not None and window.isVisible():
                window.hide()
            return
        if mac != self._mac:
            self._mac = mac
            self._set_note("")
            self._close_editor()  # an unsaved edit of the previous device is dropped
        name = snapshot.tracked.name if snapshot.tracked is not None else mac
        self._set_content(name, snapshot.rules)
        editing = self._editing
        if isinstance(editing, int) and not any(r.level == editing for r in self._rules):
            self._close_editor()  # the rule being edited is gone
        elif editing is not None:
            self.editorChanged.emit()  # the other levels may have changed: re-check

    @Slot()
    def on_edit_refused(self) -> None:
        """The service refused the last edit: tell the user that it was not saved."""
        self._set_note(
            QCoreApplication.translate(
                "RemindersWindow",
                "Your change was not saved because the rules changed. Please try again.",
            )
        )

    def _set_note(self, text: str) -> None:
        if text != self._note:
            self._note = text
            self.noteChanged.emit()

    # --- slots for QML ---

    @Slot()
    def open(self) -> None:
        if self._mac is None:
            log.debug("the Reminders window is not opened: nothing is tracked")
            return
        window = self._ensure_window()
        if window is None:
            return
        if not window.isVisible():
            self._update_max_height(window)
        window.show()
        if not self._centred:
            self._centred = True
            self._centre(window)
        self._keep_on_screen(window)
        window.raise_()
        window.requestActivate()

    def close(self) -> None:
        """Shutdown: hide the window and delete it, emitting nothing. `open` does nothing after."""
        self._closed = True
        window, self._window = self._window, None
        self._editing = None
        if window is not None and shiboken6.isValid(window):
            window.hide()
            shiboken6.delete(window)
        # release the engine and the component: nothing may keep the app's QML engine alive
        self._component = None
        self._engine = None

    # --- the frame of the window (design D10): Windows moves it ---

    def _call_window(self, method: str, *args: Any) -> None:
        window = self._window
        if window is None or not shiboken6.isValid(window):
            return
        if getattr(window, method)(*args) is False:
            log.debug("the window system refused %s", method)

    @Slot()
    def startMove(self) -> None:  # noqa: N802 (QML name)
        self._call_window("startSystemMove")

    @Slot()
    def minimize(self) -> None:
        self._call_window("showMinimized")

    @Slot()
    def addRule(self) -> None:  # noqa: N802 (QML name)
        self._open_editor(NEW, "20", {Action.TONE}, None)

    @Slot(int)
    def editRule(self, level: int) -> None:  # noqa: N802
        rule = next((r for r in self._rules if r.level == level), None)
        if rule is None:
            log.warning("ignoring the edit of a missing %s%% rule", level)
            return
        self._open_editor(level, str(rule.level), set(rule.actions), rule.tone)

    @Slot(int)
    def deleteRule(self, level: int) -> None:  # noqa: N802
        if self._mac is None or not any(r.level == level for r in self._rules):
            log.warning("ignoring the deletion of a missing %s%% rule", level)
            return
        if self._editing == level:
            self._close_editor()
        self._set_note("")
        self.editRequested.emit(self._mac, RuleEdit(level, None))

    @Slot()
    def cancelEdit(self) -> None:  # noqa: N802
        self._close_editor()

    @Slot()
    def save(self) -> None:
        if not self._get_can_save() or self._mac is None:
            log.debug("ignoring Save: the editor is not valid")
            return
        level = parse_level(self._level_text)
        assert level is not None
        actions = frozenset(self._flags)
        tone = self._tone if Action.TONE in actions else None
        old_level = self._editing if isinstance(self._editing, int) else None
        edit = RuleEdit(old_level, Rule(level, actions, tone))
        mac = self._mac
        self._close_editor()
        self._set_note("")
        self.editRequested.emit(mac, edit)

    @Slot(str)
    def setLevelText(self, text: str) -> None:  # noqa: N802
        if self._editing is None or text == self._level_text:
            return
        self._level_text = text
        self.editorChanged.emit()

    @Slot(int)
    def stepLevel(self, delta: int) -> None:  # noqa: N802
        if self._editing is None:
            return
        current = parse_level(self._level_text)
        if current is None:  # empty or out of range: start from the nearer end
            current = 0 if delta > 0 else 100
        self.setLevelText(str(min(99, max(1, current + delta))))

    @Slot(str)
    def toggleAction(self, name: str) -> None:  # noqa: N802
        try:
            action = Action(name)
        except ValueError:
            log.warning("ignoring unknown action %r", name)
            return
        if self._editing is None:
            return
        self._flags ^= {action}
        self.editorChanged.emit()

    @Slot(str)
    def selectTone(self, tone_id: str) -> None:  # noqa: N802
        if self._editing is None:
            return
        # Choosing the tone the rule already has (the default tone for `None`) changes nothing.
        if _effective(tone_id) == _effective(self._original_tone):
            self._tone = self._original_tone
        else:
            self._tone = tone_id
        self._refresh_tones()

    @Slot()
    def preview(self) -> None:
        if self._editing is not None:
            self._player.play(self._tone)

    @Slot()
    def upload(self) -> None:
        if self._editing is None or Action.TONE not in self._flags or self._uploader.busy:
            return
        self._upload_serial = self._serial
        self._uploader.upload()

    @Slot(str)
    def deleteTone(self, tone_id: str) -> None:  # noqa: N802
        """Delete an uploaded tone (design D11): let the player go of it, then delete."""
        if self._editing is None or self._uploader.busy:
            return
        self._player.release()
        self._delete_serial = self._serial
        if self._upload_state == UPLOAD_REJECTED:  # "until the next upload or delete"
            self._set_upload(UPLOAD_IDLE)
        self._uploader.delete(tone_id)

    # --- uploader results ---

    def _current_upload(self) -> bool:
        return self._editing is not None and self._upload_serial == self._serial

    def _set_upload(self, state: str, title: str = "", message: str = "") -> None:
        self._upload_state = state
        self._upload_title = title
        self._upload_message = message
        self._changed_upload()

    def _changed_upload(self) -> None:
        self.uploadChanged.emit()
        self.editorChanged.emit()  # `canSave` follows the state

    @Slot(str)
    def _on_upload_started(self, file_name: str) -> None:
        self._copy_file = file_name
        if self._current_upload():  # the next upload clears an earlier rejection
            self._set_upload(UPLOAD_IDLE)
        else:
            self._changed_upload()

    @Slot(str)
    def _on_upload_accepted(self, tone_id: str) -> None:
        current = self._current_upload()
        self._copy_file = ""
        if self._editing is not None:
            if current:  # a late upload is listed, but selected only in the editor that asked
                self._tone = tone_id
            self._refresh_tones()
        if current:
            self._set_upload(UPLOAD_IDLE)
        else:
            self._changed_upload()

    @Slot(str, str, str)
    def _on_upload_rejected(self, reason: str, file_name: str, value: str) -> None:
        current = self._current_upload()
        self._copy_file = ""
        if current:
            title, message = rejection_text(reason, file_name, value)
            self._set_upload(UPLOAD_REJECTED, title, message)
        else:
            self._changed_upload()

    @Slot(str)
    def _on_tone_deleted(self, tone_id: str) -> None:
        if self._editing is not None:
            if self._tone == tone_id:
                self._tone = None  # the default tone
            if self._original_tone == tone_id:
                self._original_tone = None  # no longer listed as a missing tone
            self._refresh_tones()
            self.editorChanged.emit()
        # the rules that name the tone show it as missing
        self._set_content(self._name, self._rules)

    @Slot(str)
    def _on_delete_failed(self, file_name: str) -> None:
        if self._editing is not None and self._delete_serial == self._serial:
            title, message = rejection_text("delete", file_name, "")
            self._set_upload(UPLOAD_REJECTED, title, message)

    # --- internals ---

    def _error(self) -> str | None:
        if self._editing is None:
            return None
        others = (r.level for r in self._rules if r.level != self._editing)
        return check_rule(self._level_text, self._flags, others)

    def _set_content(self, name: str, rules: tuple[Rule, ...]) -> None:
        rows = rule_rows(rules, self._custom_dir)
        changed = name != self._name or rows != self._rows
        levels_changed = [r["level"] for r in rows] != self._get_row_levels()
        self._name, self._rules, self._rows = name, tuple(rules), rows
        # The list model of QML holds only the levels: the row delegates, and an editor open in
        # one of them, are rebuilt only when a rule is added or removed (review finding 6).
        if levels_changed:
            self.rowLevelsChanged.emit()
        if changed:
            self.contentChanged.emit()

    def _open_editor(
        self, editing: str | int, level_text: str, actions: set[Action], tone: str | None
    ) -> None:
        self._set_note("")
        self._editing = editing
        self._serial += 1
        self._level_text = level_text
        self._flags = set(actions)
        self._tone = tone
        self._original_tone = tone
        self._upload_state = UPLOAD_IDLE
        self._upload_title = self._upload_message = ""
        self._refresh_tones()
        self.uploadChanged.emit()
        self.editorChanged.emit()

    def _close_editor(self) -> None:
        if self._editing is None:
            return
        self._editing = None
        self._upload_state = UPLOAD_IDLE
        self._upload_title = self._upload_message = ""
        self.uploadChanged.emit()
        self.editorChanged.emit()

    def _refresh_tones(self) -> None:
        self._tone_entries = self._build_tone_entries()
        self.tonesChanged.emit()

    def _build_tone_entries(self) -> list[dict[str, Any]]:
        selected = _effective(self._tone)
        ids = [t.id for t in SHIPPED] + list_custom(self._custom_dir)
        for stored in (self._tone, self._original_tone):  # a tone that is no longer listed
            if stored is not None and stored not in ids:
                ids.append(stored)
        entries = []
        for tone_id in ids:
            name, missing = display_name(tone_id, self._custom_dir)
            entries.append(
                {
                    "id": tone_id,
                    "name": name,
                    "default": tone_id == DEFAULT_TONE,
                    "missing": missing,
                    "deletable": tone_id.startswith(CUSTOM_PREFIX) and not missing,
                    "selected": tone_id == selected,
                }
            )
        return entries

    def _work_area(self, window: QObject) -> QRect | None:
        """The work area of the screen the window is on; the primary screen before its first
        show, when the window has no position yet."""
        screen = window.screen() if self._centred else None
        screen = screen or QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else None

    def _update_max_height(self, window: QObject) -> None:
        area = self._work_area(window)
        if area is not None:
            window.setProperty("maxHeight", area.height())

    def _keep_on_screen(self, window: QObject) -> None:
        """Move a window whose bottom passes the work area up, never above the work area top
        (spec "Growing near the bottom of the screen")."""
        if not window.isVisible():
            return
        area = self._work_area(window)
        if area is None:
            return
        bottom = area.y() + area.height()
        before = (window.y(), window.height())
        if window.y() + window.height() > bottom:
            window.setPosition(window.x(), max(area.y(), bottom - window.height()))
        screen = window.screen()
        log.debug(
            "reminders window: y=%d height=%d -> y=%d; work area %s on %s (dpr %s)",
            *before,
            window.y(),
            area,
            screen.name() if screen is not None else None,
            screen.devicePixelRatio() if screen is not None else None,
        )

    def _on_height_changed(self) -> None:
        """The height follows the content: keep the bottom inside the work area."""
        window = self._window
        if window is not None and shiboken6.isValid(window):
            self._keep_on_screen(window)

    def _on_screen_changed(self) -> None:
        """Dragged to another screen: its work area sets the height limit."""
        window = self._window
        if window is not None and shiboken6.isValid(window) and window.isVisible():
            self._update_max_height(window)
            self._keep_on_screen(window)

    def _centre(self, window: QObject) -> None:
        area = self._work_area(window)
        if area is None:
            return
        window.setPosition(
            area.x() + (area.width() - window.width()) // 2,
            area.y() + max(0, (area.height() - window.height()) // 2),
        )

    @property
    def window(self) -> QObject | None:
        return self._window

    def _ensure_window(self) -> QObject | None:
        if self._closed:
            return None
        if self._window is not None:
            return self._window
        engine = self._engine() if callable(self._engine) else self._engine
        if engine is None:
            log.error("the QML engine is gone; the Reminders window is unavailable")
            return None
        context = engine.rootContext()
        if context.contextProperty("assetsUrl") is None:  # the popup sets it too
            context.setContextProperty("assetsUrl", QUrl.fromLocalFile(str(assets_dir())))
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(QML_FILE)))
        window = component.createWithInitialProperties({"controller": self})
        if window is None:
            for error in component.errors():
                log.error("RemindersWindow.qml: %s", error.toString())
            log.error("RemindersWindow.qml failed to load; the Reminders window is unavailable")
            return None
        self._component = component  # the window's context lives as long as the component
        self._window = window
        window.visibleChanged.connect(self._on_visible_changed)
        window.heightChanged.connect(self._on_height_changed)
        window.screenChanged.connect(self._on_screen_changed)
        return window

    def _on_visible_changed(self) -> None:
        window = self._window
        if window is not None and not window.isVisible():
            self._close_editor()  # a hidden window reopens without a stale editor
