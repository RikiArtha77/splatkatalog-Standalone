# PyInstaller spec: membangun dist/SplatKatalog/SplatKatalog.exe
#
# Satu exe windowed: katalog arca resmi, Koleksi Saya, dan viewer 3D.
# Build dengan:  python build.py

import hashlib
from pathlib import Path

ROOT = Path(SPECPATH)

# =========================
# DATA FILES
# =========================
# Renderer CPU viewer dimuat dari file (bukan di-import), lihat
# app/viewer/splat_renderer.py. Lisensi Gaussian Splatting ikut dibawa.
datas = [
    (str(ROOT / "tools" / "gaussian" / "gaussian_renderer" / "cpu_rasterizer.py"), "tools/gaussian/gaussian_renderer"),
    (str(ROOT / "tools" / "gaussian" / "LICENSE.md"), "tools/gaussian"),
]

# =========================
# KATALOG ARCA (resmi, hanya developer)
# =========================
# Setiap file katalog yang dibundel dicatat sidik jarinya di modul
# catalog_seal yang ikut terkompilasi ke dalam exe. core/catalog.py menolak
# file yang tidak cocok, jadi isi katalog resmi hanya bisa diubah dengan
# membangun rilis baru dari folder catalog/ ini.
CATALOG = ROOT / "catalog"
SEAL_DIR = ROOT / "build" / "catalog_seal"
sealed = {}


def add_catalog_file(source, target_dir):
    digest = hashlib.sha256()
    with open(source, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    datas.append((str(source), target_dir))
    relative = f"{target_dir}/{source.name}".split("/", 1)[1]   # tanpa "catalog/"
    sealed[relative] = (digest.hexdigest(), source.stat().st_size)


add_catalog_file(CATALOG / "arca.json", "catalog")

for cover in (CATALOG / "covers").glob("*"):
    if cover.suffix.lower() in (".jpg", ".jpeg", ".png"):
        add_catalog_file(cover, "catalog/covers")

# Tiap model cukup dibawa iterasi tertinggi dan cameras.json-nya. Dari
# iterasi itu hanya satu file: object.ply (objek saja) bila ada, karena itu
# yang ditampilkan core/catalog.py, selain itu point_cloud.ply.
for model in (CATALOG / "models").glob("*"):
    plys = []
    for folder in model.glob("point_cloud/iteration_*"):
        suffix = folder.name.rsplit("_", 1)[-1]
        if not suffix.isdigit():
            continue
        for name in ("object.ply", "point_cloud.ply"):
            if (folder / name).is_file():
                plys.append((int(suffix), folder / name))
                break
    if not plys:
        continue
    ply = max(plys)[1]
    target = f"catalog/models/{model.name}"
    add_catalog_file(ply, f"{target}/point_cloud/{ply.parent.name}")
    if ply.name == "object.ply" and (ply.parent / "object.json").exists():
        add_catalog_file(ply.parent / "object.json", f"{target}/point_cloud/{ply.parent.name}")
    if (model / "cameras.json").exists():
        add_catalog_file(model / "cameras.json", target)

SEAL_DIR.mkdir(parents=True, exist_ok=True)
with open(SEAL_DIR / "catalog_seal.py", "w", encoding="utf-8") as f:
    f.write('"""Dibuat main.spec saat build. Jangan diubah."""\n\n')
    f.write(f"FILES = {sealed!r}\n")

excludes = [
    "tensorboard",
    "torch.utils.tensorboard",
    "matplotlib",
    "tkinter",
    "IPython",
    "jupyter",
    "pytest",
]

a = Analysis(
    [str(ROOT / "app" / "main.py")],
    pathex=[str(ROOT), str(SEAL_DIR)],
    datas=datas,
    hiddenimports=[
        "catalog_seal",
        "app.viewer.splat_renderer",
        "diff_gaussian_rasterization",
        "diff_gaussian_rasterization._C",
        "plyfile",
    ],
    excludes=excludes,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SplatKatalog",
    console=False,
    debug=False,
    strip=False,
    upx=False,  # UPX merusak DLL torch / CUDA
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="SplatKatalog",
)
