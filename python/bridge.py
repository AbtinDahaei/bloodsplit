"""LangChain's RecursiveCharacterTextSplitter interface over the Blood library."""
import ctypes
import struct
from pathlib import Path

_lib = ctypes.CDLL(str(Path(__file__).resolve().parent.parent / "build" / "libbloodsplit.so"))
_split = _lib.bloodsplit_split_text
_split.argtypes = [
    ctypes.c_char_p, ctypes.c_size_t,  # text
    ctypes.c_char_p, ctypes.c_size_t,  # separators, back to back
    ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t,  # their sizes in bytes
    ctypes.c_uint64, ctypes.c_uint64,  # chunk_size, chunk_overlap
    ctypes.c_uint32, ctypes.c_uint32,  # keep, strip
    ctypes.c_void_p, ctypes.c_size_t,  # output
]
_split.restype = ctypes.c_uint64
_lib.blood_last_trap_code.restype = ctypes.c_int32
_lib.blood_last_trap_msg.restype = ctypes.c_char_p

_NOT_UTF8 = 2**64 - 1
_BAD_OPTIONS = 2**64 - 2
# Larger than any text, so clamping a bigger Python int to it changes nothing.
_HUGE = 2**62


class RecursiveCharacterTextSplitter:
    def __init__(self, separators=None, keep_separator=True, chunk_size=4000,
                 chunk_overlap=200, strip_whitespace=True):
        # Same checks, order and messages as langchain_text_splitters.base.TextSplitter.
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be > 0, got {chunk_size}")
        if chunk_overlap < 0:
            raise ValueError(f"chunk_overlap must be >= 0, got {chunk_overlap}")
        if chunk_overlap > chunk_size:
            raise ValueError(f"Got a larger chunk overlap ({chunk_overlap}) than chunk size "
                             f"({chunk_size}), should be smaller.")
        encoded = [s.encode() for s in separators or []]
        self._separators = b"".join(encoded)
        self._lengths = (ctypes.c_uint64 * len(encoded))(*map(len, encoded))
        self._chunk_size = min(chunk_size, _HUGE)
        self._chunk_overlap = min(chunk_overlap, _HUGE)
        self._keep = 0 if not keep_separator else 2 if keep_separator == "end" else 1
        self._strip = 1 if strip_whitespace else 0

    def split_text(self, text: str) -> list[str]:
        data = text.encode()  # a lone surrogate raises UnicodeEncodeError, a ValueError
        capacity = 2 * len(data) + 64
        while True:
            out = ctypes.create_string_buffer(capacity)
            need = _split(data, len(data), self._separators, len(self._separators),
                          self._lengths, len(self._lengths), self._chunk_size,
                          self._chunk_overlap, self._keep, self._strip, out, capacity)
            if need == 0:
                raise RuntimeError(f"Blood trapped with code {_lib.blood_last_trap_code()}: "
                                   f"{_lib.blood_last_trap_msg()}")
            if need in (_NOT_UTF8, _BAD_OPTIONS):
                raise RuntimeError(f"Blood refused input that Python accepted ({need})")
            if need <= capacity:
                return _decode(ctypes.string_at(out, need))
            capacity = need


def _decode(buf: bytes) -> list[str]:
    (count,) = struct.unpack_from("<I", buf, 0)
    pos, parts = 4, []
    for _ in range(count):
        (size,) = struct.unpack_from("<I", buf, pos)
        pos += 4
        parts.append(buf[pos:pos + size].decode())
        pos += size
    return parts
