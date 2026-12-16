"""Tone catalog, resolver and player (change 08, design D3, spec reminder-handlers)."""

import logging
from pathlib import Path

import pytest
from PySide6.QtCore import QUrl

from budbattery.reminders import Action, Reminder
from budbattery.ui import tones
from budbattery.ui.tones import DEFAULT_TONE, SHIPPED, TonePlayer, resolve


@pytest.fixture
def dirs(tmp_path):
    assets = tmp_path / "assets"
    custom = tmp_path / "custom"
    assets.mkdir()
    custom.mkdir()
    for tone in SHIPPED:
        (assets / tone.file).write_bytes(b"x")
    return assets, custom


def test_default_ids_are_in_the_catalog():
    assert DEFAULT_TONE in {t.id for t in SHIPPED}
    assert len({t.id for t in SHIPPED}) == len(SHIPPED) == 7
    assert DEFAULT_TONE == "chime"


def test_every_shipped_tone_exists_in_the_repo():
    assets = Path(tones.__file__).resolve().parents[3] / "assets" / "tones"
    for tone in SHIPPED:
        assert resolve(tone.id, assets, assets / "custom") == assets / tone.file


def test_none_resolves_to_the_default(dirs):
    assets, custom = dirs
    default = next(t for t in SHIPPED if t.id == DEFAULT_TONE)
    assert resolve(None, assets, custom) == assets / default.file


def test_a_shipped_id_resolves_to_its_file(dirs):
    assets, custom = dirs
    assert resolve("bird", assets, custom) == assets / "bird.ogg"


def test_an_unknown_id_gives_none(dirs):
    assert resolve("nope", *dirs) is None


def test_a_custom_id_resolves_under_the_custom_dir(dirs):
    assets, custom = dirs
    (custom / "x.wav").write_bytes(b"x")
    assert resolve("custom/x.wav", assets, custom) == custom / "x.wav"


@pytest.mark.parametrize(
    "bad", ["custom/../x.wav", "custom/a\\b.wav", "custom/a/b.wav", "custom/C:x.wav", "custom/"]
)
def test_an_invalid_custom_name_gives_none(dirs, bad):
    assets, custom = dirs
    (assets.parent / "x.wav").write_bytes(b"x")
    (custom / "b.wav").write_bytes(b"x")
    assert resolve(bad, assets, custom) is None


def test_a_missing_file_gives_none(dirs):
    assets, custom = dirs
    assert resolve("custom/gone.wav", assets, custom) is None
    (assets / "bird.ogg").unlink()
    assert resolve("bird", assets, custom) is None


# -- player ---------------------------------------------------------------------------------------


class Signal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *args):
        for slot in self.slots:
            slot(*args)


class FakePlayer:
    def __init__(self):
        self.errorOccurred = Signal()
        self.calls = []

    def setAudioOutput(self, output):
        self.calls.append(("output", output))

    def stop(self):
        self.calls.append(("stop",))

    def setSource(self, url):
        self.calls.append(("source", url))

    def play(self):
        self.calls.append(("play",))

    def sources(self):
        return [Path(c[1].toLocalFile()) for c in self.calls if c[0] == "source"]


class FakeOutput:
    def __init__(self):
        self.devices = []
        self.volume = None

    def setDevice(self, device):
        self.devices.append(device)

    def setVolume(self, volume):
        self.volume = volume


@pytest.fixture
def make_player(qapp, dirs):
    assets, custom = dirs
    devices = iter(range(100))

    def factory():
        fake, out = FakePlayer(), FakeOutput()
        player = TonePlayer(
            assets, custom, player=fake, output=out, default_device=lambda: next(devices)
        )
        return player, fake, out

    return factory


def path_of(dirs, name):
    return dirs[0] / name


def test_a_named_tone_plays_its_file(make_player, dirs):
    player, fake, out = make_player()
    player.play("bird")
    assert fake.sources() == [path_of(dirs, "bird.ogg")]
    assert fake.calls[-1] == ("play",)
    assert out.volume == 1.0


def test_none_plays_the_default_tone(make_player, dirs):
    player, fake, _ = make_player()
    player.play(None)
    default = next(t for t in SHIPPED if t.id == DEFAULT_TONE)
    assert fake.sources() == [path_of(dirs, default.file)]


def test_a_deleted_custom_tone_plays_the_default_and_warns(make_player, dirs, caplog):
    player, fake, _ = make_player()
    reminder = Reminder(
        "02:00:00:00:00:01", 15, 14, frozenset({Action.TONE}), "custom/gone.wav", False, 7, 15
    )
    with caplog.at_level(logging.WARNING, logger=tones.log.name):
        player.play_for(reminder, "Example Buds")
    default = next(t for t in SHIPPED if t.id == DEFAULT_TONE)
    assert fake.sources() == [path_of(dirs, default.file)]
    assert any("custom/gone.wav" in r.getMessage() for r in caplog.records)
    assert reminder.tone == "custom/gone.wav"  # the reminder is untouched


def test_a_missing_default_logs_an_error_and_plays_nothing(make_player, dirs, caplog):
    player, fake, _ = make_player()
    default = next(t for t in SHIPPED if t.id == DEFAULT_TONE)
    (dirs[0] / default.file).unlink()
    with caplog.at_level(logging.ERROR, logger=tones.log.name):
        player.play(None)
        player.play("custom/gone.wav")
    assert fake.sources() == []
    assert len([r for r in caplog.records if r.levelno == logging.ERROR]) == 2


def test_an_error_on_a_non_default_tone_plays_the_default_once(make_player, dirs, caplog):
    player, fake, _ = make_player()
    player.play("bird")
    with caplog.at_level(logging.WARNING, logger=tones.log.name):
        fake.errorOccurred.emit("error", "format not supported")
        fake.errorOccurred.emit("error", "again")  # now the default is playing: log only
    default = next(t for t in SHIPPED if t.id == DEFAULT_TONE)
    assert fake.sources() == [path_of(dirs, "bird.ogg"), path_of(dirs, default.file)]


def test_an_error_on_the_default_tone_only_logs(make_player, dirs, caplog):
    player, fake, _ = make_player()
    player.play(None)
    with caplog.at_level(logging.ERROR, logger=tones.log.name):
        fake.errorOccurred.emit("error", "device gone")
    assert len(fake.sources()) == 1
    assert any(r.levelno == logging.ERROR for r in caplog.records)


def test_a_second_play_replaces_the_first(make_player):
    player, fake, _ = make_player()
    player.play("bird")
    player.play("chord")
    kinds = [c[0] for c in fake.calls if c[0] != "output"]
    assert kinds == ["stop", "source", "play", "stop", "source", "play"]


def test_the_output_device_is_set_on_every_play(make_player):
    player, _, out = make_player()
    player.play("bird")
    player.play("bird")
    assert out.devices == [0, 1]


def test_stop_stops_the_player(make_player):
    player, fake, _ = make_player()
    player.stop()
    assert fake.calls[-1] == ("stop",)


def test_release_stops_and_clears_the_source(make_player):
    player, fake, _ = make_player()
    player.play("bird")
    fake.calls.clear()
    player.release()
    assert fake.calls[0] == ("stop",)
    assert fake.calls[1][0] == "source"
    assert fake.calls[1][1].isEmpty()


def test_the_source_is_a_local_file_url(make_player, dirs):
    player, fake, _ = make_player()
    player.play("bird")
    url = next(c[1] for c in fake.calls if c[0] == "source")
    assert url == QUrl.fromLocalFile(str(path_of(dirs, "bird.ogg")))


# --- change 09: display names and the uploaded tones ---------------------------------------


def test_supported_extensions():
    assert tones.SUPPORTED_EXTENSIONS == (".wav", ".ogg", ".flac", ".mp3")


def test_a_shipped_tone_has_a_translated_name(qapp, dirs):
    assets, custom = dirs
    assert tones.display_name("marimba", custom) == ("Marimba", False)
    assert tones.display_name("marimba", custom, assets) == ("Marimba", False)


def test_a_shipped_tone_is_missing_only_when_the_assets_folder_is_given(qapp, dirs):
    assets, custom = dirs
    (assets / "marimba.wav").unlink()
    assert tones.display_name("marimba", custom) == ("Marimba", False)
    assert tones.display_name("marimba", custom, assets) == ("Marimba", True)


def test_none_shows_the_default_tones_name(qapp, dirs):
    assert tones.display_name(None, dirs[1]) == ("Chime", False)


def test_a_custom_tone_shows_its_stem_and_is_missing_without_its_file(qapp, dirs):
    _, custom = dirs
    assert tones.display_name("custom/doorbell.wav", custom) == ("doorbell", True)
    (custom / "doorbell.wav").write_bytes(b"x")
    assert tones.display_name("custom/doorbell.wav", custom) == ("doorbell", False)


def test_an_unknown_id_is_shown_as_itself_and_missing(qapp, dirs):
    assert tones.display_name("nope", dirs[1]) == ("nope", True)


def test_list_custom_filters_sorts_and_skips_temporary_files(tmp_path):
    folder = tmp_path / "tones"
    folder.mkdir()
    for name in ("b.wav", "A.OGG", "c.flac", "d.mp3", "e.txt", ".upload-1.wav", "noext"):
        (folder / name).write_bytes(b"x")
    (folder / "sub.wav").mkdir()
    assert tones.list_custom(folder) == [
        "custom/A.OGG",
        "custom/b.wav",
        "custom/c.flac",
        "custom/d.mp3",
    ]


def test_list_custom_of_a_missing_folder_is_empty(tmp_path):
    assert tones.list_custom(tmp_path / "none") == []
