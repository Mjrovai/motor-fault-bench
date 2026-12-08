"""Export raw windows, Python features, and MLP probabilities so the JS port
(demo/js) can be checked with `node tests/check_js_port.mjs`. Also exports the
synthesizer constants and per-class median features of Python-synthesized
windows, so the JS synthesizer can be checked against the Python one."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from motor_sim import signals
from motor_sim.config import FAULTS, MotorParams, TORQUE_PROFILE, SPEED_PROFILE
from motor_sim.signals import synthesize_window
from motor_sim.features import extract_features, WINDOW
from simulate import load_model, predict

model, mean, std = load_model("models/mlp.pt")
cases = [("health", 1500, 20), ("bearing_inner_H", 3000, 40), ("broken_bar", 1000, 40),
         ("voltage_unbalance_L", 2000, 10), ("static_eccentricity_H_and_bearing_outer_H", 2500, 30),
         ("bearing_ball_L", 2000, 20)]
out = []
for i, (f, rpm, T) in enumerate(cases):
    X = synthesize_window(f, rpm, T, WINDOW, seed=100 + i)
    feats = extract_features(X)
    out.append({"fault": f, "rpm": rpm, "torque": T, "X": X.astype(np.float32).T.tolist(),
                "features": feats.tolist(), "probs": predict(model, mean, std, feats).tolist()})
mp = MotorParams()
const = {"K": signals.K, "VIB_RPM": signals.VIB_RPM, "VIB_BROADBAND": signals.VIB_BROADBAND,
         "VIB_GMF": signals.VIB_GMF, "VIB_GMF2": signals.VIB_GMF2, "VIB_1X": signals.VIB_1X, "VIB_2X": signals.VIB_2X,
         "VIB_RESONANCES": {k: [list(r) for r in v] for k, v in signals.VIB_RESONANCES.items()},
         "CUR_HARMONICS": [list(h) for h in signals.CUR_HARMONICS],
         "TORQUE_PROFILE": [list(p) for p in TORQUE_PROFILE], "SPEED_PROFILE": [list(p) for p in SPEED_PROFILE],
         "MP": {"polePairs": mp.pole_pairs, "fePerRpmCmd": mp.fe_per_rpm_cmd, "slipHzPerNm": mp.slip_hz_per_nm,
                "iMag": mp.i_mag_rms, "iPerNm": mp.i_per_nm, "torqueRef": mp.torque_ref,
                "brakeNm": list(mp.brake_nm), "shaftNm": list(mp.shaft_nm), "gearTeeth": mp.gear_teeth_1}}
# per-class median features of Python-synthesized windows at 2000 rpm, 40 Nm brake
dist = {f.key: np.median([extract_features(synthesize_window(f.key, 2000, 40, WINDOW, seed=500 + s))
                          for s in range(16)], 0).tolist() for f in FAULTS}
os.makedirs("tests/vectors", exist_ok=True)
with open("tests/vectors/windows.json", "w") as fh:
    json.dump(out, fh)
with open("tests/vectors/synth.json", "w") as fh:
    json.dump({"const": const, "median_features_2000rpm_40Nm": dist}, fh)
print("exported", len(out), "windows, synthesizer constants, and", len(dist), "class medians")
