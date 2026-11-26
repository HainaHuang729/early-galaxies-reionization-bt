# Track A PRD Redrawn Figures — QA Report (2026-11-21)

- **Overall Automated QA Verdict**: PASS
- **Backend**: Python (`matplotlib` + STIX serif + `scipy` + `h5py`)
- **Alignment Gate**: `audit_panel_alignment.py` (`strict=True`, `tolerance_pt=1.5`, `gutter_tolerance_pt=1.5`)
- **PDF Glyph Floor**: `audit_pdf_text.py --min-pt 5` (including mathtext subscripts/superscripts)
- **Text Overlap & Page Clipping Gate**: Matplotlib rendered display-bbox detector (`check_text_overlaps`)
- **PyMuPDF PDF Geometry Audit (`audit_figure_collisions.py`)**: Not run (`fitz`/PyMuPDF is not installed in the local Python environment; replaced locally with Matplotlib display-bbox audit + full-resolution visual inspection).

## Per-Figure Quantitative Audit

| Figure | Stem | Alignment | Comparisons | Ticks | BBox Overlaps / Clipping | PDF Min Glyph (pt) | < 5 pt Runs | Overall |
|---|---|---|---:|---:|---:|---:|---:|---|
| Fig. 1 | `prd_fig1_lf` | PASS | 4 | 18 | 0 / 0 | 5.46 | 0 | PASS |
| Fig. 2 | `prd_fig_a2_attribution` | PASS | 1 | 32 | 0 / 0 | 5.25 | 0 | PASS |
| Fig. 3 | `prd_fig_lf_comp` | PASS | 1 | 26 | 0 / 0 | 5.25 | 0 | PASS |
| Fig. 4 | `prd_fig2_sfrd` | PASS | 4 | 18 | 0 / 0 | 5.74 | 0 | PASS |
| Fig. 5 | `prd_fig4a_corner8` | PASS | 20 | 32 | 0 / 0 | 5.74 | 0 | PASS |
| Fig. 6 | `prd_fig4b_observables` | PASS | 4 | 22 | 0 / 0 | 5.46 | 0 | PASS |
| Fig. 7 | `prd_fig8_corner6` | PASS | 21 | 42 | 0 / 0 | 5.46 | 0 | PASS |
| Fig. 8 | `prd_fig5_flares` | PASS | 1 | 13 | 0 / 0 | 5.46 | 0 | PASS |
| Fig. 9 | `prd_fig7_emissivity` | NOT APPLICABLE | 0 | 8 | 0 / 0 | 5.25 | 0 | PASS |
| Fig. 10 | `prd_fig_21cm_atlas` | PASS | 4 | 48 | 0 / 0 | 5.18 | 0 | PASS |
| Fig. A1 | `prd_fig_a3_validation` | PASS | 1 | 24 | 0 / 0 | 5.25 | 0 | PASS |
| Fig. B1 | `prd_fig3_evolution` | PASS | 1 | 16 | 0 / 0 | 5.74 | 0 | PASS |
| Fig. B2 | `prd_fig6_ic` | PASS | 7 | 18 | 0 / 0 | 6.16 | 0 | PASS |

## Static Source Preflight (`validate_figure.py`)

- `style_prd.py` + `draw_all_prd_figures.py` isolate typography/export helpers (`pdf.fonttype=42`, `svg.fonttype='none'`, `dpi=600`, monotonic interpolation & positivity assertions, `require_matplotlib_panel_alignment`) inside `style_prd.py`.
- Raw single-file counts: `style_prd.py` = `{'PASS': 17, 'WARN': 3, 'FAIL': 1}`, `draw_all_prd_figures.py` = `{'PASS': 12, 'WARN': 5, 'FAIL': 4}`, `draw_blocker_figures.py` = `{'PASS': 12, 'WARN': 4, 'FAIL': 5}`.
- Intentional divergence noted: APS/PRD style explicitly uses `STIXGeneral` serif + math fontset rather than Nature's `Arial`/`Helvetica` sans-serif regex.

## Parent Directory Integrity

- Backed up pre-revision 2026-11-17 artifacts cleanly into `archive_20261117/`, deployed all 11 audited figure PDFs cleanly into `output/park_figure_examples/` with `figure_manifest.json`, and preserved `fig5_100k_data/` untouched.
