"""Command-line simulator: synthesize a window (or a full run), classify it
with the trained MLP, and optionally save the raw channels as a CSV in the
same 9-column layout as the dataset (time + 8 channels).

Examples
  python simulate.py --fault bearing_inner_H --rpm 1500 --torque 20   # commanded rpm, brake Nm
  python simulate.py --fault broken_bar --condition speed_circulation_40Nm_3000rpm --run --csv out.csv
  python simulate.py --list
"""
import argparse

import numpy as np
import torch

from motor_sim.config import FS, CHANNELS, FAULTS, FAULT_NAMES, CONDITION_NAMES, MIN_RPM_FOR_DIAGNOSIS
from motor_sim.signals import synthesize_window, synthesize_run
from motor_sim.features import extract_features, windows, WINDOW, FEATURE_NAMES
from motor_sim.model import MLP


def load_model(path):
    ck = torch.load(path, weights_only=False)
    m = MLP(len(ck["feature_names"]), len(ck["class_names"]), tuple(ck["hidden"]))
    m.load_state_dict(ck["state_dict"]); m.eval()
    return m, ck["mean"], ck["std"]


def predict(model, mean, std, feats):
    x = torch.tensor((feats - mean) / std, dtype=torch.float32)[None]
    with torch.no_grad():
        return torch.softmax(model(x), 1)[0].numpy()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fault", default="health", choices=FAULT_NAMES)
    ap.add_argument("--rpm", type=float, default=1500.0, help="commanded speed (drive setpoint), rpm")
    ap.add_argument("--torque", type=float, default=20.0,
                    help="brake torque, Nm (the 20/40 Nm of the file names; the shaft sees 0.7-6 Nm)")
    ap.add_argument("--condition", default="speed_circulation_20Nm_3000rpm", choices=CONDITION_NAMES)
    ap.add_argument("--run", action="store_true", help="simulate a whole operating profile instead of one window")
    ap.add_argument("--duration", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--model", default="models/mlp.pt")
    ap.add_argument("--csv", default=None, help="save raw channels to this CSV (dataset layout)")
    ap.add_argument("--list", action="store_true", help="list fault conditions and exit")
    a = ap.parse_args()

    if a.list:
        for f in FAULTS:
            print(f"{f.key:22s} [{f.group:10s}] {f.label} - {f.description}")
        return

    model, mean, std = load_model(a.model)
    if a.run:
        X, fr, torque, _ = synthesize_run(a.fault, a.condition, a.duration, a.seed)
        print(f"run: {a.fault} / {a.condition} / {a.duration:.0f} s  (true class: {a.fault})")
        print(f"{'t[s]':>6} {'rpm':>6} {'brake':>6}  prediction (probability)")
        for s, w in windows(X):
            rpm = fr[s:s + WINDOW].mean() * 60
            if rpm < MIN_RPM_FOR_DIAGNOSIS:
                print(f"{s / FS:6.1f} {rpm:6.0f} {torque[s:s + WINDOW].mean():6.1f}  (motor too slow, skipped)")
                continue
            p = predict(model, mean, std, extract_features(w))
            k = int(p.argmax())
            flag = "" if FAULT_NAMES[k] == a.fault else "   <-- miss"
            print(f"{s / FS:6.1f} {rpm:6.0f} {torque[s:s + WINDOW].mean():6.1f}  {FAULT_NAMES[k]} ({p[k]:.2f}){flag}")
    else:
        X = synthesize_window(a.fault, a.rpm, a.torque, WINDOW, a.seed)
        f = extract_features(X)
        p = predict(model, mean, std, f)
        print(f"window: {a.fault} at {a.rpm:.0f} rpm commanded, {a.torque:.0f} Nm brake")
        for k in np.argsort(p)[::-1][:5]:
            print(f"  {FAULT_NAMES[k]:22s} {p[k] * 100:5.1f}%")
        print("\nkey features:")
        for name in ("rpm", "torque_mean_nm", "fe_hz", "slip", "vib_h_rms", "vib_h_kurtosis", "vib_h_env_bpfo",
                     "vib_h_env_bpfi", "cur_unbalance", "cur_neg_seq", "cur_h3", "cur_env_mod"):
            print(f"  {name:18s} {f[FEATURE_NAMES.index(name)]:9.4f}")
    if a.csv:
        t = np.arange(X.shape[0]) / FS
        np.savetxt(a.csv, np.column_stack([t, X]), delimiter=",", fmt="%.6f",
                   header="time," + ",".join(CHANNELS), comments="")
        print(f"saved {a.csv}")


if __name__ == "__main__":
    main()
