"""Synthesizer of the eight acquisition channels, calibrated on the real
MCC5-THU recordings.

The healthy baseline is measured, not assumed: a variable-frequency drive sets
the supply frequency fe, the shaft lags by a slip proportional to the shaft
torque, the stator current follows the measured torque curve, and the
vibration is a broadband structural response (resonances near 1.85 kHz
horizontal, 1.15 kHz axial, 4.3 kHz vertical) plus the first-stage gear mesh
at 29x, with levels interpolated from the real healthy runs (tables below).

Each fault mechanism adds a textbook signature on top, with amplitudes tuned
so the feature changes match the real recordings (calibration/compare.py):

  bent shaft    -> 1x vibration, stronger axially
  static ecc.   -> 3rd current harmonic, current sidebands at fe +/- fr,
                   unbalanced magnetic pull at 2*fe
  dynamic ecc.  -> 1x vibration, current sidebands at fe +/- fr, 2*fe torque
  broken bars   -> current sidebands at fe*(1 +/- 2s) growing with load (seen
                   as slow envelope modulation in a 1.28 s window), axial 1x
  winding short -> nearly invisible, as on the real rig: a little 5th harmonic
                   and 2*fe vibration
  volt. unbal.  -> negative-sequence current, 3rd harmonic, 2*fe torque ripple
  bearing       -> noise in a 3-4.5 kHz resonance, amplitude-modulated at
                   BPFO / BPFI / 2*BSF (the real defects raise the envelope
                   line, not the kurtosis); inner race also modulated at 1x
                   (load zone), ball at the cage frequency

With one pole pair, 2*fe and 2*fr are less than 1.5 Hz apart: the 2x and 2fe
features see the same spectral line, exactly as on the real rig.

All channels are returned as raw sensor volts, exactly like the CSV files of
the dataset (Table 4 of the paper), so the same feature extractor works on
both synthetic and real data.
"""
from dataclasses import dataclass
import numpy as np
from scipy.signal import lfilter

from .config import (FS, SENS_TORQUE, SENS_VIB, SENS_CUR, KEYPHASE_HIGH, KEYPHASE_DUTY,
                     MotorParams, FAULTS, FAULT_INDEX, CONDITIONS, profile_point)

TWO_PI = 2.0 * np.pi

# --------------------------------------------------------------------------- #
# Measured healthy vibration (MCC5-THU, healthy runs, g), per axis h / a / v,
# as a function of shaft speed in rpm. Linear interpolation between points.
# --------------------------------------------------------------------------- #
VIB_RPM = [0.0, 200.0, 462.0, 965.0, 1464.0, 1961.0, 2468.0, 2970.0, 3200.0]
VIB_BROADBAND = {   # rms of the broadband structural response
    "h": [0.0, 0.01, 0.056, 0.305, 0.72, 0.92, 0.78, 1.165, 1.2],
    "a": [0.0, 0.01, 0.066, 0.263, 0.40, 1.215, 1.316, 0.67, 0.7],
    "v": [0.0, 0.01, 0.043, 0.134, 0.277, 0.66, 1.147, 0.914, 0.95],
}
VIB_GMF = {         # amplitude of the gear-mesh line at 29x
    "h": [0.0, 0.0, 0.001, 0.027, 0.046, 0.365, 0.285, 0.388, 0.39],
    "a": [0.0, 0.0, 0.002, 0.029, 0.213, 1.129, 1.754, 0.129, 0.13],
    "v": [0.0, 0.0, 0.001, 0.027, 0.099, 0.271, 0.121, 0.219, 0.22],
}
VIB_GMF2 = {        # amplitude of its second harmonic, 58x
    "h": [0.0, 0.0, 0.004, 0.041, 0.047, 0.381, 0.015, 0.026, 0.026],
    "a": [0.0, 0.0, 0.004, 0.163, 0.096, 0.018, 0.004, 0.040, 0.040],
    "v": [0.0, 0.0, 0.001, 0.014, 0.020, 0.043, 0.021, 0.060, 0.060],
}
VIB_1X = {          # residual unbalance line, 1x (the horizontal one meets a resonance near 50 Hz)
    "h": [0.0, 0.0, 0.001, 0.0015, 0.0037, 0.0079, 0.0137, 0.0653, 0.07],
    "a": [0.0, 0.0, 0.003, 0.0016, 0.0038, 0.0093, 0.0072, 0.0109, 0.011],
    "v": [0.0, 0.0, 0.001, 0.005, 0.003, 0.003, 0.002, 0.012, 0.012],
}
VIB_2X = {          # 2x line (with one pole pair it coincides with 2fe)
    "h": [0.0, 0.0, 0.0002, 0.0012, 0.004, 0.0039, 0.0042, 0.006, 0.006],
    "a": [0.0, 0.0, 0.0003, 0.0006, 0.0022, 0.0014, 0.006, 0.006, 0.006],
    "v": [0.0, 0.0, 0.0002, 0.0004, 0.003, 0.001, 0.0022, 0.0055, 0.0055],
}
# Shape of the broadband response: (center Hz, bandwidth Hz, relative weight)
VIB_RESONANCES = {
    "h": [(1850, 200, 1.0), (1500, 200, 0.25), (2500, 300, 0.15), (3500, 500, 0.15), (4500, 500, 0.10), (500, 150, 0.06)],
    "a": [(1150, 200, 1.0), (1500, 250, 0.35), (850, 150, 0.35), (3500, 500, 0.17), (4500, 500, 0.13)],
    "v": [(4300, 500, 1.0), (3500, 400, 0.7), (1100, 200, 0.45), (1900, 300, 0.25), (800, 150, 0.3)],
}
# Healthy stator-current harmonics, fraction of the fundamental (measured: 0.1-0.5%
# 2nd, ~0.3% 3rd, ~0.15% 4th, 0.55-0.8% 5th, 0.2-1% 7th)
CUR_HARMONICS = [(2, 0.003), (3, 0.003), (4, 0.0015), (5, 0.007), (7, 0.006)]

# Fault amplitudes (tuned with calibration/compare.py against the real recordings)
K = {
    "outer": 1.5, "inner": 1.0, "ball": 1.2,        # bearing defect noise, g rms at 3000 rpm
    "bearing_mod": 0.5,                             # its modulation depth at the defect frequency
    "bb_sb": 0.017,                                  # broken-bar lower sideband at full load
    "bb_ax1x": 0.0,   # the real broken-bar rotor also shows 4x axial 1x (a trait of that rotor, not modeled)
    "bent_1x": 0.5, "bent_ax1x": 0.9,               # bent shaft: extra 1x (x baseline)
    "dyn_1x": 0.4, "dyn_ax1x": 0.8, "dyn_sb": 0.0005, "dyn_neg": 0.002, "dyn_t2fe": 0.0002,
    "st_h3": 0.0042, "st_sb": 0.0025, "st_neg": 0.0025, "st_2fe": 1.5,
    "wd_h5": 0.0035, "wd_neg": 0.001, "wd_2fe": 3.0,
    "vu_neg": 0.22, "vu_h3": 0.035, "vu_2fe": 4.0, "vu_t2fe": 0.0008,
}


# --------------------------------------------------------------------------- #
# Operating profiles
# --------------------------------------------------------------------------- #
@dataclass
class OperatingProfile:
    """Commanded speed [Hz] and brake torque [Nm] as functions of time for one condition."""
    condition_key: str
    duration_s: float

    def arrays(self):
        cond = next(c for c in CONDITIONS if c.key == self.condition_key)
        n = int(round(self.duration_s * FS))
        u = np.arange(n) / n                      # normalized time 0..1
        rpm, brake = profile_point(cond.family, cond.rpm, cond.torque, u)
        return rpm / 60.0, brake


# --------------------------------------------------------------------------- #
# Per-run random variation (sensor gains, mounting, inherent asymmetries)
# --------------------------------------------------------------------------- #
def sample_run_variation(rng):
    return {
        "noise": float(np.exp(rng.normal(0.0, 0.2))),
        "vib_base": float(np.exp(rng.normal(0.0, 0.15))),
        "vib_axis": np.exp(rng.normal(0.0, 0.10, size=3)).tolist(),
        "vib_lines": np.exp(rng.normal(0.0, 0.30, size=4)).tolist(),   # 1x, 2x, gmf, gmf2
        "fault_gain": float(np.exp(rng.normal(0.0, 0.15))),
        "res_hz": float(rng.uniform(3000.0, 4500.0)),
        "inherent_ecc": float(rng.uniform(0.001, 0.003)),      # current sideband ratio
        "inherent_cur_unbal": float(rng.uniform(0.0015, 0.004)),  # negative-sequence ratio
        "cur_unbal_angle": float(rng.uniform(0.0, TWO_PI)),
        "harm": np.exp(rng.normal(0.0, 0.3, size=len(CUR_HARMONICS))).tolist(),
        "harm_phase": rng.uniform(0.0, TWO_PI, size=len(CUR_HARMONICS)).tolist(),
        "lf_hz": rng.uniform(0.2, 5.0, size=3).tolist(),         # slow load fluctuation
        "lf_phase": rng.uniform(0.0, TWO_PI, size=3).tolist(),
        # sensor gains: 3% spread, but the three current clamps agree within 0.3% (the real
        # currents are balanced to 0.4%, so a 3% spread would fake a current unbalance)
        "gains": (1.0 + rng.normal(0.0, 1.0, size=8) * np.array([0.03] * 5 + [0.003] * 3)).tolist(),
        "inherent_inner": float(rng.uniform(0.02, 0.12)),        # the "healthy" bearing shows a weak BPFI line
        "phase0": float(rng.uniform(0.0, TWO_PI)),
        "phase_e0": float(rng.uniform(0.0, TWO_PI)),
        "slip_gain": float(np.exp(rng.normal(0.0, 0.08))),
        "torque_gain": float(np.exp(rng.normal(0.0, 0.04))),
    }


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _phase(freq_hz):
    """Integrate an instantaneous frequency array into a phase array [rad]."""
    return TWO_PI * np.cumsum(freq_hz) / FS


def _resonator(x, f0, bw):
    """Two-pole band-pass resonator at f0 [Hz] with -3 dB bandwidth bw [Hz], unit-rms output."""
    r = np.exp(-np.pi * bw / FS)
    y = lfilter([1.0, 0.0, -1.0], [1.0, -2.0 * r * np.cos(TWO_PI * f0 / FS), r * r], x)   # zeros at DC and FS/2
    return y / (np.std(y) + 1e-12)


def _broadband(white, axis):
    """White noise shaped by the axis resonances, unit rms."""
    y = sum(w * _resonator(white, f0, bw) for f0, bw, w in VIB_RESONANCES[axis])
    return y / (np.std(y) + 1e-12)


# --------------------------------------------------------------------------- #
# Main synthesizer
# --------------------------------------------------------------------------- #
def synthesize(speed_cmd, brake, mech, rng, mp=None, var=None):
    """Synthesize the eight channels.

    speed_cmd : array, commanded speed in Hz (rpm / 60), the drive setpoint
    brake     : array, brake torque in Nm (the 20 / 40 Nm of the file names)
    mech      : dict of mechanism -> severity weight (see config.FAULTS)
    rng       : numpy Generator
    mp        : MotorParams
    var       : per-run variation dict (sample_run_variation)

    Returns X with shape (n, 8) in sensor volts, channel order config.CHANNELS.
    """
    mp = mp or MotorParams()
    var = var or sample_run_variation(rng)
    n = len(speed_cmd)
    speed_cmd = np.asarray(speed_cmd, dtype=float)
    brake = np.asarray(brake, dtype=float)
    g = lambda key: mech.get(key, 0.0) * var["fault_gain"]
    t = np.arange(n) / FS

    # --- drive, slip, and shaft --------------------------------------------
    T = mp.shaft_torque(brake) * var["torque_gain"]           # shaft torque, Nm
    fe = np.maximum(mp.pole_pairs * speed_cmd * 60.0 * mp.fe_per_rpm_cmd, 0.5)
    f_slip = np.minimum(mp.slip_hz_per_nm * T * var["slip_gain"], 0.5 * fe)
    slip = f_slip / fe
    fr = (fe - f_slip) / mp.pole_pairs                        # shaft speed, Hz
    rpm = fr * 60.0
    phi_r = _phase(fr) + var["phase0"]            # shaft angle
    phi_e = _phase(fe) + var["phase_e0"]          # electrical angle
    load_norm = T / mp.torque_ref
    lf = sum(np.cos(TWO_PI * f * t + p) for f, p in zip(var["lf_hz"], var["lf_phase"])) / np.sqrt(1.5)
    i_rms = np.sqrt(mp.i_mag_rms ** 2 + (mp.i_per_nm * T) ** 2) * (1.0 + 0.004 * lf)

    # --- key-phase -----------------------------------------------------------
    keyphase = np.where((phi_r % TWO_PI) / TWO_PI < KEYPHASE_DUTY, KEYPHASE_HIGH, 0.0)
    keyphase = keyphase + rng.normal(0.0, 0.02, n)

    # --- currents ------------------------------------------------------------
    amp = np.sqrt(2.0) * i_rms
    k = np.arange(3)[:, None]
    th = phi_e[None, :] - TWO_PI * k / 3.0                      # phase angle of A, B, C
    pos = np.cos(th)
    # negative sequence: inherent asymmetry + faults
    neg_inh = var["inherent_cur_unbal"] * np.cos(phi_e[None, :] + TWO_PI * k / 3.0 + var["cur_unbal_angle"])
    neg_f = ((K["wd_neg"] * g("winding") + K["st_neg"] * g("static_ecc") + K["dyn_neg"] * g("dynamic_ecc"))
             * np.cos(phi_e[None, :] + TWO_PI * k / 3.0)
             + K["vu_neg"] * g("volt_unbal") * np.cos(phi_e[None, :] + TWO_PI * k / 3.0 - np.pi / 3.0))
    cur = amp[None, :] * (pos + neg_inh + neg_f)
    # harmonics: measured healthy levels; static eccentricity and voltage unbalance add a 3rd,
    # the winding short a 5th (in phase with the healthy line, so they add)
    extra = {3: K["st_h3"] * g("static_ecc") + K["vu_h3"] * g("volt_unbal"), 5: K["wd_h5"] * g("winding")}
    for (m, a_m), hg, hp in zip(CUR_HARMONICS, var["harm"], var["harm_phase"]):
        cur += amp[None, :] * (a_m * hg + extra.get(m, 0.0)) * np.cos(m * th + hp)
    # broken rotor bars: sidebands at fe*(1 +/- 2s), growing with load (slip)
    bb = g("broken_bar")
    phi_2s = _phase(2.0 * slip * fe)
    if bb > 0:
        sb = K["bb_sb"] * bb * np.clip(load_norm, 0.1, 1.2)
        cur += amp[None, :] * sb[None, :] * (np.cos(th - phi_2s[None, :]) + 0.6 * np.cos(th + phi_2s[None, :]))
    # eccentricity: sidebands at fe +/- fr
    ecc_sb = var["inherent_ecc"] + K["st_sb"] * g("static_ecc") + K["dyn_sb"] * g("dynamic_ecc")
    cur += amp[None, :] * ecc_sb * (np.cos(th - phi_r[None, :]) + np.cos(th + phi_r[None, :]))
    cur += rng.normal(0.0, 0.003 * var["noise"], size=(3, n))

    # --- torque (shaft) ------------------------------------------------------
    t2fe = 0.0002 + K["dyn_t2fe"] * g("dynamic_ecc") + K["vu_t2fe"] * g("volt_unbal")
    trq = T * (1.0 + 0.0015 * lf + t2fe * np.cos(2 * phi_e) + 0.001 * np.cos(phi_r))
    if bb > 0:
        trq += T * 0.001 * bb * np.cos(phi_2s)
    trq += 0.02 * np.sin(TWO_PI * 1002.8 * t) + 0.02 * np.sin(TWO_PI * 4000.0 * t + 1.0)   # pickup seen on the real channel
    trq += rng.normal(0.0, 0.02 * var["noise"], n)

    # --- vibration (g) -------------------------------------------------------
    L = lambda table, ax: np.interp(rpm, VIB_RPM, table[ax])
    ln = var["vib_lines"]
    vib = {}
    for j, ax in enumerate("hav"):
        base = var["vib_base"] * var["vib_axis"][j]
        a1 = L(VIB_1X, ax) * ln[0]
        a2 = L(VIB_2X, ax) * ln[1]
        if ax == "a":
            a1 = a1 * (1.0 + K["bent_ax1x"] * g("bent") + K["dyn_ax1x"] * g("dynamic_ecc") + K["bb_ax1x"] * bb)
        else:
            a1 = a1 * (1.0 + K["bent_1x"] * g("bent") + K["dyn_1x"] * g("dynamic_ecc"))
        a2fe = L(VIB_2X, ax) * (K["st_2fe"] * g("static_ecc") + K["wd_2fe"] * g("winding")
                                + K["vu_2fe"] * g("volt_unbal")) * (0.5 + 0.5 * load_norm)
        y = (a1 * np.cos(phi_r + 0.3 * j) + a2 * np.cos(2 * phi_r + 0.7 + j)
             + a2fe * np.cos(2 * phi_e + 1.1 + 0.5 * j)
             + base * (L(VIB_GMF, ax) * ln[2] * np.cos(mp.gear_teeth_1 * phi_r + j)
                       + L(VIB_GMF2, ax) * ln[3] * np.cos(2 * mp.gear_teeth_1 * phi_r + 2 * j)))
        if bb > 0 and ax != "a":   # 1x sidebands at +/- 2*s*fe
            y = y + 0.3 * a1 * bb * (np.cos(phi_r - phi_2s) + np.cos(phi_r + phi_2s))
        am = 1.0 + 0.25 * np.cos(phi_r + 0.9 * j)              # once-per-revolution modulation
        y = y + base * L(VIB_BROADBAND, ax) * am / np.sqrt(1.03125) * _broadband(rng.normal(0.0, 1.0, n), ax)
        vib[ax] = y
    # bearing defects: on the real rig they show up as broadband noise in a 3-4.5 kHz
    # resonance, amplitude-modulated at the defect frequency, not as clean impacts
    # (kurtosis barely moves); inner race also modulated at 1x (load zone), ball at FTF
    cyc_r = np.cumsum(fr) / FS
    scale = np.clip(rpm / 3000.0, 0.02, 1.2) ** 1.5 * (0.8 + 0.2 * load_norm)
    env = np.zeros(n)
    m = K["bearing_mod"]
    if g("outer") > 0:
        env += K["outer"] * g("outer") * (1.0 + m * np.cos(TWO_PI * mp.bpfo * cyc_r))
    g_inner = g("inner") + var["inherent_inner"]
    env += (K["inner"] * g_inner * (1.0 + m * np.cos(TWO_PI * mp.bpfi * cyc_r))
            * (1.0 + 0.4 * np.cos(phi_r + 0.5)))
    if g("ball") > 0:
        env += (K["ball"] * g("ball") * (1.0 + m * np.cos(TWO_PI * 2.0 * mp.bsf * cyc_r))
                * (1.0 + 0.6 * np.cos(TWO_PI * mp.ftf * cyc_r)))
    imp = scale * env * _resonator(rng.normal(0.0, 1.0, n), var["res_hz"], 1000.0)
    vib_h = vib["h"] + imp
    vib_v = vib["v"] + 0.85 * imp
    vib_a = vib["a"] + 0.35 * imp

    # --- assemble in sensor volts -------------------------------------------
    gains = var["gains"]
    X = np.empty((n, 8))
    X[:, 0] = keyphase
    X[:, 1] = trq * SENS_TORQUE * gains[1]
    X[:, 2] = vib_h * SENS_VIB * gains[2]
    X[:, 3] = vib_a * SENS_VIB * gains[3]
    X[:, 4] = vib_v * SENS_VIB * gains[4]
    X[:, 5] = cur[0] * SENS_CUR * gains[5]
    X[:, 6] = cur[1] * SENS_CUR * gains[6]
    X[:, 7] = cur[2] * SENS_CUR * gains[7]
    return X


# --------------------------------------------------------------------------- #
# Convenience wrappers
# --------------------------------------------------------------------------- #
def synthesize_run(fault_key, condition_key, duration_s=30.0, seed=0, mp=None):
    """One recording run following an operating profile.
    Returns (X, speed_cmd [Hz], brake torque [Nm], var)."""
    rng = np.random.default_rng(seed)
    fr, torque = OperatingProfile(condition_key, duration_s).arrays()
    mech = FAULTS[FAULT_INDEX[fault_key]].mech
    var = sample_run_variation(rng)
    X = synthesize(fr, torque, mech, rng, mp, var)
    return X, fr, torque, var


def synthesize_window(fault_key, rpm, torque_nm, n, seed=0, rpm_end=None, torque_end=None,
                      mp=None, var=None):
    """A single window at a fixed (or linearly ramping) operating point:
    commanded speed in rpm and brake torque in Nm."""
    rng = np.random.default_rng(seed)
    rpm_end = rpm if rpm_end is None else rpm_end
    torque_end = torque_nm if torque_end is None else torque_end
    fr = np.linspace(rpm, rpm_end, n) / 60.0
    torque = np.linspace(torque_nm, torque_end, n)
    mech = FAULTS[FAULT_INDEX[fault_key]].mech
    var = var or sample_run_variation(rng)
    return synthesize(fr, torque, mech, rng, mp, var)
