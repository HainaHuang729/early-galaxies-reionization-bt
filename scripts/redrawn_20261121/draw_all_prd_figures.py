"""Redraw all 9 Track A PRD manuscript figures cleanly from archived source data.

Strict non-destructive guarantees:
- Reads existing archived data read-only from parent and sibling directories.
- Writes outputs exclusively inside this directory (redrawn_20261121/).
- Never touches manuscript_prd.tex, existing prd_fig* files, or fig5_100k_data/.
- Does not import plot.py (which has write side effects on import/call).
"""
from __future__ import annotations

import json
from pathlib import Path

import h5py
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, MaxNLocator, NullFormatter, NullLocator, StrMethodFormatter
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d

from style_prd import (
    AMBER,
    APPENDIX_COL_MM,
    BAND_68,
    BAND_95,
    COMPACT_LABEL_SIZE,
    COMPACT_TICK_SIZE,
    DOUBLE_COL_MM,
    EXTRAP_TINT,
    GRID_FAINT,
    INK,
    INSET_LABEL_SIZE,
    INSET_TICK_SIZE,
    INSET_TITLE_SIZE,
    LABEL_SIZE,
    LEGEND_SIZE,
    MM_TO_IN,
    NAVY,
    PANEL_TITLE_SIZE,
    PLANCK_BAND,
    SINGLE_COL_MM,
    SLATE,
    SPECTRA_STYLE,
    SPINE,
    apply_prd_style,
    export_prd_figure,
    format_box_axes,
    format_corner_axes,
    hpd_levels_2d,
    interp_monotone,
    legend_band,
    legend_line,
    panel_header,
    plot_lf_obs_with_ul,
)

OUT_DIR = Path(__file__).resolve().parent
PRD_DIR = OUT_DIR.parent
REPO_DIR = PRD_DIR.parents[1]
LF_COMPARISON_DIR = REPO_DIR / "21cm-cosmic-dawn-atlas/web_data/lf_main_comparison"
FIG5_100K_DIR = PRD_DIR / "fig5_100k_data"

LF_CASES = (
    ("PL", "kp3_ms2", "pl"),
    ("BT (1, 2.5)", "kp1_ms2.5", "bpl"),
    ("BT (3, 2)", "kp3_ms2", "bpl"),
    ("BT (10, 2.5)", "kp10_ms2.5", "bpl"),
)
SFRD_LIMITS = (-17, -13)
PARAMS_6D = ("ETA_STAR", "t_STAR", "ALPHA_STAR", "M_TURN", "F_ESC10", "ALPHA_ESC")


def load_lf_curves_and_obs() -> tuple[list[dict[str, list[list[float]]]], dict[str, list[dict[str, float]]]]:
    """Load archived fixed-spectrum LF curves and 34-point observational compilation read-only."""
    records = [json.loads((LF_COMPARISON_DIR / f"lf_corner_{tag}.json").read_text()) for _, tag, _ in LF_CASES]
    curves = [rec[family] for rec, (_, _, family) in zip(records, LF_CASES)]
    return curves, records[0]["observations"]


def compute_sfrd_integrals() -> tuple[list[float], np.ndarray]:
    """Integrate archived fixed-spectrum UV LFs from M_UV=-28 to -17 and -13."""
    curves, _ = load_lf_curves_and_obs()
    redshifts = sorted(map(float, curves[0]))
    density = np.empty((len(SFRD_LIMITS), len(LF_CASES), len(redshifts)), dtype=float)
    trapezoid_fn = getattr(np, "trapezoid", None) or getattr(np, "trapz")
    for i, case in enumerate(curves):
        for j, faint in enumerate(SFRD_LIMITS):
            grid = np.linspace(-28.0, float(faint), 1501)
            for k, z in enumerate(redshifts):
                mag, logphi = (np.asarray(arr, dtype=float) for arr in case[f"{z:.1f}"])
                if not np.all(np.diff(mag) > 0):
                    raise ValueError(f"Non-monotonic magnitude grid at z={z}")
                if not (mag[0] <= grid[0] and grid[-1] <= mag[-1]):
                    raise ValueError(f"Integration grid outside LF bounds at z={z}")
                exponent = 0.4 * (51.63 - grid) + interp_monotone(grid, mag, logphi)
                integrand = 1.15e-28 * (10.0 ** exponent)
                density[j, i, k] = float(trapezoid_fn(integrand, grid))
    if not np.all(density > 0):
        raise ValueError("Computed SFRD values must be strictly positive")
    return redshifts, density


def draw_fig1_lf() -> dict[str, str]:
    """Fig. 1 (single col 86 mm): Fixed-spectrum UV LFs at z=6-10 with legend in slot [2, 1]."""
    curves, obs = load_lf_curves_and_obs()
    fig = plt.figure(figsize=(SINGLE_COL_MM * MM_TO_IN, 108.0 * MM_TO_IN))
    gs = fig.add_gridspec(3, 2, left=0.22, right=0.97, bottom=0.105, top=0.955, wspace=0.14, hspace=0.26)

    floor = 3.0e-5
    n_obs = 0
    # Plot BT models first and PL dashed last so PL stays legible over BT (10, 2.5)
    draw_order = [3, 2, 1, 0]
    axes_grid = np.empty((3, 2), dtype=object)
    for i, z in enumerate(range(6, 11)):
        r_idx, c_idx = divmod(i, 2)
        shared = axes_grid[0, 0] if i > 0 else None
        ax = fig.add_subplot(gs[r_idx, c_idx], sharex=shared, sharey=shared)
        axes_grid[r_idx, c_idx] = ax

        panel_curves = [curves[idx][f"{z}.0"] for idx in range(len(LF_CASES))]
        for idx in draw_order:
            m, lp = (np.asarray(arr, dtype=float) for arr in panel_curves[idx])
            if not np.all(np.diff(m) > 0):
                raise ValueError(f"Non-monotonic M_UV grid in Fig. 1 at z={z}")
            grid = np.linspace(max(m.min(), -20.5), min(m.max(), -12.35), 450)
            phi = 10.0 ** interp_monotone(grid, m, lp)
            if not np.any(phi > 0):
                raise ValueError("Model LF must have positive support")
            color, ls, lw, zo, _ = SPECTRA_STYLE[idx]
            visible = (phi >= floor) & (phi <= 1.5)
            ax.plot(grid, np.where(visible, phi, np.nan), color=color, ls=ls, lw=lw, zorder=zo)

        rows = obs[str(z)]
        n_obs += len(rows)
        muv = np.array([r["muv"] for r in rows], dtype=float)
        phi_obs = np.array([r["phi"] for r in rows], dtype=float)
        s_lo = np.array([r["sigma_minus"] for r in rows], dtype=float)
        s_hi = np.array([r["sigma_plus"] for r in rows], dtype=float)
        plot_lf_obs_with_ul(ax, muv, phi_obs, s_lo, s_hi, log_y=True, ms=2.85, ul_dex=0.44)

        ax.set_yscale("log")
        ax.set(
            xlim=(-20.5, -12.35),
            ylim=(floor, 1.45),
            xticks=[-20, -17, -14],
            yticks=[1e-4, 1e-3, 1e-2, 1e-1],
        )
        panel_header(ax, "abcde"[i], rf"$z={z}$")
        format_box_axes(ax, minor_y=False)
        ax.tick_params(labelleft=(c_idx == 0), labelbottom=(i in (3, 4)))

    assert n_obs == 34, f"Expected 34 UV LF measurements, got {n_obs}"

    leg_ax = fig.add_subplot(gs[2, 1])
    axes_grid[2, 1] = leg_ax
    leg_ax.set_axis_off()
    handles = [
        legend_line(label, *SPECTRA_STYLE[idx][:3])
        for idx, (label, _, _) in enumerate(LF_CASES)
    ]
    handles.append(Line2D([], [], ls="", marker="o", mfc="white", mec=INK, mew=0.75, ms=3.1, label="UV LF data"))
    leg_ax.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.03, 1.00),
        fontsize=LEGEND_SIZE,
        handlelength=2.1,
        labelspacing=0.30,
        borderaxespad=0.0,
    )
    leg_ax.text(
        0.05,
        0.00,
        r"$\downarrow$: $\phi - 1\sigma \leq 0$",
        transform=leg_ax.transAxes,
        fontsize=INSET_TICK_SIZE,
        color=SLATE,
        ha="left",
        va="bottom",
    )

    fig.supxlabel(r"$M_{\rm UV}$", y=0.024, fontsize=LABEL_SIZE, fontweight="normal")
    fig.supylabel(r"$\phi\ (\mathrm{cMpc}^{-3}\,\mathrm{mag}^{-1})$", x=0.032, fontsize=LABEL_SIZE, fontweight="normal")

    return export_prd_figure(
        fig,
        OUT_DIR,
        "prd_fig1_lf",
        alignment_kwargs={"exclude_axes": [leg_ax]},
    )


def draw_fig2_sfrd() -> dict[str, str]:
    """Fig. 2 (single col 86 mm): SFRD integrals and BT/PL ratios at M_UV,lim = -17, -13."""
    z, density = compute_sfrd_integrals()
    fig, axes = plt.subplots(
        2, 2,
        figsize=(SINGLE_COL_MM * MM_TO_IN, 94.0 * MM_TO_IN),
        sharex=True,
        sharey="row",
        gridspec_kw={"height_ratios": [1.55, 1.0]},
    )
    fig.subplots_adjust(left=0.255, right=0.97, top=0.805, bottom=0.125, wspace=0.14, hspace=0.25)

    draw_order = [3, 2, 1, 0]
    for col, (cut, val_mat) in enumerate(zip(SFRD_LIMITS, density)):
        top, bottom = axes[:, col]
        for idx in draw_order:
            color, ls, lw, zo, marker = SPECTRA_STYLE[idx]
            y = val_mat[idx]
            assert np.all(y > 0)
            mkw = {"marker": marker, "ms": 3.2}
            if idx == 0:
                mkw.update({"mfc": "white", "mec": color, "mew": 0.75})
            top.plot(z, y, color=color, ls=ls, lw=lw, zorder=zo, **mkw)
            if idx > 0:
                bottom.plot(z, y / val_mat[0], color=color, ls=ls, lw=lw, zorder=zo, **mkw)

        bottom.axhline(1.0, color=SLATE, ls=":", lw=0.75, zorder=1.5)
        top.set_yscale("log")
        top.set(ylim=(8.5e-4, 5.5e-2), yticks=[0.001, 0.003, 0.01, 0.03])
        top.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        bottom.set(xlim=(5.75, 10.25), xticks=[6, 7, 8, 9, 10], ylim=(0.36, 2.28), yticks=[0.5, 1.0, 1.5, 2.0])
        bottom.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        panel_header(top, "ab"[col], rf"$M_{{\rm UV,lim}}={cut}$")
        panel_header(bottom, "cd"[col])
        format_box_axes(top, minor_y=True)
        format_box_axes(bottom)

    axes[0, 0].set_ylabel(r"$\rho_{\rm SFR}$" + "\n" + r"$(\mathrm{M_\odot\,yr^{-1}\,cMpc^{-3}})$", labelpad=4)
    axes[1, 0].set_ylabel("BT / PL", labelpad=4)
    fig.align_ylabels(axes[:, 0])
    fig.supxlabel("Redshift", y=0.024, fontsize=LABEL_SIZE, fontweight="normal")

    handles = []
    for idx, (label, _, _) in enumerate(LF_CASES):
        color, ls, lw, _, marker = SPECTRA_STYLE[idx]
        mkw = {"mfc": "white", "mec": color, "mew": 0.75} if idx == 0 else {}
        handles.append(legend_line(label, color, ls=ls, lw=lw, marker=marker, **mkw))
    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.56, 0.985),
        ncol=2,
        fontsize=LEGEND_SIZE,
        handlelength=2.1,
        columnspacing=1.2,
        borderaxespad=0.15,
    )
    return export_prd_figure(fig, OUT_DIR, "prd_fig2_sfrd")


def draw_fig3_corner8() -> dict[str, str]:
    """Fig. 3 (double col 168 mm): 8D posterior corner with 68% + 95% HPD contours."""
    with np.load(PRD_DIR / "predictions.npz") as f:
        data = {k: f[k] for k in f.files}
    theta = np.asarray(data["theta"], dtype=float).copy()
    if not np.all(theta[:, 6] > 0):
        raise ValueError("k_p samples must be strictly positive for log10 transform")
    theta[:, 6] = np.log10(theta[:, 6])

    tags = ("ext", "indep1", "indep2", "indep3")
    groups = [data["locations"][:, 0] == tag for tag in tags]
    assert np.isfinite(theta).all() and all(int(g.sum()) == 512 for g in groups)

    labels = (
        r"$\eta_\star$",
        r"$t_\star$",
        r"$\alpha_\star$",
        r"$\log_{10} M_{\rm turn}$",
        r"$\log_{10} f_{\rm esc,10}$",
        r"$\alpha_{\rm esc}$",
        r"$k_p$",
        r"$m_s$",
    )
    bounds = [
        (-2.05, -0.52),
        (0.0, 1.0),
        (0.25, 1.04),
        (7.98, 10.13),
        (-2.12, 0.035),
        (-1.0, 0.5),
        (0.0, np.log10(30.0)),
        (0.5, 4.0),
    ]
    ticks = [
        [-1.8, -1.0],
        [0.2, 0.8],
        [0.4, 0.8],
        [8.5, 9.5],
        [-1.8, -0.6],
        [-0.7, 0.2],
        [2, 6, 20],
        [1, 3],
    ]
    for col_idx, (lo, hi) in enumerate(bounds):
        assert np.all((theta[:, col_idx] >= lo) & (theta[:, col_idx] <= hi)), f"Param {col_idx} outside bounds"

    fig = plt.figure(figsize=(DOUBLE_COL_MM * MM_TO_IN, DOUBLE_COL_MM * MM_TO_IN))
    fig.subplots_adjust(left=0.105, right=0.982, top=0.925, bottom=0.088, wspace=0.14, hspace=0.14)
    grid = fig.add_gridspec(8, 8)

    for row in range(8):
        for col in range(row + 1):
            ax = fig.add_subplot(grid[row, col])
            ax.set_xlim(*bounds[col])
            xt = np.log10(ticks[col]) if col == 6 else ticks[col]
            ax.set_xticks(xt)
            ax.set_xticklabels([f"{v:g}" for v in ticks[col]])

            if row == col:
                lo, hi = bounds[col]
                edges = np.linspace(lo, hi, 30)
                hist1d, _ = np.histogram(theta[:, col], bins=edges, density=True)
                hist1d = gaussian_filter1d(hist1d, sigma=1.2, mode="reflect")
                centers = 0.5 * (edges[:-1] + edges[1:])
                coords = np.r_[edges[0], centers, edges[-1]]
                density = np.r_[hist1d[0], hist1d, hist1d[-1]]

                q16, q50, q84 = np.quantile(theta[:, col], [0.16, 0.50, 0.84])
                ax.fill_between(coords, density, color=BAND_95, lw=0, zorder=1)
                mask68 = (coords >= q16) & (coords <= q84)
                x68 = np.r_[q16, coords[mask68], q84]
                y68 = interp_monotone(x68, coords, density)
                ax.fill_between(x68, y68, color=BAND_68, lw=0, zorder=1.5)
                y_med = float(interp_monotone(np.array([q50]), coords, density)[0])
                ax.plot([q50, q50], [0.0, y_med], color=NAVY, lw=0.85, alpha=0.9, zorder=2.5)
                ax.plot(coords, density, color=NAVY, lw=1.15, zorder=3)
                if col in (6, 7):
                    ax.axhline(1.0 / (hi - lo), color=AMBER, ls="--", lw=0.95, zorder=3.5)
                ax.set_ylim(0.0, max(density.max() * 1.12, 1e-6))
                ax.set_yticks([])
            else:
                xc, yc, dens, levels = hpd_levels_2d(
                    theta[:, col], theta[:, row], bounds[col], bounds[row], bins=24, sigma=1.50, probs=(0.68, 0.95)
                )
                lvl95, lvl68 = levels
                ax.contourf(xc, yc, dens, levels=[lvl95, lvl68, dens.max() + 1.0], colors=[BAND_95, BAND_68], zorder=1)
                ax.contour(xc, yc, dens, levels=[lvl95], colors=[NAVY], linewidths=0.62, zorder=2.5)
                ax.contour(xc, yc, dens, levels=[lvl68], colors=[NAVY], linewidths=0.98, zorder=3.0)
                ax.set_ylim(*bounds[row])
                yt = np.log10(ticks[row]) if row == 6 else ticks[row]
                ax.set_yticks(yt)
                ax.set_yticklabels([f"{v:g}" for v in ticks[row]])
                if col == 0:
                    ax.set_ylabel(labels[row], fontsize=COMPACT_LABEL_SIZE, labelpad=4)

            if row == 7:
                ax.set_xlabel(labels[col], fontsize=COMPACT_LABEL_SIZE, labelpad=3)
            format_corner_axes(ax, row, col, 8)

    fig.legend(
        handles=[
            legend_line("1D density / median", NAVY, lw=1.25),
            legend_band("68% CI", BAND_68, edge=NAVY),
            legend_band("95% CI", BAND_95, edge=NAVY),
            legend_line("Spectrum priors", AMBER, ls="--", lw=1.0),
        ],
        loc="upper center",
        bbox_to_anchor=(0.54, 0.985),
        ncol=4,
        fontsize=LEGEND_SIZE,
        handlelength=1.9,
        columnspacing=1.35,
    )
    return export_prd_figure(fig, OUT_DIR, "prd_fig4a_corner8")


def draw_fig4_observables() -> dict[str, str]:
    """Fig. 4 (single col 86 mm): Separated top x_HI hero panel and 3x2 UV LF panels."""
    with np.load(PRD_DIR / "predictions.npz") as f:
        data = {k: f[k] for k in f.files}

    fig = plt.figure(figsize=(SINGLE_COL_MM * MM_TO_IN, 140.0 * MM_TO_IN))
    outer = fig.add_gridspec(2, 1, left=0.22, right=0.97, top=0.955, bottom=0.075, height_ratios=[0.95, 3.05], hspace=0.27)
    top_gs = outer[0].subgridspec(1, 1)
    lf_gs = outer[1].subgridspec(3, 2, wspace=0.14, hspace=0.28)

    ax_hi = fig.add_subplot(top_gs[0, 0])
    z = np.asarray(data["z"], dtype=float)
    q_hist = np.quantile(data["hist"], [0.025, 0.16, 0.50, 0.84, 0.975], axis=0)
    ax_hi.fill_between(z, q_hist[0], q_hist[4], color=BAND_95, lw=0, zorder=1)
    ax_hi.fill_between(z, q_hist[1], q_hist[3], color=BAND_68, lw=0, zorder=1.5)
    ax_hi.plot(z, q_hist[2], color=NAVY, lw=1.35, zorder=2.5)
    ax_hi.plot(5.9, 0.06, marker="v", ms=3.8, mfc="white", mec=INK, mew=0.72, ls="none", zorder=5)
    ax_hi.set(xlim=(4.6, 20.4), ylim=(0.0, 1.05), xticks=[5, 10, 15, 20], yticks=[0.0, 0.5, 1.0])
    ax_hi.set_xlabel("Redshift", labelpad=2.5)
    ax_hi.set_ylabel(r"$x_{\rm HI}$", labelpad=6)
    ax_hi.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    panel_header(ax_hi, "a", "Neutral fraction")
    format_box_axes(ax_hi)

    lf_axes = np.empty((3, 2), dtype=object)
    mags = np.asarray(data["mags"], dtype=float)
    floor = 3.0e-6
    for i, (z_val, vals) in enumerate(zip(data["lf_z"], data["lf"].transpose(1, 0, 2))):
        r_idx, c_idx = divmod(i, 2)
        share_x = lf_axes[0, 0] if i > 0 else None
        share_y = lf_axes[0, 0] if i > 0 else None
        ax = fig.add_subplot(lf_gs[r_idx, c_idx], sharex=share_x, sharey=share_y)
        lf_axes[r_idx, c_idx] = ax

        use = (mags >= -21.0) & np.isfinite(vals).all(axis=0)
        q_lf = 10.0 ** np.quantile(vals[:, use], [0.025, 0.16, 0.50, 0.84, 0.975], axis=0)
        assert np.all(q_lf > 0)
        ax.fill_between(mags[use], q_lf[0], q_lf[4], color=BAND_95, lw=0, zorder=1)
        ax.fill_between(mags[use], q_lf[1], q_lf[3], color=BAND_68, lw=0, zorder=1.5)
        ax.plot(mags[use], q_lf[2], color=NAVY, lw=1.25, zorder=2.5)

        take = data["obs_z"] == z_val
        plot_lf_obs_with_ul(
            ax, data["obs_m"][take], data["obs_phi"][take],
            data["obs_sigma"][take], data["obs_sigma"][take],
            log_y=True, ms=2.7, ul_dex=0.46,
        )
        ax.set_yscale("log")
        ax.set(xlim=(-20.8, -12.35), ylim=(floor, 1.4), xticks=[-20, -17, -14], yticks=[1e-5, 1e-3, 1e-1])
        panel_header(ax, "bcdef"[i], rf"$z={z_val:g}$")
        format_box_axes(ax, minor_y=False)
        ax.yaxis.set_minor_locator(FixedLocator([1e-4, 1e-2]))
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.tick_params(axis="y", which="minor", direction="in", left=True, right=True, length=1.8, width=0.5)
        ax.tick_params(axis="y", which="both", labelleft=(c_idx == 0))
        ax.tick_params(axis="x", labelbottom=(i in (3, 4)))

    leg_ax = fig.add_subplot(lf_gs[2, 1])
    lf_axes[2, 1] = leg_ax
    leg_ax.set_axis_off()
    handles = [
        legend_line("Median", NAVY, lw=1.35),
        legend_band("68% CI", BAND_68),
        legend_band("95% CI", BAND_95),
        Line2D([], [], ls="", marker="o", mfc="white", mec=INK, mew=0.72, ms=3.0, label="UV LF data"),
        Line2D([], [], ls="", marker="v", mfc="white", mec=INK, mew=0.72, ms=3.5, label=r"$x_{\rm HI}(5.9)$"),
    ]
    leg_ax.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.02, 1.02),
        fontsize=INSET_LABEL_SIZE,
        handlelength=1.8,
        labelspacing=0.25,
        borderaxespad=0.0,
    )
    leg_ax.text(
        0.04,
        0.00,
        r"$\downarrow$: $\phi - 1\sigma \leq 0$",
        transform=leg_ax.transAxes,
        fontsize=INSET_TICK_SIZE,
        color=SLATE,
        ha="left",
        va="bottom",
    )

    lf_axes[1, 0].set_ylabel(r"$\phi\ (\mathrm{cMpc}^{-3}\,\mathrm{mag}^{-1})$", labelpad=4)
    fig.supxlabel(r"$M_{\rm UV}$", y=0.018, fontsize=LABEL_SIZE, fontweight="normal")

    return export_prd_figure(
        fig,
        OUT_DIR,
        "prd_fig4b_observables",
        alignment_kwargs={"exclude_axes": [leg_ax]},
    )


def draw_fig5_corner6() -> dict[str, str]:
    """Fig. 5 (double col 168 mm): 6D fixed-spectrum posterior using direct 100k LF+tau."""
    tags = ("lf", "lf_tau_direct_100k", "joint")
    styles = (
        (SLATE, "--", "LF only", 1.05, 0.95),
        (AMBER, "-.", r"LF + $\tau$ (direct 100k)", 1.12, 1.05),
        (NAVY, "-", r"LF + $\tau$ + $x_{\rm HI}$", 1.45, 1.10),
    )
    labels = (
        r"$\eta_\star$",
        r"$t_\star$",
        r"$\alpha_\star$",
        r"$\log_{10} M_{\rm turn}$",
        r"$\log_{10} f_{\rm esc,10}$",
        r"$\alpha_{\rm esc}$",
    )
    ticks = (
        [-1.04, -0.90],
        [0.2, 0.8],
        [0.45, 0.72],
        [8.3, 9.3],
        [-2.4, -0.6],
        [-0.7, 0.2],
    )

    samples = []
    for tag in tags:
        with h5py.File(FIG5_100K_DIR / f"{tag}.h5", "r") as hf:
            chain = hf["chain"]
            assert tuple(hf["parameter_names"].asstr()[:]) == PARAMS_6D
            assert chain.shape[-1] == 6
            s = chain[len(chain) // 2 :].reshape(-1, 6)
            assert np.isfinite(s).all()
            samples.append(s)

    # Sanity assertion matching verified fig5_direct_100k_results.json
    esc_q = np.quantile(samples[1][:, 4], [0.025, 0.975])
    assert abs((esc_q[1] - esc_q[0]) - 2.3145) < 1e-3, f"Unexpected direct 100k width: {esc_q}"

    with np.load(FIG5_100K_DIR / "predictions_direct_100k.npz") as f:
        pred = {k: f[k] for k in f.files}
    assert pred["locations"].shape == (3, 256, 2)
    assert float(np.max(pred["logp_max_delta"])) < 1e-6

    all_draws = np.concatenate(samples, axis=0)
    bounds = [(min(lo, min(t)), max(hi, max(t))) for lo, hi, t in zip(all_draws.min(0), all_draws.max(0), ticks)]

    fig = plt.figure(figsize=(DOUBLE_COL_MM * MM_TO_IN, DOUBLE_COL_MM * MM_TO_IN))
    fig.subplots_adjust(left=0.105, right=0.978, top=0.918, bottom=0.088, wspace=0.18, hspace=0.18)
    grid = fig.add_gridspec(6, 6)
    corner_cols: dict[int, list[plt.Axes]] = {c: [] for c in range(6)}
    corner_rows: dict[int, list[plt.Axes]] = {r: [] for r in range(6)}

    for row in range(6):
        for col in range(row + 1):
            ax = fig.add_subplot(grid[row, col])
            corner_cols[col].append(ax)
            corner_rows[row].append(ax)

            if row == col:
                lo, hi = bounds[col]
                edges = np.linspace(lo, hi, 38)
                centers = 0.5 * (edges[:-1] + edges[1:])
                coords = np.r_[edges[0], centers, edges[-1]]
                ymax = 0.0
                for j, (s, (color, ls, _, lw1, _)) in enumerate(zip(samples, styles)):
                    h, _ = np.histogram(s[:, col], bins=edges, density=True)
                    h = gaussian_filter1d(h, sigma=1.15, mode="reflect")
                    dens = np.r_[h[0], h, h[-1]]
                    ymax = max(ymax, float(dens.max()))
                    if j == 2:
                        q16, q50, q84 = np.quantile(s[:, col], [0.16, 0.50, 0.84])
                        ax.fill_between(coords, dens, color=BAND_95, lw=0, zorder=1)
                        mask68 = (coords >= q16) & (coords <= q84)
                        x68 = np.r_[q16, coords[mask68], q84]
                        y68 = interp_monotone(x68, coords, dens)
                        ax.fill_between(x68, y68, color=BAND_68, lw=0, zorder=1.5)
                        y_med = float(interp_monotone(np.array([q50]), coords, dens)[0])
                        ax.plot([q50, q50], [0.0, y_med], color=NAVY, lw=0.85, zorder=2.5)
                    ax.plot(coords, dens, color=color, ls=ls, lw=lw1, zorder=3 + 0.1 * j)
                ax.set_ylim(0.0, ymax * 1.12)
                ax.set_yticks([])
            else:
                for j, (s, (color, ls, _, _, lw2)) in enumerate(zip(samples, styles)):
                    xc, yc, dens, levels = hpd_levels_2d(
                        s[:, col], s[:, row], bounds[col], bounds[row], bins=32, sigma=1.55, probs=(0.68, 0.95)
                    )
                    lvl95, lvl68 = levels
                    if j == 2:
                        ax.contourf(xc, yc, dens, levels=[lvl95, lvl68, dens.max() + 1.0], colors=[BAND_95, BAND_68], zorder=1)
                        ax.contour(xc, yc, dens, levels=[lvl95], colors=[color], linewidths=0.75, zorder=3.2)
                        ax.contour(xc, yc, dens, levels=[lvl68], colors=[color], linewidths=1.08, zorder=3.4)
                    else:
                        ax.contour(xc, yc, dens, levels=[lvl95], colors=[color], linestyles=[ls], linewidths=lw2, zorder=2.5 + 0.1 * j)
                ax.set_ylim(*bounds[row])
                ax.set_yticks(ticks[row])
                ax.set_yticklabels([f"{v:g}" for v in ticks[row]])
                if col == 0:
                    ax.set_ylabel(labels[row], fontsize=COMPACT_LABEL_SIZE, labelpad=4)

            ax.set_xlim(*bounds[col])
            ax.set_xticks(ticks[col])
            ax.set_xticklabels([f"{v:g}" for v in ticks[col]])
            if row == 5:
                ax.set_xlabel(labels[col], fontsize=COMPACT_LABEL_SIZE, labelpad=3)
            format_corner_axes(ax, row, col, 6)

    # Upper-right observables block: 2x3 grid of LFs (z=6..10) + optical depth tau
    obs_box = grid[:2, 2:].get_position(fig)
    obs_gs = fig.add_gridspec(
        2, 3,
        left=obs_box.x0 + 0.036,
        right=obs_box.x1,
        bottom=obs_box.y0 + 0.018,
        top=obs_box.y1,
        wspace=0.34,
        hspace=0.36,
    )
    obs_axes = [fig.add_subplot(cell) for cell in obs_gs]
    lf_axes = obs_axes[:5]
    mags = np.asarray(pred["mags"], dtype=float)
    vis = (mags >= -20.8) & (mags <= -12.35)
    m_vis = mags[vis]

    for i, (ax, z_val) in enumerate(zip(lf_axes, pred["lf_z"])):
        intervals = pred["lf"][:, :, i]
        for j, (color, ls, _, _, _) in enumerate(styles):
            lo, med, hi = intervals[j][:, vis]
            keep = (med >= -4.8) & (med <= 0.35)
            med_plot = np.where(keep, med, np.nan)
            if j == 2:
                ax.fill_between(m_vis, np.maximum(lo, -4.8), np.minimum(hi, 0.35), color=BAND_95, lw=0, zorder=1)
            ax.plot(m_vis, med_plot, color=color, ls=ls, lw=1.22 if j == 2 else 0.92, zorder=2.5 + 0.1 * j)

        take = pred["obs_z"] == z_val
        plot_lf_obs_with_ul(
            ax, pred["obs_m"][take], pred["obs_phi"][take],
            pred["obs_sigma"][take], pred["obs_sigma"][take],
            log_y=False, ms=2.1, ul_dex=0.45, capsize=0.0, lw=0.52, mew=0.55,
        )
        ax.set(xlim=(-20.8, -12.35), ylim=(-4.8, 0.35), xticks=[-20, -16, -13], yticks=[-4, -2])
        ax.set_title(rf"$z={z_val:g}$", loc="left", fontsize=INSET_TITLE_SIZE, pad=3.0)
        format_box_axes(ax, top_ticks=True, right_ticks=True, tick_size=INSET_TICK_SIZE)
        ax.tick_params(labelbottom=(i >= 3), labelleft=(i % 3 == 0), pad=1.8)

    for ax in (lf_axes[0], lf_axes[3]):
        ax.set_ylabel(r"$\log_{10}\phi$", fontsize=INSET_LABEL_SIZE, labelpad=1.8)
    lf_axes[3].set_xlabel(r"$M_{\rm UV}$", fontsize=INSET_LABEL_SIZE, labelpad=2.0)
    first_pos = lf_axes[3].get_position()
    last_pos = lf_axes[4].get_position()
    lf_center = 0.5 * (first_pos.x0 + last_pos.x1)
    lf_axes[3].xaxis.get_label().set_x((lf_center - first_pos.x0) / first_pos.width)

    # Optical depth panel: widen x-axis to (0.020, 0.148) so LF-only 95% bar [0.0307, 0.1364] never clips
    tau_draws = np.asarray(pred["tau_samples"], dtype=float)
    assert tau_draws.shape == pred["locations"].shape[:2] and np.isfinite(tau_draws).all()
    q_low, q_med, q_high = np.quantile(tau_draws, [0.025, 0.5, 0.975], axis=1)
    assert q_low.min() > 0.020 and q_high.max() < 0.148
    planck_mean, planck_minus, planck_plus = pred["planck_tau"]
    tau_ax = obs_axes[-1]
    tau_ax.axvspan(planck_mean - planck_minus, planck_mean + planck_plus, color=PLANCK_BAND, lw=0, zorder=0.5)
    tau_ax.axvline(planck_mean, color=SLATE, lw=0.75, ls=":", zorder=1.0)
    for j, (color, ls, _, _, _) in enumerate(styles):
        y_row = 2 - j
        tau_ax.hlines(y_row, q_low[j], q_high[j], colors=color, linestyles=ls, lw=1.55, zorder=2.5)
        tau_ax.plot(q_med[j], y_row, "o", color=color, ms=3.2, zorder=3.0)
    tau_ax.set(xlim=(0.020, 0.148), ylim=(-0.45, 2.45), xticks=[0.04, 0.08, 0.12], yticks=[])
    tau_ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.2f}"))
    tau_ax.set_xlabel(r"$\tau$", fontsize=INSET_LABEL_SIZE, labelpad=2.0)
    tau_ax.set_title("Optical depth", loc="left", fontsize=INSET_TITLE_SIZE, pad=3.0)
    format_box_axes(tau_ax, top_ticks=True, right_ticks=True, tick_size=INSET_TICK_SIZE)
    tau_ax.tick_params(left=False, right=False, pad=1.8)

    # Neutral fraction inset below the LF/tau grid
    hist_box = grid[2:4, 4:].get_position(fig)
    hist_left = hist_box.x0 + 0.028
    hist_bottom = hist_box.y0 + 0.032
    hist_height = (hist_box.x1 - hist_left) * fig.get_figwidth() / (1.72 * fig.get_figheight())
    hist_gs = fig.add_gridspec(1, 1, left=hist_left, right=hist_box.x1, bottom=hist_bottom, top=hist_bottom + hist_height)
    hist_ax = fig.add_subplot(hist_gs[0, 0])
    z_hist = np.asarray(pred["z"], dtype=float)
    vis_z = (z_hist >= 5.0) & (z_hist <= 15.0)
    for j, (color, ls, _, _, _) in enumerate(styles):
        lo, med, hi = pred["hist"][j][:, vis_z]
        if j == 2:
            hist_ax.fill_between(z_hist[vis_z], lo, hi, color=BAND_95, lw=0, zorder=1)
        hist_ax.plot(z_hist[vis_z], med, color=color, ls=ls, lw=1.28 if j == 2 else 0.94, zorder=2.5 + 0.1 * j)
    hist_ax.plot(5.9, 0.06, marker="v", ms=3.6, mfc="white", mec=INK, mew=0.68, ls="none", zorder=5)
    hist_ax.set(xlim=(4.7, 15.3), ylim=(0.0, 1.04), xticks=[6, 9, 12, 15], yticks=[0.0, 0.5, 1.0])
    hist_ax.set_xlabel(r"$z$", fontsize=INSET_LABEL_SIZE, labelpad=2.0)
    hist_ax.set_title(r"Neutral fraction $x_{\rm HI}$", loc="left", fontsize=INSET_TITLE_SIZE, pad=3.0)
    hist_ax.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    hist_ax.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    format_box_axes(hist_ax, top_ticks=True, right_ticks=True, tick_size=INSET_TICK_SIZE)
    hist_ax.tick_params(pad=1.8)

    handles = [legend_line(name, c, ls=ls, lw=1.4) for c, ls, name, _, _ in styles]
    handles.extend([legend_band("68% CI (joint)", BAND_68, edge=NAVY), legend_band("95% CI (joint)", BAND_95, edge=NAVY)])
    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.50, 0.985),
        ncol=5,
        fontsize=LEGEND_SIZE,
        handlelength=1.8,
        columnspacing=1.1,
    )

    return export_prd_figure(fig, OUT_DIR, "prd_fig8_corner6")


def draw_fig6_flares() -> dict[str, str]:
    """Fig. 6 (single col 86 mm): Bright-end z=10 comparison against FLARES V."""
    with np.load(PRD_DIR / "predictions.npz") as f:
        j10 = int(np.flatnonzero(f["lf_z"] == 10)[0])
        mags = np.asarray(f["mags"], dtype=float)
        q_log = np.quantile(f["lf"][:, j10], [0.025, 0.16, 0.50, 0.84, 0.975], axis=0)

    if not np.all(np.diff(mags) > 0):
        raise ValueError("predictions.npz magnitude grid must increase")

    tbl = np.genfromtxt(PRD_DIR / "flares_uvlf.dat", names=True)
    keep = np.isfinite(tbl["log10phi_z10"])
    mag_f = 51.63 - 2.5 * tbl["log10LFUV"][keep]
    logphi_f = tbl["log10phi_z10"][keep] + np.log10(0.4)

    # Sanity assertion matching AUD-01
    for m_ref, exp_diff in ((-21.87, 1.1114), (-22.87, 0.7322)):
        ix = int(np.argmin(np.abs(mag_f - m_ref)))
        mod_val = float(interp_monotone(np.array([mag_f[ix]]), mags, q_log[2])[0])
        assert abs((mod_val - logphi_f[ix]) - exp_diff) < 0.01

    use = (mags >= mag_f.min() - 0.1) & (mags <= mag_f.max() + 0.1)
    fig, (top, bot) = plt.subplots(
        2, 1,
        figsize=(SINGLE_COL_MM * MM_TO_IN, 90.0 * MM_TO_IN),
        sharex=True,
        gridspec_kw={"height_ratios": [1.55, 1.0]},
    )
    fig.subplots_adjust(left=0.23, right=0.965, top=0.835, bottom=0.13, hspace=0.24)

    for ax in (top, bot):
        ax.axvspan(-23.35, -20.0, color=EXTRAP_TINT, lw=0, zorder=0.2)
        ax.axvline(-20.0, color=SLATE, ls=":", lw=0.8, zorder=1.0)

    top.fill_between(mags[use], 10.0 ** q_log[0][use], 10.0 ** q_log[4][use], color=BAND_95, lw=0, zorder=1)
    top.fill_between(mags[use], 10.0 ** q_log[1][use], 10.0 ** q_log[3][use], color=BAND_68, lw=0, zorder=1.5)
    top.plot(mags[use], 10.0 ** q_log[2][use], color=NAVY, lw=1.4, zorder=2.5)
    top.plot(mag_f, 10.0 ** logphi_f, "o", mfc="white", mec=AMBER, mew=1.05, ms=4.0, zorder=4)
    top.set_yscale("log")
    top.set(ylim=(1.0e-8, 4.5e-3), yticks=[1e-7, 1e-5, 1e-3])
    top.set_ylabel(r"$\phi\ (\mathrm{cMpc}^{-3}\,\mathrm{mag}^{-1})$", labelpad=4)
    top.text(-23.1, 2.2e-3, "Extrapolated", fontsize=INSET_TICK_SIZE, color=SLATE, ha="left", va="top")
    top.text(-19.65, 1.8e-8, "Fitted", fontsize=INSET_TICK_SIZE, color=SLATE, ha="left", va="bottom")
    panel_header(top, "a", r"$z=10$")
    format_box_axes(top, minor_y=False)
    top.yaxis.set_minor_locator(FixedLocator([1e-8, 1e-6, 1e-4, 1e-2]))
    top.yaxis.set_minor_formatter(NullFormatter())
    top.tick_params(axis="y", which="minor", direction="in", left=True, right=True, length=1.8, width=0.5)

    bot.fill_between(mags[use], q_log[0][use] - q_log[2][use], q_log[4][use] - q_log[2][use], color=BAND_95, lw=0, zorder=1)
    bot.fill_between(mags[use], q_log[1][use] - q_log[2][use], q_log[3][use] - q_log[2][use], color=BAND_68, lw=0, zorder=1.5)
    bot.axhline(0.0, color=NAVY, lw=1.0, zorder=2.5)
    valid = (mag_f >= mags[0]) & (mag_f <= mags[-1])
    diff_f = logphi_f[valid] - interp_monotone(mag_f[valid], mags, q_log[2])
    bot.plot(mag_f[valid], diff_f, "o", mfc="white", mec=AMBER, mew=1.05, ms=4.0, zorder=4)
    bot.set(xlim=(-23.35, -17.45), ylim=(-1.36, 0.62), xticks=[-23, -22, -21, -20, -19, -18], yticks=[-1.0, -0.5, 0.0, 0.5])
    bot.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    bot.set_xlabel(r"$M_{\rm UV}$", labelpad=3)
    bot.set_ylabel(r"$\Delta\log_{10}\phi$", labelpad=4)
    panel_header(bot, "b")
    format_box_axes(bot)
    fig.align_ylabels([top, bot])

    fig.legend(
        handles=[
            legend_line("Median", NAVY, lw=1.4),
            legend_band("68%", BAND_68),
            legend_band("95%", BAND_95),
            Line2D([], [], ls="", marker="o", mfc="white", mec=AMBER, mew=1.05, ms=4.0, label="FLARES V"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.56, 0.98),
        ncol=4,
        fontsize=LEGEND_SIZE - 0.3,
        handlelength=1.4,
        columnspacing=0.9,
        handletextpad=0.45,
    )
    return export_prd_figure(fig, OUT_DIR, "prd_fig5_flares")


def draw_fig7_emissivity() -> dict[str, str]:
    """Fig. 7 (single col 86 mm): Escaped ionizing emissivity from selected galaxies."""
    with np.load(PRD_DIR / "predictions.npz") as f:
        z = np.asarray(f["lf_z"], dtype=float)
        em = np.asarray(f["emissivity"], dtype=float)
    if not np.all(em > 0):
        raise ValueError("Emissivity values must be strictly positive")
    q = np.quantile(np.log10(em), [0.025, 0.16, 0.50, 0.84, 0.975], axis=0)

    fig, ax = plt.subplots(figsize=(SINGLE_COL_MM * MM_TO_IN, 64.0 * MM_TO_IN))
    fig.subplots_adjust(left=0.20, right=0.965, top=0.81, bottom=0.195)
    ax.grid(axis="y", color=GRID_FAINT, lw=0.6, zorder=0)
    ax.fill_between(z, q[0], q[4], color=BAND_95, lw=0, zorder=1)
    ax.fill_between(z, q[1], q[3], color=BAND_68, lw=0, zorder=1.5)
    ax.plot(z, q[2], color=NAVY, marker="o", ms=3.8, mfc=NAVY, mec="white", mew=0.6, lw=1.45, zorder=3)
    ax.set(xlim=(5.82, 10.18), ylim=(48.85, 51.72), xticks=[6, 7, 8, 9, 10], yticks=[49, 50, 51])
    ax.set_xlabel("Redshift", labelpad=3)
    ax.set_ylabel(r"$\log_{10}[\dot{n}_{\rm ion}\ (\mathrm{s}^{-1}\,\mathrm{cMpc}^{-3})]$", labelpad=4)
    ax.text(9.98, 51.45, r"$-20 \leq M_{\rm UV} \leq -13$", fontsize=INSET_TICK_SIZE, color=SLATE, ha="right", va="top")
    format_box_axes(ax)

    fig.legend(
        handles=[
            legend_line("Median", NAVY, lw=1.45),
            legend_band("68% CI", BAND_68),
            legend_band("95% CI", BAND_95),
        ],
        loc="upper center",
        bbox_to_anchor=(0.56, 0.98),
        ncol=3,
        fontsize=LEGEND_SIZE,
        handlelength=1.8,
        columnspacing=1.2,
    )
    return export_prd_figure(fig, OUT_DIR, "prd_fig7_emissivity")


def draw_figA1_evolution() -> dict[str, str]:
    """Appendix Fig. A1 (150 mm): Paired x_HI and 21-cm PS redshift evolution across 4 ICs."""
    with np.load(PRD_DIR / "ps_validation_case.npz") as f:
        z = np.asarray(f["z"], dtype=float)
        k = np.asarray(f["ps_k"], dtype=float)
        ps = np.asarray(f["ps_full"], dtype=float)
        xhi = np.asarray(f["global_xHI"], dtype=float)
    if not np.all(np.diff(k) > 0):
        raise ValueError("Wavenumber grid ps_k must be strictly increasing")

    fig, (top, bot) = plt.subplots(
        2, 1,
        figsize=(APPENDIX_COL_MM * MM_TO_IN, 90.0 * MM_TO_IN),
        sharex=True,
        gridspec_kw={"height_ratios": [1.0, 1.85]},
    )
    fig.subplots_adjust(left=0.12, right=0.975, top=0.84, bottom=0.135, hspace=0.28)

    top.fill_between(z, xhi.min(0), xhi.max(0), color=BAND_95, lw=0, zorder=1)
    top.plot(z, xhi.mean(0), color=NAVY, lw=1.55, zorder=2.5)
    top.set(ylim=(0.76, 1.015), yticks=[0.8, 0.9, 1.0])
    top.set_ylabel(r"$x_{\rm HI}$", labelpad=8)
    top.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    panel_header(top, "a", "Neutral fraction")
    format_box_axes(top)

    handles = []
    for t, c, ls in zip((0.1, 0.3, 1.0), (SLATE, AMBER, NAVY), ("--", "-.", "-")):
        p = np.array([[interp_monotone(np.array([t]), k, row)[0] for row in ic] for ic in ps])
        bot.fill_between(z, p.min(0), p.max(0), color=c, alpha=0.16, lw=0, zorder=1)
        mean = p.mean(0)
        bot.plot(z, mean, color=c, ls=ls, lw=1.4, zorder=2.5)
        pk = int(np.argmax(mean))
        bot.plot(z[pk], mean[pk], "o", mfc=c, mec="white", mew=0.6, ms=3.8, zorder=4)
        handles.append(legend_line(rf"$k={t:g}\ \mathrm{{Mpc}}^{{-1}}$", c, ls=ls, lw=1.4))
    handles.append(legend_band("4-IC range", BAND_95, edge=SPINE))

    bot.set(xlim=(4.7, 35.3), ylim=(0.0, 25.0), xticks=np.arange(5, 36, 5), yticks=[0, 5, 10, 15, 20, 25])
    bot.set_xlabel("Redshift", labelpad=3)
    bot.set_ylabel(r"$\Delta^2_{21}\ (\mathrm{mK}^2)$", labelpad=8)
    panel_header(bot, "b", "21-cm power")
    format_box_axes(bot)
    fig.align_ylabels([top, bot])

    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.55, 0.985),
        ncol=4,
        fontsize=LEGEND_SIZE,
        handlelength=2.0,
        columnspacing=1.25,
    )
    return export_prd_figure(fig, OUT_DIR, "prd_fig3_evolution")


def draw_figA2_ic() -> dict[str, str]:
    """Appendix Fig. A2 (150 mm): Full-box 21-cm PS variation across 4 IC realizations."""
    with np.load(PRD_DIR / "ps_validation_case.npz") as f:
        redshifts = (7, 8, 10)
        ix = np.searchsorted(f["z"], redshifts)
        k = np.asarray(f["ps_k"], dtype=float)
        ps = np.asarray(f["ps_full"], dtype=float)[:, ix]
    if not np.all(k > 0):
        raise ValueError("Wavenumber ps_k must be strictly positive")
    mean = ps.mean(axis=0)

    fig, axes = plt.subplots(
        2, 3,
        figsize=(APPENDIX_COL_MM * MM_TO_IN, 92.0 * MM_TO_IN),
        sharex=True,
        sharey="row",
        gridspec_kw={"height_ratios": [1.65, 1.0]},
    )
    fig.subplots_adjust(left=0.115, right=0.978, top=0.84, bottom=0.135, wspace=0.16, hspace=0.25)

    for i, z_val in enumerate(redshifts):
        top, bot = axes[:, i]
        bot.axhline(10.0, color=GRID_FAINT, lw=0.7, ls=":", zorder=0.5)
        bot.axhline(-10.0, color=GRID_FAINT, lw=0.7, ls=":", zorder=0.5)
        for y, ls in zip(ps[:, i], ("-", "--", "-.", ":")):
            top.plot(k, y, color=SLATE, alpha=0.78, ls=ls, lw=0.88, zorder=2)
            bot.plot(k, 100.0 * (y / mean[i] - 1.0), color=SLATE, alpha=0.78, ls=ls, lw=0.88, zorder=2)
        top.plot(k, mean[i], color=NAVY, lw=1.6, zorder=3.5)
        bot.axhline(0.0, color=NAVY, lw=1.0, zorder=3.5)

        top.set(ylim=(4.0, 32.0), yticks=[5, 15, 25])
        bot.set(ylim=(-14.0, 14.0), yticks=[-10, 0, 10])
        bot.set_xscale("log")
        bot.set_xlim(0.095, 1.06)
        bot.xaxis.set_major_locator(FixedLocator([0.1, 0.2, 0.5, 1.0]))
        bot.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        panel_header(top, "abc"[i], rf"$z={z_val}$")
        panel_header(bot, "def"[i])
        format_box_axes(top, minor_x=True)
        format_box_axes(bot, minor_x=True)

    axes[0, 0].set_ylabel(r"$\Delta^2_{21}\ (\mathrm{mK}^2)$", labelpad=5)
    axes[1, 0].set_ylabel("From mean (%)", labelpad=5)
    fig.align_ylabels(axes[:, 0])
    fig.supxlabel(r"$k\ (\mathrm{Mpc}^{-1})$", y=0.025, fontsize=LABEL_SIZE, fontweight="normal")

    fig.legend(
        handles=[
            legend_line("Individual ICs (4)", SLATE, ls="--", lw=1.0),
            legend_line("IC arithmetic mean", NAVY, lw=1.6),
        ],
        loc="upper center",
        bbox_to_anchor=(0.55, 0.985),
        ncol=2,
        fontsize=LEGEND_SIZE,
        handlelength=2.2,
        columnspacing=1.5,
    )
    return export_prd_figure(fig, OUT_DIR, "prd_fig6_ic")


def build_contact_sheet(rendered: list[tuple[str, str]]) -> Path:
    """Assemble a crisp 3x3 overview PNG of all 9 redrawn figures for side-by-side browsing."""
    cell_w, cell_h = 980, 920
    pad_x, pad_y, head_h = 30, 30, 52
    sheet = Image.new("RGB", (3 * cell_w + 4 * pad_x, 3 * cell_h + 4 * pad_y), "white")
    draw = ImageDraw.Draw(sheet)

    for idx, (label, stem) in enumerate(rendered):
        r, c = divmod(idx, 3)
        x0 = pad_x + c * (cell_w + pad_x)
        y0 = pad_y + r * (cell_h + pad_y)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], outline="#d5dbe0", width=2)
        draw.text((x0 + 18, y0 + 16), label, fill="#164c78")
        with Image.open(OUT_DIR / f"{stem}.png") as im:
            im_rgb = im.convert("RGB")
            im_rgb.thumbnail((cell_w - 28, cell_h - head_h - 18), Image.Resampling.LANCZOS)
            ix = x0 + (cell_w - im_rgb.width) // 2
            iy = y0 + head_h + (cell_h - head_h - im_rgb.height) // 2
            sheet.paste(im_rgb, (ix, iy))

    out_path = OUT_DIR / "prd_redrawn_overview.png"
    sheet.save(out_path, dpi=(300, 300))
    return out_path


def main() -> None:
    apply_prd_style()
    jobs = (
        ("FIG. 1  UV LFs (fixed spectra)", "prd_fig1_lf", draw_fig1_lf),
        ("FIG. 2  SFRD & BT/PL ratio", "prd_fig2_sfrd", draw_fig2_sfrd),
        ("FIG. 3  8D Joint Posterior (68% + 95%)", "prd_fig4a_corner8", draw_fig3_corner8),
        ("FIG. 4  x_HI & Posterior UV LFs", "prd_fig4b_observables", draw_fig4_observables),
        ("FIG. 5  6D Comparison (direct 100k LF+tau)", "prd_fig8_corner6", draw_fig5_corner6),
        ("FIG. 6  FLARES V Bright-End z=10", "prd_fig5_flares", draw_fig6_flares),
        ("FIG. 7  Escaped Ionizing Emissivity", "prd_fig7_emissivity", draw_fig7_emissivity),
        ("FIG. A1 Full-Box x_HI & PS Evolution", "prd_fig3_evolution", draw_figA1_evolution),
        ("FIG. A2 Full-Box PS IC Variation", "prd_fig6_ic", draw_figA2_ic),
    )
    summary = {}
    for label, stem, fn in jobs:
        res = fn()
        summary[stem] = res
        print(f"{stem}: alignment={res['alignment']} bbox={res['bbox']}")
    overview = build_contact_sheet([(label, stem) for label, stem, _ in jobs])
    print(f"Overview written: {overview}")


if __name__ == "__main__":
    main()
