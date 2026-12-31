"""Checks of the Python-to-Blood boundary. Behaviour is checked by scripts/parity.py."""
import resource
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
from bridge import RecursiveCharacterTextSplitter  # noqa: E402


class BoundaryTest(unittest.TestCase):
    def test_output_larger_than_the_first_buffer(self):
        # Heavy overlap repeats the text many times over.
        splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=99, separators=[""])
        text = "".join(chr(0x531 + i % 38) for i in range(2000))
        self.assertEqual(splitter.split_text(text), [text[i:i + 100] for i in range(1901)])

    def test_nul_survives(self):
        splitter = RecursiveCharacterTextSplitter(chunk_size=3, chunk_overlap=0, separators=["\0"])
        self.assertEqual(splitter.split_text("ab\0cd"), ["ab", "\0cd"])

    def test_lone_surrogate_is_refused(self):
        with self.assertRaises(ValueError):
            RecursiveCharacterTextSplitter().split_text("\ud800")

    def test_threads(self):
        splitter = RecursiveCharacterTextSplitter(chunk_size=20, chunk_overlap=5)
        texts = [f"سلام Բարև 👩‍👩‍👧 {i}\n\n" * (i % 30) for i in range(2000)]
        expected = [splitter.split_text(text) for text in texts]
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(list(pool.map(splitter.split_text, texts)), expected)

    def test_memory_does_not_grow_with_calls(self):
        splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=20)
        text = "line of text\n" * 1000
        for _ in range(200):
            splitter.split_text(text)
        before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        for _ in range(3000):
            splitter.split_text(text)
        self.assertLess(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before, 10_000)


if __name__ == "__main__":
    unittest.main()
