"""Draw new Track A PRD review-blocker figures (A2 attribution and A3 validation).

Reads archived A2, A3, and matched prior-box dev JSON/CSV files read-only and exports
publication-ready PDF, SVG, and 600 dpi PNG files inside redrawn_20261121/ through
style_prd.export_prd_figure().
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, NullFormatter, StrMethodFormatter
import numpy as np

from style_prd import (
    AMBER,
    APPENDIX_COL_MM,
    BAND_68,
    BAND_95,
    COMPACT_TICK_SIZE,
    DOUBLE_COL_MM,
    INK,
    INSET_LABEL_SIZE,
    LEGEND_SIZE,
    MM_TO_IN,
    NAVY,
    SLATE,
    SPINE,
    TEAL_SLATE,
    apply_prd_style,
    export_prd_figure,
    format_box_axes,
    legend_band,
    legend_line,
    panel_header,
)

OUT_DIR = Path(__file__).resolve().parent
PRD_DIR = OUT_DIR.parent
BLOCKER_DIR = PRD_DIR / "review_blockers_20261121"


def _log_edges(centers: np.ndarray) -> np.ndarray:
    """Compute strictly positive cell edges on a log scale from sorted centers."""
    log_c = np.log10(centers)
    mid = 0.5 * (log_c[:-1] + log_c[1:])
    left = log_c[0] - 0.5 * (log_c[1] - log_c[0])
    right = log_c[-1] + 0.5 * (log_c[-1] - log_c[-2])
    return 10.0 ** np.r_[left, mid, right]


def _lin_edges(centers: np.ndarray, *, lo_min: float = 0.28, hi_max: float = 4.22) -> np.ndarray:
    """Compute clamped monotonic cell edges on a linear scale from sorted centers."""
    mid = 0.5 * (centers[:-1] + centers[1:])
    left = max(lo_min, centers[0] - 0.5 * (centers[1] - centers[0]))
    right = min(hi_max, centers[-1] + 0.5 * (centers[-1] - centers[-2]))
    return np.r_[left, mid, right]


def draw_fig_a2_attribution() -> dict[str, str]:
    """Fig. 2 (double col 168 mm): 10x10 (kp, ms) attribution grid & fixed-vs-refit benchmarks."""
    rows = list(csv.DictReader((BLOCKER_DIR / "a2_grid.csv").open()))
    a2_json = json.loads((BLOCKER_DIR / "a2_results.json").read_text())

    kp_vals = np.array(sorted({float(r["kp"]) for r in rows}), dtype=float)
    ms_vals = np.array(sorted({float(r["ms"]) for r in rows}), dtype=float)
    resid = np.empty((len(ms_vals), len(kp_vals)), dtype=float)
    fixed = np.empty((len(ms_vals), len(kp_vals)), dtype=float)
    kp_idx = {v: i for i, v in enumerate(kp_vals)}
    ms_idx = {v: j for j, v in enumerate(ms_vals)}
    for r in rows:
        j = ms_idx[float(r["ms"])]
        i = kp_idx[float(r["kp"])]
        resid[j, i] = float(r["delta_lnL_resid_vs_PL_refit"])
        fixed[j, i] = float(r["lnL_LF_fixed"])

    fig = plt.figure(figsize=(DOUBLE_COL_MM * MM_TO_IN, 76.0 * MM_TO_IN))
    gs_a = fig.add_gridspec(1, 1, left=0.072, right=0.405, bottom=0.165, top=0.800)
    gs_b = fig.add_gridspec(1, 1, left=0.620, right=0.975, bottom=0.165, top=0.800)
    ax_a = fig.add_subplot(gs_a[0, 0])
    ax_b = fig.add_subplot(gs_b[0, 0])
    cbar_ax = fig.add_axes([0.417, 0.165, 0.015, 0.635])

    # Panel a: 10x10 (kp, ms) grid of residual likelihood after 4D galaxy refit
    # Under TwoSlopeNorm(vmin=-30, vcenter=-2, vmax=3), norm(vcenter=-2)=0.50;
    # keep <0.50 warm amber/brown (excluded) and >=0.50 cool light blue (viable).
    cmap = LinearSegmentedColormap.from_list(
        "prd_resid",
        [
            (0.00, "#753508"),
            (0.25, "#b55d15"),
            (0.43, "#e3b587"),
            (0.50, "#f5f7f9"),
            (0.70, BAND_95),
            (1.00, BAND_68),
        ],
    )
    norm = TwoSlopeNorm(vmin=-30.0, vcenter=-2.0, vmax=3.0)
    kp_edges = _log_edges(kp_vals)
    ms_edges = _lin_edges(ms_vals)
    pcm = ax_a.pcolormesh(
        kp_edges,
        ms_edges,
        np.clip(resid, -30.0, 3.0),
        cmap=cmap,
        norm=norm,
        shading="flat",
        edgecolors="#ffffff",
        linewidth=0.35,
        zorder=1,
    )

    ax_a.contour(
        kp_vals, ms_vals, resid, levels=[-2.0],
        colors=[NAVY], linestyles=["solid"], linewidths=1.30, zorder=3.2,
    )
    ax_a.contour(
        kp_vals, ms_vals, fixed, levels=[-100.0],
        colors=[INK], linestyles=["dashed"], linewidths=1.05, zorder=3.4,
    )
    ax_a.axhline(0.968, color=SLATE, ls=":", lw=0.90, zorder=2.8)
    ax_a.text(
        28.0, 1.01, r"$m_s = n_s$",
        ha="right", va="bottom", fontsize=COMPACT_TICK_SIZE, color=INK, zorder=4.2,
        bbox={"boxstyle": "round,pad=0.10", "fc": "white", "ec": "none", "alpha": 0.72},
    )

    bench_pts = [
        (1.0, 2.5, AMBER, "s", "BT (1, 2.5)"),
        (3.0, 2.0, TEAL_SLATE, "^", "BT (3, 2)"),
        (10.0, 2.5, NAVY, "D", "BT (10, 2.5)"),
    ]
    for kp_p, ms_p, color, marker, _ in bench_pts:
        ax_a.plot(kp_p, ms_p, marker=marker, ms=5.0, color=color, mec="white", mew=0.80, ls="none", zorder=5)

    ax_a.set_xscale("log")
    ax_a.set(
        xlim=(kp_edges[0], kp_edges[-1]),
        ylim=(ms_edges[0], ms_edges[-1]),
        yticks=[0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0],
    )
    ax_a.xaxis.set_major_locator(FixedLocator([1, 2, 5, 10, 20, 30]))
    ax_a.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    ax_a.set_xlabel(r"$k_p\ (h\,\mathrm{Mpc}^{-1})$", labelpad=3)
    ax_a.set_ylabel(r"$m_s$", labelpad=3)
    panel_header(ax_a, "a", "4D galaxy-refitted LF grid")
    format_box_axes(ax_a, top_ticks=False, right_ticks=False)
    ax_a.xaxis.set_minor_locator(FixedLocator([1.5, 3, 4, 6, 7, 8, 9, 15, 25]))
    ax_a.xaxis.set_minor_formatter(NullFormatter())
    ax_a.tick_params(axis="x", which="minor", direction="in", top=False, bottom=True, length=1.4, width=0.45)

    cbar = fig.colorbar(pcm, cax=cbar_ax, extend="min", ticks=[-30, -16, -2, 0, 3])
    cbar.outline.set_edgecolor(SPINE)
    cbar.outline.set_linewidth(0.58)
    cbar.ax.tick_params(labelsize=COMPACT_TICK_SIZE, length=2.0, width=0.55, color=INK, pad=2.0)
    cbar.set_label(r"$\Delta\ln\mathcal{L}_{\rm resid}$", fontsize=INSET_LABEL_SIZE, labelpad=3.0)

    # Panel b: Benchmark attribution (fixed PL galaxy vs 4D galaxy refit)
    bench_keys = ["(1,2.5)", "(1,1.5)", "(3,2)", "(5,1.5)", "(10,2.5)", "(20,2.5)", "(30,2.5)"]
    bench_labels = ["(1, 2.5)", "(1, 1.5)", "(3, 2.0)", "(5, 1.5)", "(10, 2.5)", "(20, 2.5)", "(30, 2.5)"]
    pl_nll = -float(a2_json["part2_benchmarks"]["PL"]["refitted_galaxy"]["lnL_LF"])
    fixed_nll = [-float(a2_json["part2_benchmarks"][k]["fixed_pl_galaxy"]["lnL_LF"]) for k in bench_keys]
    refit_nll = [-float(a2_json["part2_benchmarks"][k]["refitted_galaxy"]["lnL_LF"]) for k in bench_keys]

    ax_b.axvspan(max(pl_nll - 2.0, 8.5), pl_nll + 2.0, color=BAND_95, alpha=0.80, lw=0, zorder=1)
    ax_b.axvline(pl_nll, color=SLATE, ls=":", lw=0.95, zorder=2)

    y_pos = np.arange(len(bench_keys), dtype=float)
    for y, nll_f, nll_r in zip(y_pos, fixed_nll, refit_nll):
        ax_b.plot([nll_r, nll_f], [y, y], color=SPINE, lw=1.0, zorder=2.5)
        ax_b.plot(nll_f, y, marker="o", ms=5.0, mfc="white", mec=AMBER, mew=1.10, ls="none", zorder=3.5)
        ax_b.plot(nll_r, y, marker="D", ms=3.5, mfc=NAVY, mec=NAVY, mew=0.6, ls="none", zorder=4.2)

    ax_b.set_xscale("log")
    ax_b.set(xlim=(7.5, 4.0e6), ylim=(-0.65, len(bench_keys) - 0.35), yticks=y_pos, yticklabels=bench_labels)
    ax_b.invert_yaxis()
    ax_b.xaxis.set_major_locator(FixedLocator([1e1, 1e2, 1e3, 1e4, 1e5, 1e6]))
    ax_b.set_xlabel(r"$-\ln\mathcal{L}_{\rm LF}$", labelpad=3)
    ax_b.set_ylabel(r"$(k_p,\,m_s)$", labelpad=3)
    panel_header(ax_b, "b", "Fixed PL galaxy vs. 4D refit")
    format_box_axes(ax_b, top_ticks=True, right_ticks=True, minor_x=True, minor_y=False)

    # Non-overlapping figure legend centered above Panel a and Panel b respectively
    fig.legend(
        handles=[
            legend_line(r"$\Delta\ln\mathcal{L}_{\rm resid}=-2$", NAVY, lw=1.25),
            legend_line(r"$\ln\mathcal{L}_{\rm fixed}=-100$", INK, ls="--", lw=1.05),
            Line2D([], [], ls="", marker="s", ms=4.2, mfc=AMBER, mec="white", mew=0.5, label="(1, 2.5)"),
            Line2D([], [], ls="", marker="^", ms=4.4, mfc=TEAL_SLATE, mec="white", mew=0.5, label="(3, 2)"),
            Line2D([], [], ls="", marker="D", ms=4.0, mfc=NAVY, mec="white", mew=0.5, label="(10, 2.5)"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.255, 0.992),
        ncol=3,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.55,
        columnspacing=0.95,
        handletextpad=0.45,
        labelspacing=0.25,
    )
    fig.legend(
        handles=[
            Line2D([], [], ls="", marker="o", ms=4.8, mfc="white", mec=AMBER, mew=1.1, label="Fixed PL galaxy"),
            Line2D([], [], ls="", marker="D", ms=3.5, mfc=NAVY, mec=NAVY, label="4D galaxy refit"),
            legend_line("PL reference", SLATE, ls=":", lw=1.0),
            legend_band(r"$\Delta\ln\mathcal{L}_{\rm resid}\geq-2$", BAND_95, edge=NAVY),
        ],
        loc="upper center",
        bbox_to_anchor=(0.795, 0.992),
        ncol=2,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.6,
        columnspacing=1.15,
        handletextpad=0.45,
        labelspacing=0.25,
    )

    return export_prd_figure(
        fig,
        OUT_DIR,
        "prd_fig_a2_attribution",
        alignment_kwargs={
            "axes": [ax_a, ax_b],
            "panel_ids": {ax_a: "a", ax_b: "b"},
            "row_groups": [["a", "b"]],
            "exclude_axes": [cbar_ax],
        },
    )


def draw_fig_a3_validation() -> dict[str, str]:
    """Fig. A1 (appendix 150 mm): Posterior direct-21cmFAST errors and 4-IC stability."""
    a3 = json.loads((BLOCKER_DIR / "a3_summary.json").read_text())
    val = json.loads((PRD_DIR / "joint_sampling_validation.json").read_text())
    dev = val["validation"]["100000_matched"]["joint_history_logL"]

    fig = plt.figure(figsize=(APPENDIX_COL_MM * MM_TO_IN, 76.0 * MM_TO_IN))
    gs_a = fig.add_gridspec(1, 1, left=0.220, right=0.535, bottom=0.170, top=0.800)
    gs_b = fig.add_gridspec(1, 1, left=0.695, right=0.980, bottom=0.170, top=0.800)
    ax_a = fig.add_subplot(gs_a[0, 0])
    ax_b = fig.add_subplot(gs_b[0, 0])

    # Panel a: MAE, q90, and max/q95 absolute log-likelihood errors across posterior strata
    row_specs = [
        ("Fixed joint (20)", a3["by_group"]["fixed_joint"]["lnL_reion"], "max"),
        ("8D joint (28)", a3["by_group"]["joint8d"]["lnL_reion"], "max"),
        (r"$x_{\rm HI}(5.9)\leq 0.06$ (12)", a3["by_stratum"]["threshold_below006"]["lnL_reion"], "max"),
        (r"$x_{\rm HI}(5.9)>0.06$ (12)", a3["by_stratum"]["threshold_above006"]["lnL_reion"], "max"),
        (r"LF+$\tau$, $\ln\mathcal{L}_\tau$ (8)", a3["by_group"]["fixed_lf_tau"]["lnL_tau"], "max"),
        (r"LF+$\tau$, $\ln\mathcal{L}_{\rm reion}$ (8)", a3["by_group"]["fixed_lf_tau"]["lnL_reion"], "max"),
        ("Prior-box dev (512)", dev, "q95"),
    ]
    y_a = np.arange(len(row_specs), dtype=float)
    ax_a.axhline(3.5, color="#cfd6dd", ls="-", lw=0.7, zorder=1)
    ax_a.axvline(float(dev["q90_abs"]), color=SLATE, ls=":", lw=0.95, zorder=2)

    for y, (_, rec, hi_kind) in zip(y_a, row_specs):
        mae = float(rec["mae"])
        q90 = float(rec["q90_abs"])
        hi_val = float(rec["max_abs"]) if hi_kind == "max" else float(rec["q95_abs"])
        ax_a.plot([mae, hi_val], [y, y], color=SPINE, lw=1.05, zorder=2.5)
        ax_a.plot(mae, y, marker="o", ms=3.5, mfc=SLATE, mec=SLATE, ls="none", zorder=3.5)
        ax_a.plot(q90, y, marker="D", ms=3.2, mfc=NAVY, mec=NAVY, ls="none", zorder=4.2)
        if hi_kind == "max":
            ax_a.plot(hi_val, y, marker="s", ms=5.0, mfc="white", mec=AMBER, mew=1.08, ls="none", zorder=3.8)
        else:
            ax_a.plot(hi_val, y, marker="^", ms=4.8, mfc="white", mec=AMBER, mew=1.08, ls="none", zorder=3.8)

    ax_a.set_xscale("log")
    ax_a.set(
        xlim=(4.5e-3, 4.5),
        ylim=(-0.65, len(row_specs) - 0.35),
        yticks=y_a,
        yticklabels=[lbl for lbl, _, _ in row_specs],
    )
    ax_a.invert_yaxis()
    ax_a.xaxis.set_major_locator(FixedLocator([1e-2, 1e-1, 1e0]))
    ax_a.set_xlabel(r"$|\Delta\ln\mathcal{L}|$", labelpad=3)
    panel_header(ax_a, "a", "Posterior vs. prior-box")
    format_box_axes(ax_a, top_ticks=True, right_ticks=True, minor_x=True, minor_y=False)

    # Panel b: 8 Multi-IC (4 realizations each) comparisons relative to exact IC-averaged likelihood
    b_labels = [
        "8D bulk 1",
        "8D bulk 2",
        r"8D $\leq 0.06$",
        r"8D $> 0.06$",
        "Fixed bulk 1",
        "Fixed bulk 2",
        r"Fixed $\leq 0.06$",
        r"Fixed $> 0.06$",
    ]
    comps = a3["multi_ic_comparisons"]
    y_b = np.arange(len(comps), dtype=float)
    ax_b.axvline(0.0, color=SLATE, ls=":", lw=0.95, zorder=2)

    for y, comp in zip(y_b, comps):
        ic_avg = float(comp["sim_lnL_reion_ic_avg_like"])
        ic_diffs = np.asarray(comp["sim_lnL_reion_ics"], dtype=float) - ic_avg
        mean_diff = float(comp["mean_xhi_minus_ic_avg_like_lnL"])
        emu_diff = float(comp["emu_minus_ic_avg_like_lnL"])
        lo_ic, hi_ic = float(np.min(ic_diffs)), float(np.max(ic_diffs))
        if hi_ic - lo_ic > 1e-4:
            ax_b.plot([lo_ic, hi_ic], [y, y], color="#b8c1c8", lw=1.1, zorder=2.2)
        ax_b.plot(ic_diffs, np.full_like(ic_diffs, y), marker="o", ms=3.5, mfc="white", mec=SLATE, mew=0.82, ls="none", zorder=3.2)
        ax_b.plot(mean_diff, y, marker="P", ms=4.5, mfc=AMBER, mec=AMBER, mew=0.4, ls="none", zorder=3.8)
        ax_b.plot(emu_diff, y, marker="D", ms=3.6, mfc=NAVY, mec=NAVY, ls="none", zorder=4.4)

    ax_b.set(
        xlim=(-0.068, 0.048),
        ylim=(-0.65, len(comps) - 0.35),
        xticks=[-0.06, -0.04, -0.02, 0.0, 0.02, 0.04],
        yticks=y_b,
        yticklabels=b_labels,
    )
    ax_b.invert_yaxis()
    ax_b.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    ax_b.set_xlabel(r"$\ln\mathcal{L}_{\rm reion} - \ln\mathcal{L}_{\rm reion}^{\rm IC\text{-}avg}$", labelpad=3)
    panel_header(ax_b, "b", "Four-IC likelihood stability")
    format_box_axes(ax_b, top_ticks=True, right_ticks=True)

    fig.legend(
        handles=[
            Line2D([], [], ls="", marker="o", ms=3.8, mfc=SLATE, mec=SLATE, label="MAE"),
            Line2D([], [], ls="", marker="D", ms=3.7, mfc=NAVY, mec=NAVY, label=r"$q_{90}$"),
            Line2D([], [], ls="", marker="s", ms=4.0, mfc="white", mec=AMBER, mew=1.05, label="Max"),
            Line2D([], [], ls="", marker="^", ms=4.3, mfc="white", mec=AMBER, mew=1.05, label=r"$q_{95}$ (dev)"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.378, 0.992),
        ncol=2,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.4,
        columnspacing=1.0,
        handletextpad=0.35,
        labelspacing=0.25,
    )
    fig.legend(
        handles=[
            Line2D([], [], ls="", marker="o", ms=3.5, mfc="white", mec=SLATE, mew=0.82, label="Single IC (4)"),
            Line2D([], [], ls="", marker="P", ms=4.4, mfc=AMBER, mec=AMBER, label="Mean history"),
            Line2D([], [], ls="", marker="D", ms=3.6, mfc=NAVY, mec=NAVY, label="100k emulator"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.835, 0.992),
        ncol=2,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.4,
        columnspacing=0.95,
        handletextpad=0.35,
        labelspacing=0.25,
    )

    return export_prd_figure(
        fig,
        OUT_DIR,
        "prd_fig_a3_validation",
        alignment_kwargs={
            "axes": [ax_a, ax_b],
            "panel_ids": {ax_a: "a", ax_b: "b"},
            "row_groups": [["a", "b"]],
        },
    )


def main() -> None:
    apply_prd_style()
    for fn in (draw_fig_a2_attribution, draw_fig_a3_validation):
        res = fn()
        print(f"{fn.__name__}: alignment={res['alignment']} bbox={res['bbox']}")


if __name__ == "__main__":
    main()
