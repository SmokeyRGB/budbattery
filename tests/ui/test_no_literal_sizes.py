"""UI code uses size tokens only: no bare pixel sizes in the QML files (0 and 1 are allowed)."""

import re
from pathlib import Path

QML = Path(__file__).resolve().parents[2] / "src" / "budbattery" / "ui" / "qml"
_SIZE = re.compile(
    r"\b(?:width|height|implicitWidth|implicitHeight|size|pixelSize|barHeight|cardWidth"
    r"|shadowVerticalOffset|shadowOpacity|radius|spacing|margins?|padding)"
    r"\s*:\s*(\d+(?:\.\d+)?)\b"
)


def find_literal_sizes(folder: Path) -> list[str]:
    """Return "<file>:<line>: <match>" for every size literal other than 0 and 1."""
    hits = []
    for path in sorted(folder.glob("*.qml")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for match in _SIZE.finditer(line):
                if float(match.group(1)) not in (0, 1):
                    hits.append(f"{path.name}:{number}: {match.group()}")
    return hits


def test_qml_has_no_literal_sizes():
    assert list(QML.glob("*.qml"))
    assert find_literal_sizes(QML) == []


def test_a_literal_size_is_found(tmp_path):
    (tmp_path / "x.qml").write_text(
        "Item {\n    width: 380\n    border.width: 1\n    spacing: 0\n    radius: 4.5\n}\n",
        encoding="utf-8",
    )
    assert find_literal_sizes(tmp_path) == ["x.qml:2: width: 380", "x.qml:5: radius: 4.5"]


def test_tokens_are_not_flagged(tmp_path):
    (tmp_path / "x.qml").write_text(
        "Item { width: Theme.size.iconLg; height: parent.height }\n", encoding="utf-8"
    )
    assert find_literal_sizes(tmp_path) == []
