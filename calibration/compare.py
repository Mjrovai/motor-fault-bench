"""Compare synthetic features with the real MCC5-THU recordings.

The reference (real_thu_reference.json) holds, for the real data, the median of
each of the 54 features for the healthy motor in each operating condition and
plateau, and each fault's "signature": the median change of each feature
relative to the healthy motor in the same condition (log10 units for the
log-compressed features, so +1 = ten times larger). This script synthesizes
the same conditions and prints both comparisons.

  python calibration/compare.py                 # summary
  python calibration/compare.py --full          # every feature
  python calibration/compare.py --classes broken_bar winding_H

The output of the last run is kept in compare_output.txt.
"""
import argparse, json, os, sys
from multiprocessing import Pool
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor_sim.config import FAULTS, FAULT_INDEX, CONDITIONS, profile_point
from motor_sim.signals import synthesize, sample_run_variation
from motor_sim.features import extract_features, WINDOW, FEATURE_NAMES

HERE = os.path.dirname(os.path.abspath(__file__))
REF = json.load(open(os.path.join(HERE, "real_thu_reference.json")))
SEG_U = {"pk": 20.0 / 90.0, "p75": 45.0 / 90.0}
KEY = ["vib_h_rms", "vib_a_rms", "vib_v_rms", "vib_h_kurtosis", "vib_h_amp_1x", "vib_a_amp_1x", "vib_h_amp_2x",
       "vib_h_hf_rms", "vib_h_env_bpfo", "vib_h_env_bpfi", "vib_h_env_2bsf", "vib_h_env_bpfi_sb",
       "cur_rms_a", "cur_unbalance", "cur_neg_seq", "cur_h3", "cur_h5", "cur_sb_fr", "cur_env_mod",
       "trq_ripple", "trq_amp_2fe", "trq_amp_1x", "trq_lf_rms", "torque_mean_nm", "rpm", "slip"]


def cond_key(c):   # "t40/2000" style keys of the reference
    return f"{c.family[0]}{int(c.torque)}/{int(c.rpm)}"


def _job(args):
    fault, ci, seg, rep = args
    c = CONDITIONS[ci]
    rpm, brake = profile_point(c.family, c.rpm, c.torque, SEG_U[seg])
    rng = np.random.default_rng(1000 * ci + 17 * rep + (seg == "p75") * 7 + 100000 * FAULT_INDEX[fault])
    var = sample_run_variation(rng)
    X = synthesize(np.full(WINDOW, float(rpm) / 60.0), np.full(WINDOW, float(brake)),
                   FAULTS[FAULT_INDEX[fault]].mech, rng, None, var)
    return extract_features(X)


def synth_medians(faults, reps=3, workers=None):
    tasks = [(f, ci, s, r) for f in faults for ci in range(len(CONDITIONS)) for s in SEG_U for r in range(reps)]
    with Pool(workers or max(1, os.cpu_count() - 2)) as p:
        out = p.map(_job, tasks, chunksize=4)
    med = {}
    for (f, ci, s, r), v in zip(tasks, out):
        med.setdefault((f, cond_key(CONDITIONS[ci]), s), []).append(v)
    return {k: np.median(v, 0) for k, v in med.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--classes", nargs="*", default=None)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    names = REF["feature_names"]; assert names == FEATURE_NAMES
    keys = names if a.full else KEY
    J = [names.index(k) for k in keys]
    faults = ["health"] + [f for f in (a.classes or REF["signature"].keys()) if f != "health"]
    med = synth_medians(faults, a.reps)
    conds = REF["conditions"]
    pts = [(k, s) for k in conds for s in SEG_U]
    # healthy levels
    print("HEALTHY: synthetic minus real, median over the 24 operating points (worst in brackets)")
    gaps = np.array([med[("health", k, s)] - np.array(REF["healthy_median"][f"{k}|{s}"]) for k, s in pts])
    for j, kname in zip(J, keys):
        g = gaps[:, j]; w = g[np.argmax(np.abs(g))]
        real = np.median([REF["healthy_median"][f"{k}|{s}"][j] for k, s in pts])
        print(f"  {kname:22s} real {real:9.3f}   gap {np.median(g):+7.3f}  [{w:+7.3f}]")
    # signatures
    print("\nSIGNATURES: fault minus healthy, synthetic / real (median over operating points)")
    short = [k.replace("vib_", "").replace("cur_", "I").replace("trq_", "T")[:7] for k in keys]
    print(f"{'':44s}" + " ".join(f"{s:>11s}" for s in short))
    err = []
    for f in faults[1:]:
        sig = np.median([med[(f, k, s)] - med[("health", k, s)] for k, s in pts], 0)
        real = np.array(REF["signature"][f])
        print(f"{f:44s}" + " ".join(f"{sig[j]:+5.2f}/{real[j]:+5.2f}" for j in J))
        err.append(np.abs(sig - real))
    err = np.array(err)
    print(f"\nmedian |signature error| over classes and all 54 features: {np.median(err):.3f}")


if __name__ == "__main__":
    main()
