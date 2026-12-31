# Contributing

The goal is the same output as `langchain-text-splitters` 1.2.0 for the arguments bloodsplit
supports. A difference from LangChain is a bug: open an issue with the text and the constructor
arguments.

Set up as in the [README](README.md#-install). Before opening a pull request:

```bash
(cd blood && blood check && blood test && blood lint)
```

```bash
sh scripts/check.sh
```

```bash
build/check-venv/bin/python scripts/fuzz.py
```

- Never edit `tests/data/cases.jsonl` or an expected value to make a test pass. The cases come from
  LangChain through `scripts/make_cases.py`.
- Keep the versions of Blood, Python and the packages pinned.
- A speed claim needs a rerun of `sh scripts/bench.sh`, including the results that got worse.
