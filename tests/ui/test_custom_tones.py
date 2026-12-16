"""Uploaded tones: names, the upload flow and the real probe (change 09, design D5-D6b)."""

import os
import sys
import threading
import time
import wave
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QTimer

from budbattery.ui import custom_tones, tones
from budbattery.ui.custom_tones import (
    ToneUploader,
    final_name,
    probe_duration,
    rejection_text,
    safe_name,
)

# --- safe_name -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("original", "expected"),
    [
        ("doorbell.wav", "doorbell.wav"),
        ("My Tone.OGG", "My Tone.OGG"),
        ('a<b>c:d"e/f\\g|h?i*j.wav', "a_b_c_d_e_f_g_h_i_j.wav"),
        ("tab\there\x01.wav", "tab_here_.wav"),
        ("a..b.wav", "a_b.wav"),
        ("a...b.wav", "a_.b.wav"),
        ("name. .wav", "name.wav"),
        ("trail  ..wav", "trail.wav"),
        ("con.wav", "_con.wav"),
        ("NUL.mp3", "_NUL.mp3"),
        ("Com7.flac", "_Com7.flac"),
        ("lpt1.wav", "_lpt1.wav"),
        ("nul.tar.wav", "_nul.tar.wav"),
        ("con.ringtone.mp3", "_con.ringtone.mp3"),
        ("Com1 .x.wav", "_Com1 .x.wav"),
        ("COM\u00b9.wav", "_COM\u00b9.wav"),
        ("lpt\u00b3.x.ogg", "_lpt\u00b3.x.ogg"),
        ("console.x.wav", "console.x.wav"),
        ("a.nul.wav", "a.nul.wav"),
        ("console.wav", "console.wav"),
        ("   .wav", "tone.wav"),
        ("..wav", "tone.wav"),
        ("x..wav", "x.wav"),
        (".upload-1.wav", "upload-1.wav"),
        (".hidden.ogg", "hidden.ogg"),
    ],
)
def test_safe_name(original, expected):
    assert safe_name(original) == expected


@pytest.mark.parametrize(
    "original",
    ["a<b.wav", "x..y.wav", "CON.wav", "q?.ogg", " .mp3", "a/b.wav", "x..wav", ".upload-1.wav"],
)
def test_a_safe_name_passes_the_resolver(tmp_path, original):
    name = safe_name(original)
    (tmp_path / name).write_bytes(b"x")
    assert tones.resolve("custom/" + name, tmp_path / "assets", tmp_path) == tmp_path / name
    # the extension survives and the copy is listed (not hidden like a temporary file)
    assert Path(name).suffix == Path(original).suffix
    assert tones.list_custom(tmp_path) == ["custom/" + name]


# --- final_name ----------------------------------------------------------------------------


def test_a_free_name_is_used_as_is(tmp_path):
    src = tmp_path / "src.wav"
    src.write_bytes(b"a")
    folder = tmp_path / "t"
    folder.mkdir()
    assert final_name(folder, src, "doorbell.wav") == ("doorbell.wav", False)


def test_a_taken_name_gets_a_number(tmp_path):
    src = tmp_path / "src.wav"
    src.write_bytes(b"new")
    folder = tmp_path / "t"
    folder.mkdir()
    (folder / "doorbell.wav").write_bytes(b"one")
    assert final_name(folder, src, "doorbell.wav") == ("doorbell (2).wav", False)
    (folder / "doorbell (2).wav").write_bytes(b"two")
    assert final_name(folder, src, "doorbell.wav") == ("doorbell (3).wav", False)


def test_identical_bytes_are_reused_also_under_a_number(tmp_path):
    src = tmp_path / "src.wav"
    src.write_bytes(b"same" * 1000)
    folder = tmp_path / "t"
    folder.mkdir()
    (folder / "doorbell.wav").write_bytes(b"other")
    (folder / "doorbell (2).wav").write_bytes(b"same" * 1000)
    assert final_name(folder, src, "doorbell.wav") == ("doorbell (2).wav", True)
    (folder / "doorbell (2).wav").write_bytes(b"same" * 999 + b"diff")  # same size, other bytes
    assert final_name(folder, src, "doorbell.wav") == ("doorbell (3).wav", False)


def test_every_final_name_passes_the_resolver(tmp_path):
    src = tmp_path / "src.wav"
    src.write_bytes(b"z")
    folder = tmp_path / "t"
    folder.mkdir()
    (folder / "_con.wav").write_bytes(b"y")
    name, _ = final_name(folder, src, safe_name("con.wav"))
    (folder / name).write_bytes(b"z")
    assert tones.resolve("custom/" + name, tmp_path / "assets", folder) == folder / name


def test_a_name_that_exists_but_is_not_a_file_is_skipped(tmp_path):
    src = tmp_path / "src.wav"
    src.write_bytes(b"a")
    folder = tmp_path / "t"
    folder.mkdir()
    (folder / "x.wav").mkdir()  # exists, not a regular file
    assert final_name(folder, src, "x.wav") == ("x (2).wav", False)


def test_the_name_search_is_bounded(tmp_path, monkeypatch):
    src = tmp_path / "src.wav"
    src.write_bytes(b"a")
    monkeypatch.setattr(Path, "exists", lambda self: True)
    monkeypatch.setattr(Path, "is_file", lambda self: False)
    with pytest.raises(OSError):
        final_name(tmp_path, src, "x.wav")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows device names")
def test_an_upload_named_like_a_device_finishes(qapp, tmp_path):
    src = make_wav(tmp_path / "plain.wav", 1)
    named = "\\\\?\\" + str(tmp_path / "nul.tar.wav")
    os.rename("\\\\?\\" + str(src), named)
    uploader = ToneUploader(tmp_path / "tones", pick=lambda: named)
    out = Outcome(uploader)
    uploader.upload()
    assert out.wait() == ("accepted", "custom/_nul.tar.wav")


# --- rejection_text ------------------------------------------------------------------------


def test_rejection_texts(qapp):
    assert rejection_text("type", "x.txt", "") == (
        "Unsupported file type",
        "x.txt cannot be used. Choose a WAV, OGG, FLAC, or MP3 file.",
    )
    assert rejection_text("size", "big.wav", "6.4") == (
        "File too large",
        "big.wav is 6.4 MB. Uploaded tones must be 5 MB or smaller.",
    )
    assert rejection_text("length", "long.wav", "8.2") == (
        "Audio too long",
        "long.wav is 8.2 s. Uploaded tones must be 5 s or shorter.",
    )
    assert rejection_text("unplayable", "bad.wav", "") == (
        "File is not playable",
        "bad.wav could not be decoded. Check that it is a valid audio file.",
    )
    assert rejection_text("copy", "a.wav", "") == (
        "Could not save tone",
        "Failed to copy a.wav into the budbattery tones folder. Check permissions or free space.",
    )


# --- the upload flow -----------------------------------------------------------------------


def wait_until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        QCoreApplication.processEvents()
        time.sleep(0.005)
    assert condition(), "timed out"


class Outcome:
    def __init__(self, uploader):
        self.events = []
        uploader.started.connect(lambda n: self.events.append(("started", n)))
        uploader.accepted.connect(lambda i: self.events.append(("accepted", i)))
        uploader.rejected.connect(lambda r, n, v: self.events.append(("rejected", r, n, v)))

    def wait(self):
        wait_until(lambda: any(e[0] in ("accepted", "rejected") for e in self.events))
        return self.events[-1]


def fake_probe(duration, error=False):
    def probe(path, callback):
        assert Path(path).is_file()
        callback(duration, error)

    return probe


def make(tmp_path, source, *, probe=None, copy=None):
    kwargs = {}
    if copy is not None:
        kwargs["copy"] = copy
    uploader = ToneUploader(
        tmp_path / "tones",
        pick=lambda: str(source) if source is not None else None,
        probe=probe or fake_probe(1000),
        **kwargs,
    )
    return uploader, Outcome(uploader)


def write(path, size):
    path.write_bytes(b"\0" * size)
    return path


def tones_folder(tmp_path):
    folder = tmp_path / "tones"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def test_a_good_file_is_accepted_and_stored_under_its_name(qapp, tmp_path):
    src = write(tmp_path / "Door Bell.WAV", 100)
    uploader, out = make(tmp_path, src)
    uploader.upload()
    assert out.wait() == ("accepted", "custom/Door Bell.WAV")
    assert out.events[0] == ("started", "Door Bell.WAV")
    assert tones_folder(tmp_path) == ["Door Bell.WAV"]
    assert src.read_bytes() == b"\0" * 100  # the original is untouched
    assert not uploader.busy


def test_cancelling_the_dialog_does_nothing(qapp, tmp_path):
    uploader, out = make(tmp_path, None)
    uploader.upload()
    assert out.events == []
    assert not uploader.busy


def test_a_wrong_type_is_rejected_at_once(qapp, tmp_path):
    src = write(tmp_path / "x.txt", 10)
    uploader, out = make(tmp_path, src)
    uploader.upload()
    assert out.events == [("rejected", "type", "x.txt", "")]
    assert tones_folder(tmp_path) == []
    assert not uploader.busy


def test_the_extension_check_ignores_case(qapp, tmp_path):
    uploader, out = make(tmp_path, write(tmp_path / "a.MP3", 10))
    uploader.upload()
    assert out.wait()[0] == "accepted"


def test_exactly_5_mib_is_accepted_and_one_byte_more_is_rejected(qapp, tmp_path):
    uploader, out = make(tmp_path, write(tmp_path / "edge.wav", 5_242_880))
    uploader.upload()
    assert out.wait() == ("accepted", "custom/edge.wav")
    big = write(tmp_path / "big.wav", 5_242_881)
    uploader2, out2 = make(tmp_path, big)
    uploader2.upload()
    assert out2.events == [("rejected", "size", "big.wav", "5.1")]


def test_the_size_value_rounds_up(qapp, tmp_path):
    uploader, out = make(tmp_path, write(tmp_path / "b.wav", 6_710_887))  # just over 6.4 MiB
    uploader.upload()
    assert out.events == [("rejected", "size", "b.wav", "6.5")]


def test_exactly_5000_ms_is_accepted(qapp, tmp_path):
    uploader, out = make(tmp_path, write(tmp_path / "a.wav", 10), probe=fake_probe(5000))
    uploader.upload()
    assert out.wait() == ("accepted", "custom/a.wav")


@pytest.mark.parametrize(("ms", "value"), [(5001, "5.1"), (8200, "8.2"), (6000, "6.0")])
def test_a_long_file_is_rejected_and_nothing_is_left(qapp, tmp_path, ms, value):
    uploader, out = make(tmp_path, write(tmp_path / "l.wav", 10), probe=fake_probe(ms))
    uploader.upload()
    assert out.wait() == ("rejected", "length", "l.wav", value)
    assert tones_folder(tmp_path) == []
    assert not uploader.busy


@pytest.mark.parametrize(
    "probe", [fake_probe(None, True), fake_probe(None), fake_probe(0), fake_probe(-1)]
)
def test_an_unplayable_file_is_rejected_and_nothing_is_left(qapp, tmp_path, probe):
    uploader, out = make(tmp_path, write(tmp_path / "u.wav", 10), probe=probe)
    uploader.upload()
    assert out.wait() == ("rejected", "unplayable", "u.wav", "")
    assert tones_folder(tmp_path) == []


def test_a_copy_failure_is_rejected_and_nothing_is_left(qapp, tmp_path):
    def broken(src, dst):
        Path(dst).write_bytes(b"partial")
        raise OSError("disk full")

    uploader, out = make(tmp_path, write(tmp_path / "c.wav", 10), copy=broken)
    uploader.upload()
    assert out.wait() == ("rejected", "copy", "c.wav", "")
    assert tones_folder(tmp_path) == []
    assert not uploader.busy


def test_a_left_over_temporary_file_is_deleted_by_the_next_upload(qapp, tmp_path):
    (tmp_path / "tones").mkdir()
    (tmp_path / "tones" / ".upload-x.wav").write_bytes(b"old")
    (tmp_path / "tones" / "keep.wav").write_bytes(b"keep")
    uploader, out = make(tmp_path, write(tmp_path / "n.wav", 10))
    uploader.upload()
    out.wait()
    assert tones_folder(tmp_path) == ["keep.wav", "n.wav"]


def test_an_identical_file_is_reused_and_a_different_one_gets_a_number(qapp, tmp_path):
    src = tmp_path / "bell.wav"
    src.write_bytes(b"one")
    uploader, out = make(tmp_path, src)
    uploader.upload()
    assert out.wait() == ("accepted", "custom/bell.wav")
    uploader.upload()
    wait_until(lambda: sum(e[0] == "accepted" for e in out.events) == 2)
    assert out.events[-1] == ("accepted", "custom/bell.wav")
    assert tones_folder(tmp_path) == ["bell.wav"]
    src.write_bytes(b"two")
    uploader.upload()
    wait_until(lambda: sum(e[0] == "accepted" for e in out.events) == 3)
    assert out.events[-1] == ("accepted", "custom/bell (2).wav")
    assert tones_folder(tmp_path) == ["bell (2).wav", "bell.wav"]


def test_a_slow_copy_does_not_block_the_ui_thread(qapp, tmp_path):
    import shutil

    def slow(src, dst):
        time.sleep(0.5)
        return shutil.copyfile(src, dst)

    uploader, out = make(tmp_path, write(tmp_path / "s.wav", 10), copy=slow)
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start(20)
    start = time.monotonic()
    uploader.upload()
    assert time.monotonic() - start < 0.2  # upload() returned while the copy still runs
    assert uploader.busy
    assert out.wait()[0] == "accepted"
    timer.stop()
    assert len(ticks) >= 5


def test_a_second_upload_while_busy_is_ignored(qapp, tmp_path):
    release = threading.Event()
    picks = []

    def blocking(src, dst):
        release.wait(5)
        Path(dst).write_bytes(Path(src).read_bytes())

    src = write(tmp_path / "b.wav", 10)

    def pick():
        picks.append(1)
        return str(src)

    uploader = ToneUploader(tmp_path / "tones", pick=pick, probe=fake_probe(1000), copy=blocking)
    out = Outcome(uploader)
    uploader.upload()
    uploader.upload()
    assert picks == [1]
    release.set()
    assert out.wait()[0] == "accepted"
    assert [e for e in out.events if e[0] == "started"] == [("started", "b.wav")]


# --- deleting an uploaded tone (design D11) -------------------------------------------------


class Deletes:
    def __init__(self, uploader):
        self.events = []
        uploader.deleted.connect(lambda i: self.events.append(("deleted", i)))
        uploader.deleteFailed.connect(lambda n: self.events.append(("failed", n)))

    def wait(self):
        wait_until(lambda: bool(self.events))
        return self.events[-1]


def stored(tmp_path, name="doorbell.wav"):
    folder = tmp_path / "tones"
    folder.mkdir(exist_ok=True)
    return write(folder / name, 10)


def test_a_delete_removes_the_file_and_says_so(qapp, tmp_path):
    path = stored(tmp_path)
    uploader, _ = make(tmp_path, None)
    out = Deletes(uploader)
    uploader.delete("custom/doorbell.wav")
    assert out.wait() == ("deleted", "custom/doorbell.wav")
    assert not path.exists()
    assert not uploader.busy


def test_a_locked_file_gives_delete_failed_and_stays(qapp, tmp_path):
    path = stored(tmp_path)

    def locked(p):
        raise PermissionError("in use")

    uploader = ToneUploader(tmp_path / "tones", remove=locked)
    out = Deletes(uploader)
    uploader.delete("custom/doorbell.wav")
    assert out.wait() == ("failed", "doorbell.wav")
    assert path.exists()
    assert not uploader.busy


def test_a_missing_file_gives_delete_failed(qapp, tmp_path):
    (tmp_path / "tones").mkdir()
    uploader, _ = make(tmp_path, None)
    out = Deletes(uploader)
    uploader.delete("custom/gone.wav")
    assert out.wait() == ("failed", "gone.wav")


@pytest.mark.parametrize(
    "tone_id",
    [
        "chime",
        "custom/",
        "custom/../x.wav",
        "custom/a/b.wav",
        "custom/a\\b.wav",
        "custom/c:x.wav",
        "custom/.upload-1.wav",
        "",
    ],
)
def test_unsafe_ids_and_shipped_tones_are_refused(qapp, tmp_path, tone_id, caplog):
    stored(tmp_path)
    (tmp_path / "x.wav").write_bytes(b"x")
    calls = []
    uploader = ToneUploader(tmp_path / "tones", remove=calls.append)
    out = Deletes(uploader)
    uploader.delete(tone_id)
    for _ in range(20):
        QCoreApplication.processEvents()
        time.sleep(0.005)
    assert calls == [] and out.events == []
    assert not uploader.busy
    assert "refusing to delete" in caplog.text


def test_a_delete_while_an_upload_runs_is_ignored(qapp, tmp_path):
    release = threading.Event()

    def blocking(src, dst):
        release.wait(5)
        Path(dst).write_bytes(Path(src).read_bytes())

    stored(tmp_path)
    src = write(tmp_path / "b.wav", 10)
    removed = []
    uploader = ToneUploader(
        tmp_path / "tones",
        pick=lambda: str(src),
        probe=fake_probe(1000),
        copy=blocking,
        remove=removed.append,
    )
    up = Outcome(uploader)
    deletes = Deletes(uploader)
    uploader.upload()
    uploader.delete("custom/doorbell.wav")
    release.set()
    assert up.wait()[0] == "accepted"
    assert removed == [] and deletes.events == []


def test_an_upload_while_a_delete_runs_is_ignored(qapp, tmp_path):
    release = threading.Event()
    picks = []
    stored(tmp_path)

    def slow_remove(p):
        release.wait(5)
        p.unlink()

    uploader = ToneUploader(tmp_path / "tones", pick=lambda: picks.append(1), remove=slow_remove)
    out = Deletes(uploader)
    uploader.delete("custom/doorbell.wav")
    uploader.upload()
    assert picks == []
    release.set()
    assert out.wait() == ("deleted", "custom/doorbell.wav")


def test_a_slow_delete_does_not_block_the_ui_thread(qapp, tmp_path):
    path = stored(tmp_path)

    def slow(p):
        time.sleep(0.5)
        p.unlink()

    uploader = ToneUploader(tmp_path / "tones", remove=slow)
    out = Deletes(uploader)
    start = time.monotonic()
    uploader.delete("custom/doorbell.wav")
    assert time.monotonic() - start < 0.2
    assert uploader.busy
    assert out.wait()[0] == "deleted"
    assert not path.exists()


# --- the real probe ------------------------------------------------------------------------


def make_wav(path, seconds, rate=8000):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b"\0\0" * int(rate * seconds))
    return path


def real_uploader(tmp_path, src):
    uploader = ToneUploader(tmp_path / "tones", pick=lambda: str(src))
    return uploader, Outcome(uploader)


def test_the_real_probe_reports_a_wavs_duration(qapp, tmp_path):
    result = []
    probe_duration(str(make_wav(tmp_path / "one.wav", 1)), lambda d, e: result.append((d, e)))
    wait_until(lambda: result)
    ((duration, error),) = result
    assert not error
    assert abs(duration - 1000) <= 50
    assert custom_tones._probes == set()


def test_a_one_second_wav_is_accepted(qapp, tmp_path):
    uploader, out = real_uploader(tmp_path, make_wav(tmp_path / "one.wav", 1))
    uploader.upload()
    assert out.wait() == ("accepted", "custom/one.wav")


def test_a_six_second_wav_is_rejected_as_too_long(qapp, tmp_path):
    uploader, out = real_uploader(tmp_path, make_wav(tmp_path / "six.wav", 6))
    uploader.upload()
    assert out.wait() == ("rejected", "length", "six.wav", "6.0")
    assert tones_folder(tmp_path) == []


def test_a_text_file_named_wav_is_unplayable(qapp, tmp_path):
    src = tmp_path / "text.wav"
    src.write_text("this is not audio at all", encoding="utf-8")
    uploader, out = real_uploader(tmp_path, src)
    uploader.upload()
    wait_until(lambda: any(e[0] == "rejected" for e in out.events), timeout=6)
    assert out.events[-1] == ("rejected", "unplayable", "text.wav", "")
    assert tones_folder(tmp_path) == []
