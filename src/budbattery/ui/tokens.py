"""Design tokens in code: colours, type, spacing, radii, motion, focus, taskbar samples.

Qt-free on purpose. Every value is checked against the YAML blocks in
`design/budbattery_design_system.md` by `tests/ui/test_tokens.py`; change both together.
"""

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class Palette:
    """One colour per role, `#RRGGBB`."""

    primary: str
    on_primary: str
    primary_container: str
    on_primary_container: str
    secondary: str
    on_secondary: str
    secondary_container: str
    on_secondary_container: str
    background: str
    on_background: str
    surface: str
    surface_dim: str
    surface_bright: str
    surface_container_lowest: str
    surface_container_low: str
    surface_container: str
    surface_container_high: str
    surface_container_highest: str
    on_surface: str
    surface_variant: str
    on_surface_variant: str
    outline: str
    outline_variant: str
    healthy: str
    on_healthy: str
    healthy_container: str
    on_healthy_container: str
    warning: str
    on_warning: str
    warning_container: str
    on_warning_container: str
    critical: str
    on_critical: str
    critical_container: str
    on_critical_container: str
    disconnected: str
    on_disconnected: str
    disconnected_container: str
    on_disconnected_container: str
    error: str
    on_error: str


LIGHT = Palette(
    primary="#233662",
    on_primary="#FFFFFF",
    primary_container="#DCE2F9",
    on_primary_container="#151B2C",
    secondary="#585E72",
    on_secondary="#FFFFFF",
    secondary_container="#EBEDF7",
    on_secondary_container="#2A3042",
    background="#F7F6F3",
    on_background="#181C22",
    surface="#F7F6F3",
    surface_dim="#E6E5E0",
    surface_bright="#FFFFFF",
    surface_container_lowest="#FFFFFF",
    surface_container_low="#F1F0EC",
    surface_container="#EAE9E4",
    surface_container_high="#E2E1DC",
    surface_container_highest="#D9D8D2",
    on_surface="#181C22",
    surface_variant="#E1E2EC",
    on_surface_variant="#4F535C",
    outline="#74777F",
    outline_variant="#D4D5DC",
    healthy="#146C43",
    on_healthy="#FFFFFF",
    healthy_container="#D3F4E2",
    on_healthy_container="#06371F",
    warning="#C25700",
    on_warning="#FFFFFF",
    warning_container="#FCE6D2",
    on_warning_container="#461E00",
    critical="#B42318",
    on_critical="#FFFFFF",
    critical_container="#FEE4E2",
    on_critical_container="#550D08",
    disconnected="#5B616E",
    on_disconnected="#FFFFFF",
    disconnected_container="#E8EAEE",
    on_disconnected_container="#2B2F36",
    error="#B42318",
    on_error="#FFFFFF",
)


DARK = Palette(
    primary="#B3C5FA",
    on_primary="#1C2F5A",
    primary_container="#334572",
    on_primary_container="#DAE2FF",
    secondary="#C0C6DD",
    on_secondary="#2A3042",
    secondary_container="#2D3240",
    on_secondary_container="#DCE2F9",
    background="#101318",
    on_background="#E6E8EE",
    surface="#14171D",
    surface_dim="#0E1015",
    surface_bright="#2A2E37",
    surface_container_lowest="#0C0E13",
    surface_container_low="#191D24",
    surface_container="#1E222B",
    surface_container_high="#262B35",
    surface_container_highest="#303642",
    on_surface="#E6E8EE",
    surface_variant="#2E333E",
    on_surface_variant="#AEB4C0",
    outline="#8B919E",
    outline_variant="#2F3440",
    healthy="#5FD397",
    on_healthy="#05331C",
    healthy_container="#0F4D2F",
    on_healthy_container="#C7F6DC",
    warning="#F5A65B",
    on_warning="#421D00",
    warning_container="#5C2B00",
    on_warning_container="#FCE6D2",
    critical="#F9897E",
    on_critical="#540B06",
    critical_container="#7A1610",
    on_critical_container="#FEE4E2",
    disconnected="#9AA0AC",
    on_disconnected="#1D2026",
    disconnected_container="#2A2E37",
    on_disconnected_container="#D4D7DF",
    error="#F9897E",
    on_error="#540B06",
)


@dataclass(frozen=True)
class TypeStyle:
    """One text style. `letter_spacing_em` is in em; `tabular` turns on `tnum`."""

    family: str
    size_px: int
    weight: int
    line_height_px: int
    letter_spacing_em: float
    tabular: bool


TYPE: dict[str, TypeStyle] = {
    "display_hero": TypeStyle("Plus Jakarta Sans", 44, 700, 48, -0.03, True),
    "display_hero_mobile": TypeStyle("Plus Jakarta Sans", 32, 700, 36, -0.02, True),
    "headline_lg": TypeStyle("Plus Jakarta Sans", 22, 600, 28, -0.015, False),
    "title_md": TypeStyle("Plus Jakarta Sans", 15, 600, 20, -0.01, False),
    "body_md": TypeStyle("Instrument Sans", 14, 400, 20, 0.0, False),
    "body_sm": TypeStyle("Instrument Sans", 12, 400, 16, 0.005, False),
    "label_lg": TypeStyle("Instrument Sans", 13, 500, 18, 0.005, False),
    "label_sm": TypeStyle("Instrument Sans", 11, 500, 14, 0.02, False),
    "mono_sm": TypeStyle("Instrument Sans", 12, 500, 16, 0.0, True),
}

SPACING: dict[str, int] = {
    "gutter_xs": 4,
    "gutter_sm": 8,
    "gutter_md": 12,
    "gutter_lg": 16,
    "gutter_xl": 24,
    "section": 24,
    "page_margin": 20,
}

RADII: dict[str, int] = {
    "bar": 4,
    "sm": 6,
    "default": 8,
    "md": 10,
    "lg": 12,
    "full": 9999,
}

# Fixed sizes of the popup and its parts, in px (opacities are unitless). Added by change 05.
SIZES: dict[str, int | float] = {
    "popup_card_width": 380,
    "reminders_window_width": 520,  # change 09
    "settings_window_width": 520,  # change 10
    "toggle_width": 40,  # change 10
    "toggle_height": 24,  # change 10
    "toggle_knob": 16,  # change 10
    "level_field_width": 56,  # change 09
    "scroll_bar_width": 8,  # change 09
    "icon_sm": 16,
    "icon_md": 18,
    "icon_lg": 20,
    "icon_xl": 24,
    "header_height": 32,
    "footer_height": 28,
    "subgroup_height": 28,
    "icon_button": 32,
    "text_button_height": 28,
    "bar_height": 8,
    "row_bar_height": 4,
    "popup_enter_offset": 6,
    "shadow_offset_y": 12,
    "shadow_opacity_light": 0.14,
    "shadow_opacity_dark": 0.45,
    "disabled_opacity": 0.38,  # change 08: a disabled control (design/components/code.html)
    "hover_opacity": 0.9,  # change 08: a filled button under the pointer
}

# Shadows are black in both modes; the tray menu draws its shadow in rings of these alphas
# (0-255, outermost first). Added by change 05.
SHADOW_COLOUR = "#000000"
MENU_SHADOW_ALPHA: tuple[int, ...] = (1, 1, 2, 2, 3, 3, 4, 4)


@dataclass(frozen=True)
class Motion:
    """One transition: duration and delay in ms, cubic Bezier control points."""

    duration_ms: int
    delay_ms: int
    bezier: tuple[float, float, float, float]


MOTION: dict[str, Motion] = {
    "state_change": Motion(120, 0, (0.0, 0.0, 0.58, 1.0)),
    "popup_enter": Motion(180, 0, (0.16, 1.0, 0.3, 1.0)),
    "bar_ease": Motion(280, 0, (0.2, 0.0, 0.0, 1.0)),
    "dialog_enter": Motion(220, 0, (0.16, 1.0, 0.3, 1.0)),
}


@dataclass(frozen=True)
class Focus:
    """Keyboard focus ring. `ring_color` is a palette role name."""

    ring_width_px: int
    ring_offset_px: int
    ring_color: str


FOCUS = Focus(2, 2, "primary")

# Windows 10 default taskbar colours, for the tray icon contrast test and render sheet only.
TASKBAR: dict[str, str] = {"light": "#EEEEEE", "dark": "#101010"}

# Present on Windows 10 and 11; used when a bundled font cannot be loaded.
FALLBACK_FAMILY = "Segoe UI"


class Status(StrEnum):
    """Battery status shown by colour."""

    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    DISCONNECTED = "disconnected"


def level_status(level: int | None, connected: bool) -> Status:
    """Map a battery level to its status; not connected or no level is disconnected."""
    if not connected or level is None:
        return Status.DISCONNECTED
    if not 0 <= level <= 100:
        raise ValueError(f"battery level out of range: {level}")
    if level >= 31:
        return Status.HEALTHY
    if level >= 16:
        return Status.WARNING
    return Status.CRITICAL


def _luminance(colour: str) -> float:
    """WCAG 2.x relative luminance of `#RRGGBB`."""
    channels = []
    for i in (1, 3, 5):
        c = int(colour[i : i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    """WCAG 2.x contrast ratio of two `#RRGGBB` colours, from 1 to 21."""
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)
