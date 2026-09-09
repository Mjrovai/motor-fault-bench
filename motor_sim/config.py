"""Physical constants, fault catalog, and operating conditions.

All numbers that come from the paper are marked with the table or section they
come from. Everything else is a modeling assumption and is marked as such.
"""
from dataclasses import dataclass, field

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
KEYPHASE_HIGH = 5.0  # V, assumed TTL-like pulse level
KEYPHASE_DUTY = 0.05 # fraction of a revolution the pulse stays high (assumed)


@dataclass
class MotorParams:
    """Motor and bearing constants (paper Tables 2, 3, 7) plus assumptions."""
    pole_pairs: int = 2                    # Table 2
    air_gap_mm: float = 0.5                # Table 2, single-side air gap
    # SKF 6205 dimensionless defect frequencies (Table 7), multiples of shaft speed
    bpfo: float = 3.585
    bpfi: float = 5.415
    bsf: float = 2.357
    ftf: float = 0.398   # cage frequency, (1 - Bd/Pd)/2 with Bd=7.94, Pd=39.04 (Table 3)
    # Assumed electrical model of the test rig (not in the paper)
    i_noload_rms: float = 1.5     # A, no-load phase current
    i_per_nm: float = 0.12        # A/Nm, current increase with torque
    slip_ref: float = 0.04        # slip at torque_ref
    torque_ref: float = 40.0      # Nm, maximum torque in the profiles (Fig. 2a)
    # Assumed gearbox on the test rig (two-stage parallel gearbox, Fig. 1)
    gear_teeth_1: int = 29
    # Assumed structural resonance excited by bearing impacts
    resonance_hz: float = 3600.0
    resonance_decay_s: float = 0.0006

    def slip(self, torque_nm):
        return self.slip_ref * max(0.05, torque_nm / self.torque_ref)


# --- Fault catalog --------------------------------------------------------------
# Each fault condition is a dictionary of "mechanisms" with severity weights.
# The paper's 24 conditions are described in Section 3 and 4; the paper text
# explicitly names the ones below. Severity codes: L = light, H = high.

@dataclass
class FaultSpec:
    key: str
    label: str
    group: str                      # healthy | mechanical | electrical | bearing | compound
    mech: dict = field(default_factory=dict)
    description: str = ""


FAULTS = [
    FaultSpec("healthy", "Healthy", "healthy", {},
              "Reference condition, no fault introduced."),
    # --- Mechanical single faults (Section 4) ---
    FaultSpec("unbalance", "Rotor unbalance", "mechanical", {"unbalance": 1.0},
              "Imbalance mass attached to the rotor shaft (Fig. 5)."),
    FaultSpec("bent_shaft", "Bent shaft", "mechanical", {"bent": 1.0},
              "Permanent 0.2 mm shaft bend from a four-point bending test."),
    FaultSpec("static_ecc_L", "Static eccentricity (L)", "mechanical", {"static_ecc": 0.5},
              "0.125 mm radial offset of the stator bore (25% of the air gap)."),
    FaultSpec("static_ecc_H", "Static eccentricity (H)", "mechanical", {"static_ecc": 1.0},
              "0.250 mm radial offset of the stator bore (50% of the air gap)."),
    FaultSpec("dynamic_ecc", "Dynamic eccentricity", "mechanical", {"dynamic_ecc": 1.0},
              "Rotor center whirls around the stator center."),
    # --- Electrical single faults ---
    FaultSpec("broken_bar", "Broken rotor bars", "electrical", {"broken_bar": 1.0},
              "Three consecutive rotor bars removed, end ring rebalanced (Fig. 6)."),
    FaultSpec("winding_L", "Stator winding short (L)", "electrical", {"winding": 0.5},
              "Inter-turn short, circulating current 5% of rated phase current."),
    FaultSpec("winding_H", "Stator winding short (H)", "electrical", {"winding": 1.0},
              "Inter-turn short, circulating current 10% of rated phase current."),
    FaultSpec("volt_unbal_L", "Voltage unbalance (L)", "electrical", {"volt_unbal": 0.5},
              "Series resistor in one supply phase, 4% voltage unbalance (Fig. 9)."),
    FaultSpec("volt_unbal_H", "Voltage unbalance (H)", "electrical", {"volt_unbal": 1.0},
              "Series resistor in one supply phase, 8% voltage unbalance (Fig. 9)."),
    # --- Bearing single faults (Table 6, Figs. 7 and 8) ---
    FaultSpec("bearing_inner_L", "Bearing inner race (L)", "bearing", {"inner": 0.5},
              "Inner raceway notch 0.2 mm wide, 0.5 mm deep."),
    FaultSpec("bearing_inner_H", "Bearing inner race (H)", "bearing", {"inner": 1.0},
              "Inner raceway notch 0.6 mm wide, 0.5 mm deep."),
    FaultSpec("bearing_outer_L", "Bearing outer race (L)", "bearing", {"outer": 0.5},
              "Outer raceway notch 0.2 mm wide, 0.5 mm deep."),
    FaultSpec("bearing_outer_H", "Bearing outer race (H)", "bearing", {"outer": 1.0},
              "Outer raceway notch 0.6 mm wide, 0.5 mm deep."),
    FaultSpec("bearing_ball", "Bearing rolling element", "bearing", {"ball": 1.0},
              "360-degree circumferential pitting on one ball."),
    FaultSpec("bearing_compound", "Bearing compound (inner + outer)", "bearing",
              {"inner": 1.0, "outer": 1.0},
              "Inner and outer raceway defects at the same time."),
    # --- Mechanical-electrical compound faults (Section 4, last paragraph, Table 5) ---
    FaultSpec("outer_H+static_ecc", "Outer race (H) + static eccentricity", "compound",
              {"outer": 1.0, "static_ecc": 1.0},
              "Outer-race defect combined with a fixed radial offset."),
    FaultSpec("outer_H+unbalance", "Outer race (H) + rotor unbalance", "compound",
              {"outer": 1.0, "unbalance": 1.0},
              "Outer-race defect combined with an imbalance mass."),
    FaultSpec("outer_H+broken_bar", "Outer race (H) + broken rotor bars", "compound",
              {"outer": 1.0, "broken_bar": 1.0},
              "Outer-race defect combined with three broken bars."),
    FaultSpec("winding_H+outer_H", "Winding short (H) + outer race (H)", "compound",
              {"winding": 1.0, "outer": 1.0},
              "10% inter-turn short combined with a 0.6 mm outer-race notch."),
    FaultSpec("winding_H+inner_H", "Winding short (H) + inner race (H)", "compound",
              {"winding": 1.0, "inner": 1.0},
              "10% inter-turn short combined with a 0.6 mm inner-race notch."),
]
FAULT_NAMES = [f.key for f in FAULTS]
FAULT_INDEX = {f.key: i for i, f in enumerate(FAULTS)}


# --- Operating conditions (paper Section 4, Fig. 2) -----------------------------
# Two families of 90 s profiles:
#   torque_circulation: constant speed (1000/2000/3000 rpm), torque follows
#       0 -> Tmax (10-30 s) -> 0.75 Tmax (35-55 s) -> Tmax (60-80 s) -> 0
#   speed_circulation:  constant torque (20/40 Nm), speed follows the same shape.
# 3 speeds x 2 torques x 2 families = 12 conditions, as in the paper.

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

# Breakpoints of the Fig. 2 profile in normalized time (0..1 of the run):
# (u, fraction of peak value)
PROFILE_BREAKPOINTS = [
    (0.000, 0.00), (0.111, 1.00), (0.333, 1.00), (0.389, 0.75),
    (0.611, 0.75), (0.667, 1.00), (0.889, 1.00), (1.000, 0.00),
]

# Windows whose mean speed falls below this value are discarded: at standstill
# there is no rotation to diagnose.
MIN_RPM_FOR_DIAGNOSIS = 200.0
