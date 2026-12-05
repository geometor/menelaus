:layout: book
:type: summary
:canonical_id: Book III
:breadcrumb_title: Book III (Summary)
:order: 3
:folio: halley_1758_menelai_sphaericorum:0096
:folios: halley_1758_menelai_sphaericorum:0096

.. _liber-iii-summary:

Analytical Summary: Book III — The Transversal Theorem & Spherical Trigonometry
===============================================================================

.. rubric:: *The Rule of Six Quantities, Law of Sines, Harmonic Pencils & Concurrency (Halley 1758, pp. 80–112; Heiberg 1898, pp. 68–76)*

Book III of the *Sphaerica* creates quantitative spherical trigonometry and initiates projective geometry sixteen centuries before Desargues, Ceva, and Poncelet. Every quantitative identity in Book III flows from a single six-arc compound ratio relation.

Core Deductive Milestones
-------------------------

1. **The Spherical Menelaus Theorem (*Figura Catha*, :ref:`III.1 <liber-iii-prop-01>`) & Witnesses**:
   Demonstrates the six-quantity sine-ratio identity on a spherical complete quadrilateral by projecting great-circle intersections from the center of the sphere onto a planar transversal configuration (:ref:`Lemma I <liber-iii-lemma-01>`, :ref:`Lemma II <liber-iii-lemma-02>`). Accompanied by :person:`Edmond Halley <halley>`'s historical :ref:`Scholion <liber-iii-scholion>` and :person:`Claudius Ptolemy <ptolemy>`'s intact Greek double-arc chord proof in :ref:`Almagest I.13 <liber-iii-ptolemy-i-13>` (verified symbolically in :mod:`geometor.menelaus.planar_transversal` and :mod:`geometor.menelaus.spherical`).
2. **Spherical Law of Sines & Right-Triangle Canon (:ref:`III.2 <liber-iii-prop-02>`, :ref:`III.3 <liber-iii-prop-03>`)**:
   Derives the Spherical Law of Sines (:math:`\sin a / \sin A = \sin b / \sin B = \sin c / \sin C`) directly from :ref:`III.1 <liber-iii-prop-01>`, followed by the compound-ratio rules for right-angled spherical triangles that powered medieval and Renaissance astronomy.
3. **Angle Bisectors, Harmonic Cross-Ratio & Concurrencies (:ref:`III.6 <liber-iii-prop-06>`, :ref:`III.8 <liber-iii-prop-08>`, :ref:`III.9 <liber-iii-prop-09>`, :ref:`III.10 <liber-iii-prop-10>`)**:
   Proves the spherical sine angle-bisector theorem (:ref:`III.6 <liber-iii-prop-06>`), establishes the invariance of the four-ray spherical cross-ratio pencil under transversal cuts (:ref:`III.8 <liber-iii-prop-08>`), and uses triple Menelaus compositions to prove the concurrency of spherical angle bisectors (:ref:`III.9 <liber-iii-prop-09>`) and spherical altitudes (:ref:`III.10 <liber-iii-prop-10>`), unveiling the orthic axis as a projective trilinear polar (:mod:`geometor.menelaus.duality_ceva`).
4. **Astronomical Ratio Bounds (:ref:`III.11 <liber-iii-prop-11>`–:ref:`III.15 <liber-iii-prop-15>`)**:
   Applies the transversal calculus to derive quantitative bounds on arc-difference ratios and small-circle extrema (corresponding to III.11–III.25 in :person:`Abū Naṣr Manṣūr <abu-nasr-mansur>`'s Arabic recension).
