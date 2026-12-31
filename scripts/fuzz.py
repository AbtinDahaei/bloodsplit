"""Compares bloodsplit with the installed LangChain on new random inputs.

    python scripts/fuzz.py                      # new seeds every time; prints them
    python scripts/fuzz.py --seed 123 --seeds 1 # repeat one

Exit status 1 if any input gives a different result.
"""
import argparse
import json
import logging
import random
import secrets
import sys

import make_cases  # LangChain's side, and the generator behind the answer key
import parity      # bloodsplit's side


def unstructured(rng, count=2000):
    """Text from a small mixed alphabet, with separators cut out of the text itself."""
    alphabet = ["a", "b", " ", " ", "\n", "\n", ".", "|", "\x1c", "\xa0", "\u200c", "\u3000", "س", "Բ", "漢", "😀", "\x00"]
    for _ in range(count):
        text = "".join(rng.choices(rng.sample(alphabet, rng.randint(2, len(alphabet))), k=rng.randint(0, 120)))
        args = {"chunk_size": rng.randint(1, 30), "keep_separator": rng.choice([True, False, "start", "end"]),
                "strip_whitespace": rng.random() < 0.7}
        args["chunk_overlap"] = rng.randint(0, args["chunk_size"])
        if text and rng.random() < 0.7:
            cuts = [(rng.randrange(len(text)), rng.randint(1, 3)) for _ in range(rng.randint(1, 4))]
            args["separators"] = [text[i:i + n] for i, n in cuts] + rng.choice([[], [""]])
        yield "unstructured", text, args


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=None, help="first seed (default: random)")
    parser.add_argument("--seeds", type=int, default=10, help="how many seeds to run")
    options = parser.parse_args()
    first = secrets.randbits(32) if options.seed is None else options.seed
    logging.disable(logging.WARNING)

    total = different = 0
    print(f"seeds {first} to {first + options.seeds - 1}")
    for seed in range(first, first + options.seeds):
        rng = random.Random(seed)
        for _, text, args in [*make_cases.make_inputs(rng), *unstructured(rng)]:
            want, got = make_cases.run(text, args), parity.run({"text": text, "args": args})
            total += 1
            if want != got:
                different += 1
                if different <= 5:
                    print(json.dumps({"seed": seed, "text": text, "args": args, "langchain": want, "bloodsplit": got}))
    print(f"{total - different} / {total} the same")
    sys.exit(1 if different else 0)


if __name__ == "__main__":
    main()
