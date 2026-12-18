"""
Membuat rilis SplatKatalog. Semua file yang perlu diunggah masuk ke release/.

  python build.py      PyInstaller -> dist/SplatKatalog/, lalu Inno Setup -> release/

Nomor versi diambil dari core/version.py.
Jalankan dari venv developer:  venv\\Scripts\\python build.py
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from core.version import APP_VERSION

ROOT = Path(__file__).resolve().parent
APP_DIR = ROOT / "dist" / "SplatKatalog"
RELEASE_DIR = ROOT / "release"

ISCC_CANDIDATES = [
    shutil.which("iscc"),
    os.path.expandvars(r"%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"),
    os.path.expandvars(r"%ProgramFiles%\Inno Setup 6\ISCC.exe"),
    os.path.expandvars(r"%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"),
]


def run(command):
    print(">", " ".join(str(c) for c in command), flush=True)
    subprocess.run([str(c) for c in command], cwd=ROOT, check=True)


def build_app():

    print("Cleaning old build...")
    for folder in ("build", "dist"):
        shutil.rmtree(ROOT / folder, ignore_errors=True)

    print("Building app with PyInstaller...")
    run([sys.executable, "-m", "PyInstaller", "main.spec", "--noconfirm", "--clean"])

    if not (APP_DIR / "SplatKatalog.exe").exists():
        sys.exit("Build failed: SplatKatalog.exe missing")

    print(f"App folder ready: {APP_DIR}")


def main():

    print(f"SplatKatalog {APP_VERSION}")
    build_app()

    iscc = next((c for c in ISCC_CANDIDATES if c and Path(c).exists()), None)
    if iscc is None:
        print(
            "\nInno Setup not found, skipping installer.\n"
            "Install it (winget install JRSoftware.InnoSetup) and run build.py again."
        )
        return

    print("Building installer with Inno Setup...")
    shutil.rmtree(RELEASE_DIR, ignore_errors=True)
    RELEASE_DIR.mkdir()
    run([iscc, f"/DAppVersion={APP_VERSION}", f"/O{RELEASE_DIR}", ROOT / "installer" / "SplatKatalog.iss"])

    print(f"\nDONE. Files in {RELEASE_DIR}:")
    for path in sorted(RELEASE_DIR.iterdir()):
        print(f"  {path.name}  ({path.stat().st_size / (1024 * 1024):.1f} MB)")


if __name__ == "__main__":
    main()
