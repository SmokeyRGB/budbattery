"""Builds the packaged app (change 11, ADR 0029 / design D1, D4-D7).

Run as `uv run --group build python tools/build.py`. Writes the app folder
`dist/budbattery/` and `dist/budbattery-<version>-win64.zip`. Stdlib only at
import time; PyInstaller is imported inside the step that runs it.
"""

import importlib.metadata
import os
import re
import shutil
import struct
import sys
import tempfile
import tomllib
import zipfile
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPEC = REPO / "packaging" / "budbattery.spec"
DIST = REPO / "dist"
BUILD = REPO / "build"
APP = "budbattery"

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")

# Relative bundle paths of the Qt parts the app needs (design D3, D6). Confirmed against the
# spike build (task 2.1); the planner may correct them.
QT_REQUIRED: tuple[str, ...] = (
    "_internal/PySide6/plugins/platforms/qwindows.dll",
    "_internal/PySide6/plugins/imageformats/qsvg.dll",
    "_internal/PySide6/plugins/iconengines/qsvgicon.dll",
    "_internal/PySide6/plugins/multimedia/ffmpegmediaplugin.dll",
    "_internal/PySide6/avcodec-63.dll",
    "_internal/PySide6/avformat-63.dll",
    "_internal/PySide6/avutil-61.dll",
    "_internal/PySide6/swresample-7.dll",
    "_internal/PySide6/swscale-10.dll",
    # one qmldir per QML module the spec keeps (QML_KEEP_*): a filter that drops a module
    # the app imports fails here, not on the user's machine
    "_internal/PySide6/qml/QtQml/qmldir",
    "_internal/PySide6/qml/QtQml/Models/qmldir",
    "_internal/PySide6/qml/QtQml/WorkerScript/qmldir",
    "_internal/PySide6/qml/QtQuick/qmldir",
    "_internal/PySide6/qml/QtQuick/Controls/qmldir",
    "_internal/PySide6/qml/QtQuick/Controls/impl/qmldir",
    "_internal/PySide6/qml/QtQuick/Controls/Basic/qmldir",
    "_internal/PySide6/qml/QtQuick/Controls/Basic/impl/qmldir",
    "_internal/PySide6/qml/QtQuick/Templates/qmldir",
    "_internal/PySide6/qml/QtQuick/Layouts/qmldir",
    "_internal/PySide6/qml/QtQuick/Effects/qmldir",
    "_internal/PySide6/qml/QtQuick/Window/qmldir",
)

LICENCE_REF = re.compile(r"licenses/[A-Za-z0-9._-]+\.txt")
PYSIDE_LINE = re.compile(r"^Bundled PySide6 version: (\S+)[ \t]*$", re.MULTILINE)


class BuildError(Exception):
    """A build step cannot continue."""


def _check_version(version: str) -> str:
    if not VERSION_RE.match(version):
        raise BuildError(f"version {version!r} is not of the form X.Y.Z with integers")
    return version


def read_version(pyproject: Path) -> str:
    with pyproject.open("rb") as f:
        data = tomllib.load(f)
    try:
        version = data["project"]["version"]
    except KeyError as exc:
        raise BuildError(f"no [project].version in {pyproject}") from exc
    return _check_version(str(version))


def version_info_text(version: str) -> str:
    _check_version(version)
    x, y, z = version.split(".")
    nums = f"({int(x)}, {int(y)}, {int(z)}, 0)"
    return (
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3F, "
        "flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)), "
        'kids=[StringFileInfo([StringTable("040904B0", ['
        'StringStruct("FileDescription", "budbattery"), '
        f'StringStruct("FileVersion", "{version}"), '
        'StringStruct("InternalName", "budbattery"), '
        'StringStruct("OriginalFilename", "budbattery.exe"), '
        'StringStruct("ProductName", "budbattery"), '
        f'StringStruct("ProductVersion", "{version}")])]), '
        'VarFileInfo([VarStruct("Translation", [1033, 1200])])])\n'
    )


def notice_licence_files(notices_text: str) -> list[str]:
    return list(dict.fromkeys(LICENCE_REF.findall(notices_text)))


def notices_pyside_version(notices_text: str) -> str | None:
    match = PYSIDE_LINE.search(notices_text)
    return match.group(1) if match else None


def required_files(repo: Path, notices_text: str) -> list[str]:
    required = ["budbattery.exe", "LICENSE", "THIRD-PARTY-NOTICES.txt"]
    required += notice_licence_files(notices_text)
    if "licenses/Python-LICENSE.txt" not in required:
        required.append("licenses/Python-LICENSE.txt")
    assets = repo / "assets"
    rels = sorted(p.relative_to(assets).as_posix() for p in assets.rglob("*") if p.is_file())
    required += [f"_internal/assets/{rel}" for rel in rels]
    qml = repo / "src" / "budbattery" / "ui" / "qml"
    required += [f"_internal/budbattery/ui/qml/{p.name}" for p in sorted(qml.glob("*.qml"))]
    required += QT_REQUIRED
    return required


def check_bundle(folder: Path, required: Iterable[str]) -> list[str]:
    return [rel for rel in required if not (folder / rel).is_file()]


def _need_file(path: Path) -> Path:
    if not path.is_file():
        raise BuildError(f"missing file: {path}")
    return path


def copy_licences(repo: Path, folder: Path, python_licence: Path) -> None:
    packaging = repo / "packaging"
    licences = packaging / "licenses"
    if not licences.is_dir():
        raise BuildError(f"missing folder: {licences}")
    shutil.copyfile(_need_file(repo / "LICENSE"), folder / "LICENSE")
    shutil.copyfile(
        _need_file(packaging / "THIRD-PARTY-NOTICES.txt"), folder / "THIRD-PARTY-NOTICES.txt"
    )
    target = folder / "licenses"
    target.mkdir(parents=True, exist_ok=True)
    for src in sorted(licences.iterdir()):
        if src.is_file():
            shutil.copyfile(src, target / src.name)
    shutil.copyfile(_need_file(python_licence), target / "Python-LICENSE.txt")


def zip_name(version: str) -> str:
    return f"budbattery-{version}-win64.zip"


def write_zip(folder: Path, zip_path: Path) -> None:
    files = sorted(
        (p for p in folder.rglob("*") if p.is_file()),
        key=lambda p: p.relative_to(folder).as_posix(),
    )
    fd, tmp_name = tempfile.mkstemp(suffix=".tmp", dir=zip_path.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp_name, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in files:
                zf.write(p, f"{folder.name}/{p.relative_to(folder).as_posix()}")
        os.replace(tmp_name, zip_path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def write_ico(images: Sequence[tuple[int, bytes]], path: Path) -> None:
    """Writes a Windows ICO with PNG-compressed entries, in the given order."""
    if not images:
        raise BuildError("an icon needs at least one image")
    sizes = [size for size, _ in images]
    if len(set(sizes)) != len(sizes):
        raise BuildError(f"icon sizes are not unique: {sizes}")
    for size, data in images:
        if not 1 <= size <= 256:
            raise BuildError(f"icon size {size} is outside 1..256")
        if not data.startswith(PNG_SIGNATURE):
            raise BuildError(f"icon image of size {size} is not PNG data")
    offset = 6 + 16 * len(images)
    header = struct.pack("<HHH", 0, 1, len(images))
    entries = b""
    for size, data in images:
        dim = size % 256  # 256 is stored as 0
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + entries + b"".join(data for _, data in images))


def read_ico_sizes(path: Path) -> list[int]:
    """Returns the image sizes listed in an ICO's directory (a stored 0 means 256)."""
    raw = path.read_bytes()
    if len(raw) < 6:
        raise BuildError(f"{path} is not an ICO file")
    reserved, kind, count = struct.unpack_from("<HHH", raw)
    if reserved != 0 or kind != 1 or len(raw) < 6 + 16 * count:
        raise BuildError(f"{path} is not an ICO file")
    return [raw[6 + 16 * i] or 256 for i in range(count)]


def render_icon_pngs() -> list[tuple[int, bytes]]:
    """Renders the app icon sizes (budbattery.ui.app_icon) as (size, PNG bytes) pairs."""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QGuiApplication

    from budbattery.ui.app_icon import app_icon_images

    if QGuiApplication.instance() is None:
        QGuiApplication(["build"])
    result: list[tuple[int, bytes]] = []
    for image in app_icon_images():
        if image.width() != image.height():
            raise BuildError(f"icon image is not square: {image.width()}x{image.height()}")
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(buffer, "PNG"):
            raise BuildError(f"cannot encode the {image.width()} px icon as PNG")
        result.append((image.width(), bytes(buffer.data())))
    return result


def run_pyinstaller(run: Callable[[list[str]], object], args: list[str]) -> None:
    """Runs PyInstaller; its errors arrive as SystemExit, which `_step` would not catch."""
    try:
        run(args)
    except SystemExit as exc:
        if exc.code not in (None, 0):
            raise BuildError(f"PyInstaller exited with {exc.code}") from exc


def _step(name: str, fn: Callable[[], object]) -> bool:
    """Runs one build step; prints its name and the error on failure. True on success."""
    try:
        fn()
    except Exception as exc:
        print(f"build failed at step '{name}': {exc}", file=sys.stderr)
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    state: dict[str, object] = {}

    def read_ver() -> None:
        state["version"] = read_version(REPO / "pyproject.toml")
        # A zip from an earlier run must not survive a failed build (spec: no zip is written).
        (DIST / zip_name(str(state["version"]))).unlink(missing_ok=True)

    def write_resource() -> None:
        BUILD.mkdir(parents=True, exist_ok=True)
        (BUILD / "version_info.txt").write_text(
            version_info_text(str(state["version"])), encoding="utf-8"
        )

    def write_icon() -> None:
        write_ico(render_icon_pngs(), BUILD / "budbattery.ico")

    def pyinstaller() -> None:
        import PyInstaller.__main__

        run_pyinstaller(
            PyInstaller.__main__.run,
            [
                str(SPEC),
                "--noconfirm",
                "--clean",
                "--distpath",
                str(DIST),
                "--workpath",
                str(BUILD / "pyinstaller"),
            ],
        )

    def licences() -> None:
        copy_licences(REPO, DIST / APP, Path(sys.base_prefix) / "LICENSE.txt")

    def notices_version() -> None:
        text = (REPO / "packaging" / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
        state["notices"] = text
        installed = importlib.metadata.version("PySide6-Essentials")
        if notices_pyside_version(text) != installed:
            raise BuildError(
                f"THIRD-PARTY-NOTICES.txt names PySide6 {notices_pyside_version(text)}, "
                f"bundled is {installed}: review the notices for the new version"
            )

    def bundle() -> None:
        missing = check_bundle(DIST / APP, required_files(REPO, str(state["notices"])))
        if missing:
            raise BuildError("missing from the bundle:\n" + "\n".join(missing))

    def zip_it() -> None:
        zip_path = DIST / zip_name(str(state["version"]))
        write_zip(DIST / APP, zip_path)
        state["zip"] = zip_path

    steps: list[tuple[str, Callable[[], object]]] = [
        ("read version", read_ver),
        ("write version resource", write_resource),
        ("write icon", write_icon),
        ("pyinstaller", pyinstaller),
        ("copy licences", licences),
        ("check notices version", notices_version),
        ("check bundle", bundle),
        ("zip", zip_it),
    ]
    for name, fn in steps:
        if not _step(name, fn):
            return 1
    print(state["zip"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
