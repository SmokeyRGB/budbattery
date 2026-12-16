"""RemindersWindowController: editor state, edits, snapshots, the window (change 09, task 7.2)."""

import logging
from datetime import UTC, datetime

import pytest
from PySide6.QtCore import QObject, QRect, Signal
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest

from budbattery.reminders import DEFAULT_RULES, Action, Rule, RuleEdit
from budbattery.service import DeviceEntry, Snapshot, TrackedState
from budbattery.ui.reminders_window import RemindersWindowController
from budbattery.ui.theme import Theme, register_fonts, register_theme

MAC = "02:00:00:00:00:01"
OTHER = "02:00:00:00:00:02"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
TONE, DIALOG, TOAST = Action.TONE, Action.DIALOG, Action.TOAST


def snapshot(rules=DEFAULT_RULES, mac=MAC, name="Example Buds", tracked=True):
    entry = DeviceEntry(mac, name, True, 50, True, False, True, NOW)
    return Snapshot(
        TrackedState.LIVE if tracked else TrackedState.NOTHING_TRACKED,
        entry if tracked else None,
        (entry,),
        frozenset({mac}) if tracked else frozenset(),
        False,
        NOW,
        None,
        None,
        rules=tuple(rules) if tracked else (),
    )


class FakePlayer:
    def __init__(self):
        self.played = []

    def play(self, tone_id):
        self.played.append(tone_id)

    def release(self):
        self.released = getattr(self, "released", 0) + 1


class FakeUploader(QObject):
    started = Signal(str)
    accepted = Signal(str)
    rejected = Signal(str, str, str)
    deleted = Signal(str)
    deleteFailed = Signal(str)

    def __init__(self):
        super().__init__()
        self.uploads = 0
        self.deletes = []
        self.busy = False  # like ToneUploader.busy: true from `started` to `accepted`/`rejected`
        self.started.connect(lambda _: setattr(self, "busy", True))
        self.accepted.connect(lambda _: setattr(self, "busy", False))
        self.rejected.connect(lambda *_: setattr(self, "busy", False))

    def delete(self, tone_id):
        self.deletes.append(tone_id)

    def upload(self):
        self.uploads += 1


class Env:
    def __init__(self):
        self.theme = Theme(register_fonts())
        register_theme(self.theme)
        self.engine = QQmlApplicationEngine()
        self.warnings: list[str] = []
        self.engine.warnings.connect(lambda ws: self.warnings.extend(w.toString() for w in ws))


@pytest.fixture(scope="module")
def env(qapp):
    e = Env()
    yield e
    QTest.qWait(50)
    del e.engine  # QML objects must go before the singletons


@pytest.fixture
def ctl(env, tmp_path):
    player, uploader = FakePlayer(), FakeUploader()
    controller = RemindersWindowController(env.engine, player, tmp_path / "tones", uploader)
    controller.player, controller.uploader = player, uploader
    controller.edits = []
    controller.editRequested.connect(lambda mac, edit: controller.edits.append((mac, edit)))
    controller.on_snapshot(snapshot())
    env.warnings.clear()
    yield controller
    controller.close()


# -- the window ---------------------------------------------------------------------------------


def test_the_window_is_created_on_the_first_open_and_reused(env, ctl):
    assert ctl.window is None
    ctl.open()
    first = ctl.window
    assert first is not None and first.isVisible()
    first.hide()
    ctl.open()
    assert ctl.window is first and first.isVisible()
    QTest.qWait(30)
    assert env.warnings == []


def test_open_does_nothing_while_nothing_is_tracked(env, ctl):
    ctl.on_snapshot(snapshot(tracked=False))
    ctl.open()
    assert ctl.window is None


def test_the_window_is_centred_on_the_first_open_only(env, ctl):
    from PySide6.QtGui import QGuiApplication

    ctl.open()
    window = ctl.window
    avail = QGuiApplication.primaryScreen().availableGeometry()
    assert abs(window.x() + window.width() // 2 - avail.center().x()) <= 2
    window.setPosition(window.x() + 7, window.y())
    moved = window.x()
    window.hide()
    ctl.open()
    assert window.x() == moved


def test_a_failed_load_is_logged_and_the_app_keeps_running(env, ctl, monkeypatch, caplog):
    from budbattery.ui import reminders_window

    monkeypatch.setattr(
        reminders_window, "QML_FILE", reminders_window.QML_FILE.with_name("Nope.qml")
    )
    with caplog.at_level(logging.ERROR):
        ctl.open()
    assert ctl.window is None
    assert "failed to load" in caplog.text


def test_close_deletes_the_window_and_emits_nothing(env, ctl):
    ctl.open()
    ctl.addRule()
    ctl.close()
    assert ctl.window is None
    assert ctl.edits == []
    ctl.open()  # nothing happens after shutdown
    assert ctl.window is None


def test_the_window_is_hidden_when_nothing_is_tracked(env, ctl):
    ctl.open()
    ctl.on_snapshot(snapshot(tracked=False))
    assert not ctl.window.isVisible()
    assert ctl.rows == [] and ctl.deviceName == ""


# -- the content --------------------------------------------------------------------------------


def test_rows_and_the_empty_state_follow_the_snapshots(ctl):
    assert ctl.deviceName == "Example Buds"
    assert [r["level"] for r in ctl.rows] == [15] and not ctl.empty
    ctl.on_snapshot(snapshot(rules=()))
    assert ctl.rows == [] and ctl.empty


def test_the_name_is_the_mac_before_the_first_scan(ctl):
    before_scan = Snapshot(
        None, None, (), frozenset({MAC}), False, None, None, None, rules=DEFAULT_RULES
    )
    ctl.on_snapshot(before_scan)
    assert ctl.deviceName == MAC
    assert [r["level"] for r in ctl.rows] == [15]


def test_an_unchanged_snapshot_does_not_rebuild_the_rows(ctl):
    changes = []
    ctl.contentChanged.connect(lambda: changes.append(1))
    ctl.on_snapshot(snapshot())
    ctl.on_snapshot(snapshot())
    assert changes == []


# -- the editor ---------------------------------------------------------------------------------


def test_add_rule_presets_20_percent_tone_and_the_default_tone(ctl):
    ctl.addRule()
    assert ctl.editing == "new"
    assert ctl.levelText == "20" and ctl.levelBadge == "20%" and ctl.levelStatus == "warning"
    assert (ctl.toneAction, ctl.dialogAction, ctl.toastAction) == (True, False, False)
    assert ctl.tone is None
    assert ctl.error == "" and ctl.canSave
    assert [e["id"] for e in ctl.toneEntries][:2] == ["chime", "synth"]
    selected = [e["id"] for e in ctl.toneEntries if e["selected"]]
    assert selected == ["chime"]
    assert [e["id"] for e in ctl.toneEntries if e["default"]] == ["chime"]


def test_edit_rule_opens_with_the_rules_values(ctl):
    ctl.on_snapshot(snapshot(rules=[Rule(40, frozenset({TOAST, TONE}), "bird")]))
    ctl.editRule(40)
    assert ctl.editing == 40 and ctl.levelText == "40"
    assert (ctl.toneAction, ctl.dialogAction, ctl.toastAction) == (True, False, True)
    assert ctl.tone == "bird"
    assert [e["id"] for e in ctl.toneEntries if e["selected"]] == ["bird"]


def test_one_editor_at_a_time(ctl):
    ctl.on_snapshot(snapshot(rules=[Rule(40, frozenset({TOAST})), Rule(15, frozenset({TONE}))]))
    ctl.editRule(40)
    ctl.setLevelText("33")
    ctl.editRule(15)
    assert ctl.editing == 15 and ctl.levelText == "15"
    assert ctl.edits == []  # the first editor closed without saving
    ctl.addRule()
    assert ctl.editing == "new" and ctl.levelText == "20"


def test_cancel_closes_without_an_edit(ctl):
    ctl.editRule(15)
    ctl.setLevelText("10")
    ctl.cancelEdit()
    assert ctl.editing is None and ctl.edits == []


def test_checks_disable_save(ctl):
    ctl.addRule()
    ctl.setLevelText("15")  # a rule at 15 exists
    assert ctl.error == "A rule at 15% already exists for this device."
    assert not ctl.canSave
    ctl.save()
    assert ctl.edits == [] and ctl.editing == "new"
    ctl.setLevelText("0")
    assert ctl.error == "Battery level must be between 1% and 99%." and not ctl.canSave
    ctl.setLevelText("100")
    assert not ctl.canSave
    ctl.setLevelText("30")
    ctl.toggleAction("tone")
    assert ctl.error == "Keep at least one action selected (Tone, Dialog, or Toast)."
    assert not ctl.canSave
    ctl.toggleAction("toast")
    assert ctl.error == "" and ctl.canSave


def test_editing_a_rule_may_keep_its_own_level(ctl):
    ctl.editRule(15)
    assert ctl.error == "" and ctl.canSave


def test_step_level_clamps_and_starts_from_the_nearer_end(ctl):
    ctl.addRule()
    ctl.stepLevel(1)
    assert ctl.levelText == "21"
    ctl.setLevelText("99")
    ctl.stepLevel(1)
    assert ctl.levelText == "99"
    ctl.setLevelText("1")
    ctl.stepLevel(-1)
    assert ctl.levelText == "1"
    ctl.setLevelText("")
    ctl.stepLevel(1)
    assert ctl.levelText == "1"
    ctl.setLevelText("")
    ctl.stepLevel(-1)
    assert ctl.levelText == "99"


# -- save and delete ----------------------------------------------------------------------------


def test_save_a_new_rule_emits_an_add_edit_and_closes_the_editor(ctl):
    ctl.addRule()
    ctl.setLevelText("30")
    ctl.toggleAction("tone")
    ctl.toggleAction("toast")
    ctl.save()
    assert ctl.edits == [(MAC, RuleEdit(None, Rule(30, frozenset({TOAST}), None)))]
    assert ctl.editing is None


def test_save_a_changed_rule_emits_a_change_edit(ctl):
    ctl.editRule(15)
    ctl.setLevelText("10")
    ctl.toggleAction("dialog")
    ctl.selectTone("marimba")
    ctl.save()
    assert ctl.edits == [(MAC, RuleEdit(15, Rule(10, frozenset({TONE, DIALOG}), "marimba")))]


def test_an_unchanged_tone_keeps_its_stored_value(ctl):
    ctl.editRule(15)  # the default rule stores None
    ctl.selectTone("chime")  # the same sound: still None
    ctl.setLevelText("12")
    ctl.save()
    assert ctl.edits[0][1].rule.tone is None


def test_picking_another_tone_and_back_restores_the_stored_value(ctl):
    ctl.editRule(15)
    ctl.selectTone("hum")
    assert ctl.tone == "hum"
    ctl.selectTone("chime")
    assert ctl.tone is None
    ctl.save()
    assert ctl.edits[0][1].rule.tone is None


def test_turning_the_tone_action_off_stores_no_tone(ctl):
    ctl.on_snapshot(snapshot(rules=[Rule(40, frozenset({TONE, TOAST}), "bird")]))
    ctl.editRule(40)
    ctl.toggleAction("tone")
    ctl.save()
    assert ctl.edits[0][1].rule == Rule(40, frozenset({TOAST}), None)


def test_delete_emits_a_remove_edit_without_confirmation(ctl):
    ctl.deleteRule(15)
    assert ctl.edits == [(MAC, RuleEdit(15, None))]
    ctl.deleteRule(77)  # not a rule
    assert len(ctl.edits) == 1


def test_the_edit_carries_the_mac_the_window_shows(ctl):
    ctl.editRule(15)
    ctl.setLevelText("10")
    ctl.save()
    assert ctl.edits[0][0] == MAC


def test_the_list_changes_only_with_the_next_snapshot(ctl):
    ctl.deleteRule(15)
    assert [r["level"] for r in ctl.rows] == [15]
    ctl.on_snapshot(snapshot(rules=()))
    assert ctl.empty


# -- snapshots while editing --------------------------------------------------------------------


def test_another_tracked_device_closes_the_editor_and_shows_that_device(ctl):
    ctl.editRule(15)
    ctl.setLevelText("12")
    ctl.on_snapshot(
        snapshot(rules=[Rule(25, frozenset({TOAST}))], mac=OTHER, name="Example Headset")
    )
    assert ctl.editing is None and ctl.edits == []
    assert ctl.deviceName == "Example Headset"
    assert [r["level"] for r in ctl.rows] == [25]
    ctl.addRule()
    ctl.save()
    assert ctl.edits[0][0] == OTHER


def test_a_snapshot_for_the_same_device_keeps_the_editor_and_rechecks(ctl):
    ctl.addRule()
    ctl.setLevelText("30")
    assert ctl.canSave
    ctl.on_snapshot(snapshot(rules=[Rule(15, frozenset({TONE})), Rule(30, frozenset({TOAST}))]))
    assert ctl.editing == "new" and ctl.levelText == "30"
    assert ctl.error == "A rule at 30% already exists for this device." and not ctl.canSave


def test_nothing_tracked_closes_the_editor(ctl):
    ctl.addRule()
    ctl.on_snapshot(snapshot(tracked=False))
    assert ctl.editing is None


def test_the_edited_rule_disappearing_closes_the_editor(ctl):
    ctl.editRule(15)
    ctl.on_snapshot(snapshot(rules=()))
    assert ctl.editing is None


def test_hiding_the_window_closes_the_editor(ctl):
    ctl.open()
    ctl.addRule()
    ctl.window.hide()
    assert ctl.editing is None


# -- tones and upload ---------------------------------------------------------------------------


def test_the_tone_list_has_the_uploaded_tones_after_the_shipped_ones(ctl, tmp_path):
    tones = tmp_path / "tones"
    tones.mkdir()
    (tones / "doorbell.wav").write_bytes(b"x")
    ctl.addRule()
    ids = [e["id"] for e in ctl.toneEntries]
    assert ids == [
        "chime",
        "synth",
        "marimba",
        "bird",
        "ethereal",
        "hum",
        "chord",
        "custom/doorbell.wav",
    ]
    assert ctl.toneEntries[-1]["name"] == "doorbell"


def test_a_missing_stored_tone_is_listed_as_missing_and_selected(ctl):
    ctl.on_snapshot(snapshot(rules=[Rule(15, frozenset({TONE}), "custom/gone.ogg")]))
    ctl.editRule(15)
    last = ctl.toneEntries[-1]
    assert (last["id"], last["name"], last["missing"], last["selected"]) == (
        "custom/gone.ogg",
        "gone",
        True,
        True,
    )


def test_preview_plays_the_selected_tone(ctl):
    ctl.addRule()
    ctl.preview()
    ctl.selectTone("bird")
    ctl.preview()
    assert ctl.player.played == [None, "bird"]


def test_upload_asks_the_uploader_and_follows_its_signals(ctl, tmp_path):
    ctl.addRule()
    ctl.upload()
    assert ctl.uploader.uploads == 1
    ctl.uploader.started.emit("trail.wav")
    assert ctl.uploadState == "copying" and ctl.uploadFileName == "trail.wav"
    assert not ctl.canSave  # Save is disabled while copying
    tones = tmp_path / "tones"
    tones.mkdir()
    (tones / "trail.wav").write_bytes(b"x")
    ctl.uploader.accepted.emit("custom/trail.wav")
    assert ctl.uploadState == "idle" and ctl.canSave
    assert ctl.tone == "custom/trail.wav"
    assert [e["id"] for e in ctl.toneEntries if e["selected"]] == ["custom/trail.wav"]
    ctl.save()
    assert ctl.edits[0][1].rule.tone == "custom/trail.wav"


def test_a_rejection_shows_its_text_and_stays_until_the_next_upload(ctl):
    ctl.addRule()
    ctl.upload()
    ctl.uploader.rejected.emit("size", "big.wav", "6.4")
    assert ctl.uploadState == "rejected"
    assert ctl.uploadTitle == "File too large"
    assert ctl.uploadMessage == "big.wav is 6.4 MB. Uploaded tones must be 5 MB or smaller."
    assert ctl.canSave  # a rejection does not block Save
    ctl.setLevelText("33")
    ctl.toggleAction("toast")
    assert ctl.uploadState == "rejected"  # other edits do not clear it
    ctl.upload()
    ctl.uploader.started.emit("next.wav")
    assert ctl.uploadState == "copying" and ctl.uploadTitle == ""


def test_a_rejection_clears_when_the_editor_closes(ctl):
    ctl.addRule()
    ctl.upload()
    ctl.uploader.rejected.emit("type", "x.aac", "")
    ctl.cancelEdit()
    assert ctl.uploadState == "idle"
    ctl.addRule()
    assert ctl.uploadState == "idle" and ctl.uploadMessage == ""


def test_a_late_upload_result_does_not_reach_a_newer_editor(ctl):
    ctl.addRule()
    ctl.upload()
    ctl.uploader.started.emit("a.wav")
    ctl.cancelEdit()
    ctl.addRule()
    ctl.uploader.rejected.emit("unplayable", "a.wav", "")
    assert ctl.uploadState == "idle"
    ctl.uploader.accepted.emit("custom/a.wav")
    assert ctl.tone is None


def test_the_copying_state_survives_closing_and_reopening_the_editor(ctl):
    ctl.addRule()
    ctl.upload()
    ctl.uploader.started.emit("trail.wav")
    ctl.cancelEdit()
    ctl.addRule()
    assert ctl.uploadState == "copying" and ctl.uploadFileName == "trail.wav"
    assert not ctl.canSave
    ctl.save()
    assert ctl.edits == []
    ctl.upload()  # the picker is not asked again
    assert ctl.uploader.uploads == 1
    ctl.deleteTone("custom/doorbell.wav")
    assert ctl.uploader.deletes == [] and getattr(ctl.player, "released", 0) == 0
    ctl.uploader.rejected.emit("unplayable", "trail.wav", "")  # belongs to the older editor
    assert ctl.uploadState == "idle" and ctl.canSave


def test_upload_and_delete_do_nothing_while_the_uploader_is_busy(ctl, tmp_path):
    uploaded(tmp_path, "doorbell.wav")
    ctl.addRule()
    ctl.uploader.busy = True  # e.g. another delete is running
    ctl.upload()
    ctl.deleteTone("custom/doorbell.wav")
    assert ctl.uploader.uploads == 0 and ctl.uploader.deletes == []
    assert getattr(ctl.player, "released", 0) == 0
    assert ctl.uploadState == "idle" and ctl.canSave


def test_a_late_accepted_upload_is_listed_but_not_selected(ctl, tmp_path):
    ctl.addRule()
    ctl.upload()
    ctl.uploader.started.emit("late.wav")
    ctl.cancelEdit()
    ctl.addRule()
    uploaded(tmp_path, "late.wav")
    ctl.uploader.accepted.emit("custom/late.wav")
    assert "custom/late.wav" in [e["id"] for e in ctl.toneEntries]
    assert ctl.tone is None and ctl.uploadState == "idle" and ctl.canSave


def test_upload_is_ignored_without_the_tone_action(ctl):
    ctl.addRule()
    ctl.toggleAction("tone")
    ctl.upload()
    assert ctl.uploader.uploads == 0


# -- the frame calls (design D10) ----------------------------------------------------------------


def test_the_frame_slots_call_the_window_system(ctl):
    calls = []
    ctl._call_window = lambda method, *args: calls.append((method, *args))
    ctl.startMove()
    ctl.minimize()
    assert calls == [
        ("startSystemMove",),
        ("showMinimized",),
    ]


def test_the_frame_slots_do_nothing_without_a_window(ctl):
    ctl.startMove()
    ctl.minimize()  # no window yet: nothing to call, nothing raised
    ctl.close()
    ctl.startMove()


# -- deleting uploaded tones (design D11) --------------------------------------------------------


def uploaded(tmp_path, *names):
    tones = tmp_path / "tones"
    tones.mkdir(exist_ok=True)
    for name in names:
        (tones / name).write_bytes(b"x")
    return tones


def test_delete_releases_the_player_then_asks_the_uploader(ctl, tmp_path):
    uploaded(tmp_path, "doorbell.wav")
    ctl.addRule()
    ctl.deleteTone("custom/doorbell.wav")
    assert ctl.player.released == 1
    assert ctl.uploader.deletes == ["custom/doorbell.wav"]


def test_delete_needs_an_open_editor_and_waits_for_a_copy(ctl):
    ctl.deleteTone("custom/doorbell.wav")
    assert ctl.uploader.deletes == []
    ctl.addRule()
    ctl.upload()
    ctl.uploader.started.emit("trail.wav")
    ctl.deleteTone("custom/doorbell.wav")
    assert ctl.uploader.deletes == [] and getattr(ctl.player, "released", 0) == 0


def test_only_uploaded_tones_can_be_deleted_from_the_list(ctl, tmp_path):
    uploaded(tmp_path, "doorbell.wav")
    ctl.addRule()
    flags = {e["id"]: e["deletable"] for e in ctl.toneEntries}
    assert flags["custom/doorbell.wav"] is True
    assert [i for i, deletable in flags.items() if deletable] == ["custom/doorbell.wav"]


def test_a_missing_tone_has_no_delete_button(ctl):
    ctl.on_snapshot(snapshot((Rule(15, frozenset({TONE}), "custom/gone.wav"),)))
    ctl.editRule(15)
    entry = next(e for e in ctl.toneEntries if e["id"] == "custom/gone.wav")
    assert entry["missing"] and not entry["deletable"]


def test_a_deleted_tone_leaves_the_list(ctl, tmp_path):
    tones = uploaded(tmp_path, "doorbell.wav", "bell.wav")
    ctl.addRule()
    ctl.deleteTone("custom/doorbell.wav")
    (tones / "doorbell.wav").unlink()
    ctl.uploader.deleted.emit("custom/doorbell.wav")
    ids = [e["id"] for e in ctl.toneEntries]
    assert "custom/doorbell.wav" not in ids and "custom/bell.wav" in ids


def test_deleting_the_selected_tone_selects_the_default(ctl, tmp_path):
    tones = uploaded(tmp_path, "doorbell.wav")
    ctl.addRule()
    ctl.selectTone("custom/doorbell.wav")
    assert ctl.tone == "custom/doorbell.wav"
    ctl.deleteTone("custom/doorbell.wav")
    (tones / "doorbell.wav").unlink()
    ctl.uploader.deleted.emit("custom/doorbell.wav")
    assert ctl.tone is None
    assert [e["id"] for e in ctl.toneEntries if e["selected"]] == ["chime"]


def test_deleting_another_tone_keeps_the_selection(ctl, tmp_path):
    tones = uploaded(tmp_path, "doorbell.wav", "bell.wav")
    ctl.addRule()
    ctl.selectTone("custom/bell.wav")
    (tones / "doorbell.wav").unlink()
    ctl.uploader.deleted.emit("custom/doorbell.wav")
    assert ctl.tone == "custom/bell.wav"


def test_deleting_the_tone_of_the_edited_rule_drops_it_from_the_list(ctl, tmp_path):
    tones = uploaded(tmp_path, "doorbell.wav")
    ctl.on_snapshot(snapshot((Rule(15, frozenset({TONE}), "custom/doorbell.wav"),)))
    ctl.editRule(15)
    (tones / "doorbell.wav").unlink()
    ctl.uploader.deleted.emit("custom/doorbell.wav")
    assert "custom/doorbell.wav" not in [e["id"] for e in ctl.toneEntries]
    assert ctl.tone is None


def test_rules_naming_a_deleted_tone_show_it_as_missing_and_keep_it(ctl, tmp_path):
    tones = uploaded(tmp_path, "doorbell.wav")
    ctl.on_snapshot(
        snapshot((Rule(15, frozenset({TONE}), "custom/doorbell.wav"), Rule(40, frozenset({TOAST}))))
    )
    assert ctl.rows[1]["toneName"] == "doorbell" and not ctl.rows[1]["toneMissing"]
    ctl.addRule()
    ctl.deleteTone("custom/doorbell.wav")
    (tones / "doorbell.wav").unlink()
    ctl.uploader.deleted.emit("custom/doorbell.wav")
    assert ctl.rows[1]["toneName"] == "doorbell" and ctl.rows[1]["toneMissing"]
    assert ctl.edits == []  # no rule is changed


def test_a_failed_delete_shows_the_box_and_keeps_the_tone(ctl, tmp_path):
    uploaded(tmp_path, "doorbell.wav")
    ctl.addRule()
    ctl.selectTone("custom/doorbell.wav")
    ctl.deleteTone("custom/doorbell.wav")
    ctl.uploader.deleteFailed.emit("doorbell.wav")
    assert ctl.uploadState == "rejected"
    assert ctl.uploadTitle == "Could not delete tone"
    assert ctl.uploadMessage == (
        "doorbell.wav could not be deleted. Close any program that uses it and try again."
    )
    assert "custom/doorbell.wav" in [e["id"] for e in ctl.toneEntries]
    assert ctl.tone == "custom/doorbell.wav"
    assert ctl.canSave  # the box does not block Save


def test_the_delete_box_stays_until_the_next_delete_upload_or_close(ctl, tmp_path):
    uploaded(tmp_path, "doorbell.wav")
    ctl.addRule()
    ctl.deleteTone("custom/doorbell.wav")
    ctl.uploader.deleteFailed.emit("doorbell.wav")
    ctl.setLevelText("33")
    assert ctl.uploadState == "rejected"  # other edits do not clear it
    ctl.deleteTone("custom/doorbell.wav")  # the next delete clears it
    assert ctl.uploadState == "idle"
    ctl.uploader.deleteFailed.emit("doorbell.wav")
    ctl.upload()
    ctl.uploader.started.emit("a.wav")
    assert ctl.uploadTitle == ""  # the next upload clears it
    ctl.uploader.rejected.emit("type", "a.wav", "")  # the copy ends (adjusted: change 09 review 5)
    ctl.cancelEdit()
    ctl.addRule()
    assert ctl.uploadState == "idle"


def test_a_late_delete_failure_does_not_reach_a_newer_editor(ctl, tmp_path):
    uploaded(tmp_path, "doorbell.wav")
    ctl.addRule()
    ctl.deleteTone("custom/doorbell.wav")
    ctl.cancelEdit()
    ctl.addRule()
    ctl.uploader.deleteFailed.emit("doorbell.wav")
    assert ctl.uploadState == "idle"


# -- a refused edit (review finding 4) -----------------------------------------------------------

REFUSED = "Your change was not saved because the rules changed. Please try again."


def test_a_refused_edit_shows_a_note(ctl):
    assert ctl.note == ""
    ctl.on_edit_refused()
    assert ctl.note == REFUSED


@pytest.mark.parametrize("how", ["save", "delete", "open", "other device", "nothing tracked"])
def test_the_note_clears(ctl, how):
    ctl.on_edit_refused()
    if how == "save":
        ctl.editRule(15)
        ctl.on_edit_refused()
        ctl.save()
    elif how == "delete":
        ctl.deleteRule(15)
    elif how == "open":
        ctl.addRule()
    elif how == "other device":
        ctl.on_snapshot(snapshot(mac=OTHER))
    else:
        ctl.on_snapshot(snapshot(tracked=False))
    assert ctl.note == ""


def test_the_note_stays_for_a_snapshot_of_the_same_device(ctl):
    ctl.on_edit_refused()
    ctl.on_snapshot(snapshot())
    assert ctl.note == REFUSED


def test_row_levels_change_only_when_the_set_of_levels_changes(ctl):
    seen = []
    ctl.rowLevelsChanged.connect(lambda: seen.append(ctl.rowLevels))
    ctl.on_snapshot(snapshot([Rule(15, frozenset({TONE}), "bird")]))  # content only
    assert seen == [] and ctl.rowLevels == [15]
    ctl.on_snapshot(snapshot([Rule(15, frozenset({TONE})), Rule(30, frozenset({TOAST}))]))
    assert seen == [[30, 15]]
    ctl.on_snapshot(snapshot([Rule(30, frozenset({TOAST}))]))
    assert seen[-1] == [30]


# -- the window stays inside the work area (review finding 3) -----------------------------------

WORK = QRect(0, 0, 1920, 1040)


@pytest.fixture
def tall(ctl, monkeypatch):
    """A controller whose window sits on a 1920 x 1040 work area (offscreen screens are small)."""
    monkeypatch.setattr(ctl, "_work_area", lambda window: WORK, raising=False)
    ctl.on_snapshot(snapshot([Rule(40, frozenset({TONE})), Rule(15, frozenset({TONE}))]))
    ctl.open()
    ctl.window.setPosition(200, 300)
    QTest.qWait(30)
    return ctl


def test_a_growing_window_moves_up_to_stay_inside_the_work_area(tall):
    window = tall.window
    assert window.property("maxHeight") == 1040
    tall.addRule()
    QTest.qWait(50)
    assert window.height() > 600  # the editor made it grow
    assert window.y() + window.height() <= WORK.bottom() + 1
    assert window.y() >= 0
    assert window.x() == 200  # only moved up


def test_a_window_capped_by_a_small_work_area_sits_at_its_top(ctl, monkeypatch):
    small = QRect(0, 40, 1920, 700)
    monkeypatch.setattr(ctl, "_work_area", lambda window: small, raising=False)
    ctl.open()
    ctl.window.setPosition(200, 300)
    ctl.addRule()
    QTest.qWait(50)
    assert ctl.window.height() == 700 and ctl.window.y() == 40  # never above the top


def test_a_window_well_inside_the_screen_does_not_move_when_it_grows_a_little(tall, monkeypatch):
    monkeypatch.setattr(tall, "_work_area", lambda window: QRect(0, 0, 1920, 2000), raising=False)
    window = tall.window
    window.setPosition(200, 20)
    QTest.qWait(30)
    tall.addRule()
    QTest.qWait(50)
    assert window.y() == 20


def test_save_stays_reachable_after_the_editor_opened_near_the_bottom(tall):
    window = tall.window
    window.setPosition(200, 700)
    QTest.qWait(30)
    tall.addRule()
    QTest.qWait(50)
    assert window.y() + window.height() <= WORK.bottom() + 1
    assert window.y() >= 0
