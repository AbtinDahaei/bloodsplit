"""Writes the answer key: splitter inputs and what real LangChain returns for them.

    python scripts/make_cases.py          # write tests/data/cases.jsonl
    python scripts/make_cases.py --check  # fail if the committed file differs

One JSON object per line: id, category, text, args (only the constructor
arguments that were passed) and either chunks or error.
"""
import argparse
import hashlib
import json
import logging
import platform
import random
import sys
from importlib.metadata import version
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "cases.jsonl"
META = OUT.with_name("cases.meta.json")
SEED = 20261231
COUNT = 6000
LANGCHAIN = "1.2.0"
PYTHON = (ROOT / ".python-version").read_text().strip()

KEEP = [None, True, False, "start", "end"]  # None: leave the argument out
DEFAULT_SEPARATORS = ["\n\n", "\n", " ", ""]

ENGLISH = "the quick brown fox jumps over a lazy dog and runs . , ; ! ? don't e.g. 3.14".split()
PERSIAN = "سلام دنیا من کتاب می\u200cروم خانه‌ها است که را در به از ۱۲۳ ، ؛ ؟ «نقل» مــتن".split()
ARMENIAN = "Բարև աշխարհ ես գիրք կարդում եմ և ու տուն ։ ՝ ՞ ՛ ԵՒ ﬓ".split()
EMOJI = ["😀", "👩‍👩‍👧‍👦", "🇦🇲", "🇮🇷", "👍🏽", "❤️", "1️⃣", "e\u0301", "𝔘𝔫𝔦", "漢字", "ａｂ"]
CODE = ["def", "return", "self.x", "=", "(", ")", "{", "}", "[i]", "\\n", "a|b", "x*y", "^$", "+=", "# note"]
MARKDOWN = ["#", "##", "-", "*", "```", "**bold**", "[link](u)", "|", "---", "> quote", "title"]
# Everything str.isspace() accepts, plus look-alikes that str.strip() must keep.
SPACES = [chr(i) for i in range(sys.maxunicode + 1) if chr(i).isspace()]
NOT_SPACES = ["\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u180e", "\x00", "\x1b", "\x7f"]
CUSTOM = [".", ". ", ",", "|", "||", "*", "***", "(", ")", "[", "\\", "\\n", "^", "$", "+", "?", "aa",
          "aba", "ab", "\r\n", "\t", "  ", "\n\n\n", "。", "،", "։", "\u200c", "😀", "🇦🇲", "é", "e\u0301",
          "==", "the", "\n## ", "\n```", "\x00", "\u3000", "\u2028"]


def joined(rng, words, joiners, low=0, high=60):
    out = []
    for _ in range(rng.randint(low, high)):
        out.append(rng.choice(words))
        out.append(rng.choice(joiners))
    if out and rng.random() < 0.5:
        out.pop()
    return "".join(out)


def prose(rng, words):
    return joined(rng, words, [" "] * 12 + ["\n", "\n", "\n\n", "  ", "\n\n\n", ". "])


def long_word(rng):
    alphabet = rng.choice(["a", "ab", "abcdefgh", "سلام", "Բարև", "😀🇦🇲\u200d", "漢"])
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 300)))


def text_and_separators(rng, category):
    """Returns (text, separators); separators None means "leave the argument out"."""
    if category == "empty":
        text = rng.choice(["", "", " ", "\n", "\n\n", "\n\n\n\n", "".join(rng.choices(SPACES, k=rng.randint(1, 8)))])
        return text, rng.choice([None, [], [""], [" "], ["\n"], ["x", ""]])
    if category in ("english", "persian", "armenian"):
        words = {"english": ENGLISH, "persian": PERSIAN, "armenian": ARMENIAN}[category]
        return prose(rng, words), rng.choice([None, None, None, [" "], ["\n\n", "\n"], [". ", " ", ""]])
    if category == "emoji":
        return joined(rng, EMOJI + ENGLISH[:4], ["", "", " ", "\n", "\n\n", "\u200d"]), rng.choice([None, None, [""], [" ", ""]])
    if category == "whitespace":
        pieces = ["a", "bb", "ccc", "س", "Բ", *NOT_SPACES]
        text = joined(rng, pieces + SPACES, [""] + SPACES + [" ", "\n", "\n\n"])
        return text, rng.choice([None, None, [""], [" "], ["\n\n", "\n", " "], [rng.choice(SPACES), ""]])
    if category == "long_words":
        text = joined(rng, [long_word(rng) for _ in range(4)], [" ", "\n", "\n\n", ""], 1, 6)
        return text, rng.choice([None, None, [""], [" "], ["\n\n", "\n", " "]])
    if category == "custom":
        separators = rng.sample(CUSTOM, rng.randint(1, 4))
        if rng.random() < 0.5:
            separators.insert(rng.choice([len(separators), len(separators), rng.randrange(len(separators))]), "")
        if rng.random() < 0.05:
            separators += separators[:1]
        words = ["a", "b", "ab", "word", "سلام", "Բարև", "x" * rng.randint(2, 40), *separators, *separators]
        return joined(rng, words, ["", " ", *separators]), separators
    if category == "markdown":
        return joined(rng, MARKDOWN + ENGLISH[:8], [" ", " ", " ", "\n", "\n\n"]), rng.choice(
            [None, ["\n## ", "\n\n", "\n", " ", ""], ["\n```", "\n", ""]])
    if category == "code":
        return joined(rng, CODE + ENGLISH[:4], [" ", " ", "\n", "\n    ", "\n\n", "\t", "\r\n"]), rng.choice(
            [None, ["\nclass ", "\ndef ", "\n\n", "\n", " ", ""], ["(", ")", " "]])
    if category == "boundary":
        # Pieces whose lengths sit right at, just under and just over a small limit.
        size = rng.randint(2, 12)
        sep = rng.choice([" ", "\n", "\n\n", ", ", "|"])
        lengths = [max(1, size + rng.choice([-2, -1, 0, 1, 2]) - rng.choice([0, len(sep)])) for _ in range(rng.randint(1, 8))]
        return sep.join(rng.choice("abسԲ😀") * n for n in lengths), [sep, ""] if rng.random() < 0.5 else [sep]
    assert category == "large", category
    words = rng.choice([ENGLISH, PERSIAN, ARMENIAN, CODE])
    return joined(rng, words, [" "] * 15 + ["\n", "\n\n"], 600, 1500), None


def size_args(rng, category, text):
    if category == "large" and rng.random() < 0.5:
        return {}  # defaults: 4000 and 200
    if category == "boundary":
        size = max(1, len(text.split()[0]) + rng.choice([-1, 0, 1])) if text.split() else 5
    elif category == "large":
        size = rng.choice([100, 200, 500, 1000, 4000])
    else:
        size = rng.choice([1, 2, 3, 4, 5, 7, 10, 15, 20, 30, 50, 80, 200, max(1, len(text)), max(1, len(text) - 1)])
    overlap = rng.choice([0, 0, 1, size // 4, size // 2, max(0, size - 1), size])
    return {"chunk_size": size, "chunk_overlap": min(overlap, size)}


CATEGORIES = ["empty", "english", "persian", "armenian", "emoji", "whitespace", "long_words",
              "custom", "markdown", "code", "boundary"]


def make_inputs(rng):
    for i in range(COUNT):
        category = "large" if i % 60 == 59 else CATEGORIES[i % len(CATEGORIES)]
        text, separators = text_and_separators(rng, category)
        args = size_args(rng, category, text)
        if separators is not None:
            args["separators"] = separators
        keep = KEEP[(i // len(CATEGORIES)) % len(KEEP)]
        if keep is not None:
            args["keep_separator"] = keep
        if rng.random() < 0.2:
            args["strip_whitespace"] = False
        yield category, text, args

    # Invalid sizes, and the valid values right next to them.
    for size in [-5, -1, 0, 1, 2, 10, None]:
        for overlap in [-1, 0, 1, 2, 10, 11, 200, 201, 4000, 4001, None]:
            args = {}
            if size is not None:
                args["chunk_size"] = size
            if overlap is not None:
                args["chunk_overlap"] = overlap
            yield "arguments", "some text to split", args


def run(text, args):
    try:
        return {"chunks": RecursiveCharacterTextSplitter(**args).split_text(text)}
    except Exception as error:  # record whatever the original raises
        return {"error": {"type": type(error).__name__, "message": str(error)}}


def generate():
    rng = random.Random(SEED)
    lines = []
    for number, (category, text, args) in enumerate(make_inputs(rng)):
        case = {"id": number, "category": category, "text": text, "args": args, **run(text, args)}
        lines.append(json.dumps(case) + "\n")
    return "".join(lines).encode("ascii")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check

    have = version("langchain-text-splitters")
    if have != LANGCHAIN or platform.python_version() != PYTHON:
        sys.exit(f"need langchain-text-splitters {LANGCHAIN} on Python {PYTHON}, "
                 f"found {have} on {platform.python_version()}")
    logging.disable(logging.WARNING)  # "Created a chunk of size ..." on every long word

    data = generate()
    meta = {
        "seed": SEED,
        "cases": data.count(b"\n"),
        "python": PYTHON,
        "langchain-text-splitters": LANGCHAIN,
        "langchain-core": version("langchain-core"),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    if check:
        if OUT.read_bytes() != data or json.loads(META.read_text()) != meta:
            sys.exit("answer key differs from what LangChain produces now")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(data)
        META.write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
