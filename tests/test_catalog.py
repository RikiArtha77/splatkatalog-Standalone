import hashlib
import json
import os
import time

import pytest

import core.catalog as catalog
import core.config as config
import core.user_catalog as user_catalog
from core.catalog import CatalogError, latest_iteration_ply, load_catalog
from core.user_catalog import (
    KEEP_COVER,
    KoleksiItem,
    PipelineResult,
    UserCatalogError,
    add_item,
    delete_item,
    find_pipeline_results,
    load_user_catalog,
    suggested_name,
    update_item,
)


ARCA = {
    "id": "ganesha",
    "nama": "Arca Ganesha",
    "kerajaan": "Singhasari",
    "tahun": "1239",
    "lokasi": "Malang",
    "sejarah": "Contoh sejarah.",
}


def write_ply(path, content=b"ply"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


# =========================================================
# core/catalog.py
# =========================================================

@pytest.fixture
def catalog_dir(tmp_path, monkeypatch):
    folder = tmp_path / "catalog"
    folder.mkdir()
    monkeypatch.setattr(config, "CATALOG_DIR", folder)
    monkeypatch.setattr(catalog, "SEALED_FILES", None)
    catalog._matches_seal.cache_clear()
    yield folder
    catalog._matches_seal.cache_clear()


def write_catalog(folder, entries):
    path = folder / "arca.json"
    path.write_text(json.dumps({"arca": entries}), encoding="utf-8")
    return path


def seal_for(folder, *paths):
    """Segel seperti buatan main.spec: {path relatif: (sha256, ukuran)}."""
    return {
        p.relative_to(folder).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_size)
        for p in paths
    }


class TestLatestIterationPly:

    def test_empty_folder(self, tmp_path):
        assert latest_iteration_ply(tmp_path) is None

    def test_prefers_highest_iteration_and_object_ply(self, tmp_path):
        write_ply(tmp_path / "point_cloud/iteration_1000/point_cloud.ply")
        write_ply(tmp_path / "point_cloud/iteration_3000/point_cloud.ply")
        write_ply(tmp_path / "point_cloud/iteration_3000/object.ply")
        write_ply(tmp_path / "point_cloud/iteration_abc/point_cloud.ply")

        result = latest_iteration_ply(tmp_path)

        assert result.parent.name == "iteration_3000"
        assert result.name == "object.ply"

    def test_accept_filter(self, tmp_path):
        write_ply(tmp_path / "point_cloud/iteration_1000/point_cloud.ply")
        write_ply(tmp_path / "point_cloud/iteration_3000/point_cloud.ply")

        result = latest_iteration_ply(tmp_path, accept=lambda p: "1000" in str(p))

        assert result.parent.name == "iteration_1000"


class TestLoadCatalog:

    def test_developer_mode(self, catalog_dir):
        assert catalog.developer_mode()

    def test_load_valid_catalog(self, catalog_dir):
        write_catalog(catalog_dir, [ARCA])
        write_ply(catalog_dir / "models/ganesha/point_cloud/iteration_7000/object.ply")
        (catalog_dir / "covers").mkdir()
        (catalog_dir / "covers/ganesha.png").write_bytes(b"png")

        [arca] = load_catalog()

        assert arca.nama == "Arca Ganesha"
        assert not arca.editable
        assert arca.cover_path.name == "ganesha.png"
        assert arca.model_path.name == "object.ply"

    def test_arca_without_files(self, catalog_dir):
        write_catalog(catalog_dir, [ARCA])
        [arca] = load_catalog()

        assert arca.cover_path is None
        assert arca.model_path is None

    def test_missing_file(self, catalog_dir):
        with pytest.raises(CatalogError, match="tidak dapat dibuka"):
            load_catalog()

    @pytest.mark.parametrize("content", [
        "bukan json",
        '{"lain": []}',
        pytest.param('{"arca": 5}', marks=pytest.mark.xfail(
            strict=True, raises=TypeError,
            reason="BUG: load_catalog() tidak membungkus 'arca' yang bukan list menjadi CatalogError",
        )),
    ])
    def test_invalid_format(self, catalog_dir, content):
        (catalog_dir / "arca.json").write_text(content, encoding="utf-8")
        with pytest.raises(CatalogError, match="tidak valid"):
            load_catalog()

    def test_missing_required_field(self, catalog_dir):
        write_catalog(catalog_dir, [ARCA, {**ARCA, "lokasi": "", "tahun": None}])
        with pytest.raises(CatalogError, match="Arca ke-2 belum mengisi: tahun, lokasi"):
            load_catalog()


class TestCatalogSeal:
    """Aplikasi terpasang hanya memakai file yang cocok dengan segel build."""

    def test_sealed_catalog_loads(self, catalog_dir, monkeypatch):
        path = write_catalog(catalog_dir, [ARCA])
        model = write_ply(catalog_dir / "models/ganesha/point_cloud/iteration_1/point_cloud.ply")
        monkeypatch.setattr(catalog, "SEALED_FILES", seal_for(catalog_dir, path, model))

        [arca] = load_catalog()

        assert not catalog.developer_mode()
        assert arca.model_path == model

    def test_modified_catalog_is_rejected(self, catalog_dir, monkeypatch):
        path = write_catalog(catalog_dir, [ARCA])
        monkeypatch.setattr(catalog, "SEALED_FILES", seal_for(catalog_dir, path))
        write_catalog(catalog_dir, [{**ARCA, "nama": "Diubah"}])

        with pytest.raises(CatalogError, match="telah diubah"):
            load_catalog()

    def test_unsealed_model_is_hidden(self, catalog_dir, monkeypatch):
        path = write_catalog(catalog_dir, [ARCA])
        write_ply(catalog_dir / "models/ganesha/point_cloud/iteration_1/point_cloud.ply")
        monkeypatch.setattr(catalog, "SEALED_FILES", seal_for(catalog_dir, path))

        [arca] = load_catalog()

        assert arca.model_path is None

    def test_large_file_only_checks_size(self, catalog_dir, monkeypatch):
        model = write_ply(catalog_dir / "models/x/point_cloud/iteration_1/point_cloud.ply", b"12345")
        monkeypatch.setattr(catalog, "FULL_HASH_LIMIT", 2)
        monkeypatch.setattr(catalog, "SEALED_FILES", {
            "models/x/point_cloud/iteration_1/point_cloud.ply": ("hash-salah", 5),
        })

        assert catalog.is_official_file(model)

    def test_size_mismatch(self, catalog_dir, monkeypatch):
        model = write_ply(catalog_dir / "model.ply", b"12345")
        monkeypatch.setattr(catalog, "SEALED_FILES", {"model.ply": ("x", 99)})

        assert not catalog.is_official_file(model)


# =========================================================
# core/user_catalog.py
# =========================================================

@pytest.fixture
def koleksi_dir(tmp_path, monkeypatch):
    folder = tmp_path / "koleksi"
    folder.mkdir()
    monkeypatch.setattr(config, "USER_CATALOG_DIR", folder)
    return folder


@pytest.fixture
def pipeline_ply(tmp_path):
    """Hasil pipeline: <proyek>/output/point_cloud/iteration_N/object.ply"""
    output = tmp_path / "projects" / "Candi_Uji" / "output"
    ply = write_ply(output / "point_cloud/iteration_5000/object.ply", b"object")
    (ply.parent / "object.json").write_text("{}", encoding="utf-8")
    (output / "cameras.json").write_text("[]", encoding="utf-8")
    return ply


@pytest.fixture
def cover(tmp_path):
    path = tmp_path / "foto.JPEG"
    path.write_bytes(b"jpg")
    return path


class TestKoleksiItem:

    def test_tanggal_in_indonesian(self):
        item = KoleksiItem("a", "A", "", "2026-12-01T10:00:00", "")
        assert item.tanggal == "1 Desember 2026"

    def test_tanggal_invalid_is_returned_as_is(self):
        assert KoleksiItem("a", "A", "", "kemarin", "").tanggal == "kemarin"

    def test_pipeline_result_label(self, pipeline_ply):
        result = PipelineResult("Candi_Uji", pipeline_ply, 0)
        assert result.label == "Candi_Uji  ·  iterasi 5000  ·  objek utama"


class TestAddItem:

    def test_copies_model_and_extras(self, koleksi_dir, pipeline_ply, cover):
        item = add_item(pipeline_ply, "  Candi   Uji ", " catatan ", cover=cover)

        assert item.id == "candi_uji"
        assert item.nama == "Candi Uji"
        assert item.keterangan == "catatan"
        assert item.sumber == "Candi_Uji"
        assert item.editable
        assert item.model_path == koleksi_dir / "candi_uji/point_cloud/iteration_5000/object.ply"
        assert (item.model_path.parent / "object.json").exists()
        assert (item.folder / "cameras.json").exists()
        assert item.cover_path.name == "cover.jpg"
        assert not any(p.name.startswith(".baru_") for p in koleksi_dir.iterdir())

    def test_unique_ids(self, koleksi_dir, pipeline_ply):
        first = add_item(pipeline_ply, "Sama")
        second = add_item(pipeline_ply, "Sama")
        assert (first.id, second.id) == ("sama", "sama_2")

    def test_loose_ply_becomes_iteration_1(self, koleksi_dir, tmp_path):
        ply = write_ply(tmp_path / "unduhan" / "patung.ply")
        item = add_item(ply, "Patung")

        assert item.model_path.parent.name == "iteration_1"
        assert item.model_path.name == "point_cloud.ply"
        assert item.sumber == "patung.ply"

    def test_missing_model(self, koleksi_dir, tmp_path):
        with pytest.raises(UserCatalogError, match="tidak ditemukan"):
            add_item(tmp_path / "tidak_ada.ply", "X")

    def test_empty_name(self, koleksi_dir, pipeline_ply):
        with pytest.raises(UserCatalogError, match="belum diisi"):
            add_item(pipeline_ply, "   ")

    def test_wrong_cover_format(self, koleksi_dir, pipeline_ply, tmp_path):
        gif = tmp_path / "foto.gif"
        gif.write_bytes(b"gif")
        with pytest.raises(UserCatalogError, match="JPG atau PNG"):
            add_item(pipeline_ply, "X", cover=gif)

    def test_missing_cover(self, koleksi_dir, pipeline_ply, tmp_path):
        with pytest.raises(UserCatalogError, match="Foto sampul tidak ditemukan"):
            add_item(pipeline_ply, "X", cover=tmp_path / "tidak_ada.png")

    def test_copy_failure_cleans_up(self, koleksi_dir, pipeline_ply, monkeypatch):
        def broken_copy(source, target):
            raise OSError("disk penuh")

        monkeypatch.setattr(user_catalog.shutil, "copyfile", broken_copy)

        with pytest.raises(UserCatalogError, match="disk penuh"):
            add_item(pipeline_ply, "X")
        assert list(koleksi_dir.iterdir()) == []


class TestLoadAndEdit:

    def test_load_newest_first_and_skip_broken(self, koleksi_dir, pipeline_ply, monkeypatch):
        old = add_item(pipeline_ply, "Lama")
        meta = old.folder / user_catalog.META_NAME
        data = json.loads(meta.read_text(encoding="utf-8"))
        data["dibuat"] = "2020-01-01T00:00:00"
        meta.write_text(json.dumps(data), encoding="utf-8")
        add_item(pipeline_ply, "Baru")
        (koleksi_dir / "rusak").mkdir()
        (koleksi_dir / ".baru_x").mkdir()
        (koleksi_dir / "file.txt").write_text("x")

        assert [item.nama for item in load_user_catalog()] == ["Baru", "Lama"]

    def test_load_without_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "USER_CATALOG_DIR", tmp_path / "tidak_ada")
        assert load_user_catalog() == []

    def test_update_name_and_cover(self, koleksi_dir, pipeline_ply, cover, tmp_path):
        item = add_item(pipeline_ply, "Awal")
        png = tmp_path / "baru.png"
        png.write_bytes(b"png")

        updated = update_item(item, "Nama Baru", "ket", cover=png)

        assert updated.nama == "Nama Baru"
        assert updated.cover_path.name == "cover.png"
        assert load_user_catalog()[0].nama == "Nama Baru"

    def test_update_keep_and_remove_cover(self, koleksi_dir, pipeline_ply, cover):
        item = add_item(pipeline_ply, "Awal", cover=cover)

        kept = update_item(item, "Awal", "", cover=KEEP_COVER)
        assert kept.cover_path is not None

        # memilih sampul yang sudah ada = tidak berubah
        same = update_item(item, "Awal", "", cover=item.cover_path)
        assert same.cover_path is not None

        removed = update_item(item, "Awal", "", cover=None)
        assert removed.cover_path is None

    def test_delete(self, koleksi_dir, pipeline_ply):
        item = add_item(pipeline_ply, "Hapus")
        delete_item(item)
        delete_item(item)   # sudah tidak ada: tidak error
        assert load_user_catalog() == []

    def test_guard_rejects_outside_paths(self, koleksi_dir):
        outside = KoleksiItem("../luar", "X", "", "", "")
        with pytest.raises(UserCatalogError, match="di luar Koleksi Saya"):
            delete_item(outside)

        root = KoleksiItem(".", "X", "", "", "")
        with pytest.raises(UserCatalogError, match="di luar Koleksi Saya"):
            delete_item(root)


class TestPipelineResults:

    def test_newest_project_first(self, tmp_path, monkeypatch):
        projects = tmp_path / "projects"
        monkeypatch.setattr(config, "PROJECTS_DIR", projects)
        old = write_ply(projects / "lama/output/point_cloud/iteration_1/point_cloud.ply")
        new = write_ply(projects / "baru/output/point_cloud/iteration_1/object.ply")
        write_ply(projects / "kosong/output/catatan.txt")
        (projects / "file.txt").write_text("x")
        past = time.time() - 3600
        os.utime(old, (past, past))

        results = find_pipeline_results()

        assert [r.project for r in results] == ["baru", "lama"]
        assert results[0].ply_path == new

    def test_without_projects_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path / "tidak_ada")
        assert find_pipeline_results() == []

    def test_suggested_name(self, pipeline_ply, tmp_path):
        assert suggested_name(pipeline_ply) == "Candi Uji"
        assert suggested_name(write_ply(tmp_path / "arca_baru.ply")) == "arca baru"

    def test_source_name_outside_output(self, tmp_path):
        ply = write_ply(tmp_path / "Model_Lain/point_cloud/iteration_9/point_cloud.ply")
        assert suggested_name(ply) == "Model Lain"
