"""fill(): one-pass placeholder substitution (change 05, design D1)."""

import dataclasses

from budbattery.ui import tokens
from budbattery.ui.popup_view import CardView, PopupView, RowView
from budbattery.ui.text import camel, fill


def test_fill_replaces_placeholders():
    assert fill("%1 — %2%", "A", "84") == "A — 84%"


def test_argument_containing_a_placeholder_is_not_expanded_again():
    assert fill("%1 %2", "%2", "x") == "%2 x"


def test_fill_needs_no_application():
    assert fill("no placeholders") == "no placeholders"


def test_camel_converts_snake_case():
    assert camel("gutter_xl") == "gutterXl"
    assert camel("popup_card_width") == "popupCardWidth"
    assert camel("surface") == "surface"


def _legacy_theme_camel(name):  # the helper theme.py used to have
    head, *rest = name.split("_")
    return head + "".join(part.capitalize() for part in rest)


def test_camel_matches_the_old_helpers_for_every_key_in_use():
    keys = {f.name for f in dataclasses.fields(tokens.Palette)}
    keys |= set(tokens.TYPE) | set(tokens.SPACING) | set(tokens.RADII) | set(tokens.SIZES)
    keys |= set(tokens.MOTION)
    for view_class in (PopupView, CardView, RowView):
        keys |= {f.name for f in dataclasses.fields(view_class)}
    assert keys
    for key in keys:
        assert camel(key) == _legacy_theme_camel(key), key
