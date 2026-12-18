import os
import sys
from pathlib import Path


APP_NAME = "SplatKatalog"

# Folder di Documents yang dipakai bersama SplatForge3D, sehingga Koleksi
# Saya dan hasil proses (projects/) terlihat di kedua aplikasi. Ubah menjadi
# APP_NAME bila SplatKatalog ingin punya koleksi sendiri.
WORKSPACE_NAME = "SplatForge3D"

IS_FROZEN = getattr(sys, "frozen", False)


def base_path():

    # Resource yang hanya dibaca (catalog/, tools/)
    if IS_FROZEN:
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def workspace_path():

    # Lokasi yang bisa ditulis. Aplikasi terpasang biasanya ada di Program
    # Files (read-only), jadi build frozen menulis ke Documents.
    override = os.environ.get("SPLATFORGE_WORKSPACE")
    if override:
        return Path(override)

    if IS_FROZEN:
        return Path.home() / "Documents" / WORKSPACE_NAME

    return Path(__file__).resolve().parent.parent / "workspace"


BASE_DIR = base_path()

TOOLS_DIR = BASE_DIR / "tools"
WORKSPACE_DIR = workspace_path()

# Hasil proses SplatForge3D: dialog Koleksi Saya mencari model .ply di sini.
PROJECTS_DIR = WORKSPACE_DIR / "projects"

# Data katalog arca resmi (arca.json, covers/, models/). Ikut terbundel di
# dalam exe dan hanya diubah developer, lihat catalog/README.md.
CATALOG_DIR = BASE_DIR / "catalog"

# Koleksi Saya: model 3D yang ditambahkan pengguna sendiri. Terpisah dari
# katalog resmi dan selalu di lokasi yang bisa ditulis.
USER_CATALOG_DIR = WORKSPACE_DIR / "koleksi"

# Hanya gaussian_renderer/cpu_rasterizer.py yang dibawa: renderer CPU viewer.
GAUSSIAN_PATH = TOOLS_DIR / "gaussian"
