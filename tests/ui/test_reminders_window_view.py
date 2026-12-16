"""Reminders window rows and checks (change 09, task 7.1; design D4, spec reminder-settings)."""

import pytest

from budbattery.reminders import Action, Rule
from budbattery.ui.reminders_window import check_rule, parse_level, rule_rows

TONE, DIALOG, TOAST = Action.TONE, Action.DIALOG, Action.TOAST


def test_rows_are_sorted_highest_level_first(tmp_path):
    rules = [
        Rule(15, frozenset({TONE})),
        Rule(40, frozenset({TOAST})),
        Rule(20, frozenset({TOAST})),
    ]
    assert [r["level"] for r in rule_rows(rules, tmp_path)] == [40, 20, 15]


def test_status_per_level(tmp_path):
    rules = [Rule(15, frozenset({TONE})), Rule(20, frozenset({TONE})), Rule(40, frozenset({TONE}))]
    status = {r["level"]: r["status"] for r in rule_rows(rules, tmp_path)}
    assert status == {15: "critical", 20: "warning", 40: "healthy"}


def test_the_default_rule_row(tmp_path):
    (row,) = rule_rows([Rule(15, frozenset({TONE}))], tmp_path)
    assert row == {
        "level": 15,
        "status": "critical",
        "actionsText": "Tone",
        "toneName": "Chime",
        "toneMissing": False,
    }


def test_actions_text_order_is_tone_dialog_toast(tmp_path):
    (row,) = rule_rows([Rule(30, frozenset({TOAST, DIALOG, TONE}), "bird")], tmp_path)
    assert row["actionsText"] == "Tone · Dialog · Toast"
    assert row["toneName"] == "Bird"


def test_two_rules_of_the_spec_scenario(tmp_path):
    rules = [Rule(20, frozenset({DIALOG, TOAST})), Rule(40, frozenset({TOAST, TONE}), "bird")]
    first, second = rule_rows(rules, tmp_path)
    assert (first["level"], first["actionsText"], first["toneName"]) == (40, "Tone · Toast", "Bird")
    assert (second["level"], second["actionsText"], second["toneName"]) == (
        20,
        "Dialog · Toast",
        "No tone",
    )
    assert second["toneMissing"] is False


def test_a_rule_without_the_tone_action_ignores_its_stored_tone(tmp_path):
    (row,) = rule_rows([Rule(30, frozenset({TOAST}), "custom/gone.wav")], tmp_path)
    assert row["toneName"] == "No tone"
    assert row["toneMissing"] is False


def test_a_missing_uploaded_tone_is_marked(tmp_path):
    (tmp_path / "here.wav").write_bytes(b"x")
    present, gone = rule_rows(
        [
            Rule(40, frozenset({TONE}), "custom/here.wav"),
            Rule(20, frozenset({TONE}), "custom/gone.ogg"),
        ],
        tmp_path,
    )
    assert (present["toneName"], present["toneMissing"]) == ("here", False)
    assert (gone["toneName"], gone["toneMissing"]) == ("gone", True)


@pytest.mark.parametrize("text", ["", "0", "100", "abc", "-5", "1.5", " 5", "²", "007x"])
def test_level_range_message(text):
    assert check_rule(text, {TONE}, []) == "Battery level must be between 1% and 99%."


@pytest.mark.parametrize("text, level", [("1", 1), ("99", 99), ("07", 7), ("20", 20)])
def test_valid_levels_parse(text, level):
    assert parse_level(text) == level
    assert check_rule(text, {TONE}, []) is None


def test_duplicate_message():
    assert check_rule("15", {TONE}, [15, 40]) == "A rule at 15% already exists for this device."


def test_no_action_message():
    assert (
        check_rule("20", set(), [15])
        == "Keep at least one action selected (Tone, Dialog, or Toast)."
    )


def test_the_checks_come_in_the_order_level_duplicate_actions():
    assert check_rule("0", set(), [0]).startswith("Battery level")
    assert check_rule("15", set(), [15]).startswith("A rule at 15%")
    assert check_rule("15", set(), [40]).startswith("Keep at least one action")
