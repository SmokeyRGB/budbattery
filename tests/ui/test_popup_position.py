"""Popup placement next to the tray and the height cap (change 05, spec tray-popup)."""

from PySide6.QtCore import QRect

from budbattery.ui.popup import (
    effective_work_area,
    has_position,
    max_popup_height,
    popup_position,
    taskbar_side,
)

FULL = QRect(0, 0, 1920, 1080)
MARGIN = 24
GAP = 8
W, H = 428, 400  # 380 px card plus the shadow margin on both sides


def place(tray, avail, height=H):
    return popup_position(tray, avail, FULL, W, height, MARGIN, GAP)


def test_bottom_taskbar():
    avail = QRect(0, 0, 1920, 1040)
    tray = QRect(1800, 1040, 24, 40)
    x, y = place(tray, avail)
    assert x == tray.right() + 1 - W + MARGIN
    # the visible card ends GAP above the taskbar
    assert y + H - MARGIN == avail.bottom() + 1 - GAP


def test_top_taskbar():
    avail = QRect(0, 40, 1920, 1040)
    tray = QRect(1800, 0, 24, 40)
    x, y = place(tray, avail)
    assert x == tray.right() + 1 - W + MARGIN
    assert y + MARGIN == avail.top() + GAP


def test_left_taskbar():
    avail = QRect(40, 0, 1880, 1080)
    tray = QRect(0, 1000, 40, 24)
    x, y = place(tray, avail)
    assert x + MARGIN == avail.left() + GAP
    assert y == tray.bottom() + 1 - H + MARGIN


def test_right_taskbar():
    avail = QRect(0, 0, 1880, 1080)
    tray = QRect(1880, 1000, 40, 24)
    x, y = place(tray, avail)
    assert x + W - MARGIN == avail.right() + 1 - GAP
    assert y == tray.bottom() + 1 - H + MARGIN


def test_empty_tray_goes_to_bottom_right_of_work_area():
    avail = QRect(0, 0, 1920, 1040)
    x, y = place(QRect(), avail)
    assert x + W - MARGIN == avail.right() + 1 - GAP
    assert y + H - MARGIN == avail.bottom() + 1 - GAP


def test_clamped_when_icon_is_near_the_screen_edge():
    avail = QRect(0, 0, 1920, 1040)
    # icon at the far left of a bottom taskbar: the card would start left of the screen
    x, _ = place(QRect(10, 1040, 24, 40), avail)
    assert x == avail.left() - MARGIN
    # icon at the far right: the card stays inside the work area
    x, _ = place(QRect(1900, 1040, 24, 40), avail)
    assert x == avail.right() + 1 - W + MARGIN


def test_max_height_is_work_area_minus_gaps_plus_shadow_margins():
    avail = QRect(0, 0, 1920, 1040)
    assert max_popup_height(avail, MARGIN, GAP) == 1040 - 2 * GAP + 2 * MARGIN


def test_window_at_max_height_keeps_the_card_inside_the_work_area():
    avail = QRect(0, 0, 1920, 1040)
    height = max_popup_height(avail, MARGIN, GAP)
    for tray in (QRect(1800, 1040, 24, 40), QRect()):
        _, y = place(tray, avail, height)
        card_top = y + MARGIN
        card_bottom = y + height - MARGIN
        assert card_top >= avail.top() + GAP
        assert card_bottom <= avail.bottom() + 1 - GAP


# --- auto-hidden taskbar: the work area equals the screen --------------------------------------


def test_auto_hide_bottom_clears_the_taskbar_when_it_shows():
    tray = QRect(1800, 1040, 24, 40)  # taskbar 40 px thick at the bottom edge
    t = 2 * (FULL.bottom() - tray.bottom()) + tray.height()
    assert t == 40
    x, y = place(tray, FULL)
    assert y + H - MARGIN == FULL.bottom() + 1 - t - GAP
    assert x == tray.right() + 1 - W + MARGIN


def test_auto_hide_top_puts_the_popup_below_the_tray_inside_the_screen():
    tray = QRect(1800, 0, 24, 40)
    t = 2 * (tray.top() - FULL.top()) + tray.height()
    x, y = place(tray, FULL)
    assert y + MARGIN == FULL.top() + t + GAP
    assert y + MARGIN >= tray.bottom() + 1
    assert y + H - MARGIN <= FULL.bottom() + 1
    assert x == tray.right() + 1 - W + MARGIN


def test_auto_hide_left_and_right():
    left = QRect(0, 1000, 40, 24)
    x, _ = place(left, FULL)
    assert x + MARGIN == FULL.left() + 40 + GAP
    right = QRect(1880, 1000, 40, 24)
    x, _ = place(right, FULL)
    assert x + W - MARGIN == FULL.right() + 1 - 40 - GAP


def test_auto_hide_shrinks_the_height_cap_the_same_way():
    tray = QRect(1800, 1040, 24, 40)
    area = effective_work_area(tray, FULL, FULL)
    assert area == QRect(0, 0, 1920, 1040)
    height = max_popup_height(area, MARGIN, GAP)
    _, y = place(tray, FULL, height)
    assert y + MARGIN >= area.top() + GAP
    assert y + height - MARGIN <= area.bottom() + 1 - GAP


def test_a_visible_taskbar_is_not_shrunk_again():
    avail = QRect(0, 0, 1920, 1040)
    assert effective_work_area(QRect(1800, 1040, 24, 40), avail, FULL) == avail


def test_hidden_taskbar_with_the_icon_partly_below_the_screen_is_not_shrunk():
    tray = QRect(1800, 1078, 24, 40)  # extends past the bottom edge
    assert effective_work_area(tray, FULL, FULL) == FULL
    x, y = place(tray, FULL)
    assert 0 - MARGIN <= x and x + W - MARGIN <= FULL.right() + 1
    assert 0 - MARGIN <= y and y + H - MARGIN <= FULL.bottom() + 1


def test_an_icon_far_from_every_edge_is_not_a_taskbar_icon():
    # e.g. in the overflow flyout: the estimate would exceed MAX_TASKBAR_PX
    tray = QRect(900, 700, 24, 40)
    assert taskbar_side(tray, FULL, FULL) == "bottom"
    assert effective_work_area(tray, FULL, FULL) == FULL


def test_the_thickness_estimate_is_limited_to_the_maximum():
    from budbattery.ui.popup import MAX_TASKBAR_PX

    at_max = QRect(1800, 1080 - 40 - (MAX_TASKBAR_PX - 40) // 2, 24, 40)  # t == MAX
    assert effective_work_area(at_max, FULL, FULL).height() == 1080 - MAX_TASKBAR_PX
    over = at_max.translated(0, -2)  # t == MAX + 4
    assert effective_work_area(over, FULL, FULL) == FULL


def test_taskbar_side():
    assert taskbar_side(QRect(), QRect(0, 0, 1920, 1040), FULL) == "bottom"
    assert taskbar_side(QRect(), QRect(0, 40, 1920, 1040), FULL) == "top"
    assert taskbar_side(QRect(), QRect(40, 0, 1880, 1080), FULL) == "left"
    assert taskbar_side(QRect(), QRect(0, 0, 1880, 1080), FULL) == "right"
    assert taskbar_side(QRect(), FULL, FULL) == "unknown"
    assert taskbar_side(QRect(960, 500, 24, 24), FULL, FULL) in ("bottom", "top", "left", "right")


def test_unknown_geometry_picks_the_corner_next_to_the_taskbar():
    bottom = QRect(0, 0, 1920, 1040)
    x, y = place(QRect(), bottom)
    assert (x + W - MARGIN, y + H - MARGIN) == (bottom.right() + 1 - GAP, bottom.bottom() + 1 - GAP)
    top = QRect(0, 40, 1920, 1040)  # taskbar on top: top-right
    x, y = place(QRect(), top)
    assert (x + W - MARGIN, y + MARGIN) == (top.right() + 1 - GAP, top.top() + GAP)
    left = QRect(40, 0, 1880, 1080)  # taskbar on the left: bottom-left
    x, y = place(QRect(), left)
    assert (x + MARGIN, y + H - MARGIN) == (left.left() + GAP, left.bottom() + 1 - GAP)
    right = QRect(0, 0, 1880, 1080)  # taskbar on the right: bottom-right
    x, y = place(QRect(), right)
    assert (x + W - MARGIN, y + H - MARGIN) == (right.right() + 1 - GAP, right.bottom() + 1 - GAP)
    x, y = place(QRect(), FULL)  # nothing known: bottom-right
    assert (x + W - MARGIN, y + H - MARGIN) == (FULL.right() + 1 - GAP, FULL.bottom() + 1 - GAP)


def test_has_position():
    assert not has_position(QRect())
    assert not has_position(QRect(0, 0, 1, 1))
    assert not has_position(QRect(10, 10, 24, 1))
    assert has_position(QRect(1800, 1040, 24, 40))


def test_a_one_by_one_rect_behaves_like_no_position():
    one = QRect(0, 0, 1, 1)
    for avail in (
        QRect(0, 0, 1920, 1040),  # taskbar at the bottom
        QRect(0, 40, 1920, 1040),  # top
        QRect(40, 0, 1880, 1080),  # left
        QRect(0, 0, 1880, 1080),  # right
        FULL,  # auto-hide
    ):
        assert place(one, avail) == place(QRect(), avail)
        assert taskbar_side(one, avail, FULL) == taskbar_side(QRect(), avail, FULL)
    assert effective_work_area(one, FULL, FULL) == FULL
