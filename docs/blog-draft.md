# Porting LangChain's text splitter to a pre-alpha language: what worked and what broke

*Draft.*

`RecursiveCharacterTextSplitter` is the function many retrieval pipelines call before anything
else. It is also small, pure and easy to check against the original, which makes it a good first
thing to port to a new language. I ported it to [Blood](https://github.com/anomalyco/blood), a
compiled language that is still pre-alpha, and made it callable from Python.

The goal was strict: the same chunks as `langchain-text-splitters` 1.2.0, and a benchmark that
reports losses as plainly as wins.

## Build the answer key before the port

A script with a fixed seed generates 6,077 inputs and records what the real LangChain class
returns for each: empty text, Persian, Armenian, emoji, odd whitespace, long unbroken words,
custom separators, every `keep_separator` value and invalid arguments. To check that the cases
had teeth, I planted likely porting mistakes in LangChain itself. Changing `<` to `<=` broke 451
cases, and measuring length in bytes broke 2,607.

## What worked

**The bridge to Python.** Blood builds an ordinary C shared library, and `ctypes` loads it. No
binding generator and no CPython API are involved, so one wheel serves every Python version.
An exported function cannot return a list, so Python passes a buffer and Blood fills it.

**The port.** The first version matched all 6,077 cases on its first run.

**Testing.** Tests live beside the code, and Blood's `verify` package runs properties on random
input and shrinks the failures, much like Hypothesis.

## What broke

**It was slow.** The first port was a line-for-line translation, and it lost to LangChain on
three of four texts, for example 149 MB/s against 251 on Markdown. The profiler showed about
15,000 memory allocations per split: each piece became a new string. In Python that is
unavoidable and well optimised. In Blood it was the whole cost.

The fix was to stop building strings. A piece is now a pair of byte offsets into the input, and
only finished chunks are copied. Blood's `[u8]` slices are views, so recursing into part of the
text copies nothing. After that it ran at 1.6 to 8.6 times LangChain's speed.

**Memory.** Python also turned all the chunks into one big string before cutting it up, which costs
up to four bytes a character. Decoding each chunk on its own cut the memory a split needs by about
a third to a half, and raised the speed again, to 2.5 to 8.6 times LangChain's.

**Two definitions of whitespace.** `str.strip()` also removes U+001C to U+001F, which are not
Unicode `White_Space`. Blood's library follows Unicode, so the port has its own check, and a test
now compares it with Python on every code point.

**A newer glibc than expected.** Blood 0.0.28 links shared libraries with
`-z pack-relative-relocs`, which requires glibc 2.36 and would shut out Ubuntu 22.04. A
[ten-line Clang wrapper](../scripts/clang-glibc234.sh) turns it off.

## Two ways the benchmark was wrong at first

The English text had Windows line endings, so it contained no `\n\n` at all and the splitter
never saw a paragraph. And the memory test reported that LangChain used 0 MiB on Persian, because
the split reused memory that had been freed but not returned to the system. Both looked like
results until they were checked.

## Where it stands

It is not the fastest splitter, even among those with LangChain's output.
[fast-text-splitter](https://github.com/aarav-agarwal331/fast-text-splitter), in C++, returned the
same chunks and was 1.6 to 3.5 times faster on three of the four texts, level on the fourth. chonkie
is also faster on three, though it produces different chunks. On very short inputs LangChain beats bloodsplit, because crossing from Python
costs more than the work. Splitting also takes more memory than in LangChain. What bloodsplit
offers is the same output, faster on larger texts, with an import of about a millisecond instead
of well over a hundred milliseconds. What I would claim for it is evidence: a fixed answer key,
random-input comparisons and a benchmark anyone can rerun.

Code and benchmark: <https://github.com/AbtinDahaei/bloodsplit>
