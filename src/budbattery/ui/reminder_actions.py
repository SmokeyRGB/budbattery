"""Reminder actions: one handler per action kind behind one registry (change 08, design D2).

The poller hands over the snapshot of the poll that fired a reminder. `ReminderActions` runs the
handler of each action the reminder names, in `Action` declaration order. Adding an action kind is
one `Action` member (engine), one handler and one entry in the mapping built in `app.py`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping

from PySide6.QtCore import QCoreApplication

from budbattery.reminders import Action, Reminder
from budbattery.service import Snapshot
from budbattery.ui.text import fill

log = logging.getLogger(__name__)

Handler = Callable[[Reminder, str], None]  # (reminder, device name)


def reminder_text(reminder: Reminder) -> str:
    """Which reminder fired; the toast body and the dialog's subtitle (spec "Toast", D6)."""
    if reminder.after_min is not None:
        return fill(
            QCoreApplication.translate(
                "Reminder", "Reminding you again after %n min", None, reminder.after_min
            )
        )
    if reminder.follow_up:
        return fill(
            QCoreApplication.translate("Reminder", "Reminding you again at %1%"),
            str(reminder.threshold),
        )
    return fill(
        QCoreApplication.translate("Reminder", "Your %1% reminder"), str(reminder.threshold)
    )


def toast_text(reminder: Reminder, name: str) -> tuple[str, str]:
    """Title and body of the reminder's toast notification (spec "Toast")."""
    title = fill(QCoreApplication.translate("Reminder", "%1 — %2%"), name, str(reminder.level))
    return title, reminder_text(reminder)


class ReminderActions:
    def __init__(self, handlers: Mapping[Action, Handler]) -> None:
        self._handlers = dict(handlers)

    def on_reminder(self, snapshot: Snapshot) -> None:
        reminder = snapshot.reminder
        if reminder is None:
            return
        tracked = snapshot.tracked
        name = tracked.name if tracked is not None and tracked.mac == reminder.mac else reminder.mac
        for action in Action:
            if action not in reminder.actions:
                continue
            handler = self._handlers.get(action)
            if handler is None:
                log.warning("no handler for the %s action of a reminder", action.value)
                continue
            try:
                handler(reminder, name)
            except Exception:
                log.exception("the %s action of a reminder failed", action.value)
