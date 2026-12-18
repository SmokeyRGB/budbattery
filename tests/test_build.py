"""The packaging script's pure helpers (change 11, design D4-D7). No real build."""

import importlib.util
import struct
import sys
import zipfile
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "build.py"
spec = importlib.util.spec_from_file_location("budbattery_build", TOOL)
build = importlib.util.module_from_spec(spec)
sys.modules["budbattery_build"] = build
spec.loader.exec_module(build)

NOTICES = (
    "Bundled PySide6 version: 6.12.1\n"
    "Qt: see licenses/LGPL-3.0.txt and licenses/GPL-3.0.txt\n"
    "FFmpeg: licenses/LGPL-2.1.txt, again licenses/LGPL-3.0.txt\n"
)


def write(path: Path, text: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo(root: Path) -> Path:
    write(root / "assets" / "fonts" / "a.ttf")
    write(root / "assets" / "tones" / "chime.wav")
    write(root / "assets" / "LICENSES.md")
    qml = root / "src" / "budbattery" / "ui" / "qml"
    write(qml / "Popup.qml")
    write(qml / "Toggle.qml")
    write(qml / "notes.txt")
    return root


def make_bundle(folder: Path, required: list[str]) -> None:
    for rel in required:
        write(folder / rel)


def test_read_version(tmp_path):
    p = tmp_path / "pyproject.toml"
    p.write_text('[project]\nname = "x"\nversion = "0.1.0"\n', encoding="utf-8")
    assert build.read_version(p) == "0.1.0"


@pytest.mark.parametrize("bad", ["1.2", "1.2.x"])
def test_read_version_rejects_bad(tmp_path, bad):
    p = tmp_path / "pyproject.toml"
    p.write_text(f'[project]\nversion = "{bad}"\n', encoding="utf-8")
    with pytest.raises(build.BuildError, match="1.2"):
        build.read_version(p)


def test_read_version_missing(tmp_path):
    p = tmp_path / "pyproject.toml"
    p.write_text('[project]\nname = "x"\n', encoding="utf-8")
    with pytest.raises(build.BuildError):
        build.read_version(p)


def test_real_pyproject_version():
    version = build.read_version(build.REPO / "pyproject.toml")
    assert build.VERSION_RE.match(version)


def test_version_info_text():
    text = build.version_info_text("0.1.0")
    for part in (
        "filevers=(0, 1, 0, 0)",
        "prodvers=(0, 1, 0, 0)",
        'StringStruct("FileDescription", "budbattery")',
        'StringStruct("ProductName", "budbattery")',
        '"0.1.0"',
    ):
        assert part in text
    assert "CompanyName" not in text
    assert "LegalCopyright" not in text
    compile(text, "v", "eval")
    with pytest.raises(build.BuildError):
        build.version_info_text("0.1")


def test_notice_helpers():
    assert build.notice_licence_files(NOTICES) == [
        "licenses/LGPL-3.0.txt",
        "licenses/GPL-3.0.txt",
        "licenses/LGPL-2.1.txt",
    ]
    assert build.notices_pyside_version(NOTICES) == "6.12.1"
    assert build.notices_pyside_version("nothing here\n") is None


def test_required_files(tmp_path):
    repo = make_repo(tmp_path)
    req = build.required_files(repo, NOTICES)
    assert req[:7] == [
        "budbattery.exe",
        "LICENSE",
        "THIRD-PARTY-NOTICES.txt",
        "licenses/LGPL-3.0.txt",
        "licenses/GPL-3.0.txt",
        "licenses/LGPL-2.1.txt",
        "licenses/Python-LICENSE.txt",
    ]
    assert req[7:] == [
        "_internal/assets/LICENSES.md",
        "_internal/assets/fonts/a.ttf",
        "_internal/assets/tones/chime.wav",
        "_internal/budbattery/ui/qml/Popup.qml",
        "_internal/budbattery/ui/qml/Toggle.qml",
        *build.QT_REQUIRED,
    ]
    assert not any("notes.txt" in r for r in req)


def test_required_files_python_licence_not_duplicated(tmp_path):
    repo = make_repo(tmp_path)
    req = build.required_files(repo, NOTICES + "licenses/Python-LICENSE.txt\n")
    assert req.count("licenses/Python-LICENSE.txt") == 1


def test_check_bundle(tmp_path):
    repo = make_repo(tmp_path / "repo")
    req = build.required_files(repo, NOTICES)
    folder = tmp_path / "budbattery"
    make_bundle(folder, req)
    assert build.check_bundle(folder, req) == []
    for rel in (
        "_internal/budbattery/ui/qml/Popup.qml",
        "_internal/assets/tones/chime.wav",
        "_internal/PySide6/avcodec-63.dll",
        "licenses/LGPL-2.1.txt",
    ):
        (folder / rel).unlink()
        assert build.check_bundle(folder, req) == [rel]
        write(folder / rel)


def make_licence_sources(repo: Path) -> Path:
    write(repo / "LICENSE", "mine")
    write(repo / "packaging" / "THIRD-PARTY-NOTICES.txt", NOTICES)
    write(repo / "packaging" / "licenses" / "LGPL-3.0.txt", "l3")
    write(repo / "packaging" / "licenses" / "GPL-3.0.txt", "g3")
    py = repo / "py" / "LICENSE.txt"
    write(py, "py")
    return py


def test_copy_licences(tmp_path):
    repo = tmp_path / "repo"
    py = make_licence_sources(repo)
    folder = tmp_path / "out"
    folder.mkdir()
    build.copy_licences(repo, folder, py)
    assert (folder / "LICENSE").read_text() == "mine"
    assert (folder / "THIRD-PARTY-NOTICES.txt").read_text() == NOTICES
    assert (folder / "licenses" / "LGPL-3.0.txt").read_text() == "l3"
    assert (folder / "licenses" / "GPL-3.0.txt").read_text() == "g3"
    assert (folder / "licenses" / "Python-LICENSE.txt").read_text() == "py"


def test_copy_licences_missing_sources(tmp_path):
    repo = tmp_path / "repo"
    py = make_licence_sources(repo)
    folder = tmp_path / "out"
    folder.mkdir()
    with pytest.raises(build.BuildError, match="nope"):
        build.copy_licences(repo, folder, tmp_path / "nope" / "LICENSE.txt")
    (repo / "packaging" / "licenses" / "LGPL-3.0.txt").unlink()
    (repo / "packaging" / "licenses" / "GPL-3.0.txt").unlink()
    (repo / "packaging" / "licenses").rmdir()
    with pytest.raises(build.BuildError, match="licenses"):
        build.copy_licences(repo, folder, py)


def test_write_zip(tmp_path):
    folder = tmp_path / "budbattery"
    write(folder / "b.txt", "bee")
    write(folder / "a" / "z.txt", "zed")
    write(folder / "a.txt", "ay")
    zip_path = tmp_path / "out.zip"
    zip_path.write_text("old", encoding="utf-8")
    build.write_zip(folder, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        assert names == sorted(names)
        assert names == ["budbattery/a.txt", "budbattery/a/z.txt", "budbattery/b.txt"]
        assert zf.read("budbattery/a/z.txt") == b"zed"
    assert {p.name for p in tmp_path.iterdir()} == {"budbattery", "out.zip"}


def png_bytes(size: int) -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QColor, QImage

    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(QColor(10, 200, 30, 255))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    return bytes(buffer.data())


def test_write_ico_round_trip(qapp, tmp_path):
    path = tmp_path / "sub" / "a.ico"
    images = [(size, png_bytes(size)) for size in (16, 32, 256)]
    build.write_ico(images, path)
    assert build.read_ico_sizes(path) == [16, 32, 256]
    raw = path.read_bytes()
    assert struct.unpack_from("<HHH", raw) == (0, 1, 3)
    for i, (size, data) in enumerate(images):
        width, height, _, _, planes, bits, length, offset = struct.unpack_from(
            "<BBBBHHII", raw, 6 + 16 * i
        )
        assert width == height == size % 256
        assert (planes, bits, length) == (1, 32, len(data))
        assert raw[offset : offset + 8] == build.PNG_SIGNATURE
        assert raw[offset : offset + length] == data


def test_write_ico_rejects_bad_input(qapp, tmp_path):
    png = png_bytes(16)
    path = tmp_path / "a.ico"
    with pytest.raises(build.BuildError):
        build.write_ico([(16, png), (16, png)], path)
    with pytest.raises(build.BuildError):
        build.write_ico([(16, b"not a png")], path)
    for size in (0, 257):
        with pytest.raises(build.BuildError):
            build.write_ico([(size, png)], path)
    with pytest.raises(build.BuildError):
        build.write_ico([], path)
    assert not path.exists()


def test_render_icon_pngs(qapp):
    from PySide6.QtGui import QImage

    pngs = build.render_icon_pngs()
    assert [size for size, _ in pngs] == [16, 20, 24, 32, 48, 256]
    for size, data in pngs:
        image = QImage.fromData(data)
        assert (image.width(), image.height()) == (size, size)
        assert image.pixelColor(size // 2, size // 2).alpha() > 0


def test_zip_name():
    assert build.zip_name("0.1.0") == "budbattery-0.1.0-win64.zip"


def test_step_reports_failure(capsys):
    def boom():
        raise build.BuildError("it broke")

    assert build._step("check bundle", boom) is False
    err = capsys.readouterr().err
    assert "build failed at step 'check bundle': it broke" in err
    assert build._step("fine", lambda: None) is True


def test_run_pyinstaller_turns_a_failed_exit_into_build_error():
    def fails(args):
        raise SystemExit(1)

    with pytest.raises(build.BuildError, match="exited with 1"):
        build.run_pyinstaller(fails, ["spec"])


def test_run_pyinstaller_accepts_a_clean_exit():
    seen = []

    def ok(args):
        seen.append(args)
        raise SystemExit(0)

    build.run_pyinstaller(ok, ["spec"])
    assert seen == [["spec"]]


QML_DIR = build.REPO / "src" / "budbattery" / "ui" / "qml"


def test_bundle_check_covers_every_qt_qml_module_the_app_imports():
    # review finding: a QML filter that drops an imported module must fail the build
    imports = set()
    for qml in QML_DIR.rglob("*.qml"):
        for line in qml.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "import" and parts[1].startswith("Qt"):
                imports.add(parts[1])
    assert imports, "no Qt QML imports found"
    for module in sorted(imports):
        qmldir = "_internal/PySide6/qml/" + module.replace(".", "/") + "/qmldir"
        assert qmldir in build.QT_REQUIRED, module


def _run_spec_head(tmp_path):
    (tmp_path / "packaging").mkdir()
    source = build.SPEC.read_text(encoding="utf-8")

    def analysis(*args, **kwargs):
        raise RuntimeError("reached Analysis")

    exec(  # noqa: S102 - the repo's own spec, run up to Analysis
        compile(source, str(build.SPEC), "exec"),
        {"SPECPATH": str(tmp_path / "packaging"), "Analysis": analysis},
    )


def test_spec_refuses_to_run_without_the_generated_files(tmp_path):
    with pytest.raises(SystemExit, match="tools/build.py"):
        _run_spec_head(tmp_path)


def test_spec_runs_once_the_generated_files_exist(tmp_path):
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "version_info.txt").write_text("x", encoding="utf-8")
    (tmp_path / "build" / "budbattery.ico").write_bytes(b"x")
    with pytest.raises(RuntimeError, match="reached Analysis"):
        _run_spec_head(tmp_path)
