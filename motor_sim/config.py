"""Physical constants, fault catalog, and operating conditions.

All numbers that come from the paper are marked with the table or section they
come from. Everything else is a modeling assumption and is marked as such.
"""
from dataclasses import dataclass, field

import numpy as np

# --- Acquisition (paper, Section 3 and Table 4) --------------------------------
FS = 12800  # Hz, sampling frequency of all eight channels

# Column order of the CSV files in the dataset (Table 4). Column 0 is time.
CHANNELS = [
    "keyphase",   # once-per-revolution pulse, raw volts
    "torque",     # torque on the gearbox input shaft, 100 mV/Nm
    "vib_h",      # drive-end vibration, horizontal radial, 100 mV/g
    "vib_a",      # drive-end vibration, axial, 100 mV/g
    "vib_v",      # drive-end vibration, vertical radial, 100 mV/g
    "cur_a",      # phase A current, 100 mV/A
    "cur_b",      # phase B current, 100 mV/A
    "cur_c",      # phase C current, 100 mV/A
]

SENS_TORQUE = 0.100  # V/Nm  (paper: torque sensor S2001, 100 mV/Nm)
SENS_VIB = 0.100     # V/g   (paper: TES001V, 100 mV/g)
SENS_CUR = 0.100     # V/A   (paper: Fluke i30s, 100 mV/A)
KEYPHASE_HIGH = 4.0  # V, pulse level measured on the real key-phase channel (0-4 V)
KEYPHASE_DUTY = 0.05 # fraction of a revolution the pulse stays high (assumed)


@dataclass
class MotorParams:
    """Motor and bearing constants.

    Calibrated against the real MCC5-THU recordings (December 2026), which
    contradict the paper in two places: the motor has ONE pole pair (fe = 16.7,
    33.4, 50.2 Hz at 1000, 2000, 3000 rpm; Table 2 says 2), and the torque
    sensor reads the motor-shaft torque, 0.7 to 6 Nm, while the 20 and 40 Nm of
    the file names are the brake torque on the gearbox output.
    """
    pole_pairs: int = 1                    # measured (Table 2 says 2, which is wrong)
    air_gap_mm: float = 0.5                # Table 2, single-side air gap
    # SKF 6205 dimensionless defect frequencies (Table 7), multiples of shaft speed
    bpfo: float = 3.585
    bpfi: float = 5.415
    bsf: float = 2.357
    ftf: float = 0.398   # cage frequency, (1 - Bd/Pd)/2 with Bd=7.94, Pd=39.04 (Table 3)
    # Variable-frequency drive (measured): the drive sets fe; the shaft lags by the slip
    fe_per_rpm_cmd: float = 1.0027 / 60.0  # Hz per commanded rpm (16.71 Hz at "1000 rpm")
    slip_hz_per_nm: float = 0.11           # slip frequency s*fe per Nm of shaft torque
    # Stator current, measured: I = sqrt(i_mag^2 + (i_per_nm * T)^2), 1.6 A idle, 2.4 A at 6 Nm
    i_mag_rms: float = 1.55
    i_per_nm: float = 0.30
    torque_ref: float = 6.0                # Nm, shaft torque at the 40 Nm brake setting
    # Brake setting (file name, Nm) -> torque read on the motor shaft (Nm), measured
    brake_nm: tuple = (0.0, 15.0, 20.0, 30.0, 40.0)
    shaft_nm: tuple = (0.7, 1.75, 2.3, 4.3, 5.95)
    # Two-stage gearbox: the first-stage mesh shows at 29x in every real recording
    gear_teeth_1: int = 29

    def shaft_torque(self, brake_nm):
        return np.interp(brake_nm, self.brake_nm, self.shaft_nm)


# --- Fault catalog --------------------------------------------------------------
# The 24 classes of the real MCC5-THU recordings, keyed by the exact class names
# used in the dataset's file names, so a model trained here can be scored on the
# real CSV files without a mapping table. Each class is a dictionary of
# "mechanisms" with severity weights (see signals.py).

@dataclass
class FaultSpec:
    key: str
    label: str
    group: str                      # healthy | mechanical | electrical | bearing | compound
    mech: dict = field(default_factory=dict)
    description: str = ""


_IN = "Inner raceway notch 0.6 mm wide, 0.5 mm deep"
_OUT = "Outer raceway notch 0.6 mm wide, 0.5 mm deep"
FAULTS = [
    FaultSpec("health", "Healthy", "healthy", {},
              "Reference condition, no fault introduced."),
    # --- Mechanical single faults (Section 4) ---
    FaultSpec("bend", "Bent shaft", "mechanical", {"bent": 1.0},
              "Permanent 0.2 mm shaft bend from a four-point bending test."),
    FaultSpec("static_eccentricity_L", "Static eccentricity (L)", "mechanical", {"static_ecc": 0.5},
              "0.125 mm radial offset of the stator bore (25% of the air gap)."),
    FaultSpec("static_eccentricity_H", "Static eccentricity (H)", "mechanical", {"static_ecc": 1.0},
              "0.250 mm radial offset of the stator bore (50% of the air gap)."),
    FaultSpec("dynamic_eccentricity", "Dynamic eccentricity", "mechanical", {"dynamic_ecc": 1.0},
              "Rotor center whirls around the stator center (Fig. 5 shows it made with an unbalance mass)."),
    # --- Electrical single faults ---
    FaultSpec("broken_bar", "Broken rotor bars", "electrical", {"broken_bar": 1.0},
              "Three consecutive rotor bars removed, end ring rebalanced (Fig. 6)."),
    FaultSpec("winding_L", "Stator winding short (L)", "electrical", {"winding": 0.8},
              "Inter-turn short, circulating current 5% of rated phase current."),
    FaultSpec("winding_H", "Stator winding short (H)", "electrical", {"winding": 1.0},
              "Inter-turn short, circulating current 10% of rated phase current."),
    FaultSpec("voltage_unbalance_L", "Voltage unbalance (L)", "electrical", {"volt_unbal": 1.0},
              "Series resistor in one supply phase, 4% voltage unbalance (Fig. 9)."),
    # --- Bearing faults (Table 6, Figs. 7 and 8) ---
    FaultSpec("bearing_inner_L", "Bearing inner race (L)", "bearing", {"inner": 0.7},
              "Inner raceway notch 0.2 mm wide, 0.5 mm deep."),
    FaultSpec("bearing_inner_H", "Bearing inner race (H)", "bearing", {"inner": 1.0}, _IN + "."),
    FaultSpec("bearing_outer_L", "Bearing outer race (L)", "bearing", {"outer": 0.55},
              "Outer raceway notch 0.2 mm wide, 0.5 mm deep."),
    FaultSpec("bearing_outer_H", "Bearing outer race (H)", "bearing", {"outer": 1.0}, _OUT + "."),
    FaultSpec("bearing_ball_L", "Bearing rolling element (L)", "bearing", {"ball": 0.55},
              "Pitting on one ball, light."),
    FaultSpec("bearing_ball_H", "Bearing rolling element (H)", "bearing", {"ball": 1.0},
              "360-degree circumferential pitting on one ball."),
    FaultSpec("bearing_outer_H_and_inner_H", "Bearing outer (H) + inner (H)", "bearing",
              {"outer": 1.0, "inner": 1.0}, "Outer and inner raceway defects at the same time."),
    # --- Compound faults: one rotor or stator fault plus a bearing defect (Table 1) ---
]
for _k, _lab, _grp, _m in (("broken_bar", "Broken rotor bars", "electrical", {"broken_bar": 1.0}),
                           ("dynamic_eccentricity", "Dynamic eccentricity", "mechanical", {"dynamic_ecc": 1.0}),
                           ("static_eccentricity_H", "Static eccentricity (H)", "mechanical", {"static_ecc": 1.0}),
                           ("winding_H", "Winding short (H)", "electrical", {"winding": 1.0})):
    for _b, _blab, _bm, _bd in (("inner_H", "inner race (H)", {"inner": 1.0}, _IN),
                                ("outer_H", "outer race (H)", {"outer": 1.0}, _OUT)):
        FAULTS.append(FaultSpec(f"{_k}_and_bearing_{_b}", f"{_lab} + {_blab}", "compound", {**_m, **_bm},
                                f"{_lab} combined with a bearing defect: {_bd[0].lower() + _bd[1:]}."))
FAULT_NAMES = [f.key for f in FAULTS]
FAULT_INDEX = {f.key: i for i, f in enumerate(FAULTS)}


# --- Operating conditions (paper Section 4, Fig. 2) -----------------------------
# Two families of 90 s profiles, 3 speeds x 2 brake torques x 2 families = 12
# conditions, as in the paper. `torque` is the brake setting of the file names.

@dataclass
class Condition:
    key: str
    family: str          # "torque_circulation" | "speed_circulation"
    rpm: float           # constant speed, or peak speed of the ramp
    torque: float        # constant torque, or peak torque of the ramp


CONDITIONS = []
for _fam in ("torque_circulation", "speed_circulation"):
    for _T in (20.0, 40.0):
        for _rpm in (1000.0, 2000.0, 3000.0):
            CONDITIONS.append(Condition(f"{_fam}_{int(_T)}Nm_{int(_rpm)}rpm", _fam, _rpm, _T))
CONDITION_NAMES = [c.key for c in CONDITIONS]

# Operating profiles, measured on the real recordings (they differ from Fig. 2):
#   torque_circulation: the brake goes 0 -> Tmax -> 0.75 Tmax -> Tmax -> 0
#   speed_circulation:  the speed goes ~0.1 P -> P -> P - 500 rpm -> P -> ~0.1 P
# Breakpoints are (u, value) with u the normalized time 0..1 of a 90 s run.
TORQUE_PROFILE = [            # fraction of the brake setting
    (0.000, 0.00), (0.033, 0.00), (0.100, 1.00), (0.311, 1.00), (0.378, 0.75),
    (0.600, 0.75), (0.644, 1.00), (0.856, 1.00), (0.922, 0.00), (1.000, 0.00),
]
SPEED_PROFILE = [             # (u, fraction of peak, rpm offset): rpm = frac * P + offset
    (0.000, 0.10, 0.0), (0.100, 1.00, 0.0), (0.322, 1.00, 0.0), (0.378, 1.00, -500.0),
    (0.600, 1.00, -500.0), (0.644, 1.00, 0.0), (0.878, 1.00, 0.0), (0.978, 0.12, 0.0),
    (1.000, 0.10, 0.0),
]


def profile_point(family, peak_rpm, brake_nm, u):
    """Commanded speed [rpm] and brake torque [Nm] at normalized time u (array or scalar)."""
    u = np.asarray(u, dtype=float)
    if family == "torque_circulation":
        tu, tv = zip(*TORQUE_PROFILE)
        return np.full_like(u, peak_rpm), brake_nm * np.interp(u, tu, tv)
    su = [p[0] for p in SPEED_PROFILE]
    sv = [p[1] * peak_rpm + p[2] for p in SPEED_PROFILE]
    return np.interp(u, su, sv), np.full_like(u, brake_nm)


# Windows whose mean speed falls below this value are discarded: at standstill
# there is no rotation to diagnose.
MIN_RPM_FOR_DIAGNOSIS = 200.0
