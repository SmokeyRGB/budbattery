"""Config file: defaults, round trips, damaged files, atomic saves (change 03, spec app-config)."""

import json
import logging
import os
import tempfile
from datetime import UTC, datetime, timedelta, timezone

import pytest

from budbattery import config as config_module
from budbattery.config import (
    Config,
    ConfigStore,
    LastSeen,
    Settings,
    default_config_path,
)
from budbattery.reminders import Action, DeviceReminders, FollowUp, Rule

MAC1 = "02:00:00:00:00:01"
MAC2 = "02:00:00:00:00:02"
SEEN = datetime(2026, 12, 9, 9, 0, tzinfo=UTC)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "budbattery" / "config.json"


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content if isinstance(content, str) else json.dumps(content), "utf-8")


def _warnings(caplog, level=logging.WARNING):
    return [r for r in caplog.records if r.levelno == level]


def test_fresh_start_gives_defaults_and_writes_nothing(path):
    cfg = ConfigStore(path).load()
    assert cfg == Config()
    assert cfg.tracked == () and dict(cfg.last_seen) == {} and dict(cfg.extra) == {}
    assert not path.exists() and not path.parent.exists()


def test_round_trip_of_tracked_set(path):
    store = ConfigStore(path)
    assert store.save(Config(tracked=(MAC1,))) is True
    assert store.load().tracked == (MAC1,)


def test_record_round_trip(path):
    store = ConfigStore(path)
    rec = LastSeen("Example Buds", 80, SEEN)
    store.save(Config(tracked=(MAC1,), last_seen={MAC1: rec}))
    loaded = store.load()
    assert loaded.last_seen[MAC1] == rec
    assert loaded.last_seen[MAC1].seen_at == SEEN


def test_saved_file_layout(path):
    ConfigStore(path).save(
        Config(tracked=(MAC1,), last_seen={MAC1: LastSeen("Example Buds", 80, SEEN)})
    )
    assert json.loads(path.read_text("utf-8")) == {
        "version": 1,
        "tracked": [MAC1],
        "last_seen": {
            MAC1: {"name": "Example Buds", "battery": 80, "seen_at": "2026-12-09T09:00:00+00:00"}
        },
        "settings": {"poll_interval_s": 30, "appearance": "system"},
    }


def test_seen_at_with_offset_is_normalised_to_utc(path):
    _write(
        path,
        {
            "tracked": [MAC1],
            "last_seen": {
                MAC1: {"name": "X", "battery": 5, "seen_at": "2026-12-09T10:00:00+01:00"}
            },
        },
    )
    seen = ConfigStore(path).load().last_seen[MAC1].seen_at
    assert seen == SEEN and seen.tzinfo is UTC
    plus_two = datetime(2026, 12, 9, 11, 0, tzinfo=timezone(timedelta(hours=2)))
    assert LastSeen("X", 5, plus_two).seen_at == SEEN


def test_invalid_tracked_entry_is_dropped_with_warning(path, caplog):
    _write(path, {"tracked": [MAC1, "garbage", 5, "02:00:00:00:00"]})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.tracked == (MAC1,)
    assert len(_warnings(caplog)) == 3


@pytest.mark.parametrize(
    "record",
    [
        {"name": "X", "battery": 150, "seen_at": "2026-12-09T09:00:00+00:00"},
        {"name": "X", "battery": -1, "seen_at": "2026-12-09T09:00:00+00:00"},
        {"name": "X", "battery": True, "seen_at": "2026-12-09T09:00:00+00:00"},
        {"name": "X", "battery": "80", "seen_at": "2026-12-09T09:00:00+00:00"},
        {"name": "X", "battery": 80, "seen_at": "2026-12-09T09:00:00"},
        {"name": "X", "battery": 80, "seen_at": "yesterday"},
        {"name": "X", "battery": 80, "seen_at": 5},
        {"name": 7, "battery": 80, "seen_at": "2026-12-09T09:00:00+00:00"},
        {"battery": 80, "seen_at": "2026-12-09T09:00:00+00:00"},
        "not an object",
    ],
)
def test_invalid_record_is_dropped_with_warning(path, caplog, record):
    _write(path, {"tracked": [MAC1], "last_seen": {MAC1: record}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.tracked == (MAC1,)
    assert dict(cfg.last_seen) == {}
    assert len(_warnings(caplog)) == 1


def test_record_with_invalid_mac_is_dropped_and_valid_one_kept(path, caplog):
    good = {"name": "X", "battery": 5, "seen_at": "2026-12-09T09:00:00+00:00"}
    _write(path, {"tracked": [MAC1], "last_seen": {"garbage": good, MAC1: good}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert list(cfg.last_seen) == [MAC1]
    assert len(_warnings(caplog)) == 1


def test_non_list_tracked_and_non_object_last_seen_are_empty_not_damaged(path, caplog):
    _write(path, {"tracked": "02:00:00:00:00:01", "last_seen": [1], "future_option": 45})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.tracked == () and dict(cfg.last_seen) == {}
    assert cfg.extra == {"future_option": 45}
    assert len(_warnings(caplog)) == 2
    assert path.exists() and not path.with_name("config.json.bad").exists()


def test_truncated_file_is_renamed_to_bad(path, caplog):
    _write(path, '{"tracked": ["02:00')
    with caplog.at_level(logging.ERROR, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    bad = path.with_name("config.json.bad")
    assert cfg == Config()
    assert not path.exists() and bad.read_text("utf-8") == '{"tracked": ["02:00'
    assert len(_warnings(caplog, logging.ERROR)) == 1


def test_non_object_top_level_is_damaged(path):
    _write(path, "[1, 2]")
    assert ConfigStore(path).load() == Config()
    assert path.with_name("config.json.bad").exists() and not path.exists()


def test_non_utf8_file_is_damaged(path):
    _write(path, b"\xff\xfe\x00{")
    assert ConfigStore(path).load() == Config()
    assert path.with_name("config.json.bad").exists()


def test_default_config_path_honours_appdata(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert default_config_path() == tmp_path / "budbattery" / "config.json"


def test_default_config_path_falls_back_without_appdata(monkeypatch, tmp_path):
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setattr(config_module.Path, "home", classmethod(lambda cls: tmp_path))
    assert default_config_path() == tmp_path / "AppData" / "Roaming" / "budbattery" / "config.json"


def test_first_save_creates_the_folder(path):
    assert not path.parent.exists()
    assert ConfigStore(path).save(Config(tracked=(MAC1,))) is True
    assert json.loads(path.read_text("utf-8"))["tracked"] == [MAC1]


def test_foreign_key_survives(path):
    _write(path, {"tracked": [MAC1], "future_option": 45, "version": 1})
    store = ConfigStore(path)
    cfg = store.load()
    assert cfg.extra == {"future_option": 45}
    store.save(Config(tracked=(MAC2,), extra=cfg.extra))
    data = json.loads(path.read_text("utf-8"))
    assert data["future_option"] == 45 and data["version"] == 1 and data["tracked"] == [MAC2]


def test_known_keys_in_extra_do_not_override_known_fields(path):
    ConfigStore(path).save(Config(tracked=(MAC1,), extra={"tracked": ["x"], "version": 9}))
    data = json.loads(path.read_text("utf-8"))
    assert data["tracked"] == [MAC1] and data["version"] == 1


def test_untracked_devices_record_is_removed(path):
    store = ConfigStore(path)
    rec = LastSeen("Example Buds", 80, SEEN)
    store.save(Config(tracked=(MAC1,), last_seen={MAC1: rec}))
    store.save(Config(tracked=(MAC2,), last_seen={MAC1: rec}))
    data = json.loads(path.read_text("utf-8"))
    assert data["tracked"] == [MAC2] and data["last_seen"] == {}


def test_interrupted_save_keeps_old_file_and_leaves_no_temp(path, monkeypatch, caplog):
    store = ConfigStore(path)
    store.save(Config(tracked=(MAC1,)))
    before = path.read_text("utf-8")

    def boom(src, dst):
        raise OSError("disk gone")

    monkeypatch.setattr(config_module.os, "replace", boom)
    with caplog.at_level(logging.ERROR, logger="budbattery.config"):
        assert store.save(Config(tracked=(MAC2,))) is False
    assert path.read_text("utf-8") == before
    assert [p.name for p in path.parent.iterdir()] == ["config.json"]
    assert len(_warnings(caplog, logging.ERROR)) == 1


def test_read_only_folder_logs_and_does_not_raise(path, monkeypatch, caplog):
    def denied(*args, **kwargs):
        raise PermissionError("read-only folder")

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", denied)
    with caplog.at_level(logging.ERROR, logger="budbattery.config"):
        assert ConfigStore(path).save(Config(tracked=(MAC1,))) is False
    assert len(_warnings(caplog, logging.ERROR)) == 1
    assert not path.exists()


def test_after_a_failed_save_the_next_save_retries(path, monkeypatch):
    store = ConfigStore(path)
    real = os.replace
    monkeypatch.setattr(config_module.os, "replace", lambda s, d: (_ for _ in ()).throw(OSError()))
    assert store.save(Config(tracked=(MAC1,))) is False
    monkeypatch.setattr(config_module.os, "replace", real)
    assert store.save(Config(tracked=(MAC1,))) is True
    assert store.load().tracked == (MAC1,)


@pytest.mark.parametrize("battery", [150, -1, True, 50.0])
def test_last_seen_rejects_bad_battery(battery):
    with pytest.raises(ValueError):
        LastSeen("X", battery, SEEN)


def test_last_seen_rejects_naive_time():
    with pytest.raises(ValueError):
        LastSeen("X", 5, datetime(2026, 12, 9, 9, 0))


def test_name_only_record_round_trip(path):
    store = ConfigStore(path)
    store.save(Config(tracked=(MAC1,), last_seen={MAC1: LastSeen("Example Buds")}))
    assert json.loads(path.read_text("utf-8"))["last_seen"][MAC1] == {
        "name": "Example Buds",
        "battery": None,
        "seen_at": None,
    }
    rec = store.load().last_seen[MAC1]
    assert (rec.name, rec.battery, rec.seen_at) == ("Example Buds", None, None)


@pytest.mark.parametrize(
    "fields",
    [{"battery": 80, "seen_at": None}, {"battery": None, "seen_at": "2026-12-09T09:00:00+00:00"}],
)
def test_value_without_time_or_time_without_value_is_dropped(path, caplog, fields):
    _write(path, {"tracked": [MAC1], "last_seen": {MAC1: {"name": "X", **fields}}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert dict(cfg.last_seen) == {}
    assert len(_warnings(caplog)) == 1 and "both" in _warnings(caplog)[0].getMessage()


def test_value_without_time_key_is_dropped(path, caplog):
    _write(path, {"tracked": [MAC1], "last_seen": {MAC1: {"name": "X", "battery": 80}}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        assert dict(ConfigStore(path).load().last_seen) == {}
    assert len(_warnings(caplog)) == 1


def test_last_seen_needs_both_value_and_time_or_neither():
    with pytest.raises(ValueError):
        LastSeen("X", 5)
    with pytest.raises(ValueError):
        LastSeen("X", seen_at=SEEN)
    assert LastSeen("X") == LastSeen("X", None, None)


def test_byte_order_mark_is_not_damage(path):
    _write(path, b"\xef\xbb\xbf" + json.dumps({"tracked": [MAC1]}).encode("utf-8"))
    cfg = ConfigStore(path).load()
    assert cfg.tracked == (MAC1,)
    assert path.exists() and not path.with_name("config.json.bad").exists()


def test_nesting_too_deep_is_quarantined(path):
    _write(path, "[" * 100_000)
    cfg = ConfigStore(path).load()
    assert cfg == Config()
    assert path.with_name("config.json.bad").exists() and not path.exists()


def test_hand_edited_mac_is_normalised(path):
    _write(path, {"tracked": ["02-00-00-00-00-0a", "02:00:00:00:00:0A", "02:00:00:00:00:0b"]})
    assert ConfigStore(path).load().tracked == ("02:00:00:00:00:0A", "02:00:00:00:00:0B")


def test_lower_case_record_key_is_normalised(path):
    rec = {"name": "X", "battery": 5, "seen_at": "2026-12-09T09:00:00+00:00"}
    _write(path, {"tracked": ["02:00:00:00:00:0a"], "last_seen": {"02-00-00-00-00-0a": rec}})
    cfg = ConfigStore(path).load()
    assert list(cfg.last_seen) == ["02:00:00:00:00:0A"]


def test_file_locked_at_startup_is_never_overwritten(path, monkeypatch, caplog):
    _write(path, {"tracked": [MAC1], "poll_interval_s": 45})
    before = path.read_bytes()
    real = config_module.Path.read_text

    def locked(self, *args, **kwargs):
        raise PermissionError("locked by another program")

    store = ConfigStore(path)
    monkeypatch.setattr(config_module.Path, "read_text", locked)
    with caplog.at_level(logging.ERROR, logger="budbattery.config"):
        assert store.load() == Config()
    monkeypatch.setattr(config_module.Path, "read_text", real)
    assert store.read_only is True
    with caplog.at_level(logging.ERROR, logger="budbattery.config"):
        assert store.save(Config(tracked=(MAC2,))) is False
    assert path.read_bytes() == before
    assert len(_warnings(caplog, logging.ERROR)) == 2
    assert [p.name for p in path.parent.iterdir()] == ["config.json"]


def test_failed_rename_to_bad_makes_the_store_read_only(path, monkeypatch):
    _write(path, "{broken")

    def boom(src, dst):
        raise OSError("held open")

    store = ConfigStore(path)
    monkeypatch.setattr(config_module.os, "replace", boom)
    assert store.load() == Config()
    assert store.read_only is True
    assert store.save(Config(tracked=(MAC1,))) is False
    assert path.read_text("utf-8") == "{broken"


def test_a_healthy_store_is_not_read_only(path):
    store = ConfigStore(path)
    store.load()
    assert store.read_only is False


def test_load_never_asks_whether_the_file_exists(path, monkeypatch):
    _write(path, {"tracked": [MAC1]})

    def denied(self, *args, **kwargs):
        raise PermissionError("stat denied")

    monkeypatch.setattr(config_module.Path, "exists", denied)
    monkeypatch.setattr(config_module.Path, "stat", denied)
    store = ConfigStore(path)
    try:
        store.load()
    except PermissionError:
        pytest.fail("load() raised")


def test_stat_failure_at_startup_makes_the_store_read_only(path, monkeypatch):
    _write(path, {"tracked": [MAC1]})
    before = path.read_bytes()

    def denied(self, *args, **kwargs):
        raise PermissionError("locked")

    store = ConfigStore(path)
    monkeypatch.setattr(config_module.Path, "read_text", denied)
    assert store.load() == Config() and store.read_only is True
    assert store.save(Config(tracked=(MAC2,))) is False
    assert path.read_bytes() == before


def test_newer_format_version_is_read_but_never_overwritten(path, caplog):
    _write(path, {"version": 2, "tracked": [MAC1], "future": 1})
    before = path.read_bytes()
    store = ConfigStore(path)
    with caplog.at_level(logging.ERROR, logger="budbattery.config"):
        cfg = store.load()
    assert cfg.tracked == (MAC1,) and cfg.extra == {"future": 1}
    assert store.read_only is True
    assert store.save(Config(tracked=(MAC2,))) is False
    assert path.read_bytes() == before
    assert len(_warnings(caplog, logging.ERROR)) == 2


@pytest.mark.parametrize("version", [1, 0, "missing"])
def test_same_older_or_missing_version_is_not_read_only(path, version):
    document = (
        {"tracked": [MAC1]} if version == "missing" else {"version": version, "tracked": [MAC1]}
    )
    _write(path, document)
    store = ConfigStore(path)
    assert store.load().tracked == (MAC1,)
    assert store.read_only is False


@pytest.mark.parametrize("version", ["2", 2.0, True, [2], 2])
def test_unknown_version_value_is_read_only_and_never_overwritten(path, version):
    _write(path, {"version": version, "tracked": [MAC1]})
    before = path.read_bytes()
    store = ConfigStore(path)
    store.load()
    assert store.read_only is True
    assert store.save(Config(tracked=(MAC2,))) is False
    assert path.read_bytes() == before


def test_repeated_refusals_log_one_error(path, caplog):
    _write(path, {"version": 2})
    store = ConfigStore(path)
    store.load()
    caplog.clear()
    caplog.set_level(logging.DEBUG, logger="budbattery.config")
    for _ in range(3):
        assert store.save(Config()) is False
    refusals = [r for r in caplog.records if "not saving" in r.getMessage()]
    assert [r.levelno for r in refusals] == [logging.ERROR, logging.DEBUG, logging.DEBUG]
    assert {r.name for r in refusals} == {"budbattery.config"}


def test_second_damaged_file_keeps_the_earlier_bad_files(path):
    bad = path.with_name("config.json.bad")
    _write(path, "{broken")
    bad.write_text("old", "utf-8")
    ConfigStore(path).load()
    assert bad.read_text("utf-8") == "old"
    assert path.with_name("config.json.bad.1").read_text("utf-8") == "{broken"
    _write(path, "{broken again")
    ConfigStore(path).load()
    assert bad.read_text("utf-8") == "old"
    assert path.with_name("config.json.bad.1").read_text("utf-8") == "{broken"
    assert path.with_name("config.json.bad.2").read_text("utf-8") == "{broken again"


def test_malformed_device_name_is_saved_with_a_replacement_and_no_temp_file(path):
    store = ConfigStore(path)
    rec = LastSeen("Buds \ud800", 80, SEEN)
    assert store.save(Config(tracked=(MAC1,), last_seen={MAC1: rec})) is True
    assert store.load().last_seen[MAC1].name == "Buds ?"
    assert [p.name for p in path.parent.iterdir()] == ["config.json"]


def test_save_never_raises_and_cleans_up_on_any_exception(path, monkeypatch):
    def boom(src, dst):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(config_module.os, "replace", boom)
    assert ConfigStore(path).save(Config(tracked=(MAC1,))) is False
    assert list(path.parent.iterdir()) == []


def test_lower_and_upper_case_record_keys_keep_the_first(path, caplog):
    first = {"name": "First", "battery": 5, "seen_at": "2026-12-09T09:00:00+00:00"}
    second = {"name": "Second", "battery": 6, "seen_at": "2026-12-09T09:00:00+00:00"}
    mac = "02:00:00:00:00:0A"
    _write(path, {"tracked": [mac], "last_seen": {mac.lower(): first, mac: second}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.last_seen[mac].name == "First" and len(cfg.last_seen) == 1
    assert len(_warnings(caplog)) == 1


# --- change 07: reminder entries ------------------------------------------------------------


def _load_reminders(path, reminders, caplog=None):
    _write(path, {"tracked": [MAC1], "reminders": reminders})
    return ConfigStore(path).load()


def test_fresh_start_has_no_reminder_entries(path):
    cfg = ConfigStore(path).load()
    assert dict(cfg.reminders) == {} and not path.exists()


def test_reminder_round_trip(path):
    entry = DeviceReminders(
        (
            Rule(40, frozenset({Action.TOAST})),
            Rule(15, frozenset({Action.TONE, Action.DIALOG}), "chime"),
        ),
        frozenset({40}),
        FollowUp(7, 15, frozenset({Action.TONE}), None),
    )
    store = ConfigStore(path)
    store.save(Config(tracked=(MAC1,), reminders={MAC1: entry}))
    assert dict(store.load().reminders) == {MAC1: entry}
    data = json.loads(path.read_text("utf-8"))
    assert data["version"] == 1
    assert data["reminders"][MAC1] == {
        "rules": [
            {"level": 40, "actions": ["toast"], "tone": None},
            {"level": 15, "actions": ["dialog", "tone"], "tone": "chime"},
        ],
        "fired": [40],
        "follow_up": {"level": 7, "rearm_above": 15, "actions": ["tone"], "tone": None},
    }


def test_fired_is_saved_sorted(path):
    entry = DeviceReminders(tuple(Rule(n, frozenset({Action.TONE})) for n in (40, 15, 30)))
    entry = DeviceReminders(entry.rules, frozenset({40, 15, 30}))
    ConfigStore(path).save(Config(reminders={MAC1: entry}))
    assert json.loads(path.read_text("utf-8"))["reminders"][MAC1]["fired"] == [15, 30, 40]


def test_empty_rule_list_is_kept(path):
    store = ConfigStore(path)
    store.save(Config(tracked=(MAC1,), reminders={MAC1: DeviceReminders(())}))
    assert store.load().reminders[MAC1] == DeviceReminders(())


def test_untracked_device_keeps_its_reminder_entry(path):
    store = ConfigStore(path)
    entry = DeviceReminders((Rule(30, frozenset({Action.TONE})),))
    store.save(Config(tracked=(MAC2,), reminders={MAC1: entry}))
    assert json.loads(path.read_text("utf-8"))["tracked"] == [MAC2]
    assert store.load().reminders[MAC1] == entry


def test_no_reminders_key_is_written_until_an_entry_exists(path):
    store = ConfigStore(path)
    store.save(Config(tracked=(MAC1,)))
    assert "reminders" not in json.loads(path.read_text("utf-8"))
    store.save(Config(tracked=(MAC1,), reminders={MAC1: DeviceReminders(())}))
    assert "reminders" in json.loads(path.read_text("utf-8"))


def test_reminders_do_not_land_in_extra(path):
    cfg = _load_reminders(path, {MAC1: {"rules": []}})
    assert "reminders" not in cfg.extra


def test_rule_out_of_range_is_dropped_with_warning(path, caplog):
    rules = [{"level": 150, "actions": ["tone"]}, {"level": 15, "actions": ["tone"]}]
    cfg = _load_reminders(path, {MAC1: {"rules": rules}})
    assert [r.level for r in cfg.reminders[MAC1].rules] == [15]
    assert any(MAC1 in r.getMessage() for r in _warnings(caplog))


@pytest.mark.parametrize("level", [0, 100, True, 15.5, "15", None])
def test_invalid_rule_levels_are_dropped(path, caplog, level):
    cfg = _load_reminders(path, {MAC1: {"rules": [{"level": level, "actions": ["tone"]}]}})
    assert cfg.reminders[MAC1].rules == ()
    assert _warnings(caplog)


def test_unknown_action_is_dropped_with_warning(path, caplog):
    rule = {"level": 15, "actions": ["tone", "vibrate"], "tone": None}
    cfg = _load_reminders(path, {MAC1: {"rules": [rule]}})
    assert cfg.reminders[MAC1].rules == (Rule(15, frozenset({Action.TONE})),)
    assert any("vibrate" in r.getMessage() for r in _warnings(caplog))


def test_rule_without_remaining_actions_is_dropped(path, caplog):
    rules = [{"level": 15, "actions": ["vibrate"]}, {"level": 20, "actions": []}]
    cfg = _load_reminders(path, {MAC1: {"rules": rules}})
    assert cfg.reminders[MAC1].rules == ()
    assert len(_warnings(caplog)) >= 3


@pytest.mark.parametrize(
    "rule",
    [
        "15",
        None,
        {"level": 15},
        {"level": 15, "actions": "tone"},
        {"level": 15, "actions": ["tone"], "tone": 3},
    ],
)
def test_malformed_rules_are_dropped(path, caplog, rule):
    cfg = _load_reminders(path, {MAC1: {"rules": [rule, {"level": 20, "actions": ["toast"]}]}})
    assert [r.level for r in cfg.reminders[MAC1].rules] == [20]
    assert _warnings(caplog)


def test_duplicate_rule_level_is_dropped_with_warning(path, caplog):
    rules = [{"level": 15, "actions": ["tone"]}, {"level": 15, "actions": ["toast"]}]
    cfg = _load_reminders(path, {MAC1: {"rules": rules}})
    assert cfg.reminders[MAC1].rules == (Rule(15, frozenset({Action.TONE})),)
    assert any("duplicate" in r.getMessage() for r in _warnings(caplog))


@pytest.mark.parametrize(
    "entry", ["oops", None, 5, [], {}, {"rules": "x"}, {"rules": {"level": 15}}]
)
def test_damaged_entry_is_dropped_with_warning(path, caplog, entry):
    cfg = _load_reminders(path, {MAC1: entry})
    assert dict(cfg.reminders) == {}
    assert any(MAC1 in r.getMessage() for r in _warnings(caplog))


def test_damaged_entry_does_not_hurt_the_others(path):
    good = {"rules": [{"level": 15, "actions": ["tone"]}]}
    cfg = _load_reminders(path, {MAC1: "oops", MAC2: good})
    assert list(cfg.reminders) == [MAC2]


@pytest.mark.parametrize("fired", ["15", {"a": 1}, 15])
def test_fired_that_is_not_a_list_is_dropped(path, caplog, fired):
    entry = {"rules": [{"level": 15, "actions": ["tone"]}], "fired": fired}
    cfg = _load_reminders(path, {MAC1: entry})
    assert cfg.reminders[MAC1].fired == frozenset() and len(cfg.reminders[MAC1].rules) == 1
    assert any(MAC1 in r.getMessage() for r in _warnings(caplog))


@pytest.mark.parametrize("bad", ["x", True, 1.5, None, [15]])
def test_a_bad_fired_level_drops_only_that_level(path, caplog, bad):
    # Code review finding 3: one bad item must not drop the other fired flags.
    rules = [{"level": 40, "actions": ["toast"]}, {"level": 15, "actions": ["tone"]}]
    cfg = _load_reminders(path, {MAC1: {"rules": rules, "fired": [15, bad, 40]}})
    assert cfg.reminders[MAC1].fired == {15, 40}
    assert len([r for r in _warnings(caplog) if MAC1 in r.getMessage()]) == 1


def test_fired_without_a_matching_rule_is_dropped_with_a_warning(path, caplog):
    entry = {"rules": [{"level": 15, "actions": ["tone"]}], "fired": [15, 40]}
    cfg = _load_reminders(path, {MAC1: entry})
    assert cfg.reminders[MAC1].fired == {15}
    assert any("40" in r.getMessage() and MAC1 in r.getMessage() for r in _warnings(caplog))


@pytest.mark.parametrize(
    "follow_up",
    [
        "x",
        {"level": 15, "rearm_above": 15, "actions": ["tone"], "tone": None},
        {"level": 0, "rearm_above": 15, "actions": ["tone"], "tone": None},
        {"level": 7, "rearm_above": 100, "actions": ["tone"], "tone": None},
        {"level": True, "rearm_above": 15, "actions": ["tone"], "tone": None},
        {"level": 7, "rearm_above": 15, "actions": [], "tone": None},
        {"level": 7, "rearm_above": 15, "actions": ["vibrate"], "tone": None},
        {"level": 7, "rearm_above": 15, "actions": "tone", "tone": None},
        {"level": 7, "rearm_above": 15, "actions": ["tone"], "tone": 3},
    ],
)
def test_bad_follow_up_drops_only_that_field(path, caplog, follow_up):
    entry = {
        "rules": [{"level": 15, "actions": ["tone"]}],
        "fired": [15],
        "follow_up": follow_up,
    }
    cfg = _load_reminders(path, {MAC1: entry})
    assert cfg.reminders[MAC1].follow_up is None
    assert cfg.reminders[MAC1].fired == {15} and len(cfg.reminders[MAC1].rules) == 1
    assert any(MAC1 in r.getMessage() for r in _warnings(caplog))


def test_follow_up_with_an_unknown_action_among_known_ones_keeps_the_known(path, caplog):
    follow_up = {"level": 7, "rearm_above": 15, "actions": ["toast", "vibrate"], "tone": "a"}
    entry = {"rules": [{"level": 15, "actions": ["tone"]}], "follow_up": follow_up}
    cfg = _load_reminders(path, {MAC1: entry})
    assert cfg.reminders[MAC1].follow_up == FollowUp(7, 15, frozenset({Action.TOAST}), "a")
    assert _warnings(caplog)


def test_missing_fired_and_follow_up_are_fine(path, caplog):
    cfg = _load_reminders(path, {MAC1: {"rules": [{"level": 15, "actions": ["tone"]}]}})
    entry = cfg.reminders[MAC1]
    assert entry.fired == frozenset() and entry.follow_up is None and not _warnings(caplog)


def test_reminder_keys_are_normalised_and_the_first_duplicate_is_kept(path, caplog):
    first = {"rules": [{"level": 15, "actions": ["tone"]}]}
    second = {"rules": [{"level": 30, "actions": ["tone"]}]}
    mac = "02:00:00:00:00:AB"
    _write(path, {"reminders": {mac.lower(): first, mac: second}})
    cfg = ConfigStore(path).load()
    assert list(cfg.reminders) == [mac] and cfg.reminders[mac].rules[0].level == 15
    assert any("duplicate" in r.getMessage() for r in _warnings(caplog))


def test_invalid_reminder_mac_is_dropped(path, caplog):
    cfg = _load_reminders(path, {"nope": {"rules": []}})
    assert dict(cfg.reminders) == {} and _warnings(caplog)


@pytest.mark.parametrize("raw", [[], "x", 3])
def test_non_object_reminders_are_empty_not_damaged(path, caplog, raw):
    cfg = _load_reminders(path, raw)
    assert dict(cfg.reminders) == {} and cfg.tracked == (MAC1,)
    assert _warnings(caplog) and not path.with_name(path.name + ".bad").exists()


# --- change 10: app-wide settings -----------------------------------------------------------


def test_settings_round_trip(path):
    store = ConfigStore(path)
    store.save(Config(settings=Settings(60, "dark")))
    cfg = store.load()
    assert cfg.settings == Settings(60, "dark")
    assert cfg.settings.poll_interval_s == 60 and cfg.settings.appearance == "dark"


def test_no_settings_object_gives_defaults_without_a_warning(path, caplog):
    _write(path, {"tracked": [MAC1]})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.settings == Settings() == Settings(30, "system")
    assert _warnings(caplog) == []


def test_unsupported_interval_falls_back_and_keeps_the_appearance(path, caplog):
    _write(path, {"settings": {"poll_interval_s": 45, "appearance": "dark"}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.settings == Settings(30, "dark")
    assert len(_warnings(caplog)) == 1


def test_unknown_appearance_falls_back_and_keeps_the_interval(path, caplog):
    _write(path, {"settings": {"poll_interval_s": 60, "appearance": "blue"}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.settings == Settings(60, "system")
    assert len(_warnings(caplog)) == 1


def test_settings_that_is_not_an_object_loads_defaults_with_a_warning(path, caplog):
    _write(path, {"settings": "x"})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.settings == Settings()
    assert len(_warnings(caplog)) == 1
    assert "settings" not in cfg.extra


@pytest.mark.parametrize("value", [True, False, 30.0, "30", None])
def test_a_non_int_interval_is_invalid(path, caplog, value):
    _write(path, {"settings": {"poll_interval_s": value}})
    with caplog.at_level(logging.WARNING, logger="budbattery.config"):
        cfg = ConfigStore(path).load()
    assert cfg.settings.poll_interval_s == 30
    assert len(_warnings(caplog)) == 1


def test_an_unknown_settings_field_survives_a_save(path):
    _write(path, {"settings": {"poll_interval_s": 30, "language": "de"}})
    store = ConfigStore(path)
    cfg = store.load()
    assert cfg.settings.extra == {"language": "de"}
    store.save(Config(settings=Settings(30, "dark", cfg.settings.extra)))
    assert json.loads(path.read_text("utf-8"))["settings"] == {
        "language": "de",
        "poll_interval_s": 30,
        "appearance": "dark",
    }


def test_settings_extra_cannot_override_the_known_fields(path):
    extra = {"poll_interval_s": 99, "appearance": "x"}
    ConfigStore(path).save(Config(settings=Settings(15, "light", extra)))
    saved = json.loads(path.read_text("utf-8"))["settings"]
    assert saved == {"poll_interval_s": 15, "appearance": "light"}


def test_a_fresh_config_writes_both_settings_fields(path):
    ConfigStore(path).save(Config())
    assert json.loads(path.read_text("utf-8"))["settings"] == {
        "poll_interval_s": 30,
        "appearance": "system",
    }


@pytest.mark.parametrize(
    "kwargs", [{"poll_interval_s": 45}, {"poll_interval_s": True}, {"appearance": "blue"}]
)
def test_settings_validate_themselves(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs)
