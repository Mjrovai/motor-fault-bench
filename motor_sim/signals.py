"""Physics-inspired synthesizer of the eight acquisition channels.

The model is deliberately simple and transparent. Each fault mechanism adds a
textbook signature on top of a healthy baseline:

  unbalance     -> 1x radial vibration, grows with speed squared
  bent shaft    -> 1x and 2x vibration, strong axial component
  static ecc.   -> unbalanced magnetic pull: vibration at 2*fe, weak current
                   sidebands at fe +/- fr
  dynamic ecc.  -> 1x vibration, current sidebands at fe +/- fr
  broken bars   -> current sidebands at fe*(1 +/- 2s), torque ripple at 2*s*fe,
                   all proportional to slip (so nearly invisible at no load)
  winding short -> current unbalance with the faulted phase higher, negative
                   sequence, 3rd harmonic, vibration and torque ripple at 2*fe
  volt. unbal.  -> current unbalance with the resisted phase lower, negative
                   sequence, torque ripple at 2*fe, no 3rd harmonic
  bearing       -> impulse trains at BPFO / BPFI / 2*BSF exciting a structural
                   resonance; inner-race impulses are modulated at 1x (load
                   zone), ball impulses at the cage frequency

All channels are returned as raw sensor volts, exactly like the CSV files of
the dataset (Table 4 of the paper), so the same feature extractor works on
both synthetic and real data.
"""
from dataclasses import dataclass
import numpy as np
from scipy.signal import fftconvolve

from .config import (FS, SENS_TORQUE, SENS_VIB, SENS_CUR, KEYPHASE_HIGH, KEYPHASE_DUTY,
                     MotorParams, FAULTS, FAULT_INDEX, CONDITIONS, PROFILE_BREAKPOINTS)

TWO_PI = 2.0 * np.pi


# --------------------------------------------------------------------------- #
# Operating profiles (Fig. 2 of the paper)
# --------------------------------------------------------------------------- #
@dataclass
class OperatingProfile:
    """Speed [Hz] and torque [Nm] as functions of time for one condition."""
    condition_key: str
    duration_s: float

    def arrays(self):
        cond = next(c for c in CONDITIONS if c.key == self.condition_key)
        n = int(round(self.duration_s * FS))
        u = np.arange(n) / n                      # normalized time 0..1
        bp_u = np.array([b[0] for b in PROFILE_BREAKPOINTS])
        bp_v = np.array([b[1] for b in PROFILE_BREAKPOINTS])
        shape = np.interp(u, bp_u, bp_v)
        if cond.family == "torque_circulation":
            rpm = np.full(n, cond.rpm)
            torque = cond.torque * shape
        else:  # speed_circulation
            rpm = cond.rpm * shape
            torque = np.full(n, cond.torque)
        return rpm / 60.0, torque


# --------------------------------------------------------------------------- #
# Per-run random variation (sensor gains, noise, resonance, inherent asymmetry)
# --------------------------------------------------------------------------- #
def sample_run_variation(rng):
    return {
        "noise": float(np.exp(rng.normal(0.0, 0.25))),
        "vib_base": float(np.exp(rng.normal(0.0, 0.20))),
        "fault_gain": float(np.exp(rng.normal(0.0, 0.15))),
        "res_hz": float(rng.uniform(3000.0, 4500.0)),
        "res_tau": float(rng.uniform(0.4e-3, 0.8e-3)),
        "inherent_unbal": float(rng.uniform(0.005, 0.02)),     # g at 50 Hz
        "inherent_ecc": float(rng.uniform(0.002, 0.008)),      # current sideband ratio
        "inherent_cur_unbal": float(rng.uniform(0.005, 0.02)), # negative-sequence ratio
        "cur_unbal_angle": float(rng.uniform(0.0, TWO_PI)),
        "gains": (1.0 + rng.normal(0.0, 0.03, size=8)).tolist(),
        "phase0": float(rng.uniform(0.0, TWO_PI)),
        "phase_e0": float(rng.uniform(0.0, TWO_PI)),
        "slip_gain": float(np.exp(rng.normal(0.0, 0.15))),
    }


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _phase(freq_hz):
    """Integrate an instantaneous frequency array into a phase array [rad]."""
    return TWO_PI * np.cumsum(freq_hz) / FS


def _impulse_response(res_hz, tau_s):
    n = int(round(6.0 * tau_s * FS))
    t = np.arange(n) / FS
    return np.exp(-t / tau_s) * np.sin(TWO_PI * res_hz * t)


def _impulse_train(cycles, amp, modulation, rng):
    """Impulses at every integer crossing of `cycles` (a monotonic phase in
    revolutions of the defect), each scaled by `amp * modulation` at that time,
    with 1% timing jitter and 15% amplitude jitter."""
    n = len(cycles)
    k = np.floor(cycles)
    idx = np.nonzero(np.diff(k) > 0)[0] + 1
    if idx.size == 0:
        return np.zeros(n)
    local_period = np.gradient(cycles)                      # cycles per sample
    period_samples = 1.0 / np.maximum(local_period[idx], 1e-9)
    jitter = np.round(rng.normal(0.0, 0.01, size=idx.size) * period_samples).astype(int)
    idx = np.clip(idx + jitter, 0, n - 1)
    train = np.zeros(n)
    a = amp * (1.0 + 0.15 * rng.normal(0.0, 1.0, size=idx.size)) * modulation[idx]
    np.add.at(train, idx, a)
    return train


# --------------------------------------------------------------------------- #
# Main synthesizer
# --------------------------------------------------------------------------- #
def synthesize(fr, torque, mech, rng, mp=None, var=None):
    """Synthesize the eight channels.

    fr      : array, shaft speed in Hz (revolutions per second)
    torque  : array, load torque in Nm
    mech    : dict of mechanism -> severity weight (see config.FAULTS)
    rng     : numpy Generator
    mp      : MotorParams
    var     : per-run variation dict (sample_run_variation)

    Returns X with shape (n, 8) in sensor volts, channel order config.CHANNELS.
    """
    mp = mp or MotorParams()
    var = var or sample_run_variation(rng)
    n = len(fr)
    fr = np.asarray(fr, dtype=float)
    torque = np.asarray(torque, dtype=float)
    g = lambda key: mech.get(key, 0.0) * var["fault_gain"]

    # --- kinematics and electrical frequency ---------------------------------
    slip = mp.slip_ref * var["slip_gain"] * np.maximum(0.05, torque / mp.torque_ref)
    fe = mp.pole_pairs * fr / (1.0 - slip)
    phi_r = _phase(fr) + var["phase0"]            # shaft angle
    phi_e = _phase(fe) + var["phase_e0"]          # electrical angle
    speed_norm = fr / 50.0                        # 1.0 at 3000 rpm
    i_rms = mp.i_noload_rms + mp.i_per_nm * torque
    load_norm = i_rms / (mp.i_noload_rms + mp.i_per_nm * mp.torque_ref)

    # --- key-phase -----------------------------------------------------------
    keyphase = np.where((phi_r % TWO_PI) / TWO_PI < KEYPHASE_DUTY, KEYPHASE_HIGH, 0.0)
    keyphase = keyphase + rng.normal(0.0, 0.02, n)

    # --- currents ------------------------------------------------------------
    amp = np.sqrt(2.0) * i_rms
    # positive sequence (A, B, C lagging by 120 deg each)
    k = np.arange(3)[:, None]
    pos = np.cos(phi_e[None, :] - TWO_PI * k / 3.0)
    # negative sequence: inherent asymmetry + faults
    neg_ratio_inh = var["inherent_cur_unbal"]
    neg_ang_inh = var["cur_unbal_angle"]
    neg_w = 0.06 * g("winding")          # winding short: phase A rises (angle 0)
    neg_v = 0.25 * g("volt_unbal")       # voltage unbalance: phase B drops (angle -60 deg)
    neg = (neg_ratio_inh * np.cos(phi_e[None, :] + TWO_PI * k / 3.0 + neg_ang_inh)
           + neg_w * np.cos(phi_e[None, :] + TWO_PI * k / 3.0)
           + neg_v * np.cos(phi_e[None, :] + TWO_PI * k / 3.0 - np.pi / 3.0))
    # faulted-phase extra current (winding short circulates in phase A)
    phase_gain = np.ones((3, 1))
    phase_gain[0, 0] += 0.10 * g("winding")
    cur = amp[None, :] * (pos * phase_gain + neg)
    # harmonics: inherent 5th and 7th, winding short adds a 3rd
    h3 = 0.03 * g("winding")
    cur += amp[None, :] * (h3 * np.cos(3 * (phi_e[None, :] - TWO_PI * k / 3.0))
                           + 0.015 * np.cos(5 * (phi_e[None, :] - TWO_PI * k / 3.0))
                           + 0.010 * np.cos(7 * (phi_e[None, :] - TWO_PI * k / 3.0)))
    # broken rotor bars: sidebands at fe*(1 +/- 2s), proportional to slip
    bb = g("broken_bar")
    phi_2s = _phase(2.0 * slip * fe)
    if bb > 0:
        sb = 0.05 * bb * np.clip(slip / mp.slip_ref, 0.0, 1.5)
        cur += amp[None, :] * sb[None, :] * (np.cos(phi_e[None, :] - TWO_PI * k / 3.0 - phi_2s[None, :])
                                              + 0.6 * np.cos(phi_e[None, :] - TWO_PI * k / 3.0 + phi_2s[None, :]))
    # eccentricity: sidebands at fe +/- fr
    ecc_sb = var["inherent_ecc"] + 0.004 * g("static_ecc") + 0.02 * g("dynamic_ecc")
    cur += amp[None, :] * ecc_sb * (np.cos(phi_e[None, :] - TWO_PI * k / 3.0 - phi_r[None, :])
                                    + np.cos(phi_e[None, :] - TWO_PI * k / 3.0 + phi_r[None, :]))
    cur += rng.normal(0.0, 0.01 * var["noise"], size=(3, n))

    # --- torque --------------------------------------------------------------
    trq = torque.copy()
    trq += torque * (0.01 + 0.02 * g("winding") + 0.03 * g("volt_unbal") + 0.02 * g("static_ecc")) * np.cos(2 * phi_e)
    trq += torque * (0.005 + 0.01 * g("unbalance") + 0.01 * g("dynamic_ecc")) * np.cos(phi_r)
    if bb > 0:
        trq += torque * 0.04 * bb * np.cos(phi_2s)
    trq += rng.normal(0.0, 0.05 * var["noise"], n)

    # --- vibration (g) -------------------------------------------------------
    vb = var["vib_base"]
    a1 = np.zeros(n); a2 = np.zeros(n); a_ax1 = np.zeros(n); a_ax2 = np.zeros(n)
    a_2fe = np.zeros(n)
    # baseline
    a1 += (var["inherent_unbal"] * vb) * speed_norm ** 2
    a2 += 0.008 * vb * speed_norm ** 2
    a_2fe += 0.02 * vb * load_norm
    a_ax1 += 0.4 * a1
    a_ax2 += 0.4 * a2
    # faults
    a1 += 0.15 * g("unbalance") * speed_norm ** 2
    a_ax1 += 0.03 * g("unbalance") * speed_norm ** 2
    a1 += 0.05 * g("bent") * speed_norm
    a2 += 0.04 * g("bent") * speed_norm
    a_ax1 += 0.12 * g("bent") * speed_norm
    a_ax2 += 0.06 * g("bent") * speed_norm
    a_2fe += 0.10 * g("static_ecc") * (0.5 + 0.5 * load_norm)
    a1 += 0.02 * g("static_ecc") * speed_norm
    a1 += 0.06 * g("dynamic_ecc") * speed_norm
    a_2fe += 0.04 * g("winding") * (0.5 + 0.5 * load_norm)
    a_2fe += 0.03 * g("volt_unbal") * (0.5 + 0.5 * load_norm)

    radial = (a1 * np.cos(phi_r) + a2 * np.cos(2 * phi_r + 0.7) + a_2fe * np.cos(2 * phi_e + 1.1))
    axial = (a_ax1 * np.cos(phi_r + 0.3) + a_ax2 * np.cos(2 * phi_r + 1.9) + 0.3 * a_2fe * np.cos(2 * phi_e + 0.4))
    # dynamic eccentricity: 2fe +/- fr sidebands in vibration
    if g("dynamic_ecc") > 0:
        radial += 0.02 * g("dynamic_ecc") * (np.cos(2 * phi_e - phi_r) + np.cos(2 * phi_e + phi_r))
    # broken bars: 1x sidebands at +/- 2*s*fe
    if bb > 0:
        radial += 0.02 * bb * speed_norm * (np.cos(phi_r - phi_2s) + np.cos(phi_r + phi_2s))
    # gear mesh of the two-stage gearbox (first stage)
    gmf = 0.015 * vb * (0.5 + 0.5 * load_norm) * np.cos(mp.gear_teeth_1 * phi_r)
    # bearing impulses
    h = _impulse_response(var["res_hz"], var["res_tau"])
    cyc_r = np.cumsum(fr) / FS
    imp = np.zeros(n)
    bearing_scale = np.maximum(speed_norm, 0.02) ** 0.7 * (0.7 + 0.3 * load_norm)
    if g("outer") > 0:
        imp += _impulse_train(mp.bpfo * cyc_r, 0.14 * g("outer"), bearing_scale, rng)
    if g("inner") > 0:
        mod = bearing_scale * (1.0 + 0.7 * np.cos(phi_r + 0.5))
        imp += _impulse_train(mp.bpfi * cyc_r, 0.14 * g("inner"), mod, rng)
    if g("ball") > 0:
        mod = bearing_scale * (1.0 + 0.6 * np.cos(TWO_PI * mp.ftf * cyc_r))
        imp += _impulse_train(2.0 * mp.bsf * cyc_r, 0.14 * g("ball"), mod, rng)
    if np.any(imp):
        imp = fftconvolve(imp, h)[:n]
    # broadband noise plus a little resonance-colored noise
    white = rng.normal(0.0, 0.008 * var["noise"] * vb, size=(3, n))
    colored = fftconvolve(rng.normal(0.0, 1.0, n), h)[:n]
    colored *= 0.004 * var["noise"] * vb / (np.std(colored) + 1e-12)

    vib_h = 1.00 * (radial + gmf) + 1.00 * imp + white[0] + colored
    vib_v = 0.85 * (radial * np.cos(0.4) + gmf) + 0.85 * imp + white[1] + 0.8 * colored
    vib_a = 1.00 * axial + 0.3 * gmf + 0.35 * imp + 0.7 * white[2] + 0.4 * colored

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
    """One recording run following a Fig. 2 profile. Returns (X, fr, torque, var)."""
    rng = np.random.default_rng(seed)
    fr, torque = OperatingProfile(condition_key, duration_s).arrays()
    mech = FAULTS[FAULT_INDEX[fault_key]].mech
    var = sample_run_variation(rng)
    X = synthesize(fr, torque, mech, rng, mp, var)
    return X, fr, torque, var


def synthesize_window(fault_key, rpm, torque_nm, n, seed=0, rpm_end=None, torque_end=None,
                      mp=None, var=None):
    """A single window at a fixed (or linearly ramping) operating point."""
    rng = np.random.default_rng(seed)
    rpm_end = rpm if rpm_end is None else rpm_end
    torque_end = torque_nm if torque_end is None else torque_end
    fr = np.linspace(rpm, rpm_end, n) / 60.0
    torque = np.linspace(torque_nm, torque_end, n)
    mech = FAULTS[FAULT_INDEX[fault_key]].mech
    var = var or sample_run_variation(rng)
    return synthesize(fr, torque, mech, rng, mp, var)
