"""LangChain's RecursiveCharacterTextSplitter interface over the Blood library."""
import ctypes
import struct
from collections.abc import Callable
from itertools import accumulate
from pathlib import Path
from typing import Literal

_lib = ctypes.CDLL(str(Path(__file__).with_name("libbloodsplit.so")))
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
    """Same constructor and split_text as the class in langchain-text-splitters 1.2.0.

    Regex separators and custom length functions are not supported. add_start_index is
    accepted and has no effect, because it only changes Document metadata.
    """

    def __init__(
        self,
        separators: list[str] | None = None,
        keep_separator: bool | Literal["start", "end"] = True,
        is_separator_regex: bool = False,
        *,
        chunk_size: int = 4000,
        chunk_overlap: int = 200,
        length_function: Callable[[str], int] = len,
        add_start_index: bool = False,
        strip_whitespace: bool = True,
    ) -> None:
        # Same checks, order and messages as langchain_text_splitters.base.TextSplitter.
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be > 0, got {chunk_size}")
        if chunk_overlap < 0:
            raise ValueError(f"chunk_overlap must be >= 0, got {chunk_overlap}")
        if chunk_overlap > chunk_size:
            raise ValueError(f"Got a larger chunk overlap ({chunk_overlap}) than chunk size "
                             f"({chunk_size}), should be smaller.")
        if is_separator_regex:
            raise NotImplementedError("bloodsplit does not support regex separators")
        if length_function is not len:
            raise NotImplementedError("bloodsplit only measures length with len")
        encoded = [s.encode() for s in separators or []]
        # Plain bytes and ints, so that a splitter can be pickled.
        self._separators = b"".join(encoded)
        self._lengths = tuple(map(len, encoded))
        self._chunk_size = _size("chunk_size", chunk_size)
        self._chunk_overlap = _size("chunk_overlap", chunk_overlap)
        self._keep = 0 if not keep_separator else 2 if keep_separator == "end" else 1
        self._strip = 1 if strip_whitespace else 0

    def split_text(self, text: str) -> list[str]:
        data = text.encode()  # a lone surrogate raises UnicodeEncodeError, a ValueError
        lengths = (ctypes.c_uint64 * len(self._lengths))(*self._lengths)
        capacity = len(data) + len(data) // 2 + 1024
        while True:
            out = ctypes.create_string_buffer(capacity)
            need = _split(data, len(data), self._separators, len(self._separators),
                          lengths, len(lengths), self._chunk_size,
                          self._chunk_overlap, self._keep, self._strip, out, capacity)
            if need == 0:
                raise RuntimeError(f"Blood trapped with code {_lib.blood_last_trap_code()}: "
                                   f"{_lib.blood_last_trap_msg()}")
            if need in (_NOT_UTF8, _BAD_OPTIONS):
                raise RuntimeError(f"Blood refused input that Python accepted ({need})")
            if need <= capacity:
                return _decode(memoryview(out).cast("B"))
            capacity = need


def _size(name: str, value: int) -> int:
    if value != int(value):
        raise NotImplementedError(f"bloodsplit needs a whole number for {name}, got {value}")
    return min(int(value), _HUGE)


def _decode(buf: memoryview) -> list[str]:
    (count,) = struct.unpack_from("<I", buf, 0)
    sizes = struct.unpack_from(f"<{count}I", buf, 4)
    # Decode chunk by chunk, straight from the buffer. Decoding all of them at once would be
    # one large temporary string, at up to four bytes a character.
    ends = accumulate(sizes, initial=4 + 4 * count)
    start = next(ends)
    chunks = []
    for end in ends:
        chunks.append(str(buf[start:end], "utf-8"))
        start = end
    return chunks
