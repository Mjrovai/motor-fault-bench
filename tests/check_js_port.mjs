// node tests/check_js_port.mjs  -- compares demo/js against Python reference vectors
import { createRequire } from "module"; import fs from "fs";
const require = createRequire(import.meta.url);
const F = require("../demo/js/features.js"), M = require("../demo/js/mlp.js"), S = require("../demo/js/synth.js");
const model = JSON.parse(fs.readFileSync("models/mlp.json")), vecs = JSON.parse(fs.readFileSync("tests/vectors/windows.json"));
const ref = JSON.parse(fs.readFileSync("tests/vectors/synth.json"));
let worstF = 0, worstP = 0, ok = true;
// 1. feature extractor and MLP on Python-synthesized windows
for (const v of vecs) {
  const X = v.X.map(ch => Float64Array.from(ch));
  const { features } = F.extract(X);
  let wf = 0, wname = "";
  features.forEach((f, i) => { const d = Math.abs(f - v.features[i]) / (Math.abs(v.features[i]) + 1e-3); if (d > wf) { wf = d; wname = F.NAMES[i]; } });
  const p = M.predict(model, features);
  let wp = 0; p.forEach((q, i) => wp = Math.max(wp, Math.abs(q - v.probs[i])));
  const pred = model.class_names[p.indexOf(Math.max(...p))];
  const pyPred = model.class_names[v.probs.indexOf(Math.max(...v.probs))];
  console.log(`${v.fault.padEnd(44)} rpm ${String(v.rpm).padStart(4)}  feat rel err ${wf.toExponential(2)} (${wname})  prob abs err ${wp.toExponential(2)}  js pred ${pred}`);
  worstF = Math.max(worstF, wf); worstP = Math.max(worstP, wp);
  if (pred !== pyPred) ok = false;
}
// 2. synthesizer constants identical to Python
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const close = (a, b) => typeof a === "number" ? Math.abs(a - b) < 1e-12 : Array.isArray(a) ? a.length === b.length && a.every((x, i) => close(x, b[i])) : typeof a === "object" ? Object.keys(a).every(k => close(a[k], b[k])) : a === b;
let constOk = true;
for (const [k, v] of Object.entries(ref.const)) {
  const js = k === "K" ? S.K : k === "MP" ? Object.fromEntries(Object.keys(v).map(q => [q, S.MP[q]])) : S.CONST[k];
  const good = close(v, js);
  if (!good) { console.log(`constant mismatch: ${k}`); constOk = false; }
}
console.log(`synthesizer constants match Python: ${constOk}`);
// 3. JS synthesizer: same feature distribution as Python, and classified by the model
const keyFeats = ["vib_h_rms", "vib_a_rms", "vib_v_rms", "vib_h_amp_1x", "vib_a_amp_1x", "vib_h_amp_2x", "vib_h_hf_rms",
  "vib_h_env_bpfo", "vib_h_env_bpfi", "vib_h_env_2bsf", "cur_rms_a", "cur_unbalance", "cur_neg_seq", "cur_h3", "cur_h5",
  "cur_sb_fr", "cur_env_mod", "trq_ripple", "trq_amp_2fe", "torque_mean_nm", "slip"];
let worstD = 0, worstDname = "", nHit = 0;
for (const [ci, name] of model.class_names.entries()) {
  const feats = [];
  for (let s = 0; s < 16; s++) feats.push(F.extract(S.synthesizeWindow(model.class_mech[ci], 2000, 2000, 40, 40, F.N, 700 + 31 * ci + s)).features);
  const med = F.NAMES.map((_, i) => { const a = feats.map(f => f[i]).sort((x, y) => x - y); return (a[7] + a[8]) / 2; });
  const py = ref.median_features_2000rpm_40Nm[name];
  // log10 features: difference in decades; torque and slip: relative difference
  keyFeats.forEach(k => { const i = F.NAMES.indexOf(k), rel = k === "torque_mean_nm" || k === "slip";
    const d = rel ? Math.abs(med[i] - py[i]) / Math.abs(py[i]) : Math.abs(med[i] - py[i]); if (d > worstD) { worstD = d; worstDname = `${name} ${k} js ${med[i].toFixed(3)} py ${py[i].toFixed(3)}`; } });
  const p = M.predict(model, med), k = p.indexOf(Math.max(...p)); if (k === ci) nHit++;
  console.log(`synth ${name.padEnd(44)} -> ${model.class_names[k].padEnd(44)} ${(p[k] * 100).toFixed(1)}%${k === ci ? "" : "   <-- miss"}`);
}
console.log(`\nworst feature rel err ${worstF.toExponential(2)}, worst prob abs err ${worstP.toExponential(2)}, all vector preds match: ${ok}`);
console.log(`JS vs Python synthesizer, worst median difference on key features: ${worstD.toFixed(3)} (${worstDname})`);
console.log(`JS-synthesized classes recognized (median of 16 windows): ${nHit}/${model.class_names.length}`);
if (worstF > 1e-4 || worstP > 1e-4 || !ok || !constOk || worstD > 0.25) { console.log("FAIL"); process.exit(1); } else console.log("PASS");
