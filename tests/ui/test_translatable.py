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


_DIALOG_CALLS = {
    "getOpenFileName",
    "getOpenFileNames",
    "getSaveFileName",
    "setText",
    "setToolTip",
    "setWindowTitle",
    "setLabelText",
    "showMessage",
    "setInformativeText",
}
_CHECKED = (
    "budbattery/ui/custom_tones.py",
    "budbattery/ui/reminders_window.py",
    "budbattery/ui/settings_window.py",
)


def test_no_user_visible_literal_is_passed_untranslated_to_a_qt_call():
    """A string literal given straight to a dialog or label call never reaches the .ts file
    (found in change 09: the file dialog's filter). Wrap it in `QCoreApplication.translate`."""
    import ast

    hits = []
    for name in _CHECKED:
        path = SRC / name
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            called = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if called not in _DIALOG_CALLS:
                continue
            for arg in node.args:
                if (
                    isinstance(arg, ast.Constant)
                    and isinstance(arg.value, str)
                    and re.search(r"[A-Za-z]{2}", arg.value)
                ):
                    hits.append(f"{name}:{arg.lineno}: {arg.value!r}")
    assert hits == []
