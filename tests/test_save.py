"""Tests for OpenSmash system_data.bin complete-save patcher."""
from __future__ import annotations

import struct

from libultimate.save import (
    BASE_FIGHTERS,
    FLAGS,
    SAVE_FORMAT,
    SAVE_SIZE,
    SAVE_VERSION_1305,
    _STARTERS,
    complete_system_save,
)


def test_complete_system_save_idempotent(tmp_path):
    buf = bytearray(SAVE_SIZE)
    struct.pack_into("<III", buf, 0, SAVE_SIZE, SAVE_FORMAT, SAVE_VERSION_1305)
    for n in _STARTERS:
        buf[FLAGS + 8 * n] = 1

    save_path = tmp_path / "system_data.bin"
    save_path.write_bytes(buf)

    assert complete_system_save(save_path) is True
    patched = save_path.read_bytes()
    for n in range(BASE_FIGHTERS):
        assert patched[FLAGS + 8 * n] == 1

    # Running a second time is idempotent
    assert complete_system_save(save_path) is True
    assert save_path.read_bytes() == patched


def test_complete_system_save_rejects_invalid_file(tmp_path):
    bad = tmp_path / "bad.bin"
    bad.write_bytes(b"not a save")
    assert complete_system_save(bad) is False
