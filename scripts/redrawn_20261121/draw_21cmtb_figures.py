"""Draw two new Track A PRD figures integrating 21cmTB LF compensation & 55-run 21-cm atlas.

Outputs into OUT_DIR (for QA audit via qa_audit_all.py) and relies only on read-only
local JSON assets in 21cm-cosmic-dawn-atlas/web_data/lf_main_comparison and 21cm-reionization-3d/atlas-data.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, StrMethodFormatter
import numpy as np

from style_prd import (
    AMBER,
    BAND_68,
    BAND_95,
    COMPACT_TICK_SIZE,
    DOUBLE_COL_MM,
    INK,
    INSET_LABEL_SIZE,
    MM_TO_IN,
    NAVY,
    SLATE,
    SPINE,
    TEAL_SLATE,
    apply_prd_style,
    export_prd_figure,
    format_box_axes,
    legend_line,
    panel_header,
)

OUT_DIR = Path(__file__).resolve().parent


def _find_workspace_root(start: Path) -> Path:
    """Locate parent workspace containing 21cm-cosmic-dawn-atlas/ and 21cm-reionization-3d/."""
    for cand in (start, *start.parents):
        if (cand / "21cm-cosmic-dawn-atlas" / "web_data").is_dir() and (cand / "21cm-reionization-3d" / "atlas-data").is_dir():
            return cand
    raise FileNotFoundError(f"Cannot locate 21cm-cosmic-dawn-atlas & 21cm-reionization-3d workspace root from {start}")


ROOT = _find_workspace_root(OUT_DIR)
LF_DIR = ROOT / "21cm-cosmic-dawn-atlas" / "web_data" / "lf_main_comparison"
ATLAS_DIR = ROOT / "21cm-reionization-3d" / "atlas-data"

KP_COLOR_MAP = {
    1.0: AMBER,
    3.0: "#9c4783",
    10.0: NAVY,
    20.0: TEAL_SLATE,
    30.0: SLATE,
}
KP_MARKER_MAP = {
    1.0: "s",
    3.0: "^",
    10.0: "D",
    20.0: "o",
    30.0: "v",
}


def _edges_from_idx(n: int) -> np.ndarray:
    """Unit cell edges for evenly spaced categorical heatmap axes."""
    return np.arange(n + 1, dtype=float) - 0.5


def draw_fig_lf_compensation() -> dict[str, str]:
    """5x5 (kp, ms) LF-only galaxy compensation & halo-mass-to-UV magnitude shifts."""
    lf_idx = json.loads((LF_DIR / "index.json").read_text())
    pl_base = lf_idx["pl_baseline"]
    pl_logl = float(pl_base["best_log_LF"])
    pl_astro = pl_base["best_astro"]
    pl_eta = float(pl_astro["F_STAR10"]) - float(np.log10(pl_astro["t_STAR"]))

    kp_vals = [float(x) for x in lf_idx["grid"]["kp_h_Mpc"]]
    ms_vals = [float(x) for x in lf_idx["grid"]["ms"]]
    kp_pos = {v: i for i, v in enumerate(kp_vals)}
    ms_pos = {v: j for j, v in enumerate(ms_vals)}

    d_eta = np.empty((len(ms_vals), len(kp_vals)), dtype=float)
    alpha_grid = np.empty_like(d_eta)
    dlogl_grid = np.empty_like(d_eta)
    dm_uv = np.empty_like(d_eta)

    for m in lf_idx["models"]:
        kp = float(m["KP_h_Mpc"])
        ms = float(m["MS"])
        i, j = kp_pos[kp], ms_pos[ms]
        ba = m["best_astro"]
        eta = float(ba["F_STAR10"]) - float(np.log10(ba["t_STAR"]))
        d_eta[j, i] = eta - pl_eta
        alpha_grid[j, i] = float(ba["ALPHA_STAR"])
        dlogl_grid[j, i] = float(m["best_log_LF"]) - pl_logl

        kp_tok = f"{kp:g}"
        ms_tok = f"{ms:g}"
        corner = json.loads((LF_DIR / f"lf_corner_kp{kp_tok}_ms{ms_tok}.json").read_text())
        bpl_m10 = float(corner["halo_mass_markers"]["BPL"]["muv_by_redshift"]["10.0"])
        pl_m10 = float(corner["halo_mass_markers"]["PL"]["muv_by_redshift"]["10.0"])
        dm_uv[j, i] = bpl_m10 - pl_m10

    fig = plt.figure(figsize=(DOUBLE_COL_MM * MM_TO_IN, 78.0 * MM_TO_IN))
    gs_a = fig.add_gridspec(1, 1, left=0.072, right=0.415, bottom=0.165, top=0.805)
    gs_b = fig.add_gridspec(1, 1, left=0.585, right=0.978, bottom=0.165, top=0.805)
    ax_a = fig.add_subplot(gs_a[0, 0])
    ax_b = fig.add_subplot(gs_b[0, 0])
    cbar_ax = fig.add_axes([0.427, 0.165, 0.015, 0.640])

    # Panel (a): 5x5 heatmap of Delta eta_* with exact alpha_* annotated underneath
    cmap = LinearSegmentedColormap.from_list(
        "prd_eta_comp",
        [
            (0.00, "#10395c"),
            (0.30, "#2b6491"),
            (0.62, "#6c9ac0"),
            (0.86, BAND_95),
            (1.00, "#f5f7f9"),
        ],
    )
    vmin, vmax = -2.10, 0.05
    xe = _edges_from_idx(len(kp_vals))
    ye = _edges_from_idx(len(ms_vals))
    pcm = ax_a.pcolormesh(
        xe,
        ye,
        np.clip(d_eta, vmin, vmax),
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        shading="flat",
        edgecolors="#ffffff",
        linewidth=0.65,
        zorder=1,
    )

    for j in range(len(ms_vals)):
        for i in range(len(kp_vals)):
            val = d_eta[j, i]
            norm_v = (np.clip(val, vmin, vmax) - vmin) / (vmax - vmin)
            txt_col = "white" if norm_v < 0.48 else INK
            ax_a.text(
                i,
                j,
                f"{val:+.2f}\n({alpha_grid[j, i]:.2f})",
                ha="center",
                va="center",
                fontsize=6.5,
                linespacing=1.12,
                color=txt_col,
                zorder=4,
            )

    # Stepped amber contour separating the 6 excluded cells (dlogl <= -2) from 19 viable cells
    # Excluded in (i, j): i=0 has j=1..4; i=1 has j=3..4 -> stepped edge:
    # (-0.5, 0.5) -> (0.5, 0.5) -> (0.5, 2.5) -> (1.5, 2.5) -> (1.5, 4.5) -> (-0.5, 4.5) -> (-0.5, 0.5)
    bx = [-0.49, 0.50, 0.50, 1.50, 1.50, -0.49, -0.49]
    by = [0.50, 0.50, 2.50, 2.50, 4.49, 4.49, 0.50]
    ax_a.plot(bx, by, color=AMBER, lw=1.65, ls="-", zorder=5)

    ax_a.set(
        xlim=(-0.5, len(kp_vals) - 0.5),
        ylim=(-0.5, len(ms_vals) - 0.5),
        xticks=np.arange(len(kp_vals)),
        xticklabels=[f"{v:g}" for v in kp_vals],
        yticks=np.arange(len(ms_vals)),
        yticklabels=[f"{v:g}" for v in ms_vals],
    )
    ax_a.set_xlabel(r"$k_p\ (h\,\mathrm{Mpc}^{-1})$", labelpad=3)
    ax_a.set_ylabel(r"$m_s$", labelpad=3)
    panel_header(ax_a, "a", r"Refitted $\Delta\eta_\star$ and ($\alpha_\star$)")
    format_box_axes(ax_a, top_ticks=False, right_ticks=False, minor_x=False, minor_y=False)

    cbar = fig.colorbar(pcm, cax=cbar_ax, ticks=[-2.0, -1.5, -1.0, -0.5, 0.0])
    cbar.outline.set_edgecolor(SPINE)
    cbar.outline.set_linewidth(0.58)
    cbar.ax.tick_params(labelsize=COMPACT_TICK_SIZE, length=2.0, width=0.55, color=INK, pad=2.0)
    cbar.set_label(r"$\Delta\eta_\star\ (\mathrm{BT}-\mathrm{PL})$", fontsize=INSET_LABEL_SIZE, labelpad=3.0)

    # Panel (b): Halo-mass-to-UV magnitude dimming at M_h = 1e10 Msun, z = 10
    ax_b.axhline(0.0, color=SLATE, ls="--", lw=0.95, zorder=1.8)
    ms_arr = np.asarray(ms_vals, dtype=float)
    # Slight deterministic y-offset only? No — keep exact values so scientific honesty is preserved;
    # 20 and 30 sit near 0, distinguish with open/small markers and dashes.
    line_styles = {1.0: "-", 3.0: "-", 10.0: "-", 20.0: "-.", 30.0: ":"}
    for i, kp in enumerate(kp_vals):
        col = KP_COLOR_MAP[kp]
        mk = KP_MARKER_MAP[kp]
        y_vals = dm_uv[:, i]
        viable = dlogl_grid[:, i] > -2.0
        ax_b.plot(ms_arr, y_vals, color=col, ls=line_styles[kp], lw=1.25, zorder=3.0 + 0.05 * i)
        if np.any(viable):
            ax_b.plot(
                ms_arr[viable], y_vals[viable],
                ls="none", marker=mk, ms=4.5 if kp < 20 else 3.8,
                mfc=col, mec="white", mew=0.65, zorder=4.2 + 0.05 * i,
            )
        if np.any(~viable):
            ax_b.plot(
                ms_arr[~viable], y_vals[~viable],
                ls="none", marker=mk, ms=4.6,
                mfc="white", mec=col, mew=1.10, zorder=4.4 + 0.05 * i,
            )

    ax_b.set(
        xlim=(1.32, 4.18),
        ylim=(-0.45, 5.65),
        xticks=ms_vals,
        xticklabels=[f"{v:g}" for v in ms_vals],
        yticks=[0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
    )
    ax_b.set_xlabel(r"$m_s$", labelpad=3)
    ax_b.set_ylabel(r"$\Delta M_{\rm UV}(10^{10}\,M_\odot,\,z=10)\ (\mathrm{mag})$", labelpad=3)
    panel_header(ax_b, "b", "Host-halo UV dimming")
    format_box_axes(ax_b, top_ticks=True, right_ticks=True, minor_x=False, minor_y=True)

    # Panel (a) legend above Panel a
    fig.legend(
        handles=[
            Patch(facecolor="white", edgecolor=AMBER, lw=1.45, label=r"Excluded ($\Delta\ln\mathcal{L}_{\rm LF}\leq-2$, 6/25)"),
            legend_line(r"PL best fit: $\eta_\star=-0.93,\,\alpha_\star=0.55$", SLATE, ls="--", lw=1.0),
        ],
        loc="upper center",
        bbox_to_anchor=(0.245, 0.992),
        ncol=1,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.45,
        handletextpad=0.45,
        labelspacing=0.22,
    )

    # Panel (b) legend above Panel b
    leg_b = [
        legend_line(rf"$k_p={kp:g}$", KP_COLOR_MAP[kp], ls=line_styles[kp], lw=1.25,
                    marker=KP_MARKER_MAP[kp], mfc=KP_COLOR_MAP[kp], mec="white", mew=0.5)
        for kp in kp_vals
    ]
    leg_b.append(Line2D([], [], ls="none", marker="o", ms=4.2, mfc="white", mec=INK, mew=1.0, label="Excluded"))
    fig.legend(
        handles=leg_b,
        loc="upper center",
        bbox_to_anchor=(0.782, 0.992),
        ncol=3,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.35,
        columnspacing=0.90,
        handletextpad=0.35,
        labelspacing=0.22,
    )

    return export_prd_figure(
        fig,
        OUT_DIR,
        "prd_fig_lf_comp",
        alignment_kwargs={
            "axes": [ax_a, ax_b],
            "panel_ids": {ax_a: "a", ax_b: "b"},
            "row_groups": [["a", "b"]],
            "exclude_axes": [cbar_ax],
        },
    )


def _decode_lightcone(run_json: dict) -> tuple[np.ndarray, np.ndarray]:
    """Decode int16 quantized 256x900 lightcone slice in mK and return (arr_mk, z_axis)."""
    lc = run_json["lightcone"]
    raw = base64.b64decode(lc["brightness_i16_le_base64"])
    arr = np.frombuffer(raw, dtype="<i2").reshape(lc["shape"]).astype(float) * float(lc["quantization_mk"])
    z_lc = np.asarray(lc["redshift"], dtype=float)
    return arr, z_lc


def draw_fig_21cm_atlas() -> dict[str, str]:
    """2x2 PRD figure from 55-run (768^3/256^3, 250 Mpc) 21-cm cosmic-dawn atlas."""
    aidx = json.loads((ATLAS_DIR / "index.json").read_text())

    runs: dict[str, dict] = {}
    for item in aidx["inventory"]:
        rid = item["run_id"]
        runs[rid] = json.loads((ATLAS_DIR / "runs" / f"{rid}.json").read_text())
        runs[rid]["_role"] = item["role"]

    pl_refs: dict[str, dict] = {}
    for pitem in aidx["pl_inventory"]:
        pid = pitem["pl_id"]
        pl_refs[pid] = json.loads((ATLAS_DIR / "pl" / f"{pid}.json").read_text())

    fig = plt.figure(figsize=(DOUBLE_COL_MM * MM_TO_IN, 132.0 * MM_TO_IN))
    gs_a = fig.add_gridspec(1, 1, left=0.082, right=0.440, bottom=0.555, top=0.865)
    gs_b = fig.add_gridspec(1, 1, left=0.542, right=0.900, bottom=0.555, top=0.865)
    gs_c = fig.add_gridspec(1, 1, left=0.082, right=0.440, bottom=0.095, top=0.405)
    gs_d = fig.add_gridspec(1, 1, left=0.542, right=0.900, bottom=0.095, top=0.405)

    ax_a = fig.add_subplot(gs_a[0, 0])
    ax_b = fig.add_subplot(gs_b[0, 0])
    ax_c = fig.add_subplot(gs_c[0, 0])
    ax_d = fig.add_subplot(gs_d[0, 0])
    cbar_ax = fig.add_axes([0.912, 0.095, 0.014, 0.310])

    # Panel (a): Global delta T_b(z) comparing matched PL with key BT (kp, ms) spectra
    base_run = runs["run_380acb7f3e11"]
    pl_base = pl_refs[base_run["pl_reference"]["pl_id"]]
    z_pl = np.asarray(pl_base["global"]["redshift"], dtype=float)
    tb_pl = np.asarray(pl_base["global"]["brightness_mk"], dtype=float)

    ax_a.axhline(0.0, color="#c3cbd3", ls=":", lw=0.85, zorder=1)
    curve_specs = [
        ("Matched PL", z_pl, tb_pl, INK, "--", 1.35),
        ("BT (10, 2.5)", np.asarray(runs["run_736b0bfde6c2"]["global"]["redshift"]),
         np.asarray(runs["run_736b0bfde6c2"]["global"]["brightness_mk"]), TEAL_SLATE, "-", 1.25),
        ("BT (10, 3.25)", np.asarray(runs["run_ce474e5c5075"]["global"]["redshift"]),
         np.asarray(runs["run_ce474e5c5075"]["global"]["brightness_mk"]), "#267a6e", "-.", 1.25),
        ("BT (10, 4.0)", np.asarray(runs["run_95b6837f6d31"]["global"]["redshift"]),
         np.asarray(runs["run_95b6837f6d31"]["global"]["brightness_mk"]), NAVY, "-", 1.45),
        ("BT (3, 2.0)", np.asarray(runs["run_3c8b696679a6"]["global"]["redshift"]),
         np.asarray(runs["run_3c8b696679a6"]["global"]["brightness_mk"]), "#9c4783", "-", 1.25),
        ("BT (1, 1.5)", np.asarray(base_run["global"]["redshift"]),
         np.asarray(base_run["global"]["brightness_mk"]), AMBER, "-", 1.30),
    ]
    for idx_c, (lbl, zc, tbc, col, ls, lw) in enumerate(curve_specs):
        ax_a.plot(zc, tbc, color=col, ls=ls, lw=lw, zorder=2.5 + 0.1 * idx_c)

    ax_a.set(
        xlim=(6.0, 35.0),
        ylim=(-128.0, 36.0),
        xticks=[6, 10, 15, 20, 25, 30, 35],
        yticks=[-120, -90, -60, -30, 0, 30],
    )
    ax_a.set_xlabel(r"Redshift $z$", labelpad=3)
    ax_a.set_ylabel(r"$\overline{\delta T_b}\ (\mathrm{mK})$", labelpad=3)
    panel_header(ax_a, "a", "Global 21-cm history vs. PL")
    format_box_axes(ax_a, top_ticks=True, right_ticks=True, minor_x=False, minor_y=False)

    # Panel (b): Cosmic-dawn trough plane (z_trough, Tb_trough)
    # 1. Plot PL reference
    ax_b.plot(
        pl_base["summary"]["trough_redshift"],
        pl_base["summary"]["trough_brightness_mk"],
        marker="*", ms=7.2, mfc="white", mec=INK, mew=1.0, ls="none", zorder=6.0,
    )

    # 2. Plot non-saturated (kp, ms) grid tracks (z_trough > 6.5) connected by kp
    by_kp: dict[float, list[tuple[float, float, float]]] = {}
    for r in runs.values():
        rk = r["_role"]["kind"]
        if rk in ("baseline", "kp_ms_grid"):
            zt = float(r["summary"]["trough_redshift"])
            tbt = float(r["summary"]["trough_brightness_mk"])
            if zt <= 6.5:
                continue  # skip premature instantaneous reionization runs
            kp = float(r["parameters"]["KP_h_Mpc"])
            ms = float(r["parameters"]["MS"])
            by_kp.setdefault(kp, []).append((ms, zt, tbt))

    for kp, pts in sorted(by_kp.items()):
        pts.sort(key=lambda t: t[0])
        col = KP_COLOR_MAP[kp]
        mk = KP_MARKER_MAP[kp]
        ax_b.plot([p[1] for p in pts], [p[2] for p in pts], color=col, lw=1.10, ls="-", zorder=3.5)
        ax_b.plot(
            [p[1] for p in pts], [p[2] for p in pts],
            ls="none", marker=mk, ms=3.8, mfc=col, mec="white", mew=0.5, zorder=4.2,
        )

    # 3. Plot 31 astrophysical OAT sweeps grouped into 3 physical families around baseline (1, 1.5)
    fam_styles = {
        "Escape (f_esc10, a_esc)": ({"F_ESC10", "ALPHA_ESC"}, "#267a6e", "P"),
        "X-ray (L_X, E_0)": ({"L_X", "NU_X_THRESH"}, "#c0392b", "^"),
        "SF (f_*, M_t, a_*, t_*)": ({"F_STAR10", "M_TURN", "ALPHA_STAR", "t_STAR"}, "#7a8691", "o"),
    }
    bx0 = float(base_run["summary"]["trough_redshift"])
    by0 = float(base_run["summary"]["trough_brightness_mk"])
    for fname, (pset, fcol, fmk) in fam_styles.items():
        fx, fy = [], []
        for r in runs.values():
            if r["_role"]["kind"] == "astro_oat" and r["_role"]["parameter"] in pset:
                zt = float(r["summary"]["trough_redshift"])
                tbt = float(r["summary"]["trough_brightness_mk"])
                fx.append(zt)
                fy.append(tbt)
                ax_b.plot([bx0, zt], [by0, tbt], color=fcol, lw=0.65, alpha=0.50, ls=":", zorder=2.2)
        ax_b.plot(
            fx, fy, ls="none", marker=fmk, ms=3.5,
            mfc="white", mec=fcol, mew=0.90, zorder=3.8,
        )

    # Highlight baseline (1, 1.5) prominently
    ax_b.plot(bx0, by0, marker="s", ms=5.0, mfc=AMBER, mec="white", mew=0.75, ls="none", zorder=5.5)

    ax_b.set(
        xlim=(9.0, 36.2),
        ylim=(-188.0, -10.0),
        xticks=[10, 15, 20, 25, 30, 35],
        yticks=[-180, -150, -120, -90, -60, -30],
    )
    ax_b.set_xlabel(r"Trough redshift $z_{\rm trough}$", labelpad=3)
    ax_b.set_ylabel(r"$\overline{\delta T_b}(z_{\rm trough})\ (\mathrm{mK})$", labelpad=3)
    panel_header(ax_b, "b", "55-run cosmic-dawn trough plane")
    format_box_axes(ax_b, top_ticks=True, right_ticks=True, minor_x=False, minor_y=False)

    # Panels (c) and (d): Continuous 256 x 900 matched-seed lightcone slices (BT(30,1.5) vs BT(10,4.0))
    arr_c, z_lc_c = _decode_lightcone(runs["run_e223569fee87"])
    arr_d, z_lc_d = _decode_lightcone(runs["run_95b6837f6d31"])
    norm_lc = TwoSlopeNorm(vmin=-135.0, vcenter=0.0, vmax=30.0)
    tick_zs = [30, 20, 15, 10, 8, 6]
    tick_cols = [int(np.argmin(np.abs(z_lc_c - zt))) for zt in tick_zs]

    for ax, arr, letter, title in (
        (ax_c, arr_c, "c", r"BT (30, 1.5) [near-PL, $\tau=0.052$]"),
        (ax_d, arr_d, "d", r"BT (10, 4.0) [$\ln\mathcal{L}_{\rm LF}\approx\mathrm{PL}$, $\tau=0.149$]"),
    ):
        im = ax.imshow(
            arr,
            origin="lower",
            aspect="auto",
            cmap="RdBu_r",
            norm=norm_lc,
            extent=(0, arr.shape[1] - 1, 0, 250.0),
            interpolation="nearest",
            rasterized=True,
        )
        ax.set(
            xlim=(0, arr.shape[1] - 1),
            ylim=(0, 250.0),
            xticks=tick_cols,
            xticklabels=[str(z) for z in tick_zs],
            yticks=[0, 50, 100, 150, 200, 250],
        )
        ax.set_xlabel(r"Lightcone redshift $z$", labelpad=3)
        panel_header(ax, letter, title, title_size=7.4)
        format_box_axes(ax, top_ticks=False, right_ticks=False, minor_x=False, minor_y=False)

    ax_c.set_ylabel(r"Transverse $y\ (\mathrm{cMpc})$", labelpad=3)
    ax_d.set_yticklabels([])

    cbar = fig.colorbar(im, cax=cbar_ax, extend="both", ticks=[-120, -80, -40, 0, 25])
    cbar.outline.set_edgecolor(SPINE)
    cbar.outline.set_linewidth(0.58)
    cbar.ax.tick_params(labelsize=COMPACT_TICK_SIZE, length=2.0, width=0.55, color=INK, pad=2.0)
    cbar.set_label(r"$\delta T_b\ (\mathrm{mK})$", fontsize=INSET_LABEL_SIZE, labelpad=2.0)

    # Top legends above (a) and (b) cleanly separated
    fig.legend(
        handles=[
            legend_line("Matched PL", INK, ls="--", lw=1.35),
            legend_line("(10, 2.5)", TEAL_SLATE, ls="-", lw=1.25),
            legend_line("(10, 3.25)", "#267a6e", ls="-.", lw=1.25),
            legend_line("(10, 4.0)", NAVY, ls="-", lw=1.45),
            legend_line("(3, 2.0)", "#9c4783", ls="-", lw=1.25),
            legend_line("(1, 1.5)", AMBER, ls="-", lw=1.30),
        ],
        loc="upper center",
        bbox_to_anchor=(0.261, 0.992),
        ncol=3,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.45,
        columnspacing=0.85,
        handletextpad=0.35,
        labelspacing=0.22,
    )
    fig.legend(
        handles=[
            Line2D([], [], ls="none", marker="*", ms=6.2, mfc="white", mec=INK, mew=0.9, label="Matched PL"),
            legend_line(r"$k_p$ tracks", NAVY, ls="-", lw=1.15, marker="D", mfc=NAVY, mec="white", mew=0.4),
            Line2D([], [], ls="none", marker="P", ms=3.8, mfc="white", mec="#267a6e", mew=0.85, label="Escape OAT"),
            Line2D([], [], ls="none", marker="^", ms=3.8, mfc="white", mec="#c0392b", mew=0.85, label="X-ray OAT"),
            Line2D([], [], ls="none", marker="o", ms=3.6, mfc="white", mec="#7a8691", mew=0.85, label="SF OAT"),
            Line2D([], [], ls="none", marker="s", ms=4.2, mfc=AMBER, mec="white", mew=0.6, label="Base (1, 1.5)"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.721, 0.992),
        ncol=3,
        fontsize=COMPACT_TICK_SIZE,
        handlelength=1.35,
        columnspacing=0.75,
        handletextpad=0.32,
        labelspacing=0.22,
    )

    return export_prd_figure(
        fig,
        OUT_DIR,
        "prd_fig_21cm_atlas",
        alignment_kwargs={
            "axes": [ax_a, ax_b, ax_c, ax_d],
            "panel_ids": {ax_a: "a", ax_b: "b", ax_c: "c", ax_d: "d"},
            "row_groups": [["a", "b"], ["c", "d"]],
            "column_groups": [["a", "c"], ["b", "d"]],
            "exclude_axes": [cbar_ax],
        },
    )


def main() -> None:
    apply_prd_style()
    for fn in (draw_fig_lf_compensation, draw_fig_21cm_atlas):
        res = fn()
        print(f"{fn.__name__}: alignment={res['alignment']} bbox={res['bbox']}")


if __name__ == "__main__":
    main()
