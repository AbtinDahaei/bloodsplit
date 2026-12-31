#!/bin/sh
# Clang, minus one link option. Blood 0.0.28 links with -z pack-relative-relocs, which makes
# the library need glibc 2.36. Turning it off again (the last -z wins) lowers that to 2.34, so
# the wheel also installs on Ubuntu 22.04 and RHEL 9. Used only by scripts/build.sh.
for arg in "$@"; do
  if [ "$arg" = -shared ]; then
    exec "$REAL_CC" "$@" -Wl,-z,nopack-relative-relocs
  fi
done
exec "$REAL_CC" "$@"
