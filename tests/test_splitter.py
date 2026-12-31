"""Checks of the Python-to-Blood boundary. Behaviour is checked by scripts/parity.py."""
import inspect
import pickle
import resource
import unittest
from concurrent.futures import ThreadPoolExecutor

import langchain_text_splitters as langchain
from bloodsplit import RecursiveCharacterTextSplitter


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

    def test_takes_the_same_arguments_as_langchain(self):
        def parameters(function):
            return {name: p.default for name, p in inspect.signature(function).parameters.items()
                    if p.kind is not p.VAR_KEYWORD}

        theirs = parameters(langchain.TextSplitter.__init__)
        theirs.update(parameters(langchain.RecursiveCharacterTextSplitter.__init__))
        self.assertEqual(parameters(RecursiveCharacterTextSplitter.__init__), theirs)
        positional = RecursiveCharacterTextSplitter(["|"], False, False, chunk_size=1, chunk_overlap=0)
        self.assertEqual(positional.split_text("a|b"), ["a", "b"])

    def test_unsupported_arguments_are_refused(self):
        for kwargs in ({"is_separator_regex": True}, {"length_function": lambda s: 1},
                       {"chunk_size": 10.5, "chunk_overlap": 0}):
            with self.subTest(kwargs=list(kwargs)), self.assertRaises(NotImplementedError):
                RecursiveCharacterTextSplitter(**kwargs)

    def test_can_be_pickled(self):
        splitter = RecursiveCharacterTextSplitter(["|"], chunk_size=1, chunk_overlap=0)
        self.assertEqual(pickle.loads(pickle.dumps(splitter)).split_text("a|b"), splitter.split_text("a|b"))

    def test_strips_exactly_the_code_points_python_strips(self):
        splitter = RecursiveCharacterTextSplitter(["|"], keep_separator=False)
        for code in range(0x110000):
            if 0xD800 <= code <= 0xDFFF:  # surrogates are not text
                continue
            c = chr(code)
            if c != "|":
                text = f"{c}a{c}"
                self.assertEqual(splitter.split_text(text), [text.strip()], hex(code))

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
