"""DEVPROPTYPE decoding from raw bytes."""

import uuid
from datetime import UTC, datetime

from budbattery.backend.cfgmgr import (
    RawValue,
    decode_property,
    format_value,
)


def test_byte():
    assert decode_property(0x03, bytes([84])) == 84


def test_boolean_true_and_false():
    assert decode_property(0x11, b"\xff") is True
    assert decode_property(0x11, b"\x00") is False


def test_unsigned_ints():
    assert decode_property(0x05, (513).to_bytes(2, "little")) == 513
    assert decode_property(0x07, (70000).to_bytes(4, "little")) == 70000
    assert decode_property(0x09, (2**40).to_bytes(8, "little")) == 2**40


def test_int32_negative():
    assert decode_property(0x06, (-5).to_bytes(4, "little", signed=True)) == -5


def test_string_strips_terminator():
    assert decode_property(0x12, "Synthetic Buds\x00".encode("utf-16-le")) == "Synthetic Buds"


def test_string_list_drops_trailing_empties():
    raw = "one\x00two\x00\x00".encode("utf-16-le")
    assert decode_property(0x2012, raw) == ["one", "two"]


def test_guid():
    g = uuid.UUID("11111111-2222-3333-4444-555555555555")
    assert decode_property(0x0D, g.bytes_le) == "{11111111-2222-3333-4444-555555555555}"


def test_filetime_is_utc():
    unix_epoch_ticks = 116444736000000000
    raw = unix_epoch_ticks.to_bytes(8, "little")
    assert decode_property(0x10, raw) == datetime(1970, 1, 1, tzinfo=UTC)


def test_unknown_type_becomes_raw_with_type_code_and_hex():
    v = decode_property(0x0A, b"\x01\x02")
    assert v == RawValue(0x0A, b"\x01\x02")
    assert str(v) == "type=0x000A hex=0102"


def test_array_type_becomes_raw():
    v = decode_property(0x1003, b"\xde\xad")  # BINARY (BYTE | ARRAY)
    assert isinstance(v, RawValue)
    assert str(v) == "type=0x1003 hex=dead"


def test_wrong_length_falls_back_to_raw():
    assert isinstance(decode_property(0x07, b"\x01"), RawValue)


def test_format_value():
    assert format_value(None) == "none"
    assert format_value(True) == "true"
    assert format_value(["a", "b"]) == "[a, b]"
    assert format_value(0) == "0"
