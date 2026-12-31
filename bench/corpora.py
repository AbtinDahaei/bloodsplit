"""Downloads the four benchmark corpora from pinned commits into build/corpora/.

Each finished corpus is checked against the SHA-256 in corpora.sha256.json, so a run either
uses exactly the text the published numbers were measured on or stops.
"""
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "corpora"
HASHES = Path(__file__).with_name("corpora.sha256.json")

RAW = "https://raw.githubusercontent.com"
CPYTHON = f"{RAW}/python/cpython/23116f998f6789d8c2fbe5ed5b8146854c8c2a4f/Lib"
CPYTHON_FILES = ["_pydecimal.py", "argparse.py", "inspect.py", "typing.py", "dataclasses.py",
                 "enum.py", "subprocess.py", "tarfile.py", "zipfile/__init__.py", "pydoc.py"]
BOOK = "0dc9b6b273e51160f839868c1b8287a4e4221cec"


def fetch(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def english():
    """Jane Austen, Pride and Prejudice (public domain), Project Gutenberg text.

    The file has Windows line endings, which would hide every paragraph break from the
    default separators, so they are turned into plain newlines.
    """
    return fetch(f"{RAW}/GITenberg/Pride-and-Prejudice_1342/81db45c9c48c592f0b77f01fc59e677ad0a5634e/1342-0.txt"
                 ).decode("utf-8-sig").replace("\r\n", "\n")


def markdown():
    """The Rust Programming Language, src/*.md (MIT or Apache-2.0)."""
    archive = fetch(f"https://codeload.github.com/rust-lang/book/tar.gz/{BOOK}")
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:  # read in memory, nothing is extracted
        names = sorted(n for n in tar.getnames()
                       if n.startswith(f"book-{BOOK}/src/") and n.endswith(".md"))
        return "\n\n".join(tar.extractfile(n).read().decode() for n in names)


def code():
    """Ten modules of the CPython 3.14.4 standard library (PSF licence)."""
    return "\n\n".join(fetch(f"{CPYTHON}/{name}").decode() for name in CPYTHON_FILES)


def persian():
    """Sentences of the UD Persian-Seraji treebank (CC BY-SA 4.0), ten to a paragraph."""
    conllu = fetch(f"{RAW}/UniversalDependencies/UD_Persian-Seraji/"
                   "5af470685991bc4669468d6e4dcfe2e097cd7ee7/fa_seraji-ud-train.conllu").decode()
    sentences = [line.removeprefix("# text = ") for line in conllu.split("\n")
                 if line.startswith("# text = ")]
    return "\n\n".join(" ".join(sentences[i:i + 10]) for i in range(0, len(sentences), 10))


CORPORA = {"english": english, "markdown": markdown, "code": code, "persian": persian}


def main():
    record = "--record" in sys.argv  # only for the person adding or changing a corpus
    want = {} if record else json.loads(HASHES.read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in CORPORA.items():
        path = OUT / f"{name}.txt"
        data = path.read_bytes() if path.exists() and not record else build().encode()
        digest = hashlib.sha256(data).hexdigest()
        if record:
            want[name] = digest
        elif digest != want[name]:
            sys.exit(f"{name}: SHA-256 {digest} is not the pinned {want[name]} (delete {path} and retry)")
        path.write_bytes(data)
        print(f"{name:9} {len(data):>9,} bytes")
    if record:
        HASHES.write_text(json.dumps(want, indent=2) + "\n")


if __name__ == "__main__":
    main()
