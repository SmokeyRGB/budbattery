"""Every file under ``assets/`` has a recorded, accepted licence (spec asset-licensing)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COLUMNS = [
    "Path",
    "Kind",
    "Author",
    "Source URL",
    "Licence",
    "Attribution needed",
    "Date checked",
]
EXEMPT_NAMES = {"LICENSES.md", "OFL.txt", "LICENSE", "LICENSE.txt"}
TEXT_NAMES = ("OFL.txt", "LICENSE", "LICENSE.txt")
FIXED_LICENCES = {"CC0-1.0", "Public domain", "OFL-1.1", "Apache-2.0", "MIT"}
CC_BY = re.compile(r"CC-BY-\d+(\.\d+)?")
NEEDS_TEXT = {"OFL-1.1", "Apache-2.0", "MIT"}


def _parse_rows(text: str) -> tuple[list[dict[str, str]], list[str]]:
    rows: list[dict[str, str]] = []
    problems: list[str] = []
    header_seen = False
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not header_seen:
            if cells != COLUMNS:
                problems.append(f"LICENSES.md table header must be: {' | '.join(COLUMNS)}")
                return rows, problems
            header_seen = True
            continue
        if all(set(c) <= {"-", ":", " "} for c in cells):
            continue  # separator row
        if len(cells) != len(COLUMNS):
            problems.append(f"LICENSES.md row has {len(cells)} columns, expected 7: {line}")
            continue
        rows.append(dict(zip(COLUMNS, cells, strict=True)))
    if not header_seen:
        problems.append("LICENSES.md has no table")
    return rows, problems


def check_assets(assets_dir: Path) -> list[str]:
    """Return human-readable problems; an empty list means the assets are fine."""
    root = assets_dir.parent
    licences_file = assets_dir / "LICENSES.md"
    if not licences_file.is_file():
        return [f"{licences_file.name} is missing"]
    rows, problems = _parse_rows(licences_file.read_text(encoding="utf-8"))

    recorded = set()
    for row in rows:
        path = row["Path"]
        licence = row["Licence"]
        recorded.add(path)
        for column in ("Kind", "Author", "Source URL", "Attribution needed", "Date checked"):
            if not row[column]:
                problems.append(f"{path}: '{column}' is empty")
        target = root / path
        if not target.is_file():
            problems.append(f"{path}: listed in LICENSES.md but the file does not exist")
        if licence not in FIXED_LICENCES and not CC_BY.fullmatch(licence):
            problems.append(f"{path}: licence '{licence}' is not accepted")
            continue
        if licence in NEEDS_TEXT and not any((target.parent / n).is_file() for n in TEXT_NAMES):
            problems.append(f"{path}: {licence} needs a licence text file next to it")
        if CC_BY.fullmatch(licence) and row["Attribution needed"].lower() != "yes":
            problems.append(f"{path}: {licence} requires 'Attribution needed' to be yes")

    for file in sorted(assets_dir.rglob("*")):
        if not file.is_file() or file.name in EXEMPT_NAMES:
            continue
        rel = file.relative_to(root).as_posix()
        if rel not in recorded:
            problems.append(f"{rel}: no row in LICENSES.md")
    return problems


HEADER = "| " + " | ".join(COLUMNS) + " |\n|---|---|---|---|---|---|---|\n"


def _make(tmp_path: Path, rows: list[str], files: list[str]) -> Path:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "LICENSES.md").write_text(HEADER + "".join(r + "\n" for r in rows), encoding="utf-8")
    for f in files:
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")
    return assets


def _row(path: str, licence: str, attribution: str = "no") -> str:
    cells = [path, "icon", "Someone", "https://example.org/x", licence, attribution, "2026-12-09"]
    return "| " + " | ".join(cells) + " |"


def test_empty_required_cell(tmp_path):
    row = "| assets/icons/a.svg | icon |  | https://example.org/x | CC0-1.0 | no | 2026-12-09 |"
    problems = check_assets(_make(tmp_path, [row], ["assets/icons/a.svg"]))
    assert problems == ["assets/icons/a.svg: 'Author' is empty"]


def test_repo_assets_have_no_problems():
    assert check_assets(ROOT / "assets") == []


def test_empty_table_is_fine(tmp_path):
    assert check_assets(_make(tmp_path, [], [])) == []


def test_unrecorded_file(tmp_path):
    assets = _make(tmp_path, [], ["assets/icons/new.svg"])
    problems = check_assets(assets)
    assert len(problems) == 1 and "assets/icons/new.svg" in problems[0]


def test_stale_row(tmp_path):
    assets = _make(tmp_path, [_row("assets/icons/gone.svg", "CC0-1.0")], [])
    problems = check_assets(assets)
    assert len(problems) == 1 and "assets/icons/gone.svg" in problems[0]


def test_rejected_licence(tmp_path):
    assets = _make(tmp_path, [_row("assets/icons/a.svg", "CC-BY-NC-4.0")], ["assets/icons/a.svg"])
    problems = check_assets(assets)
    assert len(problems) == 1 and "assets/icons/a.svg" in problems[0]
    assert "CC-BY-NC-4.0" in problems[0]


def test_font_licence_missing(tmp_path):
    row = _row("assets/fonts/F/F-Bold.ttf", "OFL-1.1")
    assets = _make(tmp_path, [row], ["assets/fonts/F/F-Bold.ttf"])
    problems = check_assets(assets)
    assert len(problems) == 1 and "licence text" in problems[0]


def test_font_licence_present(tmp_path):
    row = _row("assets/fonts/F/F-Bold.ttf", "OFL-1.1")
    assets = _make(tmp_path, [row], ["assets/fonts/F/F-Bold.ttf", "assets/fonts/F/OFL.txt"])
    assert check_assets(assets) == []


def test_apache_and_mit_need_text(tmp_path):
    rows = [_row("assets/icons/a.svg", "Apache-2.0"), _row("assets/other/b.svg", "MIT")]
    assets = _make(tmp_path, rows, ["assets/icons/a.svg", "assets/other/b.svg"])
    assert len(check_assets(assets)) == 2


def test_cc_by_recorded_without_attribution(tmp_path):
    row = _row("assets/icons/a.svg", "CC-BY-4.0", "no")
    problems = check_assets(_make(tmp_path, [row], ["assets/icons/a.svg"]))
    assert len(problems) == 1 and "Attribution needed" in problems[0]


def test_cc_by_recorded_with_attribution(tmp_path):
    row = _row("assets/icons/a.svg", "CC-BY-4.0", "yes")
    assert check_assets(_make(tmp_path, [row], ["assets/icons/a.svg"])) == []


def test_wrong_header_is_a_problem(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "LICENSES.md").write_text("| File | Kind |\n|---|---|\n", encoding="utf-8")
    assert any("header" in p for p in check_assets(assets))
