"""Milestone 1 spike: call a Blood shared library from Python with ctypes."""
import ctypes
import struct
from pathlib import Path

_lib = ctypes.CDLL(str(Path(__file__).resolve().parent.parent / "build" / "libbloodsplit.so"))
_split = _lib.bloodsplit_split_lines
_split.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
_split.restype = ctypes.c_uint64
_lib.blood_last_trap_code.restype = ctypes.c_int32

_NOT_UTF8 = 2**64 - 1


def split_bytes(data: bytes) -> list[str]:
    capacity = 2 * len(data) + 64
    while True:
        out = ctypes.create_string_buffer(capacity)
        need = _split(data, len(data), out, capacity)
        if need == 0:
            raise RuntimeError(f"Blood trapped, code {_lib.blood_last_trap_code()}")
        if need == _NOT_UTF8:
            raise ValueError("input is not valid UTF-8")
        if need <= capacity:
            return _decode(ctypes.string_at(out, need))
        capacity = need


def split_lines(text: str) -> list[str]:
    return split_bytes(text.encode())


def _decode(buf: bytes) -> list[str]:
    (count,) = struct.unpack_from("<I", buf, 0)
    pos, parts = 4, []
    for _ in range(count):
        (size,) = struct.unpack_from("<I", buf, pos)
        pos += 4
        parts.append(buf[pos:pos + size].decode())
        pos += size
    return parts
