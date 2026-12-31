import resource
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import bridge  # noqa: E402

CASES = [
    "", "a", "\n", "a\n\nb\n", "hello\nworld",
    "سلام دنیا\nمی\u200cروم", "Բարև\nաշխարհ", "👩‍👩‍👧\n🇦🇲", "nul\0byte\nx",
    "a long line that does not fit in the inline string " * 100,
    "\n" * 10_000,  # output is 4x the input, so the buffer has to grow
]


class BridgeTest(unittest.TestCase):
    def test_matches_python_split(self):
        for text in CASES:
            with self.subTest(text=text[:40]):
                self.assertEqual(bridge.split_lines(text), text.split("\n"))

    def test_rejects_invalid_utf8(self):
        with self.assertRaises(ValueError):
            bridge.split_bytes(b"\xff")

    def test_threads(self):
        with ThreadPoolExecutor(8) as pool:
            for text, parts in zip(CASES * 200, pool.map(bridge.split_lines, CASES * 200)):
                self.assertEqual(parts, text.split("\n"))

    def test_memory_does_not_grow_with_calls(self):
        text = "line of text\n" * 1000
        for _ in range(200):
            bridge.split_lines(text)
        before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        for _ in range(5000):
            bridge.split_lines(text)
        grown_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before
        self.assertLess(grown_kib, 10_000)


if __name__ == "__main__":
    unittest.main()
