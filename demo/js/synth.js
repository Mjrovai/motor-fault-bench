// Port of motor_sim/signals.py for a single window (constant or ramping speed
// and torque). Returns 8 Float64Array channels in sensor volts.
// Inputs: commanded speed [Hz] (drive setpoint) and brake torque [Nm], as in Python.
// The constants below must match signals.py and config.py; tests/check_js_port.mjs checks them.
var MotorSynth = (function () {
  var FS = 12800, TWO_PI = 2 * Math.PI;
  var SENS_TORQUE = 0.1, SENS_VIB = 0.1, SENS_CUR = 0.1, KEY_HIGH = 4.0, KEY_DUTY = 0.05;
  var MP = { polePairs: 1, bpfo: 3.585, bpfi: 5.415, bsf: 2.357, ftf: 0.398,
             fePerRpmCmd: 1.0027 / 60, slipHzPerNm: 0.11, iMag: 1.55, iPerNm: 0.30, torqueRef: 6.0,
             brakeNm: [0, 15, 20, 30, 40], shaftNm: [0.7, 1.75, 2.3, 4.3, 5.95], gearTeeth: 29 };
  var VIB_RPM = [0, 200, 462, 965, 1464, 1961, 2468, 2970, 3200];
  var VIB_BROADBAND = { h: [0, 0.01, 0.056, 0.305, 0.72, 0.92, 0.78, 1.165, 1.2],
                        a: [0, 0.01, 0.066, 0.263, 0.40, 1.215, 1.316, 0.67, 0.7],
                        v: [0, 0.01, 0.043, 0.134, 0.277, 0.66, 1.147, 0.914, 0.95] };
  var VIB_GMF = { h: [0, 0, 0.001, 0.027, 0.046, 0.365, 0.285, 0.388, 0.39],
                  a: [0, 0, 0.002, 0.029, 0.213, 1.129, 1.754, 0.129, 0.13],
                  v: [0, 0, 0.001, 0.027, 0.099, 0.271, 0.121, 0.219, 0.22] };
  var VIB_GMF2 = { h: [0, 0, 0.004, 0.041, 0.047, 0.381, 0.015, 0.026, 0.026],
                   a: [0, 0, 0.004, 0.163, 0.096, 0.018, 0.004, 0.040, 0.040],
                   v: [0, 0, 0.001, 0.014, 0.020, 0.043, 0.021, 0.060, 0.060] };
  var VIB_1X = { h: [0, 0, 0.001, 0.0015, 0.0037, 0.0079, 0.0137, 0.0653, 0.07],
                 a: [0, 0, 0.003, 0.0016, 0.0038, 0.0093, 0.0072, 0.0109, 0.011],
                 v: [0, 0, 0.001, 0.005, 0.003, 0.003, 0.002, 0.012, 0.012] };
  var VIB_2X = { h: [0, 0, 0.0002, 0.0012, 0.004, 0.0039, 0.0042, 0.006, 0.006],
                 a: [0, 0, 0.0003, 0.0006, 0.0022, 0.0014, 0.006, 0.006, 0.006],
                 v: [0, 0, 0.0002, 0.0004, 0.003, 0.001, 0.0022, 0.0055, 0.0055] };
  var VIB_RESONANCES = {
    h: [[1850, 200, 1.0], [1500, 200, 0.25], [2500, 300, 0.15], [3500, 500, 0.15], [4500, 500, 0.10], [500, 150, 0.06]],
    a: [[1150, 200, 1.0], [1500, 250, 0.35], [850, 150, 0.35], [3500, 500, 0.17], [4500, 500, 0.13]],
    v: [[4300, 500, 1.0], [3500, 400, 0.7], [1100, 200, 0.45], [1900, 300, 0.25], [800, 150, 0.3]] };
  var CUR_HARMONICS = [[2, 0.003], [3, 0.003], [4, 0.0015], [5, 0.007], [7, 0.006]];
  var K = { outer: 1.5, inner: 1.0, ball: 1.2, bearing_mod: 0.5, bb_sb: 0.017, bb_ax1x: 0.0,
            bent_1x: 0.5, bent_ax1x: 0.9, dyn_1x: 0.4, dyn_ax1x: 0.8, dyn_sb: 0.0005, dyn_neg: 0.002, dyn_t2fe: 0.0002,
            st_h3: 0.0042, st_sb: 0.0025, st_neg: 0.0025, st_2fe: 1.5, wd_h5: 0.0035, wd_neg: 0.001, wd_2fe: 3.0,
            vu_neg: 0.22, vu_h3: 0.035, vu_2fe: 4.0, vu_t2fe: 0.0008 };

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
    var i, gains = [], vibAxis = [], vibLines = [], harm = [], harmPhase = [], lfHz = [], lfPhase = [];
    for (i = 0; i < 3; i++) vibAxis.push(Math.exp(rng.normal(0, 0.10)));
    for (i = 0; i < 4; i++) vibLines.push(Math.exp(rng.normal(0, 0.30)));
    for (i = 0; i < CUR_HARMONICS.length; i++) { harm.push(Math.exp(rng.normal(0, 0.3))); harmPhase.push(rng.uniform(0, TWO_PI)); }
    for (i = 0; i < 3; i++) { lfHz.push(rng.uniform(0.2, 5.0)); lfPhase.push(rng.uniform(0, TWO_PI)); }
    // 3% sensor-gain spread, but the three current clamps agree within 0.3%
    for (i = 0; i < 8; i++) gains.push(1 + rng.normal(0, i >= 5 ? 0.003 : 0.03));
    return { noise: Math.exp(rng.normal(0, 0.2)), vibBase: Math.exp(rng.normal(0, 0.15)), vibAxis: vibAxis,
             vibLines: vibLines, faultGain: Math.exp(rng.normal(0, 0.15)), resHz: rng.uniform(3000, 4500),
             inherentEcc: rng.uniform(0.001, 0.003), inherentCurUnbal: rng.uniform(0.0015, 0.004),
             curUnbalAngle: rng.uniform(0, TWO_PI), harm: harm, harmPhase: harmPhase, lfHz: lfHz, lfPhase: lfPhase,
             gains: gains, inherentInner: rng.uniform(0.02, 0.12), phase0: rng.uniform(0, TWO_PI),
             phaseE0: rng.uniform(0, TWO_PI), slipGain: Math.exp(rng.normal(0, 0.08)),
             torqueGain: Math.exp(rng.normal(0, 0.04)) };
  }

  function interp(x, xp, fp) {
    if (x <= xp[0]) return fp[0];
    for (var i = 1; i < xp.length; i++) if (x <= xp[i]) return fp[i - 1] + (fp[i] - fp[i - 1]) * (x - xp[i - 1]) / (xp[i] - xp[i - 1]);
    return fp[fp.length - 1];
  }
  function shaftTorque(brake) { return interp(brake, MP.brakeNm, MP.shaftNm); }
  function phase(freq, offset) {
    var n = freq.length, out = new Float64Array(n), acc = 0;
    for (var i = 0; i < n; i++) { acc += freq[i]; out[i] = TWO_PI * acc / FS + offset; }
    return out;
  }
  function normalize(y) {
    var n = y.length, m = 0, s = 0, i;
    for (i = 0; i < n; i++) m += y[i]; m /= n;
    for (i = 0; i < n; i++) s += (y[i] - m) * (y[i] - m);
    var k = 1 / (Math.sqrt(s / n) + 1e-12);
    for (i = 0; i < n; i++) y[i] *= k;
    return y;
  }
  // two-pole band-pass resonator (zeros at DC and FS/2), unit-rms output
  function resonator(x, f0, bw) {
    var n = x.length, y = new Float64Array(n), r = Math.exp(-Math.PI * bw / FS);
    var c1 = 2 * r * Math.cos(TWO_PI * f0 / FS), c2 = -r * r, x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    for (var i = 0; i < n; i++) { var v = x[i] - x2 + c1 * y1 + c2 * y2; y[i] = v; x2 = x1; x1 = x[i]; y2 = y1; y1 = v; }
    return normalize(y);
  }
  function broadband(white, ax) {
    var n = white.length, out = new Float64Array(n), res = VIB_RESONANCES[ax];
    for (var k = 0; k < res.length; k++) { var y = resonator(white, res[k][0], res[k][1]), w = res[k][2];
      for (var i = 0; i < n; i++) out[i] += w * y[i]; }
    return normalize(out);
  }
  function whiteNoise(rng, n) { var w = new Float64Array(n); for (var i = 0; i < n; i++) w[i] = rng.normal(0, 1); return w; }

  // mech: {bent, static_ecc, dynamic_ecc, broken_bar, winding, volt_unbal, inner, outer, ball}
  function synthesize(speedCmd, brake, mech, rng, v) {
    var n = speedCmd.length, i, k, j;
    v = v || sampleVariation(rng);
    function g(key) { return (mech[key] || 0) * v.faultGain; }
    var T = new Float64Array(n), fe = new Float64Array(n), fr = new Float64Array(n), slip = new Float64Array(n),
        rpm = new Float64Array(n), loadNorm = new Float64Array(n), lf = new Float64Array(n), iRms = new Float64Array(n);
    for (i = 0; i < n; i++) {
      T[i] = shaftTorque(brake[i]) * v.torqueGain;
      fe[i] = Math.max(MP.polePairs * speedCmd[i] * 60 * MP.fePerRpmCmd, 0.5);
      var fSlip = Math.min(MP.slipHzPerNm * T[i] * v.slipGain, 0.5 * fe[i]);
      slip[i] = fSlip / fe[i]; fr[i] = (fe[i] - fSlip) / MP.polePairs; rpm[i] = fr[i] * 60;
      loadNorm[i] = T[i] / MP.torqueRef;
      var t = i / FS, s = 0;
      for (k = 0; k < 3; k++) s += Math.cos(TWO_PI * v.lfHz[k] * t + v.lfPhase[k]);
      lf[i] = s / Math.sqrt(1.5);
      iRms[i] = Math.sqrt(MP.iMag * MP.iMag + MP.iPerNm * MP.iPerNm * T[i] * T[i]) * (1 + 0.004 * lf[i]);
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
    var negF = K.wd_neg * g("winding") + K.st_neg * g("static_ecc") + K.dyn_neg * g("dynamic_ecc");
    var negV = K.vu_neg * g("volt_unbal"), bb = g("broken_bar");
    var extra = { 3: K.st_h3 * g("static_ecc") + K.vu_h3 * g("volt_unbal"), 5: K.wd_h5 * g("winding") };
    var hAmp = CUR_HARMONICS.map(function (h, q) { return h[1] * v.harm[q] + (extra[h[0]] || 0); });
    var eccSb = v.inherentEcc + K.st_sb * g("static_ecc") + K.dyn_sb * g("dynamic_ecc");
    for (k = 0; k < 3; k++) {
      var off = TWO_PI * k / 3, c = cur[k];
      for (i = 0; i < n; i++) {
        var amp = Math.SQRT2 * iRms[i], pe = phiE[i], th = pe - off;
        var val = Math.cos(th) + v.inherentCurUnbal * Math.cos(pe + off + v.curUnbalAngle)
          + negF * Math.cos(pe + off) + negV * Math.cos(pe + off - Math.PI / 3);
        for (var q = 0; q < CUR_HARMONICS.length; q++) val += hAmp[q] * Math.cos(CUR_HARMONICS[q][0] * th + v.harmPhase[q]);
        if (bb > 0) { var sb = K.bb_sb * bb * Math.min(Math.max(loadNorm[i], 0.1), 1.2);
          val += sb * (Math.cos(th - phi2s[i]) + 0.6 * Math.cos(th + phi2s[i])); }
        val += eccSb * (Math.cos(th - phiR[i]) + Math.cos(th + phiR[i]));
        c[i] = amp * val + rng.normal(0, 0.003 * v.noise);
      }
    }

    // torque (shaft)
    var trq = new Float64Array(n), t2fe = 0.0002 + K.dyn_t2fe * g("dynamic_ecc") + K.vu_t2fe * g("volt_unbal");
    for (i = 0; i < n; i++) {
      var tt = i / FS;
      trq[i] = T[i] * (1 + 0.0015 * lf[i] + t2fe * Math.cos(2 * phiE[i]) + 0.001 * Math.cos(phiR[i]))
        + (bb > 0 ? T[i] * 0.001 * bb * Math.cos(phi2s[i]) : 0)
        + 0.02 * Math.sin(TWO_PI * 1002.8 * tt) + 0.02 * Math.sin(TWO_PI * 4000 * tt + 1.0)
        + rng.normal(0, 0.02 * v.noise);
    }

    // vibration (g)
    var ln = v.vibLines, vib = {}, axes = ["h", "a", "v"], amNorm = 1 / Math.sqrt(1.03125);
    for (j = 0; j < 3; j++) {
      var ax = axes[j], base = v.vibBase * v.vibAxis[j], y = new Float64Array(n);
      var bbW = broadband(whiteNoise(rng, n), ax);
      var m1 = ax === "a" ? 1 + K.bent_ax1x * g("bent") + K.dyn_ax1x * g("dynamic_ecc") + K.bb_ax1x * bb
                          : 1 + K.bent_1x * g("bent") + K.dyn_1x * g("dynamic_ecc");
      var m2fe = K.st_2fe * g("static_ecc") + K.wd_2fe * g("winding") + K.vu_2fe * g("volt_unbal");
      for (i = 0; i < n; i++) {
        var r = rpm[i], a1 = interp(r, VIB_RPM, VIB_1X[ax]) * ln[0] * m1, a2 = interp(r, VIB_RPM, VIB_2X[ax]) * ln[1];
        var a2fe = interp(r, VIB_RPM, VIB_2X[ax]) * m2fe * (0.5 + 0.5 * loadNorm[i]);
        var val2 = a1 * Math.cos(phiR[i] + 0.3 * j) + a2 * Math.cos(2 * phiR[i] + 0.7 + j)
          + a2fe * Math.cos(2 * phiE[i] + 1.1 + 0.5 * j)
          + base * (interp(r, VIB_RPM, VIB_GMF[ax]) * ln[2] * Math.cos(MP.gearTeeth * phiR[i] + j)
                    + interp(r, VIB_RPM, VIB_GMF2[ax]) * ln[3] * Math.cos(2 * MP.gearTeeth * phiR[i] + 2 * j));
        if (bb > 0 && ax !== "a") val2 += 0.3 * a1 * bb * (Math.cos(phiR[i] - phi2s[i]) + Math.cos(phiR[i] + phi2s[i]));
        var am = 1 + 0.25 * Math.cos(phiR[i] + 0.9 * j);
        y[i] = val2 + base * interp(r, VIB_RPM, VIB_BROADBAND[ax]) * am * amNorm * bbW[i];
      }
      vib[ax] = y;
    }
    // bearing defects: resonance noise amplitude-modulated at the defect frequency
    var carrier = resonator(whiteNoise(rng, n), v.resHz, 1000), imp = new Float64Array(n), acc = 0, mBr = K.bearing_mod;
    var gOut = g("outer"), gIn = g("inner") + v.inherentInner, gBall = g("ball");
    for (i = 0; i < n; i++) {
      acc += fr[i]; var cyc = acc / FS;
      var scale = Math.pow(Math.min(Math.max(rpm[i] / 3000, 0.02), 1.2), 1.5) * (0.8 + 0.2 * loadNorm[i]);
      var env = K.inner * gIn * (1 + mBr * Math.cos(TWO_PI * MP.bpfi * cyc)) * (1 + 0.4 * Math.cos(phiR[i] + 0.5));
      if (gOut > 0) env += K.outer * gOut * (1 + mBr * Math.cos(TWO_PI * MP.bpfo * cyc));
      if (gBall > 0) env += K.ball * gBall * (1 + mBr * Math.cos(TWO_PI * 2 * MP.bsf * cyc)) * (1 + 0.6 * Math.cos(TWO_PI * MP.ftf * cyc));
      imp[i] = scale * env * carrier[i];
    }

    var gn = v.gains, X = [key, new Float64Array(n), new Float64Array(n), new Float64Array(n), new Float64Array(n),
                           new Float64Array(n), new Float64Array(n), new Float64Array(n)];
    for (i = 0; i < n; i++) {
      X[1][i] = trq[i] * SENS_TORQUE * gn[1];
      X[2][i] = (vib.h[i] + imp[i]) * SENS_VIB * gn[2];
      X[3][i] = (vib.a[i] + 0.35 * imp[i]) * SENS_VIB * gn[3];
      X[4][i] = (vib.v[i] + 0.85 * imp[i]) * SENS_VIB * gn[4];
      X[5][i] = cur[0][i] * SENS_CUR * gn[5]; X[6][i] = cur[1][i] * SENS_CUR * gn[6]; X[7][i] = cur[2][i] * SENS_CUR * gn[7];
    }
    return X;
  }

  // Operating profiles measured on the real recordings (config.py)
  var TORQUE_PROFILE = [[0, 0], [0.033, 0], [0.100, 1], [0.311, 1], [0.378, 0.75], [0.600, 0.75], [0.644, 1], [0.856, 1], [0.922, 0], [1, 0]];
  var SPEED_PROFILE = [[0, 0.10, 0], [0.100, 1, 0], [0.322, 1, 0], [0.378, 1, -500], [0.600, 1, -500], [0.644, 1, 0], [0.878, 1, 0], [0.978, 0.12, 0], [1, 0.10, 0]];
  function profilePoint(family, peakRpm, brakeNm, u) {
    if (family === "torque_circulation")
      return { rpm: peakRpm, T: brakeNm * interp(u, TORQUE_PROFILE.map(function (p) { return p[0]; }), TORQUE_PROFILE.map(function (p) { return p[1]; })) };
    return { rpm: interp(u, SPEED_PROFILE.map(function (p) { return p[0]; }), SPEED_PROFILE.map(function (p) { return p[1] * peakRpm + p[2]; })), T: brakeNm };
  }

  function synthesizeWindow(mech, rpm0, rpm1, T0, T1, n, seed, v) {
    var rng = RNG(seed), sp = new Float64Array(n), tq = new Float64Array(n);
    for (var i = 0; i < n; i++) { var u = n > 1 ? i / (n - 1) : 0; sp[i] = (rpm0 + (rpm1 - rpm0) * u) / 60; tq[i] = T0 + (T1 - T0) * u; }
    return synthesize(sp, tq, mech, rng, v || sampleVariation(rng));
  }
  return { FS: FS, MP: MP, K: K, CONST: { VIB_RPM: VIB_RPM, VIB_BROADBAND: VIB_BROADBAND, VIB_GMF: VIB_GMF, VIB_GMF2: VIB_GMF2,
           VIB_1X: VIB_1X, VIB_2X: VIB_2X, VIB_RESONANCES: VIB_RESONANCES, CUR_HARMONICS: CUR_HARMONICS,
           TORQUE_PROFILE: TORQUE_PROFILE, SPEED_PROFILE: SPEED_PROFILE },
           RNG: RNG, sampleVariation: sampleVariation, synthesize: synthesize, synthesizeWindow: synthesizeWindow,
           profilePoint: profilePoint, shaftTorque: shaftTorque };
})();
if (typeof module !== "undefined") module.exports = MotorSynth;
