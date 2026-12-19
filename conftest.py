"""Repository-wide pytest setup: keep tested trees clean and put our Python first on PATH."""

import atexit
import os
import shlex
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"


def _python_on_path() -> None:
    directory = str(Path(sys.executable).parent)
    existing = os.environ.get("PATH", "")
    first = existing.split(os.pathsep, 1)[0] if existing else ""
    if first and Path(first) == Path(directory):
        return
    if not shutil.which("python", path=directory):
        # A bare system interpreter may ship only `python3`. A wrapper rather than a symlink keeps
        # the interpreter's own path, which is how a virtual environment finds its pyvenv.cfg.
        directory = tempfile.mkdtemp(prefix="pytest-python-")
        atexit.register(shutil.rmtree, directory, ignore_errors=True)
        if os.name == "nt":
            shim = Path(directory, "python.cmd")
            shim.write_text(f'@echo off\r\n"{sys.executable}" %*\r\n', encoding="utf-8")
        else:
            shim = Path(directory, "python")
            shim.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} "$@"\n', encoding="utf-8")
            shim.chmod(0o755)
    os.environ["PATH"] = os.pathsep.join((directory, existing)) if existing else directory


_python_on_path()
