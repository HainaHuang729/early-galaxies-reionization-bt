"""Figure 4: all eight sampled parameters and their paired observables."""
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import NullLocator, StrMethodFormatter
from plot import plt, out, export
from prd_figures import (
    AMBER, BAND, BLUE as blue, COLUMN_WIDTH, COMPACT_LABEL_SIZE, COMPACT_TICK_SIZE,
    INK as ink, LEGEND_SIZE, MUTED, PANEL_TITLE_SIZE, panel, corner_axes,
)

with np.load(out/"predictions.npz") as f:
    data = dict(f)
x = data["theta"].copy()
x[:,6] = np.log10(x[:,6])
tags = ("ext", "indep1", "indep2", "indep3")
groups = [data["locations"][:,0] == tag for tag in tags]
assert np.isfinite(x).all() and all(g.sum()==512 for g in groups)
labels = (r"$\eta_\star$",r"$t_\star$",r"$\alpha_\star$",
          r"$\log_{10} M_{\rm turn}$",r"$\log_{10} f_{\rm esc,10}$",
          r"$\alpha_{\rm esc}$",r"$k_p$",r"$m_s$")
bounds = [(-2.05,-.52),(0,1),(.25,1.04),(7.98,10.13),
          (-2.12,.035),(-1,.5),(0,np.log10(30)),(.5,4)]
ticks = [[-2,-1],[.2,.8],[.4,.8],[8,10],[-2,-.5],[-.75,0],[1,5,30],[1,3]]
assert all(np.all((x[:,i]>=a)&(x[:,i]<=b)) for i,(a,b) in enumerate(bounds))
fig = plt.figure(figsize=(150/25.4,150/25.4))
fig.subplots_adjust(left=.102,right=.977,top=.92,bottom=.10,wspace=.115,hspace=.115)
grid=fig.add_gridspec(8,8)
for row in range(8):
    for col in range(row+1):
        ax=fig.add_subplot(grid[row,col])
        ax.set_xlim(*bounds[col])
        xt = np.log10(ticks[col]) if col==6 else ticks[col]
        ax.set_xticks(xt,labels=[f"{v:g}" for v in ticks[col]])
        if row==col:
            edges=np.linspace(*bounds[col],28)
            centers=(edges[:-1]+edges[1:])/2
            h,_=np.histogram(x[:,col],edges,density=True)
            h=gaussian_filter1d(h,1.3)
            coords=np.r_[edges[0],centers,edges[-1]]
            density=np.r_[h[0],h,h[-1]]
            ax.fill_between(coords,density,color=BAND,lw=0)
            ax.plot(coords,density,color=blue,lw=1.15)
            if col in (6,7):
                lo,hi=bounds[col]
                ax.axhline(1/(hi-lo),color=AMBER,ls="--",lw=.9)
            ax.set_ylim(bottom=0)
            ax.set_yticks([])
            ax.spines["left"].set_visible(False)
        else:
            ybins=24
            h,xe,ye=np.histogram2d(x[:,col],x[:,row],bins=ybins,range=[bounds[col],bounds[row]])
            h=gaussian_filter(h,1.58)
            v=np.sort(h.ravel())[::-1]
            level=v[np.searchsorted(np.cumsum(v),.95*v.sum())]
            xc=np.r_[xe[0],(xe[:-1]+xe[1:])/2,xe[-1]]
            yc=np.r_[ye[0],(ye[:-1]+ye[1:])/2,ye[-1]]
            padded=np.pad(h,1,mode="edge").T
            ax.contourf(xc,yc,padded,levels=[level,padded.max()+1],colors=[BAND])
            ax.contour(xc,yc,padded,levels=[level],colors=[blue],linewidths=.73)
            ax.set_ylim(*bounds[row])
            yt=np.log10(ticks[row]) if row==6 else ticks[row]
            ax.set_yticks(yt,labels=[f"{v:g}" for v in ticks[row]])
            if col==0:
                ax.set_ylabel(labels[row],fontsize=COMPACT_LABEL_SIZE,labelpad=2)
        if row==7:
            ax.set_xlabel(labels[col],fontsize=COMPACT_LABEL_SIZE,labelpad=3)
        ax.tick_params(labelbottom=row==7,labelleft=col==0,length=1.5,width=.55,
                       pad=1.6,labelsize=COMPACT_TICK_SIZE)
        corner_axes(ax,row,col,8)
        ax.spines["bottom"].set_linewidth(.55)
        ax.spines["left"].set_linewidth(.55)
fig.legend(handles=[Line2D([],[],color=blue,lw=1.15,label="Pooled posterior"),
                    Line2D([],[],color=AMBER,ls="--",lw=.9,label="Spectrum priors")],
           loc="upper center",bbox_to_anchor=(.54,.987),ncol=2,frameon=False,
           fontsize=LEGEND_SIZE,handlelength=2.25,columnspacing=1.4)
export(fig,"prd_fig4a_corner8")

fig, axes = plt.subplots(3, 2, figsize=(COLUMN_WIDTH, 120/25.4))
fig.subplots_adjust(left=.20,right=.97,bottom=.105,top=.86,wspace=.38,hspace=.48)
ax = axes[0,0]
lo,med,hi=np.quantile(data["hist"],[.025,.5,.975],axis=0)
ax.fill_between(data["z"],lo,hi,color=BAND,lw=0)
ax.plot(data["z"],med,color=blue,lw=1.3)
ax.set(xlim=(5,20),ylim=(0,1.04),xlabel="Redshift",ylabel=r"$x_{\rm HI}$",
       yticks=[0,.5,1],xticks=[5,10,15,20])
ax.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
for ax,z,vals in zip(axes.ravel()[1:],data["lf_z"],data["lf"].transpose(1,0,2)):
    m=data["mags"]
    use=(m>=-21)&np.isfinite(vals).all(axis=0)
    lo,med,hi=10**np.quantile(vals[:,use],[.025,.5,.975],axis=0)
    ax.fill_between(m[use],lo,hi,color=BAND,lw=0)
    ax.plot(m[use],med,color=blue,lw=1.2)
    take=data["obs_z"]==z
    obs,sigma=data["obs_phi"][take],data["obs_sigma"][take]
    ax.errorbar(data["obs_m"][take],obs,yerr=[np.minimum(sigma,obs-3.05e-6),np.minimum(sigma,.397-obs)],
                fmt="o",ms=2.85,lw=.65,mfc="white",mec=ink,mew=.7,ecolor=MUTED)
    ax.set_yscale("log")
    ax.set(xlim=(-21,-12.5),ylim=(3e-6,.4),xticks=[-20,-17,-14],
           yticks=[1e-5,1e-3,1e-1])
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_title(rf"$z={z:g}$",loc="right",fontsize=PANEL_TITLE_SIZE,pad=4,fontweight="normal")
    if ax is axes[1,0]:
        ax.set_ylabel(r"$\phi$")
    elif ax is not axes[0,1] and ax is not axes[2,0]:
        ax.tick_params(labelleft=False)
    if ax in axes[2]:
        ax.set_xlabel(r"$M_{\rm UV}$")
for char,ax in zip("abcdef",axes.ravel()):
    panel(ax,char)
fig.legend(handles=[Line2D([],[],color=blue,label="Median"),
                    Patch(facecolor=BAND,label="95%"),
                    Line2D([],[],color=ink,marker="o",mfc="white",ls="",ms=3,label="LF data")],
           loc="upper center",bbox_to_anchor=(.55,.985),ncol=3,fontsize=LEGEND_SIZE)
export(fig,"prd_fig4b_observables")
