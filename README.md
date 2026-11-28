# Can Early Galaxies and Global Reionization Constrain Small-Scale Matter Power?

**Track A (Astrophysical Inference Manuscript, APS / Physical Review D)**  
Author: Haina Huang (Department of Physics, The Chinese University of Hong Kong)

This repository contains the standalone Track A physics manuscript, all 13 publication-audited PDF figures, figure-generation scripts, and validation receipts. The neural reionization emulator and 21-cm power-spectrum methods paper (**Track B**) is maintained separately in [`HainaHuang729/21cm-reionization-emulator`](https://github.com/HainaHuang729/21cm-reionization-emulator).

## Repository Layout

- `paper/manuscript_prd.tex`, `paper/manuscript_prd.bib`, `paper/manuscript_prd.pdf`: Compiled 16-page REVTeX4-2 (`aps,prd`) manuscript.
- `paper/figures/`: All 13 audited PDF figures (`fig1_lf.pdf`–`fig8_emissivity.pdf`, `fig_lf_compensation.pdf`, `fig_21cm_atlas.pdf`, `figA1_validation.pdf`, `figB1_evolution.pdf`, `figB2_ic.pdf`) and [`figure_manifest.json`](paper/figures/figure_manifest.json).
- `scripts/`: Figure plotting (`scripts/redrawn_20261121/` and legacy analysis helpers) and QA audit scripts (`qa_audit_all.py`).
- `validation/`: Posterior-stratified direct-simulation audits (`a2`, `a3`, `a4`), 65k vs. 100k paired validation receipts (`joint_sampling_validation.json`), direct 100k `LF+tau` summary, and review closure logs.

## Build Instructions

```bash
cd paper
latexmk -pdf -interaction=nonstopmode -halt-on-error manuscript_prd.tex
```

## Synced Venues

- **Track A GitHub (this repo)**: `https://github.com/HainaHuang729/early-galaxies-reionization-bt`
- **Track A Overleaf**: `https://www.overleaf.com/project/65bb0b5b88b6a217ce396530`
- **Track B Emulator & Methods Repo**: `https://github.com/HainaHuang729/21cm-reionization-emulator`
- **Interactive 3D/2D/1D Atlas Portal**: `https://github.com/HainaHuang729/21cm-reionization-3d`
