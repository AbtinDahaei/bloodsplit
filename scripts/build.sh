#!/bin/sh
# Builds build/libbloodsplit.so. Needs the Blood version in .blood-version and Clang 16+.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
local_clang="$PWD/.toolchain/clang/usr/lib/llvm-21/bin/clang"
if [ -z "${BLOOD_CC:-}" ] && [ -x "$local_clang" ]; then export BLOOD_CC="$local_clang"; fi
want="$(cat .blood-version)"
have="$(blood --version | awk '{print $2}')"
[ "$want" = "$have" ] || { echo "need blood $want, found $have" >&2; exit 1; }
mkdir -p build
cd blood
blood build bloodsplit --emit cdylib -o ../build/libbloodsplit.so
