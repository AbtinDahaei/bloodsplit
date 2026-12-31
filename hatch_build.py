"""Compiles the Blood library while the wheel is built."""
import subprocess

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class BloodBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        subprocess.run(["sh", "scripts/build.sh"], cwd=self.root, check=True)
        build_data["pure_python"] = False
        # ctypes needs no CPython ABI. glibc 2.34 is the newest symbol the library uses.
        build_data["tag"] = "py3-none-manylinux_2_34_x86_64"
