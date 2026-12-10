"""Translation calls stay extractable by `pyside6-lupdate` (found in change 05, task 7.1).

lupdate does not follow an alias such as `tr = QCoreApplication.translate`: it reads
`tr("Popup", "text")` as the source text "Popup", so the real strings never reach the .ts file.
"""

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
_ALIAS = re.compile(r"=\s*QCoreApplication\.translate\s*(?:#.*)?$")


def test_no_alias_for_translate():
    hits = [
        f"{path.relative_to(SRC).as_posix()}:{number}"
        for path in sorted(SRC.rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if _ALIAS.search(line)
    ]
    assert hits == []
