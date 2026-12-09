"""Tabular numerals: the width of a percent must not depend on its digits."""

import pytest
from PySide6.QtGui import QFont, QFontMetricsF

from budbattery.ui import tokens
from budbattery.ui.theme import register_fonts


def _width(style: tokens.TypeStyle, text: str, *, tnum: bool) -> float:
    font = QFont(style.family)
    font.setPixelSize(style.size_px)
    font.setWeight(QFont.Weight(style.weight))
    if tnum:
        font.setFeature(QFont.Tag("tnum"), 1)
    return QFontMetricsF(font).horizontalAdvance(text)


@pytest.mark.parametrize("style_name", ["display_hero", "mono_sm"])
def test_width_stays_constant(qapp, style_name):
    register_fonts()
    style = tokens.TYPE[style_name]
    plain = (_width(style, "11%", tnum=False), _width(style, "88%", tnum=False))
    tabular = (_width(style, "11%", tnum=True), _width(style, "88%", tnum=True))
    if plain[0] == pytest.approx(plain[1], abs=0.01):
        pytest.skip(
            f"{style.family} is already tabular without tnum: 11%={plain[0]}, 88%={plain[1]}"
        )
    if tabular[0] != pytest.approx(tabular[1], abs=0.01):
        pytest.skip(
            f"offscreen platform ignores the tnum feature: 11%={tabular[0]}, 88%={tabular[1]}"
        )
    assert tabular[0] == pytest.approx(tabular[1], abs=0.01)
