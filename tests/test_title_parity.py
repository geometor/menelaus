"""Title-parity, track-language purity, and RST heading hygiene regression tests."""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCSRC = REPO_ROOT / "docsrc"
SPHAERICA = DOCSRC / "sphaerica"
RESOURCES = REPO_ROOT / "resources"

_FRONTMATTER_RE = re.compile(r"^:([a-zA-Z0-9_-]+):(?!`)\s*(.*)$")
_UNDERLINE_RE = re.compile(r"^([=\-~^\"+#*`])\1{2,}\s*$")

_HALLEY_LA_H1_RE = re.compile(
    r"^(?:"
    r"Benevolo Lectori"
    r"|Definitiones"
    r"|Scholion"
    r"|Lemma (?:I|II)\."
    r"|Prop\. [IVX]+\.(?: (?:Probl|Theor)\.)?"
    r")$"
)

_EN_UNIT_H1_RE = re.compile(
    r"^(?:"
    r"To the Kind Reader"
    r"|Definitions"
    r"|Scholion"
    r"|Lemma (?:I|II)"
    r"|Syntaxis I\.13 — Preliminaries to Spherical Proofs"
    r"|Proposition (?:I|II|III)\.\d+(?: — (?:Problem|Theorem))?"
    r")$"
)

_FORBIDDEN_LA_TOKENS = (
    "Halley",
    "Heiberg",
    "1758",
    "1898",
    "(Latin)",
    "(Greek)",
    "— Latin",
    "— Greek",
    "Proposition ",
)
_PAGE_CITE_RE = re.compile(r"\bpp?\.\s*(?:\d|\[)")

_FORBIDDEN_EN_SUBTITLE_TOKENS = (
    "SAS",
    "AAA",
    "Congruence",
    "Inequality",
    "Hinge",
    "Excess",
    "Law of Sines",
    "Transversal",
    "Orthocenter",
    "Incenter",
    "Harmonic",
    "Theodosius",
    "Praefatio",
    "Definitiones",
    "Finis",
    "Witness",
    "Halley",
    "1758",
)


def _parse_frontmatter_and_headings(path: Path) -> tuple[dict[str, str], list[tuple[str, str, int, int]]]:
    """Return ``(frontmatter, headings)`` where each heading is ``(char, text, text_len, ul_len)``."""
    lines = path.read_text(encoding="utf-8").splitlines()
    fm: dict[str, str] = {}
    for ln in lines:
        if not ln.strip():
            if fm:
                break
            continue
        m = _FRONTMATTER_RE.match(ln)
        if m:
            fm[m.group(1)] = m.group(2).strip()
        else:
            break

    headings: list[tuple[str, str, int, int]] = []
    i = 0
    while i < len(lines) - 1:
        cur = lines[i].rstrip()
        nxt = lines[i + 1].rstrip()
        m_ul = _UNDERLINE_RE.match(nxt)
        if m_ul and cur.strip() and not cur.lstrip().startswith(".."):
            # Skip overline line of overlined headings (e.g. ====\nTitle\n====)
            if _UNDERLINE_RE.match(cur):
                i += 1
                continue
            headings.append((m_ul.group(1), cur.strip(), len(cur.strip()), len(nxt.strip())))
            i += 2
            continue
        i += 1
    return fm, headings


def _h1(headings: list[tuple[str, str, int, int]], path: Path) -> str:
    h1s = [text for ch, text, _, _ in headings if ch == "="]
    assert h1s, f"Missing H1 heading in {path}"
    return h1s[0]


def _unit_dirs() -> list[Path]:
    return [
        unit_dir
        for liber in ("liber_i", "liber_ii", "liber_iii")
        for unit_dir in sorted(d for d in (SPHAERICA / liber).iterdir() if d.is_dir())
    ]


def test_book_containers_have_clean_primary_titles() -> None:
    """Book containers I–III use bare authorial titles without modern editorial subtitles."""
    expected = {
        "liber_i": "Book I",
        "liber_ii": "Book II",
        "liber_iii": "Book III",
    }
    for liber, exp_title in expected.items():
        idx = SPHAERICA / liber / "index.rst"
        fm, headings = _parse_frontmatter_and_headings(idx)
        assert _h1(headings, idx) == exp_title
        assert fm.get("title") == exp_title
        assert fm.get("breadcrumb_title") == exp_title
        assert fm.get("nav_title") == exp_title
        assert len(fm.get("excerpt", "")) >= 40

        summary_path = SPHAERICA / liber / "summary.rst"
        s_fm, s_headings = _parse_frontmatter_and_headings(summary_path)
        assert _h1(s_headings, summary_path) == f"{exp_title} — Summary"
        assert s_fm.get("breadcrumb_title") == f"{exp_title} (Summary)"


def test_primary_witness_tracks_match_halley_1758_and_heiberg_1898() -> None:
    """Every ``la.rst`` track uses exact Halley 1758 Latin or Heiberg 1898 Greek headings."""
    unit_dirs = _unit_dirs()
    assert len(unit_dirs) == 31

    for unit_dir in unit_dirs:
        la_path = unit_dir / "la.rst"
        fm, headings = _parse_frontmatter_and_headings(la_path)
        h1 = _h1(headings, la_path)
        bc = fm.get("breadcrumb_title", "")
        title_meta = fm.get("title", "")

        for field_name, val in (("H1", h1), (":breadcrumb_title:", bc), (":title:", title_meta)):
            for bad in _FORBIDDEN_LA_TOKENS:
                assert bad not in val, f"Forbidden token {bad!r} in {la_path} {field_name}: {val!r}"
            assert not _PAGE_CITE_RE.search(val), (
                f"Page citation in {la_path} {field_name}: {val!r}"
            )

        if unit_dir.name == "ptolemy_i_13":
            assert h1 == "ιγ΄. Προλαμβανόμενα εἰς τὰς σφαιρικὰς δείξεις."
            assert bc == "ιγ΄. Προλαμβανόμενα"
            assert "Greek: la" in fm.get("tracks", "")
        else:
            assert _HALLEY_LA_H1_RE.match(h1), f"Non-Halley H1 in {la_path}: {h1!r}"
            assert bc == h1, f"Breadcrumb mismatch in {la_path}: {bc!r} != {h1!r}"
            assert "Latin: la" in fm.get("tracks", "")

        # Ensure no H2 inside la.rst carries bibliographic citations or language tags
        for ch, text, _, _ in headings:
            if ch != "=":
                for bad in _FORBIDDEN_LA_TOKENS:
                    assert bad not in text, f"Polluted subheading in {la_path}: {text!r}"
                assert not _PAGE_CITE_RE.search(text), (
                    f"Page citation in subheading of {la_path}: {text!r}"
                )


def test_english_tracks_have_authorial_title_parity_and_rich_excerpts() -> None:
    """Every ``index.rst`` uses clean English structural labels matching Halley/Heiberg."""
    for unit_dir in _unit_dirs():
        en_path = unit_dir / "index.rst"
        la_path = unit_dir / "la.rst"

        en_fm, en_headings = _parse_frontmatter_and_headings(en_path)
        la_fm, la_headings = _parse_frontmatter_and_headings(la_path)
        en_h1 = _h1(en_headings, en_path)
        la_h1 = _h1(la_headings, la_path)
        en_bc = en_fm.get("breadcrumb_title", "")
        en_title_meta = en_fm.get("title", "")

        assert _EN_UNIT_H1_RE.match(en_h1), f"Unexpected English H1 in {en_path}: {en_h1!r}"
        for field_name, val in (("H1", en_h1), (":breadcrumb_title:", en_bc), (":title:", en_title_meta)):
            for bad in _FORBIDDEN_EN_SUBTITLE_TOKENS:
                assert bad not in val, f"Editorial token {bad!r} in {en_path} {field_name}: {val!r}"

        # Structural Probl./Theor./bare parity between Halley Latin and English
        if la_h1.endswith("Probl."):
            assert en_h1.endswith(" — Problem"), f"Expected Problem parity: {la_h1!r} vs {en_h1!r}"
        elif la_h1.endswith("Theor."):
            assert en_h1.endswith(" — Theorem"), f"Expected Theorem parity: {la_h1!r} vs {en_h1!r}"
        elif la_h1.startswith("Prop. "):
            assert "—" not in en_h1, f"Expected bare proposition parity: {la_h1!r} vs {en_h1!r}"

        assert len(en_fm.get("excerpt", "")) >= 40, f"Short/missing :excerpt: in {en_path}"
        assert en_fm.get("tracks") == la_fm.get("tracks"), f"Track declaration mismatch in {unit_dir}"


def test_summary_and_notes_titles_clean_and_rubrics_present() -> None:
    """Summary and notes tracks use clean titles without ALL-CAPS prefixes and carry rubrics."""
    for unit_dir in _unit_dirs():
        en_fm, _ = _parse_frontmatter_and_headings(unit_dir / "index.rst")
        unit_label = en_fm["breadcrumb_title"]

        for track_name, suffix in (("summary.rst", "Summary"), ("notes.rst", "Notes")):
            tpath = unit_dir / track_name
            raw = tpath.read_text(encoding="utf-8")
            fm, headings = _parse_frontmatter_and_headings(tpath)
            h1 = _h1(headings, tpath)
            assert h1 == f"{unit_label} — {suffix}", f"Unexpected {suffix} H1 in {tpath}: {h1!r}"
            assert fm.get("breadcrumb_title") == f"{unit_label} ({suffix})"
            assert ".. rubric::" in raw, f"Missing descriptive .. rubric:: in {tpath}"
            assert not re.search(r"\b[A-Z]{4,}\b", h1), f"ALL-CAPS legacy token in {tpath} H1: {h1!r}"


def test_all_docsrc_headings_have_valid_underlines_and_zero_math() -> None:
    """Every RST heading across ``docsrc/`` has underline >= title length and zero ``:math:``."""
    for rst_path in sorted(DOCSRC.rglob("*.rst")):
        _, headings = _parse_frontmatter_and_headings(rst_path)
        for ch, text, text_len, ul_len in headings:
            assert ":math:" not in text, f"Forbidden :math: in heading of {rst_path}: {text!r}"
            assert ul_len >= text_len, (
                f"Short heading underline ({ul_len} < {text_len}) in {rst_path}: {text!r} ({ch})"
            )


def test_sources_hygiene_and_structure_map_parity() -> None:
    """No generated ``_stats.rst.inc`` in ``docsrc/sources/`` and synced ``structure_map.json``."""
    assert not (DOCSRC / "sources" / "_stats.rst.inc").exists()
    assemble_src = (REPO_ROOT / "src" / "geometor" / "menelaus" / "assemble.py").read_text(
        encoding="utf-8"
    )
    assert "emit_repo_stats_rst" not in assemble_src
    assert "render_provenance_colophon" in assemble_src

    halley_smap = json.loads(
        (RESOURCES / "halley_1758_menelai_sphaericorum" / "structure_map.json").read_text(
            encoding="utf-8"
        )
    )
    ptolemy_smap = json.loads(
        (RESOURCES / "ptolemy_1898_syntaxis_vol1_pt1" / "structure_map.json").read_text(
            encoding="utf-8"
        )
    )
    master_smap = json.loads(
        (RESOURCES / "sphaerica" / "structure_map.json").read_text(encoding="utf-8")
    )

    assert master_smap["collections"] == halley_smap["collections"]
    by_slug = {u["slug"]: u for u in master_smap["units"]}
    for u in (*halley_smap["units"], *ptolemy_smap["units"]):
        assert by_slug[u["slug"]]["la_title"] == u["la_title"]
        assert by_slug[u["slug"]]["la_breadcrumb_title"] == u["la_breadcrumb_title"]
