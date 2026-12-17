"""No private data in the repository: real MACs, personal names, emails, local paths.

Runs over every file git would track (tracked plus untracked, minus ignored). Structural checks
always run. The name check reads a local, git-ignored deny list (``.privacy-denylist.txt``, one
term per line) so the real names never appear in the repo; without that file it is skipped.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

from budbattery.backend import cfgmgr

ROOT = Path(__file__).resolve().parents[1]
DENYLIST = ROOT / ".privacy-denylist.txt"

SEPARATED_MAC = re.compile(
    r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])"
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
LOCAL_PATH = re.compile(r"[A-Za-z]:[\/](?:Users|Programming)[\/]", re.IGNORECASE)

SYNTHETIC_MAC_PREFIXES = ("020000000", "AABBCCDDEE", "112233445566", "000000000000")
SKIP_NAMES = {"uv.lock", "LICENSE", ".privacy-denylist.txt"}


def _repo_files() -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT, capture_output=True, check=True,
        ).stdout.decode("utf-8")  # fmt: skip
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git is not available")
    files = []
    for rel in filter(None, out.split("\0")):
        path = ROOT / rel
        if path.name in SKIP_NAMES or not path.is_file():
            continue
        files.append(path)
    return files


def _text(path: Path) -> str | None:
    data = path.read_bytes()
    if b"\0" in data:
        return None  # binary
    return data.decode("utf-8", errors="replace")


def _is_synthetic(mac_hex: str) -> bool:
    return mac_hex.upper().startswith(tuple(p.upper() for p in SYNTHETIC_MAC_PREFIXES))


def _scan(check) -> list[str]:
    hits = []
    for path in _repo_files():
        text = _text(path)
        if text is None:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            for problem in check(line):
                hits.append(f"{path.relative_to(ROOT)}:{line_no}: {problem}")
    return hits


def test_only_synthetic_macs_appear_in_repo_files():
    def check(line):
        for m in SEPARATED_MAC.finditer(line):
            if not _is_synthetic(re.sub(r"[:-]", "", m.group(0))):
                yield "non-synthetic MAC"
        for mac in cfgmgr.find_macs(line):
            if not _is_synthetic(mac.replace(":", "")):
                yield "non-synthetic MAC in an instance ID"

    assert _scan(check) == []


# Third-party licence texts that ship with the packaged app (change 11). They carry upstream
# authors' addresses in their copyright lines, which must stay verbatim. Only the email check
# skips them; MACs, local paths and denylisted names are still checked there.
THIRD_PARTY_LICENCES = ROOT / "packaging" / "licenses"


def test_no_email_addresses_or_local_user_paths():
    def check(line):
        for m in EMAIL.finditer(line):
            if not m.group(0).lower().endswith(("@example.com", "@example.org")):
                yield "email address"
        if LOCAL_PATH.search(line):
            yield "local user or project path"

    licences = f"{THIRD_PARTY_LICENCES.relative_to(ROOT)}{os.sep}"
    hits = [
        h for h in _scan(check) if not (h.startswith(licences) and h.endswith(": email address"))
    ]
    assert hits == []


def _public_repo_urls() -> list[str]:
    """The project's own public repository URL (README clone step; owner, 2026-12-17).

    Read from `origin`, so the login in it never appears as a literal here. Credentials are
    stripped; both the `.git` and the bare form are allowed."""
    try:
        url = (
            subprocess.run(
                ["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, check=True
            )
            .stdout.decode("utf-8")
            .strip()
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    url = re.sub(r"//[^@/]*@", "//", url)
    if not url.startswith("https://"):
        return []
    bare = url.removesuffix(".git")
    return [bare + ".git", bare]


def test_no_denylisted_names():
    if not DENYLIST.exists():
        pytest.skip("no local .privacy-denylist.txt")
    terms = [t.strip() for t in DENYLIST.read_text(encoding="utf-8").splitlines() if t.strip()]
    assert terms, "the deny list is empty"
    pattern = re.compile(
        "|".join(rf"(?<![0-9A-Za-z]){re.escape(t)}(?![0-9A-Za-z])" for t in terms), re.IGNORECASE
    )

    allowed = _public_repo_urls()

    def check(line):
        for url in allowed:
            line = line.replace(url, "")
        if pattern.search(line):
            yield "denylisted term (not shown)"

    assert _scan(check) == []


def test_the_denylist_itself_is_git_ignored():
    if not DENYLIST.exists():
        pytest.skip("no local .privacy-denylist.txt")
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", str(DENYLIST)], cwd=ROOT, capture_output=True
    )
    assert ignored.returncode == 0, ".privacy-denylist.txt must be listed in .gitignore"
