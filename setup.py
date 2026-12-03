"""Copy populations into the wheel. The git tree keeps them outside the package."""

from pathlib import Path
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        source = Path(__file__).resolve().parent / "populations"
        if not source.is_dir():
            return
        dest = Path(self.build_lib) / "tinytroupe" / "bundled_populations"
        shutil.copytree(source, dest, dirs_exist_ok=True)


setup(cmdclass={"build_py": BuildPy})
