<p align="center">
  <img src="docs/assets/banner.svg" alt="bloodsplit: LangChain's recursive text splitter, written in Blood" width="100%">
</p>

<p align="center">
  <a href="https://github.com/AbtinDahaei/bloodsplit/actions/workflows/ci.yml"><img src="https://github.com/AbtinDahaei/bloodsplit/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/parity-6%2C077%20%2F%206%2C077-b3121b" alt="Parity: 6,077 of 6,077 cases">
  <img src="https://img.shields.io/badge/Blood-0.0.28-8f0710" alt="Blood 0.0.28">
  <img src="https://img.shields.io/badge/Python-3.11%20%7C%203.14-8f0710" alt="Tested on Python 3.11 and 3.14">
  <img src="https://img.shields.io/badge/platform-Linux%20x86--64-3a0a10" alt="Linux x86-64">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-3a0a10" alt="MIT licence"></a>
</p>

<p align="center">
  <a href="#-quickstart">Quickstart</a> ·
  <a href="#-install">Install</a> ·
  <a href="#-benchmarks">Benchmarks</a> ·
  <a href="#-limitations">Limitations</a> ·
  <a href="docs/blog-draft.md">The story</a>
</p>

---

`bloodsplit` is LangChain's `RecursiveCharacterTextSplitter` rewritten in
[Blood](https://github.com/anomalyco/blood) and called from Python.

| 🩸 Same output | ⚡ Faster on real documents | 🔁 Drop-in |
|---|---|---|
| Identical chunks to LangChain on all 6,077 test cases | 1.6 to 8.6 times the speed on four texts of about 1 MB | Same constructor and `split_text`; no Python dependencies |

**Pick bloodsplit if you want LangChain's exact chunks, only faster.** If speed matters most and
any sensible chunks will do, [chonkie](https://github.com/chonkie-inc/chonkie) was quicker in our
benchmark on three of the four texts and level on source code.

> [!IMPORTANT]
> It is **slower** than LangChain on very short texts and uses **more** memory while splitting.
> See [the benchmarks](#-benchmarks).

## 🩸 Quickstart

After [building the wheel](#-install):

```python
from bloodsplit import RecursiveCharacterTextSplitter  # was: from langchain_text_splitters import ...

splitter = RecursiveCharacterTextSplitter(chunk_size=12, chunk_overlap=4)
print(splitter.split_text("Hello world, this is a test."))
# ['Hello world,', 'this is a', 'a test.']
```

## 📦 Install

There is no package on PyPI yet. You build the wheel from this repository.

You need Linux on x86-64 with AVX2 and glibc 2.34 or newer (Ubuntu 22.04, Debian 12, RHEL 9),
and Clang 16 or newer. These commands are for Ubuntu 24.04:

```bash
sudo apt-get update
```

```bash
sudo apt-get install -y clang git curl
```

Install [uv](https://docs.astral.sh/uv/) 0.13.5, which also fetches Python 3.14.4:

```bash
curl -LsSf https://astral.sh/uv/0.13.5/install.sh | sh
```

Install Blood 0.0.28:

```bash
curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.28/tools/install/install.sh | sh -s -- --version 0.0.28
```

Open a new terminal, or add both tools to this one:

```bash
export PATH="$HOME/.blood/bin:$HOME/.local/bin:$PATH"
```

```bash
git clone https://github.com/AbtinDahaei/bloodsplit.git
```

```bash
cd bloodsplit
```

```bash
sh scripts/wheel.sh
```

The wheel is now in `dist/`. Install it into your project's environment with
`pip install /path/to/bloodsplit/dist/*.whl`.

## ✅ Parity

This builds the wheel, installs it into a new environment, runs the Python tests, then compares
all 6,077 cases with what LangChain returned for them:

```bash
sh scripts/check.sh
```

The last line is `all           6077 / 6077`. To run the Blood unit and property tests:

```bash
(cd blood && blood test)
```

The cases are in `tests/data/cases.jsonl`, generated from the real LangChain class with a fixed
seed. To confirm that LangChain still produces that file byte for byte:

```bash
build/check-venv/bin/python scripts/make_cases.py --check
```

## 📊 Benchmarks

![Throughput of bloodsplit, LangChain, chonkie and semantic-text-splitter](bench/results/throughput.svg)

Median of 15 runs after 3 warm-up runs, `chunk_size=1000`, `chunk_overlap=200`, in MB/s:

| Text | bloodsplit | LangChain | chonkie * | semantic-text-splitter * |
|---|---|---|---|---|
| English prose (711 kB) | 518 | 219 | 1,241 | 355 |
| Markdown (1.2 MB) | 364 | 224 | 1,027 | 342 |
| Source code (1.2 MB) | 846 | 214 | 855 | 308 |
| Persian (1.0 MB) | 202 | 24 | 1,868 | 193 |

\* **Only LangChain is a like-for-like comparison.** chonkie and semantic-text-splitter produce
different chunks. chonkie's recursive chunker also has no overlap, so it does less work.

| Other measurements | bloodsplit | LangChain |
|---|---|---|
| Import time | 1.3 ms | 455 ms |
| Peak memory of the whole process | 26–37 MiB | 56–63 MiB |
| Peak memory added by one split | 5–13 MiB | 2–5 MiB |
| `split_text` on 0 characters | 3.5 µs | 1.8 µs |
| `split_text` on 100 characters | 4.1 µs | 2.6 µs |
| `split_text` on 1,000 characters | 5.6 µs | 5.6 µs |
| `split_text` on 10,000 characters | 20 µs | 44 µs |

A bare call from Python into the library costs about 0.14 µs.

These were measured on one laptop (AMD Ryzen 9 5900HX, `powersave` governor, Linux 7.0, Python
3.14.4) with LangChain 1.2.0, chonkie 2.0.0 and semantic-text-splitter 0.33.6. Separate full
runs have differed by 15%, so do not read much into small gaps. Every sample is in
[`raw.csv`](bench/results/raw.csv), with the spread in [`summary.csv`](bench/results/summary.csv).

### Rerun it

On an idle machine, in a few minutes:

```bash
sh scripts/bench.sh
```

It downloads four texts from pinned commits, checks their SHA-256, and overwrites
`bench/results/`. Your numbers will differ with your hardware.

## ⚠️ Limitations

- Only `split_text`. No `Document` methods, `from_language`, or token-based length.
- Regex separators, a custom `length_function` and fractional sizes raise `NotImplementedError`.
- Text containing a lone surrogate raises `UnicodeEncodeError`. LangChain accepts it.
- LangChain logs a warning when a chunk is longer than `chunk_size`. bloodsplit does not.
- Linux x86-64 only.
- Parity is with `langchain-text-splitters` 1.2.0. A later LangChain may behave differently.
- Blood is pre-alpha and changes without backward compatibility, so this builds with 0.0.28 only.
- Blood 0.0.28 links libraries so that they need glibc 2.36.
  [`scripts/clang-glibc234.sh`](scripts/clang-glibc234.sh) turns that option off to get 2.34.

## 🗂️ Layout

| Path | What is there |
|---|---|
| `blood/splitter.blood` | The splitter |
| `blood/export.blood` | The C function that Python calls |
| `python/bloodsplit/` | The Python class, which calls it with `ctypes` |
| `tests/`, `scripts/parity.py` | Python tests and parity |
| `bench/` | The benchmark |

## 🙏 Credit and licence

The algorithm and its behaviour are [LangChain's](https://github.com/langchain-ai/langchain)
(`langchain-text-splitters`, MIT, Copyright (c) LangChain, Inc.; see [NOTICE](NOTICE)).
bloodsplit is not affiliated with LangChain or Anomaly. MIT licence, see [LICENSE](LICENSE).

The benchmark texts are downloaded, not included: *Pride and Prejudice* (public domain, Project
Gutenberg), *The Rust Programming Language* (MIT or Apache-2.0), modules of CPython 3.14.4
(PSF licence) and the UD Persian-Seraji treebank (CC BY-SA 4.0).

---

<p align="center"><sub>🩸 Written in Blood.</sub></p>
