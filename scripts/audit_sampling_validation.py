"""Audit retained-chain quantiles and paired emulator validation histories."""

import argparse
import hashlib
import json
from pathlib import Path

import h5py
import numpy as np


TAIL_PROBS = (.025, .975)
GROUPS = ("ext", "indep1", "indep2", "indep3")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def retained_chain(paths, parameters=None):
    """Read the second half in stored time order, across continuation files."""
    chain, log_prob = [], []
    expected_names = None
    for path in paths:
        with h5py.File(path) as h5:
            names = list(h5["parameter_names"].asstr()[:])
            if expected_names is None:
                expected_names = names
            assert names == expected_names, path
            index = [names.index(name) for name in parameters] if parameters else slice(None)
            chain.append(h5["chain"][:][:, :, index])
            log_prob.append(h5["log_prob"][:])
    chain = np.concatenate(chain)
    start = len(chain) // 2
    chain = chain[start:]
    assert np.isfinite(chain).all() and np.isfinite(np.concatenate(log_prob)[start:]).all()
    return list(parameters or expected_names), chain


def long_run_variance(series, batch_steps):
    """Estimate the variance rate of a time-series mean by batch means."""
    batches = np.array_split(series, len(series) // batch_steps)
    sizes = np.array([len(batch) for batch in batches])
    means = np.array([batch.mean() for batch in batches])
    return float(np.dot(sizes, (means - series.mean()) ** 2) / (len(batches) - 1))


def tail_diagnostic(chains, primary_batch):
    """Estimate IID-equivalent ESS at the two endpoints of a 95% interval.

    Each time point is the fraction of walkers in the relevant tail. Its
    variance includes correlation between walkers in the same ensemble.
    """
    all_draws = np.concatenate([chain.ravel() for chain in chains])
    low, high = np.quantile(all_draws, TAIL_PROBS)
    sizes = np.array([len(chain) for chain in chains])
    results = {}
    for label, threshold, comparison in (("lower", low, np.less_equal),
                                         ("upper", high, np.greater_equal)):
        indicators = [comparison(chain, threshold).mean(axis=1) for chain in chains]
        probability = float(np.average([x.mean() for x in indicators], weights=sizes))
        estimates = {}
        for batch_steps in (primary_batch // 2, primary_batch, primary_batch * 2):
            rates = [long_run_variance(series, batch_steps) for series in indicators]
            variance = np.dot(sizes, rates) / sizes.sum() ** 2
            estimates[str(batch_steps)] = probability * (1 - probability) / variance if variance else None
        results[label] = {
            "threshold_stored_coordinates": float(threshold),
            "tail_fraction": probability,
            "ess_by_batch_steps": estimates,
        }
    minimum = [results[label]["ess_by_batch_steps"][str(primary_batch)] for label in results]
    return {"primary_batch_steps": primary_batch,
            "tail_ess": min(minimum) if all(x is not None for x in minimum) else None,
            "tails": results}


def analyze_chains(groups, primary_batch, parameters=None):
    loaded = [retained_chain(paths, parameters) for paths in groups]
    names = loaded[0][0]
    chains = [chain for _, chain in loaded]
    assert all(group_names == names for group_names, _ in loaded)
    assert len({chain.shape[1] for chain in chains}) == 1
    return {
        "retained_shapes": [list(chain.shape) for chain in chains],
        "sources": [[{"file": str(path), "sha256": sha256(path)} for path in paths] for paths in groups],
        "parameters": {name: tail_diagnostic([chain[:, :, i] for chain in chains], primary_batch)
                       for i, name in enumerate(names)},
    }


def summarize_errors(errors):
    return {
        "bias": float(errors.mean()),
        "mae": float(np.mean(abs(errors))),
        "rmse": float(np.sqrt(np.mean(errors ** 2))),
        "q90_abs": float(np.quantile(abs(errors), .90)),
        "q95_abs": float(np.quantile(abs(errors), .95)),
        "max_abs": float(abs(errors).max()),
    }


def history_validation(path):
    with np.load(path) as data:
        z, truth, ensemble, seeds, ids = (data[key] for key in
                                         ("z", "truth", "ensemble", "seeds", "sample_ids"))
    assert np.isfinite(truth).all() and np.isfinite(seeds).all()
    assert len(set(ids)) == len(ids) and len(ids) == len(truth)
    np.testing.assert_allclose(ensemble, seeds.mean(axis=0), rtol=0, atol=1e-14)
    j = int(np.flatnonzero(z == 5.9).item())
    err = ensemble - truth
    return {
        "source_sha256": sha256(path),
        "paired_histories": len(ids),
        "ensemble_members": len(seeds),
        "xhi_5p9": summarize_errors(err[:, j]),
        "xhi_5p9_individual_members": [summarize_errors(row[:, j] - truth[:, j]) for row in seeds],
        "trajectory_rmse_median": float(np.median(np.sqrt(np.mean(err ** 2, axis=1)))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--joint-artifacts", type=Path,
                        help="Optional archive of the complete 100k 8D chains.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    figure_dir = Path(__file__).resolve().parent
    materials = root / "21cm-reionization-emulator/paper/paper_materials"
    result = {
        "tail_probabilities": TAIL_PROBS,
        "fixed_spectrum": {
            name: analyze_chains([[figure_dir / "obs_chains" / f"{name}.h5"]], 50)
            for name in ("lf", "lf_tau", "joint")
        },
        "validation_65536": history_validation(materials / "tables/t5b_validation_predictions.npz"),
    }
    summary = materials / "metrics/100k_comparison_metrics.json"
    metrics = json.loads(summary.read_text())
    result["validation_100000_reported"] = {
        "source_sha256": sha256(summary),
        "metric_definition_verified": False,
        **{key: metrics[key] for key in ("validation_n", "xHI_q90", "tau_q90")},
    }
    if args.joint_artifacts:
        for label, paths in (
            ("joint_log_uniform_50k", [
                [args.joint_artifacts / f"joint_kpms8_chain_100k_logkp64_{tag}{suffix}_20261108/chain.h5"
                 for suffix in ("", "_to50k")] for tag in GROUPS
            ]),
            ("joint_linear_uniform_40k", [
                [args.joint_artifacts / f"joint_kpms8_chain_100k_{tag}{suffix}_{date}/chain.h5"
                 for suffix, date in (("", "20261106"), ("_to10k", "20261106"), ("_to40k", "20261107"))]
                for tag in GROUPS
            ]),
        ):
            result[label] = analyze_chains(paths, 200, ("KP_h_Mpc", "MS"))
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
