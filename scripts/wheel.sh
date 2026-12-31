#!/bin/sh
# Builds dist/bloodsplit-*.whl from a clean dist/ directory.
set -eu
cd "$(dirname "$0")/.."
rm -rf dist
uv build --wheel --python "$(cat .python-version)" --build-constraints requirements/build.txt --require-hashes -o dist
