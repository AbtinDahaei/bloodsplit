"""Runs every case in the answer key through the Blood splitter.

    python scripts/parity.py    # exit status 1 if any case differs
    python scripts/parity.py fast_text_splitter:RecursiveSplitter    # another library's class
"""
import hashlib
import importlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from bloodsplit import RecursiveCharacterTextSplitter


def run(case):
    try:
        return {"chunks": RecursiveCharacterTextSplitter(**case["args"]).split_text(case["text"])}
    except Exception as error:
        return {"error": {"type": type(error).__name__, "message": str(error)}}


def main():
    global RecursiveCharacterTextSplitter
    if sys.argv[1:]:
        module, _, name = sys.argv[1].partition(":")
        RecursiveCharacterTextSplitter = getattr(importlib.import_module(module), name)
    data = (ROOT / "tests" / "data" / "cases.jsonl").read_bytes()
    meta = json.loads((ROOT / "tests" / "data" / "cases.meta.json").read_text())
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        sys.exit("cases.jsonl does not match cases.meta.json: regenerate it, never edit it")

    total, failed, failures = Counter(), Counter(), []
    for line in data.splitlines():
        case = json.loads(line)
        want = {key: case[key] for key in ("chunks", "error") if key in case}
        got = run(case)
        total[case["category"]] += 1
        if got != want:
            failed[case["category"]] += 1
            failures.append((case, got))

    for category, count in total.items():
        print(f"{category:12} {count - failed[category]:5} / {count}")
    print(f"{'all':12} {sum(total.values()) - len(failures):5} / {sum(total.values())}")
    # The shortest failing texts are the quickest to debug.
    for case, got in sorted(failures, key=lambda pair: len(pair[0]["text"]))[:5]:
        print(json.dumps({**case, "got": got}))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
