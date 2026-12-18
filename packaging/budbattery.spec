"""PyInstaller spec for budbattery (change 11, design D1-D3). Built by tools/build.py."""

from pathlib import Path

REPO = Path(SPECPATH).parent  # noqa: F821 - SPECPATH is injected by PyInstaller
SRC = REPO / "src"

VERSION_INFO = REPO / "build" / "version_info.txt"
ICON = REPO / "build" / "budbattery.ico"
for _generated in (VERSION_INFO, ICON):
    if not _generated.is_file():
        raise SystemExit(
            f"{_generated} is missing: build with `uv run --group build python tools/build.py`, "
            "which writes it before running this spec"
        )

a = Analysis(  # noqa: F821
    [str(SRC / "budbattery" / "__main__.py")],
    pathex=[str(SRC)],
    datas=[
        (str(REPO / "assets"), "assets"),
        (str(SRC / "budbattery" / "ui" / "qml"), "budbattery/ui/qml"),
    ],
    hiddenimports=[],
    excludes=["_ssl", "ssl"],
    noarchive=False,
)


# Design D3: bundle only the Qt parts the app uses. Entries are (destination, source, type) tuples;
# destinations are compared with "/" separators, lower case.
QML_ROOT = "pyside6/qml/"
QML_KEEP_ROOT_FILES = ("builtins.qmltypes", "jsroot.qmltypes")
QML_KEEP_FLAT_DIRS = ("qtqml", "qtquick", "qtquick/controls")  # top-level files only
QML_KEEP_TREES = (
    "qtqml/models/",
    "qtqml/workerscript/",
    "qtquick/controls/basic/",
    "qtquick/controls/impl/",
    "qtquick/templates/",
    "qtquick/layouts/",
    "qtquick/effects/",
    "qtquick/window/",
)
PLUGIN_ROOT = "pyside6/plugins/"
PLUGINS_KEEP = (
    "platforms/qwindows.dll",
    "imageformats/qsvg.dll",
    "imageformats/qico.dll",
    "iconengines/qsvgicon.dll",
    "multimedia/ffmpegmediaplugin.dll",
    "multimedia/windowsmediaplugin.dll",
    "styles/qmodernwindowsstyle.dll",
)
# Qt modules the app uses (name after "Qt6" for DLLs, after "Qt" for .pyd), from the filtered
# build's dependency list (task 2.3). An allowlist, so a new PySide6 module never ships unnoticed.
QT_KEEP_MODULES = frozenset(m.lower() for m in (
    "Core", "Gui", "Widgets", "Network", "OpenGL", "Svg", "Multimedia", "MultimediaQuick",
    "Qml", "QmlCore", "QmlMeta", "QmlModels", "QmlWorkerScript", "Quick", "QuickControls2",
    "QuickControls2Basic", "QuickControls2BasicStyleImpl", "QuickControls2Impl",
    "QuickEffects", "QuickLayouts", "QuickShapes", "QuickTemplates2", "ShaderTools",
))  # fmt: skip
# OpenSSL DLLs that PyInstaller finds on the build machine's PATH (System32 on the owner's
# machine): the app makes no network connections. Python's own libcrypto-3.dll stays for
# _hashlib.
DROP_TOP_LEVEL = ("libssl-3-x64.dll", "libcrypto-3-x64.dll", "libssl-3.dll")


def _norm(dest):
    return str(dest).replace("\\", "/").lower()


def keep_qml(dest):
    d = _norm(dest)
    if not d.startswith(QML_ROOT):
        return True
    rel = d[len(QML_ROOT) :]
    if rel in QML_KEEP_ROOT_FILES:
        return True
    if rel.startswith(QML_KEEP_TREES):
        return True
    folder, _, _ = rel.rpartition("/")
    return folder in QML_KEEP_FLAT_DIRS


def keep_plugin(dest):
    d = _norm(dest)
    return not d.startswith(PLUGIN_ROOT) or d[len(PLUGIN_ROOT) :] in PLUGINS_KEEP


def keep_qt_module(dest):
    d = _norm(dest)
    folder, _, name = d.rpartition("/")
    if folder == "" and name in DROP_TOP_LEVEL:
        return False
    if folder != "pyside6":
        return True
    if name == "opengl32sw.dll":
        return False
    if name.startswith("qt6") and name.endswith(".dll"):
        return name[3:-4] in QT_KEEP_MODULES
    if name.startswith("qt") and name.endswith(".pyd"):
        return name[2:-4] in QT_KEEP_MODULES
    return True


def keep(entry):
    return keep_qml(entry[0]) and keep_plugin(entry[0]) and keep_qt_module(entry[0])


a.binaries = [e for e in a.binaries if keep(e)]
a.datas = [e for e in a.datas if keep(e)]
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="budbattery",
    console=False,
    debug=False,
    upx=False,
    version=str(VERSION_INFO),
    icon=str(ICON),
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    upx=False,
    name="budbattery",
)
