// Line-by-line port of motor_sim/features.py (window = 16384 samples).
var MotorFeatures = (function () {
  var FS = 12800, N = 16384, DF = FS / N, EPS = 1e-6;
  var SENS_TORQUE = 0.1, SENS_VIB = 0.1, SENS_CUR = 0.1, KEY_HIGH = 4.0;
  var MP = { polePairs: 1, bpfo: 3.585, bpfi: 5.415, bsf: 2.357, ftf: 0.398 };
  var HANN = new Float64Array(N), HANN_SUM = 0;
  for (var i = 0; i < N; i++) { HANN[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / N); HANN_SUM += HANN[i]; }

  // in-place iterative radix-2 FFT; sign=-1 forward, +1 inverse (unnormalized)
  function fft(re, im, sign) {
    var n = re.length, j = 0, k, m, i, t;
    for (i = 1; i < n; i++) {
      var bit = n >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit;
      if (i < j) { t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; }
    }
    for (var len = 2; len <= n; len <<= 1) {
      var ang = sign * 2 * Math.PI / len, wr = Math.cos(ang), wi = Math.sin(ang);
      for (i = 0; i < n; i += len) {
        var cr = 1, ci = 0;
        for (k = 0; k < len / 2; k++) {
          var a = i + k, b = a + len / 2;
          var xr = re[b] * cr - im[b] * ci, xi = re[b] * ci + im[b] * cr;
          re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi;
          t = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = t;
        }
      }
    }
  }
  function mean(x) { var s = 0; for (var i = 0; i < x.length; i++) s += x[i]; return s / x.length; }
  function ampSpectrum(x) {           // single-sided amplitude spectrum with Hann window
    var m = mean(x), re = new Float64Array(N), im = new Float64Array(N);
    for (var i = 0; i < N; i++) re[i] = (x[i] - m) * HANN[i];
    fft(re, im, -1);
    var out = new Float64Array(N / 2 + 1);
    for (i = 0; i <= N / 2; i++) out[i] = 2 * Math.hypot(re[i], im[i]) / HANN_SUM;
    return out;
  }
  function peak(spec, f, tol) {
    if (tol === undefined) tol = 2;
    if (f <= 0) return 0;
    var c = Math.round(f / DF), lo = Math.max(1, c - tol), hi = Math.min(spec.length - 1, c + tol);
    if (lo > hi) return 0;
    var mx = 0; for (var i = lo; i <= hi; i++) if (spec[i] > mx) mx = spec[i];
    return mx;
  }
  function bandRms(x, fLo, fHi) {
    var m = mean(x), re = new Float64Array(N), im = new Float64Array(N);
    for (var i = 0; i < N; i++) re[i] = x[i] - m;
    fft(re, im, -1);
    var s = 0;
    for (i = 0; i <= N / 2; i++) { var f = i * DF; if (f >= fLo && f < fHi) s += re[i] * re[i] + im[i] * im[i]; }
    return Math.sqrt(2 * s) / N;
  }
  function envelope(x, fLo, fHi) {    // |analytic signal| of the band-passed x
    var m = mean(x), re = new Float64Array(N), im = new Float64Array(N);
    for (var i = 0; i < N; i++) re[i] = x[i] - m;
    fft(re, im, -1);
    for (i = 0; i < N; i++) {
      var f = i <= N / 2 ? i * DF : (i - N) * DF;
      if (f >= fLo && f < fHi) { re[i] *= 2; im[i] *= 2; } else { re[i] = 0; im[i] = 0; }
    }
    fft(re, im, 1);
    var out = new Float64Array(N);
    for (i = 0; i < N; i++) out[i] = Math.hypot(re[i], im[i]) / N;
    return out;
  }
  function dominantFreq(spec, fLo, fHi) {
    var lo = Math.max(1, Math.floor(fLo / DF)), hi = Math.min(spec.length - 2, Math.floor(fHi / DF));
    var k = lo; for (var i = lo; i <= hi; i++) if (spec[i] > spec[k]) k = i;
    var a = spec[k - 1], b = spec[k], c = spec[k + 1], d = a - 2 * b + c;
    var delta = Math.abs(d) > 1e-12 ? 0.5 * (a - c) / d : 0;
    return (k + delta) * DF;
  }
  function kurtosis(x) {
    var m = mean(x), m2 = 0, m4 = 0;
    for (var i = 0; i < x.length; i++) { var d = x[i] - m, d2 = d * d; m2 += d2; m4 += d2 * d2; }
    m2 = m2 / x.length + 1e-18; m4 /= x.length; return m4 / (m2 * m2);
  }
  function phasor(x, f) {
    var m = mean(x), zr = 0, zi = 0;
    for (var i = 0; i < N; i++) { var a = -2 * Math.PI * f * i / FS, w = (x[i] - m) * HANN[i];
      zr += w * Math.cos(a); zi += w * Math.sin(a); }
    return [2 * zr / HANN_SUM, 2 * zi / HANN_SUM];
  }
  function estimateShaftSpeed(key) {
    var first = -1, last = -1, count = 0;
    for (var i = 1; i < key.length; i++) {
      if (key[i] > 0.5 * KEY_HIGH && !(key[i - 1] > 0.5 * KEY_HIGH)) { if (first < 0) first = i; last = i; count++; }
    }
    return count < 2 ? 0 : (count - 1) * FS / (last - first);
  }
  function cmul(a, b) { return [a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]]; }
  function cabs(a) { return Math.hypot(a[0], a[1]); }

  var NAMES = ["rpm", "torque_mean_nm", "fe_hz", "slip"], LOG = [false, false, false, false];
  ["h", "a", "v"].forEach(function (ax) {
    [["rms", 1], ["kurtosis", 0], ["crest", 0], ["amp_1x", 1], ["amp_2x", 1], ["amp_2fe", 1], ["hf_rms", 1],
     ["env_bpfo", 1], ["env_bpfi", 1], ["env_2bsf", 1], ["env_bpfi_sb", 1], ["env_2bsf_sb", 1]]
      .forEach(function (p) { NAMES.push("vib_" + ax + "_" + p[0]); LOG.push(!!p[1]); });
  });
  ["rms_a", "rms_b", "rms_c", "unbalance", "neg_seq", "h3", "h5", "sb_fr", "sb_2sfe", "env_mod"]
    .forEach(function (p) { NAMES.push("cur_" + p); LOG.push(true); });
  ["ripple", "amp_2fe", "amp_1x", "lf_rms"].forEach(function (p) { NAMES.push("trq_" + p); LOG.push(true); });

  // X: array of 8 Float64Array (volts). Returns {features, raw, aux} where aux
  // carries the spectra used by the demo plots.
  function extract(X) {
    var i, key = X[0], trq = new Float64Array(N), vib = [], cur = [];
    for (i = 0; i < N; i++) trq[i] = X[1][i] / SENS_TORQUE;
    for (var c = 0; c < 3; c++) {
      var vv = new Float64Array(N), cc = new Float64Array(N);
      for (i = 0; i < N; i++) { vv[i] = X[2 + c][i] / SENS_VIB; cc[i] = X[5 + c][i] / SENS_CUR; }
      vib.push(vv); cur.push(cc);
    }
    var specC = cur.map(ampSpectrum), specCm = new Float64Array(N / 2 + 1);
    for (i = 0; i < specCm.length; i++) specCm[i] = (specC[0][i] + specC[1][i] + specC[2][i]) / 3;
    var fe = dominantFreq(specCm, 5, 150), fr = estimateShaftSpeed(key);
    if (fr <= 0) fr = fe / MP.polePairs * 0.98;
    var slip = fe > 0 ? 1 - MP.polePairs * fr / fe : 0;
    slip = Math.min(0.5, Math.max(-0.2, slip));
    var feats = [fr * 60, mean(trq), fe, slip], aux = { fr: fr, fe: fe, specCur: specCm, specVib: [], envVib: [] };

    for (var a = 0; a < 3; a++) {
      var v = vib[a], spec = ampSpectrum(v), m = mean(v), ss = 0, mx = 0;
      for (i = 0; i < N; i++) { var d = v[i] - m; ss += d * d; if (Math.abs(d) > mx) mx = Math.abs(d); }
      var rms = Math.sqrt(ss / N), env = envelope(v, 2000, 6000), envSpec = ampSpectrum(env);
      var bpfo = MP.bpfo * fr, bpfi = MP.bpfi * fr, bsf2 = 2 * MP.bsf * fr;
      feats.push(rms, kurtosis(v), mx / (rms + 1e-12), peak(spec, fr), peak(spec, 2 * fr), peak(spec, 2 * fe),
                 bandRms(v, 2000, 6000), peak(envSpec, bpfo), peak(envSpec, bpfi), peak(envSpec, bsf2),
                 peak(envSpec, bpfi - fr) + peak(envSpec, bpfi + fr),
                 peak(envSpec, bsf2 - MP.ftf * fr) + peak(envSpec, bsf2 + MP.ftf * fr));
      aux.specVib.push(spec); aux.envVib.push(envSpec);
    }
    var rmsC = cur.map(function (x) { var s = 0; for (var j = 0; j < N; j++) s += x[j] * x[j]; return Math.sqrt(s / N); });
    var meanRms = (rmsC[0] + rmsC[1] + rmsC[2]) / 3 + 1e-12, unbal = 0;
    rmsC.forEach(function (r) { unbal = Math.max(unbal, Math.abs(r - meanRms)); }); unbal /= meanRms;
    var ph = cur.map(function (x) { return phasor(x, fe); });
    var al = [Math.cos(2 * Math.PI / 3), Math.sin(2 * Math.PI / 3)], al2 = cmul(al, al);
    var i1 = [(ph[0][0] + cmul(al, ph[1])[0] + cmul(al2, ph[2])[0]) / 3, (ph[0][1] + cmul(al, ph[1])[1] + cmul(al2, ph[2])[1]) / 3];
    var i2 = [(ph[0][0] + cmul(al2, ph[1])[0] + cmul(al, ph[2])[0]) / 3, (ph[0][1] + cmul(al2, ph[1])[1] + cmul(al, ph[2])[1]) / 3];
    var negSeq = Math.min(cabs(i1), cabs(i2)) / (Math.max(cabs(i1), cabs(i2)) + 1e-12);
    var a1 = peak(specCm, fe) + 1e-12;
    var h3 = peak(specCm, 3 * fe) / a1, h5 = peak(specCm, 5 * fe) / a1;
    var sbFr = (peak(specCm, fe - fr) + peak(specCm, fe + fr)) / (2 * a1);
    var sb2s = (peak(specCm, fe * (1 - 2 * slip), 1) + peak(specCm, fe * (1 + 2 * slip), 1)) / (2 * a1);
    var envA;
    if (fe > 2) envA = envelope(cur[0], 0.5 * fe, 1.5 * fe);
    else { envA = new Float64Array(N); for (i = 0; i < N; i++) envA[i] = Math.abs(cur[0][i]); }
    var kern = Math.floor(0.025 * FS), L = N - kern + 1, envS = new Float64Array(L), acc = 0;
    for (i = 0; i < kern; i++) acc += envA[i];
    envS[0] = acc / kern;
    for (i = 1; i < L; i++) { acc += envA[i + kern - 1] - envA[i - 1]; envS[i] = acc / kern; }
    var margin = Math.floor(0.05 * L), em = 0, es = 0, cnt = L - 2 * margin;
    for (i = margin; i < L - margin; i++) em += envS[i]; em /= cnt;
    for (i = margin; i < L - margin; i++) es += (envS[i] - em) * (envS[i] - em);
    var envMod = Math.sqrt(es / cnt) / (em + 1e-12);
    feats.push(rmsC[0], rmsC[1], rmsC[2], unbal, negSeq, h3, h5, sbFr, sb2s, envMod);
    var tm = Math.abs(mean(trq)) + 1e-3, specT = ampSpectrum(trq), tmm = mean(trq), ts = 0;
    for (i = 0; i < N; i++) ts += (trq[i] - tmm) * (trq[i] - tmm);
    feats.push(Math.sqrt(ts / N) / tm, peak(specT, 2 * fe) / tm, peak(specT, fr) / tm, bandRms(trq, 0.5, 10) / tm);
    var raw = feats.slice();
    for (i = 0; i < feats.length; i++) if (LOG[i]) feats[i] = Math.log10(Math.max(feats[i], 0) + EPS);
    return { features: feats, raw: raw, aux: aux };
  }
  return { N: N, DF: DF, FS: FS, NAMES: NAMES, LOG: LOG, extract: extract, ampSpectrum: ampSpectrum, envelope: envelope };
})();
if (typeof module !== "undefined") module.exports = MotorFeatures;
