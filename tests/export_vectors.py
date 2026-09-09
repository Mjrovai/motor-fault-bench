"""Export raw windows, Python features, and MLP probabilities so the JS port
(demo/js) can be checked with `node tests/check_js_port.mjs`."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from motor_sim.signals import synthesize_window
from motor_sim.features import extract_features, WINDOW
from simulate import load_model, predict

model, mean, std = load_model("models/mlp.pt")
cases = [("healthy", 1500, 20), ("bearing_inner_H", 3000, 40), ("broken_bar", 1000, 40),
         ("winding_L", 2000, 10), ("outer_H+static_ecc", 2500, 30), ("bearing_ball", 600, 20)]
out = []
for i, (f, rpm, T) in enumerate(cases):
    X = synthesize_window(f, rpm, T, WINDOW, seed=100 + i)
    feats = extract_features(X)
    out.append({"fault": f, "rpm": rpm, "torque": T, "X": X.astype(np.float32).T.tolist(),
                "features": feats.tolist(), "probs": predict(model, mean, std, feats).tolist()})
os.makedirs("tests/vectors", exist_ok=True)
with open("tests/vectors/windows.json", "w") as fh:
    json.dump(out, fh)
print("exported", len(out), "windows")
