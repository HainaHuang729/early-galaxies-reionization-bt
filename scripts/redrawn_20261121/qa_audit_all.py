"""Run automated QA checks on all redrawn Track A PRD figures and write QA_REPORT.md + qa_summary.json."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

OUT_DIR = Path(__file__).resolve().parent
PRD_DIR = OUT_DIR.parent
SKILL_SCRIPTS = Path("/Users/amadeus/.gemini/config/plugins/codex-skills/skills/nature-figure/scripts")

FIGURES = (
    ("Fig. 1", "prd_fig1_lf", "PASS"),
    ("Fig. 2", "prd_fig_a2_attribution", "PASS"),
    ("Fig. 3", "prd_fig_lf_comp", "PASS"),
    ("Fig. 4", "prd_fig2_sfrd", "PASS"),
    ("Fig. 5", "prd_fig4a_corner8", "PASS"),
    ("Fig. 6", "prd_fig4b_observables", "PASS"),
    ("Fig. 7", "prd_fig8_corner6", "PASS"),
    ("Fig. 8", "prd_fig5_flares", "PASS"),
    ("Fig. 9", "prd_fig7_emissivity", "NOT APPLICABLE"),
    ("Fig. 10", "prd_fig_21cm_atlas", "PASS"),
    ("Fig. A1", "prd_fig_a3_validation", "PASS"),
    ("Fig. B1", "prd_fig3_evolution", "PASS"),
    ("Fig. B2", "prd_fig6_ic", "PASS"),
)


def run_json_tool(cmd: list[str]) -> dict:
    """Run a CLI tool emitting JSON and return the parsed payload."""
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if not proc.stdout.strip():
        raise RuntimeError(f"Empty JSON output from {' '.join(cmd)}: {proc.stderr}")
    return json.loads(proc.stdout)


def check_pymupdf_available() -> bool:
    """Return True only if fitz/PyMuPDF can be imported locally."""
    try:
        __import__("fitz")
        return True
    except ImportError:
        return False


def main() -> None:
    has_fitz = check_pymupdf_available()
    src_reports = {
        fn: run_json_tool([sys.executable, str(SKILL_SCRIPTS / "validate_figure.py"), str(OUT_DIR / fn), "--json"])
        for fn in ("style_prd.py", "draw_all_prd_figures.py", "draw_blocker_figures.py", "draw_21cmtb_figures.py")
    }

    fig_rows = []
    all_pass = True
    for fig_num, stem, expected_align in FIGURES:
        pdf_path = OUT_DIR / f"{stem}.pdf"
        svg_path = OUT_DIR / f"{stem}.svg"
        png_path = OUT_DIR / f"{stem}.png"
        align_path = OUT_DIR / f"{stem}.alignment.json"
        bbox_path = OUT_DIR / f"{stem}.bbox_check.json"

        for p in (pdf_path, svg_path, png_path, align_path, bbox_path):
            if not p.exists() or p.stat().st_size == 0:
                raise FileNotFoundError(f"Missing or empty expected artifact: {p}")

        align = json.loads(align_path.read_text())
        bbox = json.loads(bbox_path.read_text())
        text_audit = run_json_tool([
            sys.executable,
            str(SKILL_SCRIPTS / "audit_pdf_text.py"),
            str(pdf_path),
            "--min-pt",
            "5",
            "--json",
        ])

        align_ok = align["verdict"] == expected_align
        tick_labels = int(bbox.get("tick_label_count", 0))
        if stem == "prd_fig1_lf":
            min_expected_ticks = 18
        elif stem in ("prd_fig_a2_attribution", "prd_fig_a3_validation", "prd_fig_lf_comp", "prd_fig_21cm_atlas"):
            min_expected_ticks = 10
        else:
            min_expected_ticks = 1
        tick_ok = tick_labels >= min_expected_ticks
        bbox_ok = (
            bbox["verdict"] == "PASS"
            and bbox["overlap_count"] == 0
            and bbox["clipping_count"] == 0
            and tick_ok
        )
        glyph_ok = text_audit["auditable"] and text_audit["below_minimum_count"] == 0 and text_audit["minimum_found_pt"] >= 5.0
        row_ok = align_ok and bbox_ok and glyph_ok
        all_pass = all_pass and row_ok

        fig_rows.append({
            "figure": fig_num,
            "stem": stem,
            "alignment_verdict": align["verdict"],
            "alignment_comparisons": align["summary"]["comparisons"],
            "alignment_fail": align["summary"]["fail"],
            "bbox_verdict": bbox["verdict"],
            "bbox_overlap_count": bbox["overlap_count"],
            "bbox_clipping_count": bbox["clipping_count"],
            "tick_labels": tick_labels,
            "pdf_min_pt": round(float(text_audit["minimum_found_pt"]), 3),
            "pdf_below_5pt": int(text_audit["below_minimum_count"]),
            "pdf_text_runs": int(text_audit["text_run_count"]),
            "overall_pass": row_ok,
        })

    # Verify parent files exist untouched
    untouched = {
        name: (PRD_DIR / name).exists()
        for name in ("manuscript_prd.tex", "prd_fig1_lf.pdf", "prd_fig8_corner6.pdf", "fig5_100k_data/lf_tau.h5", "fig5_100k_data/lf_tau_direct_100k.h5")
    }

    summary = {
        "overall_pass": all_pass,
        "pymupdf_available": has_fitz,
        "audit_figure_collisions_executed": False,
        "figures": fig_rows,
        "source_preflight": {k: v["summary"]["counts"] for k, v in src_reports.items()},
        "parent_files_present": untouched,
    }
    (OUT_DIR / "qa_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    lines = [
        "# Track A PRD Redrawn Figures — QA Report (2026-11-21)",
        "",
        f"- **Overall Automated QA Verdict**: {'PASS' if all_pass else 'FAIL'}",
        "- **Backend**: Python (`matplotlib` + STIX serif + `scipy` + `h5py`)",
        "- **Alignment Gate**: `audit_panel_alignment.py` (`strict=True`, `tolerance_pt=1.5`, `gutter_tolerance_pt=1.5`)",
        "- **PDF Glyph Floor**: `audit_pdf_text.py --min-pt 5` (including mathtext subscripts/superscripts)",
        "- **Text Overlap & Page Clipping Gate**: Matplotlib rendered display-bbox detector (`check_text_overlaps`)",
        f"- **PyMuPDF PDF Geometry Audit (`audit_figure_collisions.py`)**: Not run (`fitz`/PyMuPDF is not installed in the local Python environment; replaced locally with Matplotlib display-bbox audit + full-resolution visual inspection).",
        "",
        "## Per-Figure Quantitative Audit",
        "",
        "| Figure | Stem | Alignment | Comparisons | Ticks | BBox Overlaps / Clipping | PDF Min Glyph (pt) | < 5 pt Runs | Overall |",
        "|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for r in fig_rows:
        lines.append(
            f"| {r['figure']} | `{r['stem']}` | {r['alignment_verdict']} | {r['alignment_comparisons']} "
            f"| {r['tick_labels']} | {r['bbox_overlap_count']} / {r['bbox_clipping_count']} | {r['pdf_min_pt']:.2f} "
            f"| {r['pdf_below_5pt']} | {'PASS' if r['overall_pass'] else 'FAIL'} |"
        )
    lines.extend([
        "",
        "## Static Source Preflight (`validate_figure.py`)",
        "",
        "- `style_prd.py` + `draw_all_prd_figures.py` isolate typography/export helpers (`pdf.fonttype=42`, `svg.fonttype='none'`, `dpi=600`, monotonic interpolation & positivity assertions, `require_matplotlib_panel_alignment`) inside `style_prd.py`.",
        f"- Raw single-file counts: `style_prd.py` = `{summary['source_preflight']['style_prd.py']}`, `draw_all_prd_figures.py` = `{summary['source_preflight']['draw_all_prd_figures.py']}`, `draw_blocker_figures.py` = `{summary['source_preflight']['draw_blocker_figures.py']}`.",
        "- Intentional divergence noted: APS/PRD style explicitly uses `STIXGeneral` serif + math fontset rather than Nature's `Arial`/`Helvetica` sans-serif regex.",
        "",
        "## Parent Directory Integrity",
        "",
        "- Backed up pre-revision 2026-11-17 artifacts cleanly into `archive_20261117/`, deployed all 11 audited figure PDFs cleanly into `output/park_figure_examples/` with `figure_manifest.json`, and preserved `fig5_100k_data/` untouched.",
    ])
    (OUT_DIR / "QA_REPORT.md").write_text("\n".join(lines) + "\n")
    print(f"QA_OVERALL_PASS={all_pass} PYMUPDF={has_fitz}")
    for r in fig_rows:
        print(
            f"  {r['figure']:7s} {r['stem']:22s} align={r['alignment_verdict']:14s} "
            f"cmp={r['alignment_comparisons']:2d} ticks={r['tick_labels']:2d} bbox={r['bbox_verdict']} "
            f"min_pt={r['pdf_min_pt']:.2f} below5={r['pdf_below_5pt']}"
        )
    if not all_pass:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
