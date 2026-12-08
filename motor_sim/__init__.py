"""
motor_sim - Physics-inspired signal simulator and MLP fault classifier for a
2.2 kW three-phase asynchronous motor.

The simulator reproduces the channel layout, sampling rate, fault catalog, and
operating-condition profiles of the MCC5-THU dataset described in:

    S. Chen, Z. Liu, C. Li, D. Zou, X. He, D. Zhou, "Multi-mode fault diagnosis
    datasets of three-phase asynchronous motor under variable working
    conditions", Data in Brief 65 (2026) 112583.
    https://doi.org/10.1016/j.dib.2026.112583

The signals are synthetic, calibrated against the real recordings: the healthy
baseline (drive, slip, current, structural vibration, gear mesh) is measured,
and each fault's amplitude is tuned so its feature changes match the real data
(see calibration/). They are meant for teaching and for prototyping a pipeline
that can then be pointed at the real CSV files, which share the same layout.
"""
from .config import FS, CHANNELS, FAULTS, FAULT_NAMES, CONDITIONS, MotorParams
from .signals import synthesize_run, synthesize_window, OperatingProfile
from .features import extract_features, FEATURE_NAMES, WINDOW
from .model import MLP

__all__ = [
    "FS", "CHANNELS", "FAULTS", "FAULT_NAMES", "CONDITIONS", "MotorParams",
    "synthesize_run", "synthesize_window", "OperatingProfile",
    "extract_features", "FEATURE_NAMES", "WINDOW", "MLP",
]
