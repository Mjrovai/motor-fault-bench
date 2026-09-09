"""Window-level feature extraction shared by the training pipeline and the
browser demo (demo/js/features.js is a line-by-line port of this file).

Design rules, so the same features work under variable speed and load:
  * the shaft frequency fr is measured from the key-phase channel, the
    electrical frequency fe from the current spectrum, and every spectral
    feature is read at a *multiple of fr or fe* (order tracking), never at a
    fixed frequency;
  * amplitude-like features are log10-compressed to tame their dynamic range;
  * the operating point (rpm, torque, fe, slip) is fed to the classifier so it
    can learn that, for example, broken-bar sidebands vanish at low load.
"""
import numpy as np

from .config import FS, SENS_TORQUE, SENS_VIB, SENS_CUR, KEYPHASE_HIGH, MotorParams

WINDOW = 16384                   # samples per window (1.28 s, power of two for the JS FFT)
HOP = WINDOW // 2
DF = FS / WINDOW                 # 0.78125 Hz per bin
_HANN = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(WINDOW) / WINDOW)
_HANN_SUM = float(_HANN.sum())
_LOG_EPS = 1e-6

_MP = MotorParams()


def _amp_spectrum(x):
    """Single-sided amplitude spectrum: a pure cosine of amplitude A shows a peak of A."""
    X = np.fft.rfft((x - x.mean()) * _HANN)
    return 2.0 * np.abs(X) / _HANN_SUM


def _peak(spec, f_hz, tol_bins=2):
    """Largest amplitude within +/- tol_bins of the bin nearest to f_hz."""
    if f_hz <= 0:
        return 0.0
    c = int(round(f_hz / DF))
    lo, hi = max(1, c - tol_bins), min(len(spec) - 1, c + tol_bins)
    if lo > hi:
        return 0.0
    return float(spec[lo:hi + 1].max())


def _band_rms(x, f_lo, f_hi):
    """RMS of the signal content between f_lo and f_hi (via FFT)."""
    X = np.fft.rfft(x - x.mean())
    f = np.arange(len(X)) * DF
    m = (f >= f_lo) & (f < f_hi)
    return float(np.sqrt(2.0 * np.sum(np.abs(X[m]) ** 2)) / len(x))


def _envelope(x, f_lo, f_hi):
    """Envelope of the band-passed analytic signal (Hilbert via FFT)."""
    X = np.fft.fft(x - x.mean())
    f = np.fft.fftfreq(len(x), 1.0 / FS)
    keep = (f >= f_lo) & (f < f_hi)          # positive band only -> analytic signal
    X = np.where(keep, 2.0 * X, 0.0)
    return np.abs(np.fft.ifft(X))


def _dominant_freq(spec, f_lo, f_hi):
    """Peak frequency in [f_lo, f_hi] with parabolic interpolation."""
    lo, hi = max(1, int(f_lo / DF)), min(len(spec) - 2, int(f_hi / DF))
    k = lo + int(np.argmax(spec[lo:hi + 1]))
    a, b, c = spec[k - 1], spec[k], spec[k + 1]
    denom = a - 2 * b + c
    delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
    return (k + delta) * DF


def _kurtosis(x):
    x = x - x.mean()
    m2 = np.mean(x ** 2) + 1e-18
    return float(np.mean(x ** 4) / m2 ** 2)


def _phasor(x, f_hz):
    """Complex amplitude of x at frequency f_hz (windowed projection)."""
    t = np.arange(len(x)) / FS
    z = np.sum((x - x.mean()) * _HANN * np.exp(-2j * np.pi * f_hz * t))
    return 2.0 * z / _HANN_SUM


def estimate_shaft_speed(keyphase):
    """Shaft frequency [Hz] from the key-phase pulse train. Returns 0 if fewer
    than two pulses are present (very low speed or standstill)."""
    high = keyphase > 0.5 * KEYPHASE_HIGH
    edges = np.nonzero(high[1:] & ~high[:-1])[0] + 1
    if edges.size < 2:
        return 0.0
    return float((edges.size - 1) * FS / (edges[-1] - edges[0]))


# --------------------------------------------------------------------------- #
FEATURE_NAMES = []
_LOG = []


def _def(name, log):
    FEATURE_NAMES.append(name)
    _LOG.append(log)


_def("rpm", False); _def("torque_mean_nm", False); _def("fe_hz", False); _def("slip", False)
for _ax in ("h", "a", "v"):
    for _nm, _lg in (("rms", True), ("kurtosis", False), ("crest", False),
                     ("amp_1x", True), ("amp_2x", True), ("amp_2fe", True),
                     ("hf_rms", True),
                     ("env_bpfo", True), ("env_bpfi", True), ("env_2bsf", True),
                     ("env_bpfi_sb", True), ("env_2bsf_sb", True)):
        _def(f"vib_{_ax}_{_nm}", _lg)
for _nm, _lg in (("rms_a", True), ("rms_b", True), ("rms_c", True),
                 ("unbalance", True), ("neg_seq", True),
                 ("h3", True), ("h5", True),
                 ("sb_fr", True), ("sb_2sfe", True), ("env_mod", True)):
    _def(f"cur_{_nm}", _lg)
for _nm, _lg in (("ripple", True), ("amp_2fe", True), ("amp_1x", True), ("lf_rms", True)):
    _def(f"trq_{_nm}", _lg)

LOG_MASK = np.array(_LOG)
N_FEATURES = len(FEATURE_NAMES)


def extract_features(X, mp=_MP):
    """X: (WINDOW, 8) array in sensor volts, channel order config.CHANNELS.
    Returns a float array of N_FEATURES (already log-compressed where flagged)."""
    assert X.shape == (WINDOW, 8), X.shape
    keyphase = X[:, 0]
    trq = X[:, 1] / SENS_TORQUE
    vib = [X[:, 2] / SENS_VIB, X[:, 3] / SENS_VIB, X[:, 4] / SENS_VIB]
    cur = [X[:, 5] / SENS_CUR, X[:, 6] / SENS_CUR, X[:, 7] / SENS_CUR]

    # --- operating point -----------------------------------------------------
    spec_c = [_amp_spectrum(c) for c in cur]
    spec_c_mean = (spec_c[0] + spec_c[1] + spec_c[2]) / 3.0
    fe = _dominant_freq(spec_c_mean, 5.0, 150.0)
    fr = estimate_shaft_speed(keyphase)
    if fr <= 0:                                    # fallback: assume 2% slip
        fr = fe / mp.pole_pairs * 0.98
    slip = 1.0 - mp.pole_pairs * fr / fe if fe > 0 else 0.0
    slip = float(np.clip(slip, -0.2, 0.5))
    feats = [fr * 60.0, float(trq.mean()), fe, slip]

    # --- vibration -----------------------------------------------------------
    for v in vib:
        spec = _amp_spectrum(v)
        rms = float(np.sqrt(np.mean((v - v.mean()) ** 2)))
        env = _envelope(v, 2000.0, 6000.0)
        env_spec = _amp_spectrum(env)
        bpfo, bpfi, bsf2 = mp.bpfo * fr, mp.bpfi * fr, 2.0 * mp.bsf * fr
        feats += [
            rms, _kurtosis(v), float(np.max(np.abs(v - v.mean())) / (rms + 1e-12)),
            _peak(spec, fr), _peak(spec, 2 * fr), _peak(spec, 2 * fe),
            _band_rms(v, 2000.0, 6000.0),
            _peak(env_spec, bpfo), _peak(env_spec, bpfi), _peak(env_spec, bsf2),
            _peak(env_spec, bpfi - fr) + _peak(env_spec, bpfi + fr),
            _peak(env_spec, bsf2 - mp.ftf * fr) + _peak(env_spec, bsf2 + mp.ftf * fr),
        ]

    # --- currents ------------------------------------------------------------
    rms_c = [float(np.sqrt(np.mean(c ** 2))) for c in cur]
    mean_rms = sum(rms_c) / 3.0 + 1e-12
    unbal = max(abs(r - mean_rms) for r in rms_c) / mean_rms
    ph = [_phasor(c, fe) for c in cur]
    alpha = np.exp(2j * np.pi / 3.0)
    i1 = (ph[0] + alpha * ph[1] + alpha ** 2 * ph[2]) / 3.0
    i2 = (ph[0] + alpha ** 2 * ph[1] + alpha * ph[2]) / 3.0
    neg_seq = min(abs(i1), abs(i2)) / (max(abs(i1), abs(i2)) + 1e-12)
    a1 = _peak(spec_c_mean, fe) + 1e-12
    h3 = _peak(spec_c_mean, 3 * fe) / a1
    h5 = _peak(spec_c_mean, 5 * fe) / a1
    sb_fr = (_peak(spec_c_mean, fe - fr) + _peak(spec_c_mean, fe + fr)) / (2 * a1)
    sb_2sfe = (_peak(spec_c_mean, fe * (1 - 2 * slip), 1) + _peak(spec_c_mean, fe * (1 + 2 * slip), 1)) / (2 * a1)
    env_a = _envelope(cur[0], 0.5 * fe, 1.5 * fe) if fe > 2 else np.abs(cur[0])
    kernel = int(0.025 * FS)
    env_s = np.convolve(env_a, np.ones(kernel) / kernel, mode="valid")
    margin = int(0.05 * len(env_s))
    env_s = env_s[margin:len(env_s) - margin]
    env_mod = float(np.std(env_s) / (np.mean(env_s) + 1e-12))
    feats += rms_c + [unbal, neg_seq, h3, h5, sb_fr, sb_2sfe, env_mod]

    # --- torque --------------------------------------------------------------
    tm = abs(float(trq.mean())) + 1e-3
    spec_t = _amp_spectrum(trq)
    feats += [float(np.std(trq)) / tm, _peak(spec_t, 2 * fe) / tm, _peak(spec_t, fr) / tm,
              _band_rms(trq, 0.5, 10.0) / tm]

    f = np.array(feats, dtype=float)
    f[LOG_MASK] = np.log10(np.maximum(f[LOG_MASK], 0.0) + _LOG_EPS)
    return f


def windows(X, window=WINDOW, hop=HOP):
    """Yield (start_index, window_array) over a long recording."""
    for s in range(0, X.shape[0] - window + 1, hop):
        yield s, X[s:s + window]
