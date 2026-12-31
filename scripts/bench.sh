#!/bin/sh
# Reproduces the benchmark: builds the wheel, installs it beside the pinned competitors,
# downloads the pinned corpora and writes bench/results/. Takes a few minutes; use an idle machine.
set -eu
cd "$(dirname "$0")/.."
python="$(cat .python-version)"
venv=build/bench-venv
sh scripts/wheel.sh
rm -rf "$venv"
uv venv -q --python "$python" "$venv"
uv pip sync -q --require-hashes --python "$venv/bin/python" requirements/bench.txt
uv pip install -q --python "$venv/bin/python" --no-deps dist/*.whl
"$venv/bin/python" bench/corpora.py
"$venv/bin/python" bench/run.py
"$venv/bin/python" bench/chart.py
