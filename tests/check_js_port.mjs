// node tests/check_js_port.mjs  -- compares demo/js against Python reference vectors
import { createRequire } from "module"; import fs from "fs";
const require = createRequire(import.meta.url);
const F = require("../demo/js/features.js"), M = require("../demo/js/mlp.js"), S = require("../demo/js/synth.js");
const model = JSON.parse(fs.readFileSync("models/mlp.json")), vecs = JSON.parse(fs.readFileSync("tests/vectors/windows.json"));
let worstF = 0, worstP = 0, ok = true;
for (const v of vecs) {
  const X = v.X.map(ch => Float64Array.from(ch));
  const { features } = F.extract(X);
  let wf = 0, wname = "";
  features.forEach((f, i) => { const d = Math.abs(f - v.features[i]) / (Math.abs(v.features[i]) + 1e-3); if (d > wf) { wf = d; wname = F.NAMES[i]; } });
  const p = M.predict(model, features);
  let wp = 0; p.forEach((q, i) => wp = Math.max(wp, Math.abs(q - v.probs[i])));
  const pred = model.class_names[p.indexOf(Math.max(...p))];
  console.log(`${v.fault.padEnd(20)} rpm ${String(v.rpm).padStart(4)}  feat rel err ${wf.toExponential(2)} (${wname})  prob abs err ${wp.toExponential(2)}  js pred ${pred}`);
  worstF = Math.max(worstF, wf); worstP = Math.max(worstP, wp);
  if (pred !== v.fault) ok = false;
}
// JS synthesizer round trip: synthesize in JS, classify in JS
for (const [ci, name] of model.class_names.entries()) {
  const X = S.synthesizeWindow(model.class_mech[ci], 1800, 1800, 30, 30, F.N, 7 + ci);
  const p = M.predict(model, F.extract(X).features), k = p.indexOf(Math.max(...p));
  console.log(`synth ${name.padEnd(20)} -> ${model.class_names[k].padEnd(20)} ${(p[k] * 100).toFixed(1)}%${k === ci ? "" : "   <-- miss"}`);
}
console.log(`\nworst feature rel err ${worstF.toExponential(2)}, worst prob abs err ${worstP.toExponential(2)}, all vector preds match: ${ok}`);
if (worstF > 1e-4 || worstP > 1e-4 || !ok) { console.log("FAIL"); process.exit(1); } else console.log("PASS");
