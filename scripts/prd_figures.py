"""Redraw the paper's comparisons from the original archived data."""
import sys

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, NullLocator, StrMethodFormatter

from plot import LF_CASES, SFRD_LIMITS, compute_sfrd, export, load_lf_comparison, out, plt, repo

sys.path.insert(0,str(repo/"overleaf-nonlinear/public_data/scripts"))
from cosmology_plot_style import JOURNAL_COLORS, apply_journal_style

INK = JOURNAL_COLORS["black"]
PALETTE_01 = ("#5c626c", "#925414", "#194e78", "#dce8f2")
MUTED, AMBER, BLUE, BAND = PALETTE_01
INNER_BAND = "#b1c9df"
GRID = "#dedede"
SPECTRA = [(MUTED, "--"), (AMBER, "-."), ("#597a9c", ":"), (BLUE, "-")]
COLUMN_WIDTH = 86 / 25.4
TYPE_SCALE = 1.16
LABEL_SIZE = 8 * TYPE_SCALE
TICK_SIZE = 7 * TYPE_SCALE
LEGEND_SIZE = 8.1 * TYPE_SCALE
COMPACT_LABEL_SIZE = 7.5 * TYPE_SCALE
COMPACT_TICK_SIZE = 6.6 * TYPE_SCALE
PANEL_TITLE_SIZE = 7.1 * TYPE_SCALE
LF_Y = r"$\phi$ (cMpc$^{-3}$ mag$^{-1}$)"
PS_Y = r"$\Delta^2_{21}$ (mK$^2$)"
PS_X = r"$k$ (Mpc$^{-1}$)"

apply_journal_style()
plt.rcParams.update({
    "axes.spines.top": True, "axes.spines.right": True,
    "axes.axisbelow": True,
    "axes.labelsize": LABEL_SIZE,
    "axes.titlesize": PANEL_TITLE_SIZE,
    "xtick.labelsize": TICK_SIZE,
    "ytick.labelsize": TICK_SIZE,
    "legend.fontsize": LEGEND_SIZE,
    # Keep the physical canvas and panel positions identical in each export.
    "savefig.bbox": None,
})


def format_axes(ax):
    ax.tick_params(direction="in", top=False, right=False, length=2.1, width=.58)
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_minor_locator(NullLocator())
    for spine in ax.spines.values():
        spine.set_color("#727c83")
        spine.set_linewidth(.53)


def panel(ax, key, title=""):
    ax.set_title(key, loc="left", fontweight="bold", pad=4, fontsize=LABEL_SIZE)
    if title:
        ax.set_title(title, loc="right", pad=4, fontsize=PANEL_TITLE_SIZE, fontweight="normal")
    format_axes(ax)
    ax.yaxis.set_minor_locator(NullLocator())


def legend(fig, handles, ncol, x=.54):
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(x,.988),
               ncol=ncol, fontsize=LEGEND_SIZE, handlelength=2.0, columnspacing=1.0,
               borderaxespad=.15)


def line(name,color,ls="-"):
    return Line2D([],[],label=name,color=color,ls=ls,lw=1.35)


def corner_axes(ax,row,col,n):
    outer_x,outer_y=row==n-1,col==0
    ax.tick_params(axis="x",bottom=outer_x,top=False,labelbottom=outer_x,direction="in")
    ax.tick_params(axis="y",left=outer_y,right=False,labelleft=outer_y,direction="in")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["bottom"].set_color(INK if outer_x else GRID)
    ax.spines["left"].set_color(INK if outer_y else GRID)


def lf_fits():
    lf_curves, observations = load_lf_comparison()
    fig,axes=plt.subplots(3,2,figsize=(COLUMN_WIDTH,117/25.4),sharex=True,sharey=True)
    fig.subplots_adjust(left=.24,right=.971,bottom=.123,top=.80,wspace=.17,hspace=.39)
    n=0
    floor=3e-5
    for i,(ax,z) in enumerate(zip(axes.flat,range(6,11))):
        curves = [case[f"{z}.0"] for case in lf_curves]
        for (m,lp),(color,ls) in zip(curves,SPECTRA):
            m,lp=np.asarray(m),np.asarray(lp)
            grid=np.linspace(max(m.min(),-20.5),min(m.max(),-12.35),450)
            phi=10**np.interp(grid,m,lp)
            visible=(phi>=floor)&(phi<=1.0)
            ax.plot(grid,np.where(visible,phi,np.nan),color=color,ls=ls,lw=1.3)
        data = observations[str(z)]
        n+=len(data)
        m,phi,lo,hi=np.array([[row[key] for key in ("muv","phi","sigma_minus","sigma_plus")] for row in data]).T
        ax.errorbar(m,phi,yerr=[np.minimum(lo,phi-floor*1.01),hi],fmt="o",
                    ms=3.1,mfc="white",mec=INK,mew=.75,ecolor=MUTED,lw=.65,capsize=1.45,zorder=5)
        ax.set(yscale="log",xlim=(-20.5,-12.35),ylim=(floor,1.0),
               xticks=[-20,-17,-14],yticks=[1e-4,1e-3,1e-2,1e-1])
        panel(ax,"abcde"[i],rf"$z={z}$")
        if i==3:
            ax.tick_params(labelbottom=True)
    assert n==34
    axes[2,1].set_visible(False)
    names = [label for label, _, _ in LF_CASES]
    handles=[line(name,*style) for name,style in zip(names,SPECTRA)]
    handles.append(Line2D([],[],ls="",marker="o",mfc="white",mec=INK,ms=3.3,label="UV LF data"))
    legend(fig,handles,2)
    fig.supxlabel(r"$M_{\rm UV}$",y=.02,fontsize=LABEL_SIZE)
    fig.supylabel(LF_Y,x=.027,fontsize=LABEL_SIZE)
    export(fig,"prd_fig1_lf")


def sfrd():
    z, density = compute_sfrd()
    names = [label for label, _, _ in LF_CASES]
    fig,axes=plt.subplots(2,2,figsize=(COLUMN_WIDTH,89/25.4),sharex=True,sharey="row",
                          gridspec_kw={"height_ratios":[1.55,1]})
    fig.subplots_adjust(left=.235,right=.972,top=.775,bottom=.145,wspace=.18,hspace=.34)
    for col, (cut, y) in enumerate(zip(SFRD_LIMITS, density)):
        top, bottom = axes[:, col]
        for i, (val, (color, ls), marker) in enumerate(zip(y, SPECTRA, "os^D")):
            top.plot(z,val,color=color,ls=ls,lw=1.25,marker=marker,ms=3)
            if i > 0:
                bottom.plot(z,val/y[0],color=color,ls=ls,lw=1.25,marker=marker,ms=3)
        bottom.axhline(1,color=MUTED,lw=.75)
        top.set(yscale="log",ylim=(.0009,.052),yticks=[.001,.003,.01,.03])
        top.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        bottom.set(ylim=(.37,2.23),yticks=[.5,1,1.5,2])
        bottom.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        bottom.set(xlim=(5.82,10.18),xticks=[6,8,10])
        panel(top,"ab"[col],rf"$M_{{\rm UV,lim}}={cut}$")
        panel(bottom,"cd"[col])
    axes[0,0].set_ylabel(r"$\rho_{\rm SFR}$")
    axes[1,0].set_ylabel("BT / PL")
    fig.supxlabel("Redshift",y=.024,fontsize=LABEL_SIZE)
    legend(fig,[line(n,*s) for n,s in zip(names,SPECTRA)],2,x=.54)
    export(fig,"prd_fig2_sfrd")


def evolution():
    with np.load(out/"ps_validation_case.npz") as d:
        z,k,ps,x=(d[key] for key in ("z","ps_k","ps_full","global_xHI"))
    fig,axes=plt.subplots(2,1,figsize=(150/25.4,88/25.4),sharex=True,
                          gridspec_kw={"height_ratios":[1,1.65]})
    fig.subplots_adjust(left=.125,right=.973,top=.82,bottom=.145,hspace=.36)
    a,b=axes
    a.fill_between(z,x.min(0),x.max(0),color=BAND,lw=0)
    a.plot(z,x.mean(0),color=BLUE,lw=1.6)
    a.set(ylim=(.76,1.012),yticks=[.8,.9,1.])
    a.set_ylabel(r"$x_{\rm HI}$", labelpad=12)
    a.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    panel(a,"a","Neutral fraction")
    handles=[]
    for t,c,ls in zip((.1,.3,1.),(MUTED,AMBER,BLUE),("--","-.","-")):
        p=np.array([[np.interp(t,k,r) for r in ic] for ic in ps])
        b.fill_between(z,p.min(0),p.max(0),color=c,alpha=.14,lw=0)
        mean=p.mean(0)
        b.plot(z,mean,color=c,ls=ls,lw=1.4)
        peak=np.argmax(mean)
        b.plot(z[peak],mean[peak],"o",color=c,ms=3.0)
        handles.append(line(rf"$k={t:g}$ Mpc$^{{-1}}$",c,ls))
    panel(b,"b","21-cm power")
    b.set(xlabel="Redshift",xlim=(4.7,35.3),ylim=(0,25),xticks=np.arange(5,36,5))
    b.set_ylabel(PS_Y, labelpad=12)
    fig.align_ylabels()
    legend(fig,handles,3)
    export(fig,"prd_fig3_evolution")


def hydro():
    with np.load(out/"predictions.npz") as d:
        j=int(np.flatnonzero(d["lf_z"]==10)[0])
        m=d["mags"]
        lo,mid,hi=np.quantile(d["lf"][:,j],[.025,.5,.975],axis=0)
    table=np.genfromtxt(out/"flares_uvlf.dat",names=True)
    keep=np.isfinite(table["log10phi_z10"])
    mag=51.63-2.5*table["log10LFUV"][keep]
    phi=table["log10phi_z10"][keep]+np.log10(.4)
    use=(m>=mag.min())&(m<=mag.max())
    fig,(a,b)=plt.subplots(2,1,figsize=(COLUMN_WIDTH,84/25.4),sharex=True,
                            gridspec_kw={"height_ratios":[1.55,1]})
    fig.subplots_adjust(left=.25,right=.968,top=.805,bottom=.15,hspace=.34)
    a.fill_between(m[use],10**lo[use],10**hi[use],color=BAND,lw=0)
    a.plot(m[use],10**mid[use],color=BLUE,lw=1.4)
    a.plot(mag,10**phi,"o",mfc="white",mec=AMBER,mew=1,ms=4,zorder=4)
    a.set(yscale="log",yticks=[1e-7,1e-5,1e-3])
    a.set_ylabel(LF_Y, labelpad=10)
    panel(a,"a",r"$z=10$")
    b.fill_between(m[use],lo[use]-mid[use],hi[use]-mid[use],color=BAND,lw=0)
    b.axhline(0,color=BLUE,lw=1)
    valid=(mag>=m[0])&(mag<=m[-1])
    b.plot(mag[valid],phi[valid]-np.interp(mag[valid],m,mid),"o",mfc="white",mec=AMBER,mew=1,ms=4)
    b.set(xlim=(-23.25,-17.55), xlabel=r"$M_{\rm UV}$",
          xticks=np.arange(-23,-17))
    b.set_ylabel(r"$\Delta\log_{10}\phi$", labelpad=10)
    fig.align_ylabels()
    for ax in (a, b):
        ax.axvline(-20, color=MUTED, ls=":", lw=.7, zorder=1)
    panel(b,"b")
    legend(fig,[line("Median",BLUE),Patch(facecolor=BAND,label="95%"),
                Line2D([],[],ls="",marker="o",mfc="white",mec=AMBER,ms=4,label="FLARES V")],3)
    export(fig,"prd_fig5_flares")


def ic_spectra():
    with np.load(out/"ps_validation_case.npz") as d:
        redshifts=(7,8,10)
        ix=np.searchsorted(d["z"],redshifts)
        k,ps=d["ps_k"],d["ps_full"][:,ix]
    mean=ps.mean(0)
    fig,axes=plt.subplots(2,3,figsize=(150/25.4,93/25.4),sharex=True,sharey="row",
                         gridspec_kw={"height_ratios":[1.65,1]})
    fig.subplots_adjust(left=.115,right=.977,top=.82,bottom=.145,wspace=.17,hspace=.30)
    for i,z in enumerate(redshifts):
        a,b=axes[:,i]
        for y,ls in zip(ps[:,i],("-","--","-.",":")):
            a.plot(k,y,color=MUTED,ls=ls,lw=.85)
            b.plot(k,100*(y/mean[i]-1),color=MUTED,ls=ls,lw=.92)
        a.plot(k,mean[i],color=BLUE,lw=1.55)
        b.axhline(0,color=BLUE,lw=.85)
        a.set(ylim=(4,32),yticks=[5,15,25])
        b.set(ylim=(-14,14),yticks=[-10,0,10])
        b.set_xscale("log")
        b.set_xlim(.095,1.06)
        b.xaxis.set_major_locator(FixedLocator([.1,.2,.5,1]))
        b.xaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        b.xaxis.set_minor_locator(NullLocator())
        panel(a,"abc"[i],rf"$z={z}$")
        panel(b,"def"[i])
    axes[0,0].set_ylabel(PS_Y)
    axes[1,0].set_ylabel("From mean (%)")
    fig.supxlabel(PS_X,y=.025,fontsize=LABEL_SIZE)
    legend(fig,[line("Individual ICs",MUTED,"--"),line("IC mean",BLUE)],2)
    export(fig,"prd_fig6_ic")


def emissivity():
    with np.load(out/"predictions.npz") as d:
        z=d["lf_z"]
        q=np.quantile(np.log10(d["emissivity"]),[.025,.16,.5,.84,.975],axis=0)
    fig,ax=plt.subplots(figsize=(COLUMN_WIDTH,60/25.4))
    fig.subplots_adjust(left=.19,right=.965,top=.79,bottom=.22)
    ax.fill_between(z,q[0],q[4],color=BAND,lw=0)
    ax.fill_between(z,q[1],q[3],color=INNER_BAND,lw=0)
    ax.plot(z,q[2],color=BLUE,marker="o",ms=3.5,lw=1.5)
    ax.set(xlabel="Redshift",ylabel=r"$\log_{10}\dot n_{\rm ion}$",
           xticks=z,yticks=[49,50,51],xlim=(5.85,10.15),ylim=(48.94,51.64))
    format_axes(ax)
    legend(fig,[line("Median",BLUE),Patch(facecolor=INNER_BAND,label="68%"),
                Patch(facecolor=BAND,label="95%")],3)
    export(fig,"prd_fig7_emissivity")


if __name__=="__main__":
    for draw in (lf_fits,sfrd,evolution,hydro,ic_spectra,emissivity):
        draw()
