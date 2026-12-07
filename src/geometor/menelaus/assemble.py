"""Deterministic source-first Book Codex assembler for Menelaus's *Sphaerica*.

Compiles 100% of the Book Codex reading tracks under ``docsrc/sphaerica/`` directly from
archival folio transcriptions and curated edition sources under ``resources/`` on every
``publish assemble`` invocation:

- ``halley_1758_menelai_sphaericorum`` (129 archival scans, Oxford 1758 Latin witness):
  Book Root and Liber I–III ``.. collection::`` containers, universal container summaries,
  Latin title page, and 30 atomic Book Codex sections compiled from ``folios/<NNNN>.rst``
  with mid-folio ``.. unit-break::`` splitting, split-enunciation healing, cross-folio
  hyphenation/paragraph de-pagination, calibrated ``.euclid-graphic`` SVG sync, and
  zero-table archival provenance colophons.
- ``ptolemy_1898_syntaxis_vol1_pt1`` (562 archival scans, Heiberg 1898 Greek witness):
  Almagest Book I, Ch. 13 (folios ``0078``–``0086``, pp. 68–76) compiled into
  ``docsrc/sphaerica/liber_iii/ptolemy_i_13/`` alongside its 5 calibrated vector diagrams.
- ``bjornbo_1902_studien_menelaos`` (353 archival scans, Teubner 1902 German apparatus):
  Secondary scholarly monograph audited for 100% scan classification and provenance integrity.

Usage::

    python -m geometor.menelaus.assemble --check
    python -m geometor.menelaus.assemble
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        audit_edition_structure,
        join_across_folio_boundary,
        load_structure_map,
        parse_folio_rst,
        render_provenance_colophon,
        should_merge_folio_boundary,
        sync_collection_containers,
    )
except ModuleNotFoundError:  # Fallback to sibling photon-platform/publish checkout
    _publish_src = Path(__file__).resolve().parents[5] / "photon-platform" / "publish" / "src"
    if _publish_src.is_dir() and str(_publish_src) not in sys.path:
        sys.path.insert(0, str(_publish_src))
    from photon_platform.publish.folio_assemble import (
        FolioRecord,
        audit_edition_structure,
        join_across_folio_boundary,
        load_structure_map,
        parse_folio_rst,
        render_provenance_colophon,
        should_merge_folio_boundary,
        sync_collection_containers,
    )

BOOK_DOCSRC = "sphaerica"
PROVENANCE_BEGIN = ".. BEGIN_FOLIO_PROVENANCE"
PROVENANCE_END = ".. END_FOLIO_PROVENANCE"

EDITIONS: dict[str, dict[str, Any]] = {
    "halley_1758_menelai_sphaericorum": {
        "book_docsrc": BOOK_DOCSRC,
        "language": "la",
        "has_containers": True,
    },
    "ptolemy_1898_syntaxis_vol1_pt1": {
        "book_docsrc": BOOK_DOCSRC,
        "language": "el",
        "has_containers": False,
    },
    "bjornbo_1902_studien_menelaos": {
        "book_docsrc": BOOK_DOCSRC,
        "language": "de",
        "has_containers": False,
    },
}

_UNIT_BREAK_RE = re.compile(r"^\.\.\s+unit-break::\s*(\S+)\s*$")
_SOURCE_META_LINE_RE = re.compile(r"^:([a-zA-Z0-9_-]+):(?!`)\s*(.*)$")
_PICTURE_BLOCK_RE = re.compile(r"^\.\.\s+(?:picture|image|figure)::\s*(\S+)")
_ADMONITION_START_RE = re.compile(r"^\.\.\s+admonition::")
_ENUNC_CONT_RE = re.compile(r"^\.\.\s+enunciation-cont::\s*$")
_FN_DEF_RE = re.compile(r"^\.\.\s+\[(#[^\]]+|\*|\d+)\](?:\s|$)")
_H1_UNDERLINE_RE = re.compile(r"^={3,}\s*$")
_HYPHEN_END_RE = re.compile(r"[A-Za-z\u00C0-\u024F\u0370-\u03FF]-\s*$")

__all__ = [
    "BOOK_DOCSRC",
    "EDITIONS",
    "assemble_all",
    "assemble_book",
    "assemble_edition",
    "collect_edition_folios",
    "compile_unit_witness_rst",
    "default_repo_root",
    "main",
]


def default_repo_root() -> Path:
    """Return the root directory of the ``geometor/menelaus`` repository."""
    return Path(__file__).resolve().parents[3]


def _write_if_changed(path: Path, content: str, *, write: bool) -> bool:
    """Write ``content`` to ``path`` when different; return True if a change occurred."""
    existing = path.read_text(encoding="utf-8") if path.is_file() else None
    changed = existing != content
    if write and changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return changed


def _copy_bytes_if_changed(src: Path, dst: Path, *, write: bool) -> bool:
    """Copy binary/text file bytes from ``src`` to ``dst`` when different."""
    src_bytes = src.read_bytes()
    existing = dst.read_bytes() if dst.is_file() else None
    changed = existing != src_bytes
    if write and changed:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src_bytes)
    return changed


def _rst_heading(title: str, char: str = "=") -> str:
    """Format an RST section heading with a matching underline."""
    clean = " ".join(title.splitlines()).strip()
    return f"{clean}\n{char * max(len(clean), 4)}"


def _split_meta_and_body(text: str) -> tuple[list[tuple[str, str]], str]:
    """Split leading RST frontmatter field list from document body."""
    lines = text.splitlines()
    meta: list[tuple[str, str]] = []
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            if meta:
                break
            continue
        match = _SOURCE_META_LINE_RE.match(stripped)
        if match:
            meta.append((match.group(1).strip(), match.group(2).strip()))
            idx += 1
            continue
        break
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    return meta, "\n".join(lines[idx:]).strip()


def _upsert_folio_frontmatter(
    meta: list[tuple[str, str]],
    edition_slug: str,
    folios: list[str],
) -> list[tuple[str, str]]:
    """Replace ``:folio:`` and ``:folios:`` entries with authoritative qualified IDs."""
    qualified = [
        f"{edition_slug}:{fid}" if ":" not in fid else fid
        for fid in dict.fromkeys(folios)
        if fid
    ]
    if not qualified:
        return list(meta)

    out: list[tuple[str, str]] = []
    inserted = False
    for key, val in meta:
        if key in ("folio", "folios"):
            if not inserted:
                out.append(("folio", qualified[0]))
                out.append(("folios", ", ".join(qualified)))
                inserted = True
            continue
        out.append((key, val))
    if not inserted:
        out.append(("folio", qualified[0]))
        out.append(("folios", ", ".join(qualified)))
    return out


def _format_frontmatter(meta: list[tuple[str, str]]) -> str:
    """Render ordered ``(key, value)`` frontmatter pairs as RST field list lines."""
    return "\n".join(f":{k}: {v}" for k, v in meta if v)


def _split_folio_on_unit_breaks(rec: FolioRecord) -> list[tuple[str, FolioRecord]]:
    """Split a multi-unit folio on ``.. unit-break:: <unit_id>`` markers."""
    current_unit = rec.unit
    segments: list[tuple[str, list[str]]] = []
    buf: list[str] = []

    for blk in rec.body_blocks:
        match = _UNIT_BREAK_RE.match(blk.strip())
        if match:
            if buf:
                segments.append((current_unit, buf))
            current_unit = match.group(1).strip()
            buf = []
        else:
            buf.append(blk)
    if buf:
        segments.append((current_unit, buf))

    if len(segments) == 1 and segments[0][0] == rec.unit:
        return [(rec.unit, rec)]

    out: list[tuple[str, FolioRecord]] = []
    for seg_unit, seg_blocks in segments:
        if not seg_unit or not seg_blocks:
            continue
        seg_text = "\n\n".join(seg_blocks)
        seg_graphics = [
            gfx
            for gfx in rec.graphics
            if gfx.file in seg_text or (gfx.svg_file and gfx.svg_file in seg_text)
        ]
        seg_footnotes: list[str] = []
        for fn_blk in rec.footnote_blocks:
            m_fn = _FN_DEF_RE.match(fn_blk.strip())
            if m_fn and f"[{m_fn.group(1)}]_" in seg_text:
                seg_footnotes.append(fn_blk)
        out.append(
            (
                seg_unit,
                FolioRecord(
                    folio_id=rec.folio_id,
                    rst_path=rec.rst_path,
                    png_path=rec.png_path,
                    notes_path=rec.notes_path,
                    json_path=rec.json_path,
                    page=rec.page,
                    book=rec.book,
                    section=rec.section,
                    title=rec.title,
                    language=rec.language,
                    status=rec.status,
                    unit=seg_unit,
                    kind=rec.kind,
                    signature=rec.signature,
                    frontmatter=rec.frontmatter,
                    body_blocks=seg_blocks,
                    footnote_blocks=seg_footnotes,
                    graphics=seg_graphics,
                ),
            )
        )
    return out


def collect_edition_folios(repo_root: Path, edition_slug: str) -> dict[str, list[FolioRecord]]:
    """Load all transcribed folios for ``edition_slug`` grouped by canonical unit ID."""
    edition_dir = repo_root / "resources" / edition_slug
    smap = load_structure_map(edition_dir)
    mapped = smap.get("folios", {}) if isinstance(smap, dict) else {}
    folios_dir = edition_dir / "folios"

    grouped: dict[str, list[FolioRecord]] = {}
    for rst_path in sorted(folios_dir.glob("[0-9][0-9][0-9][0-9].rst")):
        if rst_path.name.endswith(".notes.rst"):
            continue
        fid = rst_path.stem
        rec = parse_folio_rst(rst_path, structure_entry=mapped.get(fid))
        for seg_unit, seg_rec in _split_folio_on_unit_breaks(rec):
            if seg_unit:
                grouped.setdefault(seg_unit, []).append(seg_rec)
    return grouped


def _is_picture_block(block: str) -> bool:
    """Return True if ``block`` is a standalone ``.. picture::``/``image::``/``figure::`` block."""
    first = block.strip().splitlines()[0].strip() if block.strip() else ""
    return bool(_PICTURE_BLOCK_RE.match(first))


def _is_superseded_png_block(block: str, superseded_pngs: set[str]) -> bool:
    """Return True if ``block`` embeds a routine diagram PNG superseded by a calibrated SVG."""
    if not superseded_pngs:
        return False
    first = block.strip().splitlines()[0].strip() if block.strip() else ""
    match = _PICTURE_BLOCK_RE.match(first)
    return bool(match and Path(match.group(1)).name in superseded_pngs)


def _merge_enunciation_continuation(admon_block: str, cont_text: str) -> str:
    """Merge a split italic enunciation continuation cleanly into its ``.. admonition::`` block."""
    cont_clean = " ".join(ln.strip() for ln in cont_text.splitlines() if ln.strip())
    lines = admon_block.rstrip().splitlines()
    last_idx = len(lines) - 1
    while last_idx >= 0 and not lines[last_idx].strip():
        last_idx -= 1
    if last_idx < 0:
        return admon_block

    prev_line = lines[last_idx].rstrip()
    if (
        prev_line.endswith("*")
        and not prev_line.endswith("**")
        and cont_clean.startswith("*")
        and not cont_clean.startswith("**")
    ):
        lines[last_idx] = f"{prev_line[:-1]} {cont_clean[1:]}"
    else:
        lines[last_idx] = f"{prev_line} {cont_clean}"
    return "\n".join(lines)


def _merge_admonition_with_body(blocks: list[str]) -> list[str]:
    """Re-attach indented admonition content split into adjacent blocks by blank lines."""
    merged: list[str] = []
    idx = 0
    while idx < len(blocks):
        cur = blocks[idx]
        if _ADMONITION_START_RE.match(cur.strip()) and idx + 1 < len(blocks):
            nxt = blocks[idx + 1]
            if all(ln.startswith("   ") for ln in nxt.splitlines() if ln.strip()):
                merged.append(f"{cur.rstrip()}\n\n{nxt.rstrip()}")
                idx += 2
                continue
        if _ENUNC_CONT_RE.match(cur.strip()) and idx + 1 < len(blocks):
            nxt = blocks[idx + 1]
            merged.append(f".. enunciation-cont::\n\n{nxt.rstrip()}")
            idx += 2
            continue
        merged.append(cur)
        idx += 1
    return merged


def _extract_body_footnotes(blocks: list[str]) -> tuple[list[str], list[str]]:
    """Separate inline RST footnote definition blocks (``.. [*]``, ``.. [1]``, ``.. [#...]``) from body blocks."""
    body: list[str] = []
    footnotes: list[str] = []
    for blk in blocks:
        lines = blk.splitlines()
        if lines and _FN_DEF_RE.match(lines[0].strip()):
            # Split tightly packed consecutive footnote lines (`.. [1] ...\n.. [2] ...`)
            cur_fn: list[str] = []
            for ln in lines:
                if _FN_DEF_RE.match(ln.strip()) and cur_fn:
                    footnotes.append("\n".join(cur_fn).rstrip())
                    cur_fn = [ln]
                else:
                    cur_fn.append(ln)
            if cur_fn:
                footnotes.append("\n".join(cur_fn).rstrip())
        else:
            body.append(blk)
    return body, footnotes


def _is_h1_heading(block: str) -> bool:
    """Return True if ``block`` is an ``=``-underlined H1 RST heading."""
    lines = [ln.rstrip() for ln in block.strip().splitlines() if ln.strip()]
    return len(lines) == 2 and bool(_H1_UNDERLINE_RE.match(lines[1].strip()))


def _normalize_heading_key(text: str) -> str:
    """Normalize a heading string for duplicate-title detection across case/punctuation."""
    return re.sub(r"[\s.]+", " ", text).strip().casefold()


def _is_duplicate_unit_heading(block: str, title: str) -> bool:
    """Return True if ``block`` is a 2-line RST heading duplicating ``title``."""
    lines = [ln.rstrip() for ln in block.strip().splitlines() if ln.strip()]
    if len(lines) != 2 or not re.match(r"^[=\-~^]{3,}\s*$", lines[1].strip()):
        return False
    return _normalize_heading_key(lines[0]) == _normalize_heading_key(title)


def _demote_h1_heading(block: str) -> str:
    """Demote an ``=``-underlined heading inside a body to an H2 ``-`` heading."""
    lines = block.rstrip().splitlines()
    if len(lines) == 2 and _H1_UNDERLINE_RE.match(lines[1].strip()):
        return f"{lines[0]}\n{'-' * max(len(lines[0].strip()), 4)}"
    return block


def compile_unit_witness_rst(
    unit_spec: dict[str, Any],
    folios: list[FolioRecord],
    *,
    edition_slug: str,
) -> str:
    """Compile a de-paginated primary witness track (``la.rst``) from ordered ``FolioRecord`` objects."""
    superseded_pngs = {
        gfx.file
        for rec in folios
        for gfx in rec.graphics
        if gfx.svg_exists and not gfx.publish_png
    }
    folio_ids = [str(f) for f in unit_spec.get("folios") or [r.folio_id for r in folios]]
    qualified_folios = [f"{edition_slug}:{fid}" for fid in dict.fromkeys(folio_ids)]
    ed_lang = str(EDITIONS.get(edition_slug, {}).get("language") or "la")
    witness_label = "Greek" if ed_lang == "el" else "Latin"

    fm_rows: list[tuple[str, str]] = [
        ("layout", "book"),
        ("order", str(unit_spec["order"])),
        ("canonical_id", str(unit_spec["canonical_id"])),
        ("breadcrumb_title", str(unit_spec["la_breadcrumb_title"])),
        ("folio", qualified_folios[0]),
        ("folios", ", ".join(qualified_folios)),
        ("tracks", f"English: index | {witness_label}: la | Summary: summary | Notes: notes"),
    ]

    out_parts: list[str] = [_format_frontmatter(fm_rows)]
    anchors = [str(a).strip() for a in unit_spec.get("la_anchors") or [] if str(a).strip()]
    if anchors:
        out_parts.append("\n".join(f".. _{anc}:" for anc in anchors))
    la_title = str(unit_spec["la_title"])
    out_parts.append(_rst_heading(la_title, "="))
    rubric = str(unit_spec.get("la_rubric") or "").strip()
    if rubric:
        out_parts.append(f".. rubric:: {rubric}")

    assembled_body: list[str] = []
    all_footnotes: list[str] = []

    for f_idx, rec in enumerate(folios):
        raw_blocks = _merge_admonition_with_body(rec.body_blocks)
        body_only, inline_fns = _extract_body_footnotes(raw_blocks)
        blocks = [b for b in body_only if not _is_superseded_png_block(b, superseded_pngs)]
        all_footnotes.extend(inline_fns)
        all_footnotes.extend(rec.footnote_blocks)

        if f_idx == 0:
            while blocks and (
                _is_h1_heading(blocks[0])
                or _is_duplicate_unit_heading(blocks[0], la_title)
            ):
                blocks.pop(0)
        blocks = [_demote_h1_heading(b) for b in blocks]

        if not blocks:
            continue

        # 1. Heal split `.. admonition:: Enuntiatio` across folio break
        if blocks[0].startswith(".. enunciation-cont::"):
            cont_lines = blocks[0].splitlines()[1:]
            cont_text = "\n".join(cont_lines).strip()
            if assembled_body and _ADMONITION_START_RE.match(assembled_body[-1].strip()):
                assembled_body[-1] = _merge_enunciation_continuation(assembled_body[-1], cont_text)
            else:
                assembled_body.append(cont_text)
            blocks = blocks[1:]

        if not blocks:
            continue

        # 2. Float leading `.. picture::` blocks past a hyphenated/unfinished paragraph break
        held_pictures: list[str] = []
        if assembled_body and not _is_picture_block(assembled_body[-1]):
            prev_needs_merge = bool(_HYPHEN_END_RE.search(assembled_body[-1].rstrip()))
            if not prev_needs_merge:
                # Check first non-picture block for mid-sentence continuation
                first_non_pic = next((b for b in blocks if not _is_picture_block(b)), None)
                if first_non_pic is not None:
                    prev_needs_merge = should_merge_folio_boundary(assembled_body[-1], first_non_pic)
            if prev_needs_merge:
                while blocks and _is_picture_block(blocks[0]):
                    held_pictures.append(blocks.pop(0))

        if assembled_body and blocks and should_merge_folio_boundary(assembled_body[-1], blocks[0]):
            assembled_body[-1] = join_across_folio_boundary(assembled_body[-1], blocks[0])
            blocks = blocks[1:]

        if held_pictures:
            assembled_body.extend(held_pictures)
        assembled_body.extend(blocks)

    out_parts.extend(assembled_body)
    if all_footnotes:
        out_parts.append("----")
        out_parts.extend(all_footnotes)

    return "\n\n".join(p for p in out_parts if p).rstrip() + "\n"


def _render_curated_track(
    src_path: Path,
    *,
    edition_slug: str,
    folios: list[str],
) -> str:
    """Compile a curated English or Summary track with canonical ``:folio:``/``:folios:`` parity."""
    meta, body = _split_meta_and_body(src_path.read_text(encoding="utf-8"))
    meta = _upsert_folio_frontmatter(meta, edition_slug, folios)
    return f"{_format_frontmatter(meta)}\n\n{body}\n"


def _render_notes_track(
    src_path: Path,
    *,
    edition_slug: str,
    folio_records: list[FolioRecord],
    folio_ids: list[str],
    repo_root: Path,
    unit_rel_docsrc: str,
) -> str:
    """Compile a unit ``notes.rst`` with synchronized folios and a zero-table provenance colophon."""
    meta, body = _split_meta_and_body(src_path.read_text(encoding="utf-8"))
    meta = _upsert_folio_frontmatter(meta, edition_slug, folio_ids)

    # Strip any prior provenance marker block before re-injecting deterministically
    if PROVENANCE_BEGIN in body and PROVENANCE_END in body:
        pattern = re.compile(
            r"\n*(?:----\n+)?"
            + re.escape(PROVENANCE_BEGIN)
            + r".*?"
            + re.escape(PROVENANCE_END)
            + r"\n?",
            re.DOTALL,
        )
        body = pattern.sub("", body).strip()

    colophon = render_provenance_colophon(
        folio_records,
        repo_root=repo_root,
        gh_org="geometor",
        gh_repo="menelaus",
        gh_branch="main",
        unit_rel_docsrc=unit_rel_docsrc,
    ).strip()

    parts = [_format_frontmatter(meta), body]
    if colophon:
        parts.append("----")
        parts.append(f"{PROVENANCE_BEGIN}\n\n{colophon}\n\n{PROVENANCE_END}")
    return "\n\n".join(p for p in parts if p).rstrip() + "\n"


def _sync_unit_vector_graphics(
    folio_records: list[FolioRecord],
    unit_dir: Path,
    *,
    write: bool,
) -> tuple[list[str], list[str]]:
    """Sync calibrated ``.svg`` figures into ``unit_dir`` and prune superseded ``.g*.png`` crops."""
    changed: list[str] = []
    pruned: list[str] = []

    expected_svgs: dict[str, Path] = {}
    superseded_pngs: set[str] = set()
    for rec in folio_records:
        if not rec.json_path:
            continue
        src_dir = rec.json_path.parent
        for gfx in rec.graphics:
            if gfx.svg_file and (src_dir / gfx.svg_file).is_file():
                expected_svgs[gfx.svg_file] = src_dir / gfx.svg_file
            if gfx.svg_exists and not gfx.publish_png:
                superseded_pngs.add(gfx.file)

    for svg_name, src_svg in sorted(expected_svgs.items()):
        dst_svg = unit_dir / svg_name
        if _copy_bytes_if_changed(src_svg, dst_svg, write=write):
            changed.append(svg_name)

    if unit_dir.is_dir():
        for png_name in sorted(superseded_pngs):
            stale_png = unit_dir / png_name
            if stale_png.is_file():
                pruned.append(png_name)
                if write:
                    stale_png.unlink()

    return changed, pruned


def assemble_edition(
    edition_slug: str,
    *,
    repo_root: Path | str | None = None,
    write: bool = True,
    check: bool = False,
) -> dict[str, Any]:
    """Audit ``resources/<edition_slug>/`` and deterministically assemble its Book Codex tracks."""
    if edition_slug not in EDITIONS:
        raise ValueError(
            f"Unknown edition {edition_slug!r}; expected one of {sorted(EDITIONS)}"
        )
    do_write = bool(write) and not bool(check)
    root = Path(repo_root).expanduser().resolve() if repo_root else default_repo_root()
    ed_cfg = EDITIONS[edition_slug]
    ed_dir = root / "resources" / edition_slug
    sphaerica_res = root / "resources" / BOOK_DOCSRC
    book_docsrc = root / "docsrc" / str(ed_cfg["book_docsrc"])

    smap = load_structure_map(ed_dir)
    audit = audit_edition_structure(ed_dir)
    grouped = collect_edition_folios(root, edition_slug)

    diffs: list[str] = []
    written_files: list[str] = []
    coll_results: list[dict[str, Any]] = []

    # 1. Sync Book Root & Liber I–III containers, container summaries, and Latin title page
    if ed_cfg["has_containers"]:
        containers: list[dict[str, Any]] = list(smap.get("collections") or [])
        coll_results = sync_collection_containers(book_docsrc, containers, write=do_write)
        for cr in coll_results:
            if cr.get("changed"):
                rel_c = str(cr.get("path") or "index.rst")
                diffs.append(rel_c)
                if do_write:
                    written_files.append(rel_c)

        container_summary_map = [
            (sphaerica_res / "summaries" / "index.rst", book_docsrc / "summary.rst", "summary.rst"),
            (
                sphaerica_res / "summaries" / "liber_i.rst",
                book_docsrc / "liber_i" / "summary.rst",
                "liber_i/summary.rst",
            ),
            (
                sphaerica_res / "summaries" / "liber_ii.rst",
                book_docsrc / "liber_ii" / "summary.rst",
                "liber_ii/summary.rst",
            ),
            (
                sphaerica_res / "summaries" / "liber_iii.rst",
                book_docsrc / "liber_iii" / "summary.rst",
                "liber_iii/summary.rst",
            ),
            (
                sphaerica_res / "frontmatter" / "title-la.rst",
                book_docsrc / "title-la.rst",
                "title-la.rst",
            ),
        ]
        for src_p, dst_p, rel_lbl in container_summary_map:
            if src_p.is_file():
                content = src_p.read_text(encoding="utf-8")
                if _write_if_changed(dst_p, content, write=do_write):
                    diffs.append(rel_lbl)
                    if do_write:
                        written_files.append(rel_lbl)

    # 2. Compile every atomic Book Codex unit belonging to this witness edition
    units_out: list[dict[str, Any]] = []
    for unit_spec in list(smap.get("units") or []):
        slug = str(unit_spec["slug"])
        unit_id = str(unit_spec["unit_id"])
        folio_ids = [str(f) for f in unit_spec.get("folios") or []]
        unit_dir = book_docsrc / slug
        folio_records = grouped.get(unit_id, [])
        if not folio_records:
            raise ValueError(f"No transcribed folios found in {edition_slug} for unit {unit_id}")

        changed_files: list[str] = []

        # Track 1: Primary English reading track -> index.rst
        en_src = sphaerica_res / "en" / f"{slug}.rst"
        if en_src.is_file():
            en_rendered = _render_curated_track(
                en_src, edition_slug=edition_slug, folios=folio_ids
            )
            if _write_if_changed(unit_dir / "index.rst", en_rendered, write=do_write):
                changed_files.append("index.rst")

        # Track 2: Primary witness transcription (Halley Latin or Ptolemy Greek) -> la.rst
        la_rendered = compile_unit_witness_rst(
            unit_spec, folio_records, edition_slug=edition_slug
        )
        if _write_if_changed(unit_dir / "la.rst", la_rendered, write=do_write):
            changed_files.append("la.rst")

        # Track 3: Analytical Summary -> summary.rst
        sum_src = sphaerica_res / "summaries" / f"{slug}.rst"
        if sum_src.is_file():
            sum_rendered = _render_curated_track(
                sum_src, edition_slug=edition_slug, folios=folio_ids
            )
            if _write_if_changed(unit_dir / "summary.rst", sum_rendered, write=do_write):
                changed_files.append("summary.rst")

        # Track 4: Scholarly Notes + Provenance Colophon -> notes.rst
        not_src = sphaerica_res / "notes" / f"{slug}.rst"
        if not_src.is_file():
            not_rendered = _render_notes_track(
                not_src,
                edition_slug=edition_slug,
                folio_records=folio_records,
                folio_ids=folio_ids,
                repo_root=root,
                unit_rel_docsrc=f"{BOOK_DOCSRC}/{slug}",
            )
            if _write_if_changed(unit_dir / "notes.rst", not_rendered, write=do_write):
                changed_files.append("notes.rst")

        # Graphics: sync calibrated .svg vectors & prune superseded .g*.png crops from docsrc/
        gfx_changed, gfx_pruned = _sync_unit_vector_graphics(
            folio_records, unit_dir, write=do_write
        )
        changed_files.extend(gfx_changed)
        changed_files.extend(f"prune:{name}" for name in gfx_pruned)

        for cf in changed_files:
            rel_u = f"{slug}/{cf}"
            diffs.append(rel_u)
            if do_write:
                written_files.append(rel_u)

        units_out.append(
            {
                "unit": slug,
                "canonical_id": str(unit_spec["canonical_id"]),
                "folios": folio_ids,
                "pages": str(unit_spec.get("pages") or ""),
                "changed_files": changed_files,
            }
        )

    audit_ok = bool(audit.get("ok"))
    return {
        "edition": edition_slug,
        "audit": audit,
        "audit_ok": audit_ok,
        "ok": audit_ok and (do_write or not diffs),
        "collections": coll_results,
        "collections_count": len(coll_results),
        "units": units_out,
        "units_count": len(units_out),
        "diffs": [] if do_write else diffs,
        "written": written_files,
    }


def assemble_all(
    repo_root: Path | str | None = None,
    *,
    write: bool = True,
    check: bool = False,
) -> dict[str, Any]:
    """Assemble and audit all three primary/apparatus witness editions in ``geometor/menelaus``."""
    results = [
        assemble_edition(ed_slug, repo_root=repo_root, write=write, check=check)
        for ed_slug in sorted(EDITIONS)
    ]
    all_diffs = [f"{r['edition']}:{d}" for r in results for d in r.get("diffs", [])]
    audit_ok = all(bool(r.get("audit_ok")) for r in results)
    ok = all(bool(r.get("ok")) for r in results)
    return {
        "book": BOOK_DOCSRC,
        "ok": ok,
        "audit_ok": audit_ok,
        "editions": results,
        "units_count": sum(int(r.get("units_count", 0)) for r in results),
        "diffs": all_diffs,
    }


def assemble_book(
    repo_root: Path | str | None = None,
    *,
    write: bool = True,
    check: bool = False,
) -> dict[str, Any]:
    """Assemble the complete *Sphaerica* Book Codex across all witness editions."""
    return assemble_all(repo_root=repo_root, write=write, check=check)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for ``python -m geometor.menelaus.assemble``."""
    parser = argparse.ArgumentParser(
        description="Assemble docsrc/sphaerica/ deterministically from archival folios.",
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="Path to repository root (default: auto-detected).",
    )
    parser.add_argument(
        "--edition",
        default=None,
        choices=sorted(EDITIONS),
        help="Optional single witness edition to assemble.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Dry-run audit and check for diffs without writing files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit compact JSON assembly report.",
    )
    args = parser.parse_args(argv)
    if args.edition:
        res = assemble_edition(
            args.edition, repo_root=args.repo, write=not args.check, check=args.check
        )
    else:
        res = assemble_all(repo_root=args.repo, write=not args.check, check=args.check)

    if args.as_json:
        print(json.dumps(res, indent=2, default=str))
    else:
        mode = "CHECK" if args.check else "ASSEMBLED"
        editions = res["editions"] if "editions" in res else [res]
        for ed_res in editions:
            audit = ed_res["audit"]
            print(
                f"[{mode}] menelaus:{ed_res['edition']}: "
                f"{audit['content_folios']}/{audit['total_scans']} content folios, "
                f"units={ed_res['units_count']}, diffs={len(ed_res['diffs'])}, "
                f"audit_ok={ed_res['audit_ok']}"
            )
            for diff_item in ed_res["diffs"][:15]:
                print(f"  ! diff -> {diff_item}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
