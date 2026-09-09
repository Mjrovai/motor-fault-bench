// Port of motor_sim/signals.py for a single window (constant or ramping speed
// and torque). Returns 8 Float64Array channels in sensor volts.
var MotorSynth = (function () {
  var FS = 12800, TWO_PI = 2 * Math.PI;
  var SENS_TORQUE = 0.1, SENS_VIB = 0.1, SENS_CUR = 0.1, KEY_HIGH = 5.0, KEY_DUTY = 0.05;
  var MP = { polePairs: 2, bpfo: 3.585, bpfi: 5.415, bsf: 2.357, ftf: 0.398,
             iNoload: 1.5, iPerNm: 0.12, slipRef: 0.04, torqueRef: 40.0, gearTeeth: 29 };

  function RNG(seed) {                       // mulberry32 + Box-Muller
    var s = seed >>> 0, spare = null;
    function u() { s = (s + 0x6D2B79F5) >>> 0; var t = s; t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
    function n() { if (spare !== null) { var v = spare; spare = null; return v; }
      var a = u() || 1e-12, b = u(); var r = Math.sqrt(-2 * Math.log(a));
      spare = r * Math.sin(TWO_PI * b); return r * Math.cos(TWO_PI * b); }
    return { uniform: function (lo, hi) { return lo + (hi - lo) * u(); },
             normal: function (mu, sd) { return mu + sd * n(); } };
  }

  function sampleVariation(rng) {
    var gains = []; for (var i = 0; i < 8; i++) gains.push(1 + rng.normal(0, 0.03));
    return { noise: Math.exp(rng.normal(0, 0.25)), vibBase: Math.exp(rng.normal(0, 0.2)),
             faultGain: Math.exp(rng.normal(0, 0.15)), resHz: rng.uniform(3000, 4500),
             resTau: rng.uniform(0.4e-3, 0.8e-3), inherentUnbal: rng.uniform(0.005, 0.02),
             inherentEcc: rng.uniform(0.002, 0.008), inherentCurUnbal: rng.uniform(0.005, 0.02),
             curUnbalAngle: rng.uniform(0, TWO_PI), gains: gains, phase0: rng.uniform(0, TWO_PI),
             phaseE0: rng.uniform(0, TWO_PI), slipGain: Math.exp(rng.normal(0, 0.15)) };
  }

  function phase(freq, offset) {
    var n = freq.length, out = new Float64Array(n), acc = 0;
    for (var i = 0; i < n; i++) { acc += freq[i]; out[i] = TWO_PI * acc / FS + offset; }
    return out;
  }
  function impulseResponse(resHz, tau) {
    var n = Math.round(6 * tau * FS), h = new Float64Array(n);
    for (var i = 0; i < n; i++) { var t = i / FS; h[i] = Math.exp(-t / tau) * Math.sin(TWO_PI * resHz * t); }
    return h;
  }
  // Add impulses at integer crossings of `cycles`, each convolved with h.
  function addImpulses(out, cycles, amp, modulation, h, rng) {
    var n = cycles.length;
    for (var i = 1; i < n; i++) {
      if (Math.floor(cycles[i]) > Math.floor(cycles[i - 1])) {
        var period = 1 / Math.max(cycles[i] - cycles[i - 1], 1e-9);
        var idx = i + Math.round(rng.normal(0, 0.01) * period);
        if (idx < 0) idx = 0; if (idx >= n) idx = n - 1;
        var a = amp * (1 + 0.15 * rng.normal(0, 1)) * modulation[idx];
        for (var k = 0; k < h.length && idx + k < n; k++) out[idx + k] += a * h[k];
      }
    }
  }

  // mech: {unbalance, bent, static_ecc, dynamic_ecc, broken_bar, winding, volt_unbal, inner, outer, ball}
  function synthesize(fr, torque, mech, rng, v) {
    var n = fr.length, i, k;
    v = v || sampleVariation(rng);
    function g(key) { return (mech[key] || 0) * v.faultGain; }
    var slip = new Float64Array(n), fe = new Float64Array(n), speedNorm = new Float64Array(n),
        iRms = new Float64Array(n), loadNorm = new Float64Array(n);
    var iMax = MP.iNoload + MP.iPerNm * MP.torqueRef;
    for (i = 0; i < n; i++) {
      slip[i] = MP.slipRef * v.slipGain * Math.max(0.05, torque[i] / MP.torqueRef);
      fe[i] = MP.polePairs * fr[i] / (1 - slip[i]);
      speedNorm[i] = fr[i] / 50;
      iRms[i] = MP.iNoload + MP.iPerNm * torque[i];
      loadNorm[i] = iRms[i] / iMax;
    }
    var phiR = phase(fr, v.phase0), phiE = phase(fe, v.phaseE0);
    var f2s = new Float64Array(n); for (i = 0; i < n; i++) f2s[i] = 2 * slip[i] * fe[i];
    var phi2s = phase(f2s, 0);

    // key-phase
    var key = new Float64Array(n);
    for (i = 0; i < n; i++) { var frac = ((phiR[i] % TWO_PI) + TWO_PI) % TWO_PI / TWO_PI;
      key[i] = (frac < KEY_DUTY ? KEY_HIGH : 0) + rng.normal(0, 0.02); }

    // currents
    var cur = [new Float64Array(n), new Float64Array(n), new Float64Array(n)];
    var negW = 0.06 * g("winding"), negV = 0.25 * g("volt_unbal"), h3 = 0.03 * g("winding");
    var bb = g("broken_bar"), eccSb = v.inherentEcc + 0.004 * g("static_ecc") + 0.02 * g("dynamic_ecc");
    var phaseGain = [1 + 0.10 * g("winding"), 1, 1];
    for (k = 0; k < 3; k++) {
      var off = TWO_PI * k / 3, c = cur[k];
      for (i = 0; i < n; i++) {
        var amp = Math.SQRT2 * iRms[i], pe = phiE[i];
        var val = Math.cos(pe - off) * phaseGain[k]
          + v.inherentCurUnbal * Math.cos(pe + off + v.curUnbalAngle)
          + negW * Math.cos(pe + off) + negV * Math.cos(pe + off - Math.PI / 3)
          + h3 * Math.cos(3 * (pe - off)) + 0.015 * Math.cos(5 * (pe - off)) + 0.010 * Math.cos(7 * (pe - off))
          + eccSb * (Math.cos(pe - off - phiR[i]) + Math.cos(pe - off + phiR[i]));
        if (bb > 0) { var sb = 0.05 * bb * Math.min(Math.max(slip[i] / MP.slipRef, 0), 1.5);
          val += sb * (Math.cos(pe - off - phi2s[i]) + 0.6 * Math.cos(pe - off + phi2s[i])); }
        c[i] = amp * val + rng.normal(0, 0.01 * v.noise);
      }
    }

    // torque
    var trq = new Float64Array(n);
    var r2fe = 0.01 + 0.02 * g("winding") + 0.03 * g("volt_unbal") + 0.02 * g("static_ecc");
    var r1x = 0.005 + 0.01 * g("unbalance") + 0.01 * g("dynamic_ecc");
    for (i = 0; i < n; i++) {
      var T = torque[i];
      trq[i] = T + T * r2fe * Math.cos(2 * phiE[i]) + T * r1x * Math.cos(phiR[i])
        + (bb > 0 ? T * 0.04 * bb * Math.cos(phi2s[i]) : 0) + rng.normal(0, 0.05 * v.noise);
    }

    // vibration
    var vb = v.vibBase, h = impulseResponse(v.resHz, v.resTau);
    var radial = new Float64Array(n), axial = new Float64Array(n), gmf = new Float64Array(n);
    for (i = 0; i < n; i++) {
      var sn = speedNorm[i], ln = loadNorm[i];
      var a1 = v.inherentUnbal * vb * sn * sn + 0.15 * g("unbalance") * sn * sn + 0.05 * g("bent") * sn
             + 0.02 * g("static_ecc") * sn + 0.06 * g("dynamic_ecc") * sn;
      var a2 = 0.008 * vb * sn * sn + 0.04 * g("bent") * sn;
      var a2fe = 0.02 * vb * ln + 0.10 * g("static_ecc") * (0.5 + 0.5 * ln)
               + 0.04 * g("winding") * (0.5 + 0.5 * ln) + 0.03 * g("volt_unbal") * (0.5 + 0.5 * ln);
      var ax1 = 0.4 * (v.inherentUnbal * vb * sn * sn) + 0.03 * g("unbalance") * sn * sn + 0.12 * g("bent") * sn;
      var ax2 = 0.4 * (0.008 * vb * sn * sn) + 0.06 * g("bent") * sn;
      radial[i] = a1 * Math.cos(phiR[i]) + a2 * Math.cos(2 * phiR[i] + 0.7) + a2fe * Math.cos(2 * phiE[i] + 1.1);
      axial[i] = ax1 * Math.cos(phiR[i] + 0.3) + ax2 * Math.cos(2 * phiR[i] + 1.9) + 0.3 * a2fe * Math.cos(2 * phiE[i] + 0.4);
      if (g("dynamic_ecc") > 0) radial[i] += 0.02 * g("dynamic_ecc") * (Math.cos(2 * phiE[i] - phiR[i]) + Math.cos(2 * phiE[i] + phiR[i]));
      if (bb > 0) radial[i] += 0.02 * bb * sn * (Math.cos(phiR[i] - phi2s[i]) + Math.cos(phiR[i] + phi2s[i]));
      gmf[i] = 0.015 * vb * (0.5 + 0.5 * ln) * Math.cos(MP.gearTeeth * phiR[i]);
    }
    var cyc = new Float64Array(n), acc = 0;
    for (i = 0; i < n; i++) { acc += fr[i]; cyc[i] = acc / FS; }
    var scale = new Float64Array(n);
    for (i = 0; i < n; i++) scale[i] = Math.pow(Math.max(speedNorm[i], 0.02), 0.7) * (0.7 + 0.3 * loadNorm[i]);
    var imp = new Float64Array(n), tmp = new Float64Array(n), mod;
    if (g("outer") > 0) { for (i = 0; i < n; i++) tmp[i] = MP.bpfo * cyc[i]; addImpulses(imp, tmp, 0.14 * g("outer"), scale, h, rng); }
    if (g("inner") > 0) { mod = new Float64Array(n); for (i = 0; i < n; i++) { tmp[i] = MP.bpfi * cyc[i]; mod[i] = scale[i] * (1 + 0.7 * Math.cos(phiR[i] + 0.5)); }
      addImpulses(imp, tmp, 0.14 * g("inner"), mod, h, rng); }
    if (g("ball") > 0) { mod = new Float64Array(n); for (i = 0; i < n; i++) { tmp[i] = 2 * MP.bsf * cyc[i]; mod[i] = scale[i] * (1 + 0.6 * Math.cos(TWO_PI * MP.ftf * cyc[i])); }
      addImpulses(imp, tmp, 0.14 * g("ball"), mod, h, rng); }
    // colored noise: white noise through the resonance, scaled to 0.004 g rms
    var colored = new Float64Array(n), wn = new Float64Array(n);
    for (i = 0; i < n; i++) wn[i] = rng.normal(0, 1);
    for (i = 0; i < n; i++) { var s = 0; for (k = 0; k < h.length && k <= i; k++) s += wn[i - k] * h[k]; colored[i] = s; }
    var ss = 0; for (i = 0; i < n; i++) ss += colored[i] * colored[i];
    var cs = 0.004 * v.noise * vb / (Math.sqrt(ss / n) + 1e-12);
    var wsd = 0.008 * v.noise * vb;
    var vibH = new Float64Array(n), vibV = new Float64Array(n), vibA = new Float64Array(n), c04 = Math.cos(0.4);
    for (i = 0; i < n; i++) {
      var cn = colored[i] * cs;
      vibH[i] = (radial[i] + gmf[i]) + imp[i] + rng.normal(0, wsd) + cn;
      vibV[i] = 0.85 * (radial[i] * c04 + gmf[i]) + 0.85 * imp[i] + rng.normal(0, wsd) + 0.8 * cn;
      vibA[i] = axial[i] + 0.3 * gmf[i] + 0.35 * imp[i] + 0.7 * rng.normal(0, wsd) + 0.4 * cn;
    }
    var gn = v.gains, X = [key, new Float64Array(n), new Float64Array(n), new Float64Array(n), new Float64Array(n),
                           new Float64Array(n), new Float64Array(n), new Float64Array(n)];
    for (i = 0; i < n; i++) {
      X[1][i] = trq[i] * SENS_TORQUE * gn[1];
      X[2][i] = vibH[i] * SENS_VIB * gn[2]; X[3][i] = vibA[i] * SENS_VIB * gn[3]; X[4][i] = vibV[i] * SENS_VIB * gn[4];
      X[5][i] = cur[0][i] * SENS_CUR * gn[5]; X[6][i] = cur[1][i] * SENS_CUR * gn[6]; X[7][i] = cur[2][i] * SENS_CUR * gn[7];
    }
    return X;
  }

  function synthesizeWindow(mech, rpm0, rpm1, T0, T1, n, seed, v) {
    var rng = RNG(seed), fr = new Float64Array(n), tq = new Float64Array(n);
    for (var i = 0; i < n; i++) { var u = n > 1 ? i / (n - 1) : 0; fr[i] = (rpm0 + (rpm1 - rpm0) * u) / 60; tq[i] = T0 + (T1 - T0) * u; }
    return synthesize(fr, tq, mech, rng, v || sampleVariation(rng));
  }
  return { FS: FS, MP: MP, RNG: RNG, sampleVariation: sampleVariation, synthesize: synthesize, synthesizeWindow: synthesizeWindow };
})();
if (typeof module !== "undefined") module.exports = MotorSynth;
