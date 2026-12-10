"""Token drift test against the design document, status mapping and contrast maths."""

import dataclasses
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from budbattery.ui import tokens
from budbattery.ui.tokens import Status, contrast_ratio, level_status

DOC = Path(__file__).resolve().parents[2] / "design" / "budbattery_design_system.md"

_BEZIERS = {"ease-out": (0.0, 0.0, 0.58, 1.0)}


def _bezier(text: str) -> tuple[float, ...]:
    if text in _BEZIERS:
        return _BEZIERS[text]
    m = re.fullmatch(r"cubic-bezier\(([^)]*)\)", text)
    if not m:
        raise ValueError(f"unsupported timing function: {text!r}")
    return tuple(float(x) for x in m.group(1).split(","))


def _unit(text: str, unit: str, kind: type) -> int | float:
    if not (isinstance(text, str) and text.endswith(unit)):
        raise ValueError(f"expected a value in {unit}: {text!r}")
    return kind(text[: -len(unit)])


def doc_values(path: Path) -> dict[str, object]:
    """Flat dotted path -> normalised value from every fenced yaml block of the document."""
    text = path.read_text(encoding="utf-8")
    merged: dict = {}
    for block in re.findall(r"```yaml\n(.*?)```", text, re.S):
        merged.update(yaml.safe_load(block))
    flat: dict[str, object] = {}
    for mode, colours in merged["colors"].items():
        for name, value in colours.items():
            flat[f"colors.{mode}.{name}"] = value.upper()
    for name, style in merged["typography"].items():
        feature = style.get("fontFeature")
        if feature not in (None, "tnum"):
            raise ValueError(f"unsupported fontFeature: {feature!r}")
        flat[f"typography.{name}.fontFamily"] = style["fontFamily"]
        flat[f"typography.{name}.fontSize"] = _unit(style["fontSize"], "px", int)
        flat[f"typography.{name}.fontWeight"] = style["fontWeight"]
        flat[f"typography.{name}.lineHeight"] = _unit(style["lineHeight"], "px", int)
        flat[f"typography.{name}.letterSpacing"] = _unit(style["letterSpacing"], "em", float)
        flat[f"typography.{name}.tabular"] = feature == "tnum"
    for name, value in merged["spacing"].items():
        flat[f"spacing.{name}"] = _unit(value, "px", int)
    for name, value in merged["rounded"].items():
        flat[f"rounded.{name}"] = _unit(value, "px", int)
    for name, motion in merged["motion"].items():
        flat[f"motion.{name}.duration"] = _unit(motion["duration"], "ms", int)
        flat[f"motion.{name}.delay"] = _unit(motion["delay"], "ms", int)
        flat[f"motion.{name}.timingFunction"] = _bezier(motion["timingFunction"])
    for name, value in merged["sizes"].items():
        flat[f"sizes.{name}"] = _unit(value, "px", int) if isinstance(value, str) else value
    flat["shadow.colour"] = merged["shadow"]["colour"].upper()
    flat["shadow.menu-alphas"] = tuple(merged["shadow"]["menu-alphas"])
    focus = merged["focus"]
    flat["focus.ring-width"] = _unit(focus["ring-width"], "px", int)
    flat["focus.ring-offset"] = _unit(focus["ring-offset"], "px", int)
    flat["focus.ring-color"] = focus["ring-color"]
    for name, value in merged["taskbar"].items():
        flat[f"taskbar.{name}"] = value.upper()
    return flat


def _kebab(name: str) -> str:
    return name.replace("_", "-")


def code_values() -> dict[str, object]:
    """The same flat dotted paths, built from tokens.py."""
    flat: dict[str, object] = {}
    for mode, palette in (("light", tokens.LIGHT), ("dark", tokens.DARK)):
        for field in dataclasses.fields(palette):
            flat[f"colors.{mode}.{_kebab(field.name)}"] = getattr(palette, field.name)
    for name, s in tokens.TYPE.items():
        key = f"typography.{_kebab(name)}"
        flat[f"{key}.fontFamily"] = s.family
        flat[f"{key}.fontSize"] = s.size_px
        flat[f"{key}.fontWeight"] = s.weight
        flat[f"{key}.lineHeight"] = s.line_height_px
        flat[f"{key}.letterSpacing"] = s.letter_spacing_em
        flat[f"{key}.tabular"] = s.tabular
    for name, value in tokens.SPACING.items():
        flat[f"spacing.{_kebab(name)}"] = value
    for name, value in tokens.RADII.items():
        flat[f"rounded.{'DEFAULT' if name == 'default' else _kebab(name)}"] = value
    for name, m in tokens.MOTION.items():
        key = f"motion.{_kebab(name)}"
        flat[f"{key}.duration"] = m.duration_ms
        flat[f"{key}.delay"] = m.delay_ms
        flat[f"{key}.timingFunction"] = m.bezier
    for name, value in tokens.SIZES.items():
        flat[f"sizes.{_kebab(name)}"] = value
    flat["shadow.colour"] = tokens.SHADOW_COLOUR
    flat["shadow.menu-alphas"] = tokens.MENU_SHADOW_ALPHA
    flat["focus.ring-width"] = tokens.FOCUS.ring_width_px
    flat["focus.ring-offset"] = tokens.FOCUS.ring_offset_px
    flat["focus.ring-color"] = tokens.FOCUS.ring_color
    for name, value in tokens.TASKBAR.items():
        flat[f"taskbar.{name}"] = value
    return flat


def mismatches(doc: dict[str, object], code: dict[str, object]) -> list[str]:
    """Every difference between document and code, each naming its dotted path."""
    out = []
    for path in sorted(doc.keys() | code.keys()):
        if path not in code:
            out.append(f"{path}: in the design document only ({doc[path]!r})")
        elif path not in doc:
            out.append(f"{path}: in code only ({code[path]!r})")
        elif doc[path] != code[path]:
            out.append(f"{path}: document {doc[path]!r} != code {code[path]!r}")
    return out


def test_values_agree():
    assert mismatches(doc_values(DOC), code_values()) == []


def test_document_edited_without_code(tmp_path):
    text = DOC.read_text(encoding="utf-8")
    edited = text.replace(f'healthy: "{tokens.LIGHT.healthy}"', 'healthy: "#000001"', 1)
    assert edited != text
    copy = tmp_path / "design.md"
    copy.write_text(edited, encoding="utf-8")
    found = mismatches(doc_values(copy), code_values())
    assert len(found) == 1
    assert "colors.light.healthy" in found[0]


def test_token_only_in_document_is_reported():
    doc = doc_values(DOC)
    doc["spacing.gutter-xxl"] = 99
    assert any("spacing.gutter-xxl" in m for m in mismatches(doc, code_values()))


def test_token_only_in_code_is_reported():
    code = code_values()
    code["rounded.huge"] = 99
    assert any("rounded.huge" in m for m in mismatches(doc_values(DOC), code))


def test_a_size_edited_in_the_document_is_reported(tmp_path):
    text = DOC.read_text(encoding="utf-8")
    edited = text.replace("popup-card-width: 380px", "popup-card-width: 390px", 1)
    assert edited != text
    copy = tmp_path / "design.md"
    copy.write_text(edited, encoding="utf-8")
    found = mismatches(doc_values(copy), code_values())
    assert len(found) == 1
    assert "sizes.popup-card-width" in found[0]


def test_unknown_timing_keyword_fails(tmp_path):
    text = DOC.read_text(encoding="utf-8").replace(
        "timingFunction: ease-out", "timingFunction: linear"
    )
    copy = tmp_path / "design.md"
    copy.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="linear"):
        doc_values(copy)


@pytest.mark.parametrize(
    ("level", "status"),
    [
        (100, Status.HEALTHY),
        (31, Status.HEALTHY),
        (30, Status.WARNING),
        (16, Status.WARNING),
        (15, Status.CRITICAL),
        (0, Status.CRITICAL),
    ],
)
def test_boundaries(level, status):
    assert level_status(level, connected=True) == status


def test_disconnected_overrides_level():
    assert level_status(90, connected=False) == Status.DISCONNECTED


def test_no_level_is_disconnected():
    assert level_status(None, connected=True) == Status.DISCONNECTED


@pytest.mark.parametrize("level", [101, -1])
def test_level_out_of_range(level):
    with pytest.raises(ValueError):
        level_status(level, connected=True)


def test_contrast_known_pairs():
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21, abs=0.005)
    assert contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21, abs=0.005)
    assert contrast_ratio("#336699", "#336699") == pytest.approx(1)


def test_tokens_import_without_qt():
    code = (
        "import sys\n"
        "import budbattery.ui.tokens\n"
        "bad = sorted(m for m in sys.modules if m.split('.')[0].startswith(('PySide', 'Qt')))\n"
        "assert not bad, bad\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
