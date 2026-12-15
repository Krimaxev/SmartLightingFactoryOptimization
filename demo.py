"""Portable classroom demo. Run with Python 3.12 from an extracted copy."""
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent


def main():
    if sys.version_info < (3, 12):
        raise SystemExit("Для показа установите Python 3.12.")
    env = ROOT / ".local" / "classroom"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        venv.create(env, with_pip=True)
    spec = ROOT / "app" / "requirements-demo.txt"
    installed = env / "installed.txt"
    if not installed.exists() or installed.read_bytes() != spec.read_bytes():
        print("Устанавливаю зависимости в .local/classroom…", flush=True)
        subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check",
                        "--only-binary=:all:", "-r", spec], check=True)
        installed.write_bytes(spec.read_bytes())
    return subprocess.call([python, ROOT / "app/classroom.py", *sys.argv[1:]], cwd=ROOT)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
