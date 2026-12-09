"""UI code uses tokens only: no hex colour literals outside tokens.py."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_HEX = re.compile(r"#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?\b")


def _files(root: Path):
    ui = root / "src" / "budbattery" / "ui"
    if ui.is_dir():
        yield from (p for p in ui.rglob("*.py") if p.name != "tokens.py")
    spikes = root / "spikes"
    if spikes.is_dir():
        yield from spikes.rglob("*.py")
    for top in (root / "src", spikes):
        if top.is_dir():
            yield from top.rglob("*.qml")


def find_literal_colours(root: Path) -> list[str]:
    """Return "<relative path>:<line>: <match>" for every hex colour literal found."""
    hits = []
    for path in sorted(set(_files(root))):
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), start=1):
            for match in _HEX.finditer(line):
                rel = path.relative_to(root).as_posix()
                hits.append(f"{rel}:{number}: {match.group()}")
    return hits


def test_repo_has_no_literal_colours():
    assert find_literal_colours(REPO) == []


def test_qml_literal_is_found(tmp_path):
    qml = tmp_path / "src" / "budbattery" / "ui" / "x.qml"
    qml.parent.mkdir(parents=True)
    qml.write_text('Rectangle { color: "#FFFFFF" }\n', encoding="utf-8")
    assert find_literal_colours(tmp_path) == ["src/budbattery/ui/x.qml:1: #FFFFFF"]


def test_tokens_file_is_excluded(tmp_path):
    tokens = tmp_path / "src" / "budbattery" / "ui" / "tokens.py"
    tokens.parent.mkdir(parents=True)
    tokens.write_text('X = "#FFFFFF"\n', encoding="utf-8")
    assert find_literal_colours(tmp_path) == []
