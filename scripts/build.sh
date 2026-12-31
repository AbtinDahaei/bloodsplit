#!/bin/sh
# Builds python/bloodsplit/libbloodsplit.so. Needs the Blood version in .blood-version and Clang 16+.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
local_clang="$PWD/.toolchain/clang/usr/lib/llvm-21/bin/clang"
if [ -z "${BLOOD_CC:-}" ] && [ -x "$local_clang" ]; then BLOOD_CC="$local_clang"; fi
export REAL_CC="${BLOOD_CC:-clang}"
export BLOOD_CC="$PWD/scripts/clang-glibc234.sh"
want="$(cat .blood-version)"
have="$(blood --version | awk '{print $2}')"
[ "$want" = "$have" ] || { echo "need blood $want, found $have" >&2; exit 1; }
export BLOOD_CPU=x86-64-v3  # the oldest x86-64 CPU level Blood targets (AVX2)
cd blood
blood build bloodsplit --emit cdylib -o ../python/bloodsplit/libbloodsplit.so
