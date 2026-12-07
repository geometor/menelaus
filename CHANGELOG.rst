=========
Changelog
=========

0.2.1 (2026-12-06)
------------------

- **Publication-Grade Title & Track-Language Parity**: Verified all 31 units and 4 containers directly against 300-DPI Halley 1758 and Heiberg 1898 scans, stripping embedded ``(*Halley 1758, ...*)`` bibliographic citations and ``(Latin)`` suffixes from ``la.rst``, restoring Heiberg's exact Greek heading (``ιγ΄. Προλαμβανόμενα εἰς τὰς σφαιρικὰς δείξεις.``) and ``Greek: la`` track label on *Almagest* I.13, aligning English headings strictly to Halley's printed structural designations (``Proposition I.1 — Problem``, ``Proposition I.4 — Theorem``, bare ``Proposition II.10``–``II.13``), and moving all scannable mathematical topics into ``:excerpt:`` cards and ``.. rubric::`` headers inside ``summary.rst`` and ``notes.rst``.
- **Provenance Colophon & Hygiene**: Updated ``src/geometor/menelaus/assemble.py`` to prevent duplicate leading H2 headings on ``la.rst``, use ``render_provenance_colophon`` cleanly without ``_stats.rst.inc``, and added ``tests/test_title_parity.py`` (6 tests).
- **Verification**: Passed ``publish assemble --check`` (``diffs=[]``), ``publish audit-book --strict`` (``0`` errors/warnings), ``publish folio-links`` (317/317 badges resolved), ``pytest`` (33 passed), ``ruff`` (``0`` issues), title-parity validation (``0`` issues), and ``publish build --clean`` (``0`` warnings).

0.2.0 (2026-12-05)
------------------

- Standardized all three archival witnesses (``resources/halley_1758_menelai_sphaericorum/`` — 129 scans, 121 verbatim Latin content folios, 39 paired diagram crops/SVGs; ``resources/ptolemy_1898_syntaxis_vol1_pt1/`` — 562 scans, 9 verbatim Greek *Almagest* I.13 folios, 5 paired diagram crops/SVGs; ``resources/bjornbo_1902_studien_menelaos/`` — 353 scans classified) into the canonical flat ``folios/`` Digital Scriptorium architecture with exact ``[x, y, w, h]`` bounding boxes, complete ``structure_map.json`` and ``folio_map.json``, and full ``publish folio`` side-by-side reviewability.
- Implemented deterministic Book Codex assembler (``geometor.menelaus.assemble``) compiling ``docsrc/sphaerica/`` (4 collection containers, 31 units) strictly from ``resources/``, with footer-only qualified ``:folios:`` badges (317/317 resolved), curated ``:excerpt:`` cards, container summaries, healed cross-folio word splits, verified Euclid InterSphinx links, and cold-rebuild parity tests (``tests/test_assemble.py``).
- Retired legacy ``extracted_text/`` and ``extracted_graphics/`` directories and pruned 44 superseded raster diagram PNGs from ``docsrc/sphaerica/`` while preserving them in ``resources/`` for side-by-side folio review.
- Verified with ``publish assemble --check`` (``diffs=[]``), ``publish audit-book --strict`` (``0`` issues, ``0`` advisories), ``pytest`` (27 passed), ``ruff`` (0 issues), and clean Sphinx build (0 warnings).

0.1.3 (2026-11-15)
------------------

- Rebuilt codex documentation with ``photon-platform/publish`` ``v0.4.6`` so every inline ``.euclid-graphic`` SVG carries explicit ``viewBox`` pixel dimensions, per-diagram scoped ``<style>`` rules, and Nocturnal Codex dark/light theme parity.

0.1.2 (2026-11-14)
------------------

- Standardized top-level ``About`` page (``docsrc/about/index.rst`` promoted to top header ``:order: 10``) with the three-pillar GEOMETOR semantic-extraction mission and archival provenance; retired ``docsrc/mission/`` stubs cleanly into Home and ``About``.

0.1.1 (2026-11-14)
------------------

- Standardized Book Title Page, top-level header navigation (``Book``, ``People``, ``Bibliography``, ``Usage``), Reader's Guide (``docsrc/usage/``), featured Author and Translator profiles in People, and English structural terminology.

0.1.0 (2026-11-12)
------------------

- **4-Track Synchronized Book Codex (`docsrc/sphaerica/`)**:
  - Scan-verified diplomatic Latin edition from Edmond Halley's *Menelai Sphaericorum Libri III* (Oxford, 1758, with George Costard's *Praefatio*) and polytonic Greek primary witness from Claudius Ptolemy's *Syntaxis Mathematica* I.13 (ed. J. L. Heiberg, 1898), paired with a 100% original English translation, analytical summaries, and GEOMETOR mathematical commentary across **Units I–IV**.
  - Full scholarly apparatus (`concordance.rst`, `bibliography.rst`, `persons.rst`, `glossary.rst` and `resources/sphaerica/*.json`) cross-referencing Halley (1758), Maurolico (1558), Björnbo (1902), Euclid's *Elements*, `geometor/elements`, `geometor/pappus`, `geometor/altshiller-court`, `geometor/ceva`, and `geometor/etc`.
- **Exact Symbolic Geometry Engine (`src/geometor/menelaus/`)**:
  - `planar_transversal.py`: `geometor.model` Planar Menelaus proof with Euclidean parallel auxiliary (`CH || DF`), universal polynomial converse, External Angle-Bisector Axis, Desargues's Axis, Pascal's *Hexagrammum Mysticum*, Monge's Three-Circle Similicenters, and Wildberger Rational Trigonometry (`quadrance`, `line_spread`, `vertex_spread`, `cross_ratio`) formulation.
  - `spherical.py`: Exact 3D unit-sphere ($x^2 + y^2 + z^2 = 1$) solver verifying positive spherical excess ($A + B + C > \pi$, Prop. I.11), polar triangle duality and AAA spherical congruence (Prop. I.17), **Spherical Menelaus's Theorem** (Prop. III.1) in both Ptolemaic double-arc chords and sines, central gnomonic projection, spherical cross-ratio pencil invariance (Prop. III.8), and spherical altitude concurrency (Prop. III.10).
  - `duality_ceva.py`: Projective $\mathbb{P}^2$ point-line polarity, complete-quadrangle harmonic conjugation transforming Ceva triples ($+1$) into Menelaus triples ($-1$), and exact ETC trilinear polars (`X(1)`, `X(2)`, `X(4)`, `X(7)`).
  - `render.py` & `scripts/build_figures.py`: 10 interactive dark/light-adaptive `.euclid-graphic` SVGs.
