#!/bin/sh
# Builds the wheel, installs it into a fresh environment, then runs the Python tests and parity.
# Usage: scripts/check.sh [python version]   (the default is the one in .python-version)
set -eu
cd "$(dirname "$0")/.."
python="${1:-$(cat .python-version)}"
sh scripts/wheel.sh
venv=build/check-venv
rm -rf "$venv"
uv venv -q --python "$python" "$venv"
uv pip sync -q --python "$venv/bin/python" requirements/parity.txt
uv pip install -q --python "$venv/bin/python" --no-deps dist/*.whl
"$venv/bin/python" -m unittest discover -s tests
"$venv/bin/python" scripts/parity.py
