"""
Uji waktu load katalog dengan 10, 100, dan 500 entri.

Setiap skenario membuat katalog palsu di folder sementara (arca.json /
koleksi.json, foto sampul, dan file model .ply kecil untuk SETIAP entri),
lalu mengukur berapa detik yang dibutuhkan untuk memuatnya:

  resmi (developer)   load_catalog() + cari sampul & model tiap arca,
                      seperti saat dijalankan dari source (tanpa segel)
  resmi (terpasang)   sama, tetapi dengan segel build: setiap file dicek
                      SHA-256-nya seperti di aplikasi hasil installer
  koleksi saya        load_user_catalog() + cari sampul & model tiap item
  halaman resmi       CatalogPage() dibangun dan ditampilkan (kartu Qt)
  halaman koleksi     CatalogPage.refresh_user() dengan N item Koleksi Saya

Waktu yang dilaporkan adalah median dari REPEAT kali pengukuran. Tabel
ringkasan dicetak di akhir sesi pytest. Jalankan hanya tes ini dengan:

  pytest tests/test_catalog_performance.py --no-cov -s
  pytest -m performance --no-cov

Catatan: file sampul dan model sengaja kecil, jadi yang diukur adalah biaya
per entri (membaca JSON, mencari file, mengecek segel, membuat kartu),
bukan biaya membaca foto/model berukuran asli.
"""

import hashlib
import json
import os
import statistics
import struct
import time
import zlib

import pytest

import core.catalog as catalog
import core.config as config
import core.user_catalog as user_catalog


pytestmark = pytest.mark.performance

ENTRY_COUNTS = [10, 100, 500]
REPEAT = 3

# Batas waktu (detik) untuk 500 entri; jauh di atas hasil normal, hanya
# untuk menangkap penurunan performa yang parah (misalnya O(n^2)).
LIMIT_DATA_500 = 5.0
LIMIT_PAGE_500 = 60.0

def make_png(width=1, height=1):
    """PNG RGB kecil yang valid, agar QPixmap benar-benar memuat gambar."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + b"\xa5\x53\x2f" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


TINY_PNG = make_png(4, 4)
TINY_PLY = b"ply\nformat binary_little_endian 1.0\nelement vertex 0\nend_header\n"

# {nama skenario: {jumlah entri: detik}}, dicetak di akhir sesi.
TIMINGS = {}


# =========================================================
# Pembuat data uji
# =========================================================

def arca_entry(number):
    return {
        "id": f"arca-{number:04d}",
        "nama": f"Arca Uji {number}",
        "kerajaan": "Singhasari",
        "tahun": str(1200 + number % 300),
        "lokasi": "Malang",
        "sejarah": "Contoh sejarah arca untuk uji performa. " * 8,
    }


def write_file(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def build_official_catalog(folder, count):
    """Buat catalog/ berisi `count` arca lengkap; kembalikan daftar file."""
    entries = [arca_entry(n) for n in range(1, count + 1)]
    files = [write_file(folder / "arca.json", json.dumps({"arca": entries}, ensure_ascii=False).encode("utf-8"))]

    for entry in entries:
        arca_id = entry["id"]
        files.append(write_file(folder / "covers" / f"{arca_id}.png", TINY_PNG))
        files.append(write_file(folder / "models" / arca_id / "cameras.json", b"[]"))
        files.append(write_file(
            folder / "models" / arca_id / "point_cloud" / "iteration_7000" / "object.ply", TINY_PLY,
        ))
    return files


def build_user_catalog(folder, count):
    """Buat <workspace>/koleksi/ berisi `count` model milik pengguna."""
    for n in range(1, count + 1):
        item = folder / f"model_{n:04d}"
        meta = {
            "nama": f"Model Uji {n}",
            "keterangan": "Keterangan model uji performa.",
            "dibuat": f"2026-{1 + n % 12:02d}-{1 + n % 28:02d}T10:{n % 60:02d}:00",
            "sumber": f"Proyek_{n}",
        }
        write_file(item / user_catalog.META_NAME, json.dumps(meta).encode("utf-8"))
        write_file(item / "cover.png", TINY_PNG)
        write_file(item / "point_cloud" / "iteration_7000" / "object.ply", TINY_PLY)


def seal_for(folder, files):
    """Segel seperti buatan main.spec: {path relatif: (sha256, ukuran)}."""
    return {
        path.relative_to(folder).as_posix(): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_size)
        for path in files
    }


def measure(scenario, count, action, before=None):
    """Jalankan `action` REPEAT kali, catat median detiknya, kembalikan hasil terakhir."""
    durations = []
    result = None
    for _ in range(REPEAT):
        if before:
            before()
        start = time.perf_counter()
        result = action()
        durations.append(time.perf_counter() - start)

    seconds = statistics.median(durations)
    TIMINGS.setdefault(scenario, {})[count] = seconds
    return result, seconds


# =========================================================
# Fixture
# =========================================================

@pytest.fixture(scope="module", autouse=True)
def timing_report(request):
    """Cetak tabel waktu load setelah semua tes di modul ini selesai."""
    yield
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is None or not TIMINGS:
        return

    header = f"{'Skenario':<22}" + "".join(f"{f'{n} entri':>14}" for n in ENTRY_COUNTS)
    reporter.write("\n")
    reporter.write_sep("=", f"Waktu load katalog (detik, median dari {REPEAT}x)")
    reporter.write_line(header)
    reporter.write_line("-" * len(header))
    for scenario, results in TIMINGS.items():
        cells = "".join(
            f"{results[n]:>14.4f}" if n in results else f"{'-':>14}" for n in ENTRY_COUNTS
        )
        reporter.write_line(f"{scenario:<22}{cells}")


@pytest.fixture
def catalog_dir(tmp_path, monkeypatch):
    folder = tmp_path / "catalog"
    folder.mkdir()
    monkeypatch.setattr(config, "CATALOG_DIR", folder)
    monkeypatch.setattr(catalog, "SEALED_FILES", None)
    catalog._matches_seal.cache_clear()
    yield folder
    catalog._matches_seal.cache_clear()


@pytest.fixture
def koleksi_dir(tmp_path, monkeypatch):
    folder = tmp_path / "koleksi"
    folder.mkdir()
    monkeypatch.setattr(config, "USER_CATALOG_DIR", folder)
    return folder


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PyQt6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def resolve_files(items):
    """Yang dilakukan tiap kartu di halaman Katalog: cari sampul dan model."""
    return [(item.cover_path, item.model_path) for item in items]


# =========================================================
# Lapisan data
# =========================================================

@pytest.mark.parametrize("count", ENTRY_COUNTS)
def test_load_official_catalog_developer(catalog_dir, count):
    build_official_catalog(catalog_dir, count)

    def load():
        items = catalog.load_catalog()
        return items, resolve_files(items)

    (items, files), seconds = measure("resmi (developer)", count, load)

    assert len(items) == count
    assert all(cover and model for cover, model in files)
    if count == 500:
        assert seconds < LIMIT_DATA_500


@pytest.mark.parametrize("count", ENTRY_COUNTS)
def test_load_official_catalog_sealed(catalog_dir, monkeypatch, count):
    files = build_official_catalog(catalog_dir, count)
    monkeypatch.setattr(catalog, "SEALED_FILES", seal_for(catalog_dir, files))

    def load():
        items = catalog.load_catalog()
        return items, resolve_files(items)

    # Kosongkan cache segel sebelum setiap putaran: seperti aplikasi baru dibuka.
    (items, resolved), seconds = measure(
        "resmi (terpasang)", count, load, before=catalog._matches_seal.cache_clear,
    )

    assert not catalog.developer_mode()
    assert len(items) == count
    assert all(cover and model for cover, model in resolved)
    if count == 500:
        assert seconds < LIMIT_DATA_500


@pytest.mark.parametrize("count", ENTRY_COUNTS)
def test_load_user_catalog(koleksi_dir, count):
    build_user_catalog(koleksi_dir, count)

    def load():
        items = user_catalog.load_user_catalog()
        return items, resolve_files(items)

    (items, files), seconds = measure("koleksi saya", count, load)

    assert len(items) == count
    assert all(cover and model for cover, model in files)
    if count == 500:
        assert seconds < LIMIT_DATA_500


# =========================================================
# Halaman Katalog (Qt)
# =========================================================

def close_page(qapp, page):
    page.close()
    page.deleteLater()
    qapp.processEvents()


@pytest.mark.parametrize("count", ENTRY_COUNTS)
def test_catalog_page_official(qapp, catalog_dir, koleksi_dir, count):
    from app.catalog_page import CatalogPage, ItemCard

    build_official_catalog(catalog_dir, count)
    pages = []

    def build():
        page = CatalogPage()
        page.resize(1280, 800)
        page.show()
        qapp.processEvents()   # sampai halaman benar-benar tersusun dan tergambar
        pages.append(page)
        return page

    def cleanup():
        while pages:
            close_page(qapp, pages.pop())

    try:
        page, seconds = measure("halaman resmi", count, build, before=cleanup)
        cards = page.section_widgets["resmi"].findChildren(ItemCard)
        assert len(cards) == count
        assert page.segment_buttons["resmi"].text() == f"Arca Nusantara ({count})"
    finally:
        cleanup()

    if count == 500:
        assert seconds < LIMIT_PAGE_500


@pytest.mark.parametrize("count", ENTRY_COUNTS)
def test_catalog_page_user(qapp, catalog_dir, koleksi_dir, count):
    from app.catalog_page import CatalogPage, ItemCard

    build_official_catalog(catalog_dir, 1)
    page = CatalogPage()           # Koleksi Saya masih kosong
    page.resize(1280, 800)
    page.show()
    qapp.processEvents()
    build_user_catalog(koleksi_dir, count)

    def refresh():
        page.refresh_user()
        qapp.processEvents()       # termasuk menghapus kartu lama (deleteLater)

    try:
        _, seconds = measure("halaman koleksi", count, refresh)
        cards = page.section_widgets["saya"].findChildren(ItemCard)
        assert len(cards) == count
        assert page.segment_buttons["saya"].text() == f"Koleksi Saya ({count})"
    finally:
        close_page(qapp, page)

    if count == 500:
        assert seconds < LIMIT_PAGE_500
