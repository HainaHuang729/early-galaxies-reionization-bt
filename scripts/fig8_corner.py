"""Compare the fixed-spectrum posterior across three data combinations."""
from argparse import ArgumentParser
from pathlib import Path

import h5py
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, NullLocator, StrMethodFormatter
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from plot import plt, out, export
from prd_figures import INK, PALETTE_01, TYPE_SCALE

tags = ("lf", "lf_tau", "joint")
# The order is LF only, LF + tau, joint, then the joint fill.
PALETTES = {
    "01": PALETTE_01,
    "02": ("#596577", "#9d462b", "#11635e", "#d9eae5"),
    "03": ("#66636c", "#37704d", "#663b79", "#e9dfee"),
    "04": ("#58626a", "#236481", "#9e3d28", "#f2e1da"),
    "05": ("#665f65", "#435a8e", "#8a375c", "#f0dfe8"),
}
parser = ArgumentParser(description=__doc__)
parser.add_argument("--palette", choices=PALETTES, help="Export a large-type palette variant.")
parser.add_argument("--chain-dir", type=Path, default=out / "obs_chains",
                    help="Directory containing lf.h5, lf_tau.h5, and joint.h5.")
parser.add_argument("--predictions", type=Path, default=out / "fig8_predictions.npz",
                    help="Posterior predictions from the same three data combinations.")
parser.add_argument("--lf-tau-weights", type=Path,
                    help="Optional importance weights for the LF + tau chain.")
args = parser.parse_args()
palette = args.palette
baseline, intermediate, joint, band = PALETTES[palette or "01"]
title_pad = 3.5
styles = [(baseline, "--", "LF only"), (intermediate, "-.", r"LF + $\tau$"),
          (joint, "-", r"LF + $\tau$ + $x_{\rm HI}$")]
params = ("ETA_STAR", "t_STAR", "ALPHA_STAR", "M_TURN", "F_ESC10", "ALPHA_ESC")
labels = (r"$\eta_\star$", r"$t_\star$", r"$\alpha_\star$",
          r"$\log_{10} M_{\rm turn}$", r"$\log_{10} f_{\rm esc,10}$", r"$\alpha_{\rm esc}$")
ticks = ((-1.1,-.9),(.2,.8),(.4,.8),(8,9.5),(-2.5,-.5),(-.75,.25))
samples = []
for tag in tags:
    with h5py.File(args.chain_dir / f"{tag}.h5") as file:
        chain = file["chain"]
        assert tuple(file["parameter_names"].asstr()[:]) == params
        assert chain.shape[-1] == 6
        sample = chain[len(chain)//2:].reshape(-1,6)
        assert np.isfinite(sample).all()
        samples.append(sample)
weights = [None] * len(tags)
if args.lf_tau_weights:
    with np.load(args.lf_tau_weights) as data:
        lf_tau_weights = data["weights"]
    assert lf_tau_weights.shape == (len(samples[1]),)
    assert np.isfinite(lf_tau_weights).all() and (lf_tau_weights >= 0).all()
    assert np.isclose(lf_tau_weights.sum(), 1)
    weights[1] = lf_tau_weights


def style_axes(ax):
    for spine in ax.spines.values():
        spine.set_color("#727c83")
        spine.set_linewidth(.53)
    ax.tick_params(top=False,right=False,direction="in",length=2.1,width=.58)
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_minor_locator(NullLocator())


all_draws = np.concatenate(samples)
bounds = [(min(lo, min(t)),max(hi,max(t))) for lo,hi,t in
          zip(all_draws.min(0),all_draws.max(0),ticks)]
fig = plt.figure(figsize=(150/25.4,152/25.4))
fig.subplots_adjust(left=.105, right=.975, top=.920, bottom=.064,
                    wspace=.175, hspace=.175)
grid = fig.add_gridspec(6,6)
for row in range(6):
    for col in range(row+1):
        ax = fig.add_subplot(grid[row,col])
        for sample, weight, (color, style, _) in zip(samples, weights, styles):
            if row==col:
                h,edges = np.histogram(sample[:,col], bins=36, range=bounds[col],
                                       weights=weight, density=True)
                centers = (edges[:-1]+edges[1:])/2
                h = gaussian_filter1d(h,1.15)
                coords=np.r_[edges[0],centers,edges[-1]]
                density=np.r_[h[0],h,h[-1]]
                if color==joint:
                    ax.fill_between(coords,density,color=band,lw=0,zorder=1)
                ax.plot(coords,density,color=color,ls=style,lw=1.45 if color==joint else 1.02,zorder=3)
            else:
                h,xe,ye = np.histogram2d(sample[:,col], sample[:,row], bins=35,
                                         range=[bounds[col],bounds[row]], weights=weight)
                h = gaussian_filter(h,1.45)
                ordered = np.sort(h.ravel())[::-1]
                level = ordered[np.searchsorted(ordered.cumsum(),.95*ordered.sum())]
                xc = np.r_[xe[0],(xe[:-1]+xe[1:])/2,xe[-1]]
                yc = np.r_[ye[0],(ye[:-1]+ye[1:])/2,ye[-1]]
                density=np.pad(h,1,mode="edge").T
                if color==joint:
                    ax.contourf(xc,yc,density,levels=[level,density.max()+1],
                                colors=[band],zorder=1)
                ax.contour(xc,yc,density,levels=[level],
                           colors=[color],linestyles=[style],linewidths=1.16 if color==joint else .88,zorder=3)
        ax.set(xlim=bounds[col],xticks=ticks[col])
        if row==col:
            ax.set(yticks=[],ylim=(0,None))
        else:
            ax.set(ylim=bounds[row],yticks=ticks[row])
            if col==0:
                ax.set_ylabel(labels[row],fontsize=8 * TYPE_SCALE,labelpad=2)
        if row==5:
            ax.set_xlabel(labels[col],fontsize=8 * TYPE_SCALE,labelpad=3)
        ax.tick_params(labelbottom=row==5,labelleft=col==0,
                       length=1.7,width=.55,pad=1.8,labelsize=7 * TYPE_SCALE)
        style_axes(ax)
        if row==col:
            ax.tick_params(left=False, right=False)
            ax.spines[["left", "top", "right"]].set_visible(False)


# The upper triangle contains only observables from the same three chains.
with np.load(args.predictions) as f:
    prediction=dict(f)
assert prediction["locations"].shape==(3,256,2)
assert np.max(prediction["logp_max_delta"])<1e-3
observable_box = grid[:2,2:].get_position(fig)
observable_grid = fig.add_gridspec(
    2, 3, left=observable_box.x0+.034, right=observable_box.x1,
    bottom=observable_box.y0+.026, top=observable_box.y1,
    wspace=.38, hspace=.35,
)
observable_axes = [fig.add_subplot(cell) for cell in observable_grid]
lf_axes = observable_axes[:5]
for i,(ax,z) in enumerate(zip(lf_axes,prediction["lf_z"])):
    intervals = prediction["lf"][:,:,i]
    visible_mag = (prediction["mags"]>=-20.8)&(prediction["mags"]<=-12.35)
    magnitude = prediction["mags"][visible_mag]
    for j,(color,ls,_) in enumerate(styles):
        lo,med,hi = intervals[j][:,visible_mag]
        keep = (med>=-4.8)&(med<=.35)
        med = np.where(keep,med,np.nan)
        if j==2:
            ax.fill_between(magnitude,np.maximum(lo,-4.8),np.minimum(hi,.35),color=band,lw=0)
        ax.plot(magnitude,med,color=color,ls=ls,lw=1.28 if j==2 else .94)
    rows = prediction["obs_z"]==z
    y = prediction["obs_phi"][rows]
    s = prediction["obs_sigma"][rows]
    floor = 10**(-4.79)
    lo = np.log10(np.maximum(y-s,floor))
    hi = np.log10(y+s)
    center = np.log10(y)
    ax.errorbar(prediction["obs_m"][rows],center,yerr=[center-lo,hi-center],
                fmt="o",ms=2,mfc="white",mec=INK,mew=.55,ecolor="#566172",
                elinewidth=.5,capsize=0,zorder=5)
    ax.set(xlim=(-20.8,-12.35),ylim=(-4.8,.35),xticks=[-20,-16,-13],yticks=[-4,-2])
    ax.set_title(rf"$z={z:g}$",loc="left",fontsize=7.1 * TYPE_SCALE,pad=title_pad)
    ax.tick_params(labelbottom=i>=3,labelleft=i%3==0,direction="in",
                   length=2.1,width=.6,pad=1.8,labelsize=6.6 * TYPE_SCALE)
    style_axes(ax)
for ax in (lf_axes[0], lf_axes[3]):
    ax.set_ylabel(r"$\log_{10}\phi$", fontsize=7.5 * TYPE_SCALE, labelpad=1.2)
lf_axes[3].set_xlabel(r"$M_{\rm UV}$", fontsize=7.5 * TYPE_SCALE, labelpad=1.5)
first_lf = lf_axes[3].get_position()
last_lf = lf_axes[4].get_position()
lf_center = (first_lf.x0 + last_lf.x1) / 2
lf_axes[3].xaxis.get_label().set_x((lf_center - first_lf.x0) / first_lf.width)

history_box = grid[2:4, 4:].get_position(fig)
history_left = history_box.x0 + .025
history_bottom = history_box.y0 + .035
history_aspect = 1.7
history_height = (history_box.x1 - history_left) * fig.get_figwidth()
history_height /= history_aspect * fig.get_figheight()
history_grid = fig.add_gridspec(
    1, 1, left=history_left, right=history_box.x1,
    bottom=history_bottom, top=history_bottom + history_height,
)
history = fig.add_subplot(history_grid[0, 0])
history.set_title(r"Neutral fraction $x_{\rm HI}$", loc="left", fontsize=7.5 * TYPE_SCALE, fontweight="normal", pad=title_pad)
z = prediction["z"]
visible=(z>=5)&(z<=15)
for i,(color,ls,_) in enumerate(styles):
    lo,med,hi = prediction["hist"][i][:,visible]
    if i==2:
        history.fill_between(z[visible],lo,hi,color=band,lw=0)
    history.plot(z[visible],med,color=color,ls=ls,lw=1.28 if i==2 else .94)
history.plot(5.9, .06, marker="v", ms=3.8, mfc="white",
             mec=INK, mew=.65, ls="none", zorder=5)
history.set(xlim=(5,15),ylim=(0,1.03),xlabel=r"$z$",
            xticks=[5,7.5,10,12.5,15],yticks=[0,.25,.5,.75,1])
history.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
history.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
history.tick_params(direction="in", length=2.1, width=.6, labelsize=6.6 * TYPE_SCALE, pad=1.8)
style_axes(history)
history.xaxis.label.set_size(7.5 * TYPE_SCALE)
history.xaxis.labelpad = 1.5
# Optical depth from the same history draws, compared with the fitted likelihood.
tau_draws = prediction["tau_samples"]
assert tau_draws.shape == prediction["locations"].shape[:2]
assert np.isfinite(tau_draws).all()
low, median, high = np.quantile(tau_draws, [.025, .5, .975], axis=1)
planck_mean, planck_minus, planck_plus = prediction["planck_tau"]
tau_ax = observable_axes[-1]
tau_ax.axvspan(planck_mean-planck_minus, planck_mean+planck_plus,
               color="#e7e9ed", lw=0)
tau_ax.axvline(planck_mean, color="#858b96", lw=.75, ls=":")
for i, (color, linestyle, _) in enumerate(styles):
    row = 2-i
    tau_ax.hlines(row, low[i], high[i], colors=color,
                  linestyles=linestyle, lw=1.6)
    tau_ax.plot(median[i], row, "o", color=color, ms=3.2)
tau_ax.set(ylim=(-.45, 2.45), yticks=[], xlabel=r"$\tau$")
tau_ax.xaxis.set_major_locator(MaxNLocator(nbins=3))
tau_ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.3f}"))
tau_ax.xaxis.label.set_size(7.5 * TYPE_SCALE)
tau_ax.xaxis.labelpad = 1.5
tau_ax.tick_params(labelsize=6.6 * TYPE_SCALE, pad=1.8)
tau_ax.set_title("Optical depth", loc="left", fontsize=7.1 * TYPE_SCALE,
                 fontweight="normal", pad=title_pad)
style_axes(tau_ax)

fig.legend(handles=[Line2D([],[],color=c,ls=ls,lw=1.4,label=name) for c,ls,name in styles],
           loc="upper center",bbox_to_anchor=(.54,.985),ncol=3,fontsize=8.1 * TYPE_SCALE,
           handlelength=2.3,columnspacing=1.6)
filename = f"prd_fig8_palette_{palette}" if palette else "prd_fig8_corner6"
export(fig, filename)
