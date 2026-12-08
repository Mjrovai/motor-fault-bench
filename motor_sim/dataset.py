"""Generate the windowed feature dataset with a leakage-free run-level split.

Following the paper's usage notes (Section 4.1): every recording run is
assigned to exactly one of train / val / test *before* windowing, so windows of
the same run never straddle splits. Optionally a whole operating-condition
group can be held out to measure generalization to unseen conditions.
"""
import argparse
import os
import time
from multiprocessing import Pool

import numpy as np

from .config import FAULTS, FAULT_NAMES, CONDITIONS, CONDITION_NAMES, MIN_RPM_FOR_DIAGNOSIS
from .signals import synthesize_run
from .features import extract_features, windows, N_FEATURES, FEATURE_NAMES


def _job(args):
    fi, ci, run, duration, seed = args
    X, fr, torque, _ = synthesize_run(FAULT_NAMES[fi], CONDITION_NAMES[ci], duration, seed)
    # fr: commanded speed [Hz]; torque: brake torque [Nm] (meta keeps these setpoints)
    feats, meta = [], []
    for s, w in windows(X):
        mean_rpm = float(fr[s:s + w.shape[0]].mean() * 60.0)
        if mean_rpm < MIN_RPM_FOR_DIAGNOSIS:
            continue
        feats.append(extract_features(w))
        meta.append((fi, ci, run, mean_rpm, float(torque[s:s + w.shape[0]].mean())))
    return np.array(feats, dtype=np.float32).reshape(-1, N_FEATURES), np.array(meta, dtype=np.float32)


def generate(out_path, runs_per_combo=4, duration=30.0, seed=2026, workers=None):
    tasks = []
    k = 0
    for fi in range(len(FAULTS)):
        for ci in range(len(CONDITIONS)):
            for run in range(runs_per_combo):
                tasks.append((fi, ci, run, duration, seed * 100003 + k))
                k += 1
    t0 = time.time()
    with Pool(workers or max(1, os.cpu_count() - 2)) as pool:
        results = pool.map(_job, tasks, chunksize=4)
    F = np.concatenate([r[0] for r in results])
    M = np.concatenate([r[1] for r in results])
    np.savez_compressed(out_path, features=F, meta=M,
                        feature_names=np.array(FEATURE_NAMES),
                        fault_names=np.array(FAULT_NAMES),
                        condition_names=np.array(CONDITION_NAMES),
                        runs_per_combo=runs_per_combo, duration=duration)
    print(f"{len(tasks)} runs -> {F.shape[0]} windows x {F.shape[1]} features "
          f"in {time.time() - t0:.1f} s -> {out_path}")
    return F, M


def load_split(path, holdout_conditions=None):
    """Return dict with X_train, y_train, ..., using run index for the split:
    runs 0..R-3 -> train, R-2 -> val, R-1 -> test (R = runs per combo).
    If holdout_conditions (list of condition keys) is given, *all* runs of those
    conditions form the test set and the remaining conditions are split
    train/val by run index."""
    d = np.load(path, allow_pickle=False)
    F, M = d["features"], d["meta"]
    y, cond, run = M[:, 0].astype(int), M[:, 1].astype(int), M[:, 2].astype(int)
    R = int(d["runs_per_combo"])
    if holdout_conditions:
        hold = np.array([CONDITION_NAMES.index(c) for c in holdout_conditions])
        is_test = np.isin(cond, hold)
        is_val = (~is_test) & (run == R - 1)
        is_train = (~is_test) & (~is_val)
    else:
        is_test = run == R - 1
        is_val = run == R - 2
        is_train = run < R - 2
    out = {}
    for name, m in (("train", is_train), ("val", is_val), ("test", is_test)):
        out[f"X_{name}"], out[f"y_{name}"], out[f"meta_{name}"] = F[m], y[m], M[m]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/features.npz")
    ap.add_argument("--runs", type=int, default=4, help="runs per (fault, condition)")
    ap.add_argument("--duration", type=float, default=30.0, help="seconds per run")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--workers", type=int, default=None)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    generate(a.out, a.runs, a.duration, a.seed, a.workers)
