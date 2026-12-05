"""Source-first assembly, 1,044-folio audit, and cold-rebuild parity tests for *Sphaerica*."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from geometor.menelaus.assemble import (
    BOOK_DOCSRC,
    EDITIONS,
    assemble_all,
    assemble_book,
    assemble_edition,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
RESOURCES = REPO_ROOT / "resources"
DOC_BOOK = REPO_ROOT / "docsrc" / BOOK_DOCSRC


def _assembled_tree_bytes(book_root: Path) -> dict[str, bytes]:
    """Collect byte contents of every file compiled by the source-first assembler."""
    files: dict[str, bytes] = {}
    for top_name in ("index.rst", "summary.rst", "title-la.rst"):
        path = book_root / top_name
        if path.is_file():
            files[top_name] = path.read_bytes()
    for liber in ("liber_i", "liber_ii", "liber_iii"):
        liber_dir = book_root / liber
        if not liber_dir.is_dir():
            continue
        for item in sorted(liber_dir.rglob("*")):
            if item.is_file():
                files[item.relative_to(book_root).as_posix()] = item.read_bytes()
    return files


def _copy_or_link_scan(src: str, dst: str) -> str:
    """Symlink large 300-DPI scan PNGs into ``tmp_path`` while copying text/JSON/SVG sources."""
    if src.endswith(".png"):
        os.symlink(src, dst)
        return dst
    return shutil.copy2(src, dst)


def test_folio_layer_completeness_across_all_three_editions() -> None:
    """All 1,044 archival scans across Halley, Ptolemy, and Björnbo are mapped with manifests."""
    expected_counts = {
        "halley_1758_menelai_sphaericorum": 129,
        "ptolemy_1898_syntaxis_vol1_pt1": 562,
        "bjornbo_1902_studien_menelaos": 353,
    }
    total_graphics = 0

    for ed_slug, expected_total in expected_counts.items():
        ed_dir = RESOURCES / ed_slug
        folios_dir = ed_dir / "folios"
        smap = json.loads((ed_dir / "structure_map.json").read_text(encoding="utf-8"))
        fmap = json.loads((ed_dir / "folio_map.json").read_text(encoding="utf-8"))
        fmap_entries = fmap.get("folios") if isinstance(fmap.get("folios"), dict) else fmap

        disk_scans = sorted(p.stem for p in folios_dir.glob("[0-9][0-9][0-9][0-9].png"))
        assert len(disk_scans) == expected_total, f"{ed_slug}: scan count mismatch"
        assert set(smap["folios"].keys()) == set(disk_scans)
        for fid in disk_scans:
            assert fid in fmap_entries
            assert f"{ed_slug}:{fid}" in fmap_entries
            assert (folios_dir / f"{fid}.notes.rst").is_file(), f"Missing {ed_slug}/{fid}.notes.rst"
            jpath = folios_dir / f"{fid}.json"
            assert jpath.is_file(), f"Missing {ed_slug}/{fid}.json"
            jdata = json.loads(jpath.read_text(encoding="utf-8"))
            assert jdata["folio"] == fid
            for gfx in jdata.get("graphics", []):
                total_graphics += 1
                assert len(gfx.get("bbox", [])) == 4
                assert (folios_dir / gfx["file"]).is_file()
                assert (folios_dir / gfx["svg_file"]).is_file()
                assert gfx["publish_png"] is False

            kind = smap["folios"][fid]["kind"]
            if kind not in {"blank", "archive_boilerplate", "bound_with"}:
                assert (folios_dir / f"{fid}.rst").is_file(), f"Missing {ed_slug}/{fid}.rst"

        assert not (ed_dir / "extracted_text").exists()
        assert not (ed_dir / "extracted_graphics").exists()

    assert total_graphics == 44


def test_assemble_check_clean_and_zero_inline_folios() -> None:
    """Running ``assemble_all`` in check mode reports zero diffs, clean audits, and 31 units."""
    res = assemble_all(REPO_ROOT, check=True)
    assert res["ok"] is True
    assert res["audit_ok"] is True
    assert res["diffs"] == []
    assert res["units_count"] == 31

    res_book = assemble_book(REPO_ROOT, check=True)
    assert res_book["ok"] is True
    assert res_book["diffs"] == []

    for ed_res in res["editions"]:
        audit = ed_res["audit"]
        assert audit["ok"] is True
        assert audit["unmapped_scans"] == []
        assert audit["missing_rst"] == []
        assert audit["stub_rst"] == []
        assert audit["missing_notes"] == []
        assert audit["missing_crops"] == []
        assert audit["missing_svgs"] == []

    # Verify zero inline .. folio:: directives, zero superseded .g*.png files, and provenance colophons
    assert list(DOC_BOOK.rglob("*.g*.png")) == []
    assert len(list(DOC_BOOK.rglob("*.g*.svg"))) == 44

    for liber in ("liber_i", "liber_ii", "liber_iii"):
        for unit_dir in sorted(d for d in (DOC_BOOK / liber).iterdir() if d.is_dir()):
            folios_by_track: dict[str, str] = {}
            for track in ("index.rst", "la.rst", "summary.rst", "notes.rst"):
                txt = (unit_dir / track).read_text(encoding="utf-8")
                assert not re.search(r"^\s*\.\.\s+folio::", txt, flags=re.MULTILINE)
                m_folios = re.search(r"(?m)^:folios:\s*(.+)$", txt)
                assert m_folios is not None, f"Missing :folios: in {unit_dir.name}/{track}"
                folios_by_track[track] = m_folios.group(1).strip()
                if track == "notes.rst":
                    assert "provenance-colophon" in txt
            assert len(set(folios_by_track.values())) == 1, (
                f"Track folio parity mismatch in {unit_dir}: {folios_by_track}"
            )


def test_cold_rebuild_byte_for_byte_parity(tmp_path: Path) -> None:
    """Cold-assembling into an empty ``tmp_path`` reproduces ``docsrc/sphaerica/`` byte-for-byte."""
    for ed_slug in (*sorted(EDITIONS), BOOK_DOCSRC):
        shutil.copytree(
            RESOURCES / ed_slug,
            tmp_path / "resources" / ed_slug,
            copy_function=_copy_or_link_scan,
        )
    (tmp_path / "docsrc").mkdir(parents=True, exist_ok=True)

    for ed_slug in sorted(EDITIONS):
        ed_res = assemble_edition(ed_slug, repo_root=tmp_path, write=True)
        assert ed_res["ok"] is True
        assert ed_res["audit_ok"] is True

    chk = assemble_all(tmp_path, check=True)
    assert chk["ok"] is True
    assert chk["diffs"] == []

    expected = _assembled_tree_bytes(DOC_BOOK)
    actual = _assembled_tree_bytes(tmp_path / "docsrc" / BOOK_DOCSRC)
    assert set(actual.keys()) == set(expected.keys()), (
        f"File tree mismatch: extra={sorted(set(actual) - set(expected))}, "
        f"missing={sorted(set(expected) - set(actual))}"
    )
    for rel_path, exp_bytes in expected.items():
        assert actual[rel_path] == exp_bytes, f"Byte mismatch on cold rebuild: {rel_path}"
