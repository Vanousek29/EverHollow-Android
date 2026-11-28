"""Prepare the project environment for a direct launch of main.py."""

import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path


DEPENDENCIES = ("pygame", "av")
CHECK_IMPORTS = "import pygame, av"


def ensure_dependencies(entry_path: str | None = None) -> None:
    if all(find_spec(package) is not None for package in DEPENDENCIES):
        return

    main_path = Path(__file__).with_name("main.py").resolve()
    environment = main_path.parent / ".venv"
    if os.name == "nt":
        python = environment / "Scripts" / "python.exe"
    else:
        python = environment / "bin" / "python"

    try:
        if not python.is_file():
            print("EverHollow pripravuje prostredi v source/.venv...", flush=True)
            subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)

        check = subprocess.run([str(python), "-c", CHECK_IMPORTS], capture_output=True)
        if check.returncode != 0:
            print("EverHollow instaluje Pygame a PyAV...", flush=True)
            subprocess.run([str(python), "-m", "pip", "install", *DEPENDENCIES], check=True)
            subprocess.run([str(python), "-c", CHECK_IMPORTS], check=True)

        if Path(sys.executable).absolute() == python:
            # Imports in this running process may still have cached lookups.
            from importlib import invalidate_caches

            invalidate_caches()
            return
        script = Path(entry_path).resolve() if entry_path else main_path
        raise SystemExit(subprocess.call([str(python), str(script), *sys.argv[1:]]))
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"EverHollow: priprava knihoven Pygame a PyAV selhala. {error}") from error
