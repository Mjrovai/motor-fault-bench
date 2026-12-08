# Motor Fault Bench

[![Open the live demo](https://img.shields.io/badge/%E2%96%B6%20Open%20the%20live%20demo-0A7FB0?style=for-the-badge&logoColor=white)](https://mjrovai.github.io/motor-fault-bench/demo/)

**Live demo:** [mjrovai.github.io/motor-fault-bench/demo](https://mjrovai.github.io/motor-fault-bench/demo/) (runs entirely in the browser, nothing to install)

A fault-detection simulator for a three-phase asynchronous (induction) motor, with a
multi-layer perceptron (MLP) classifier trained on synthetic signals calibrated against the
real recordings of the MCC5-THU dataset:

> S. Chen, Z. Liu, C. Li, D. Zou, X. He, D. Zhou, "Multi-mode fault diagnosis datasets of
> three-phase asynchronous motor under variable working conditions," *Data in Brief* 65
> (2026) 112583. https://doi.org/10.1016/j.dib.2026.112583 (CC BY 4.0).
> Dataset: https://data.mendeley.com/datasets/6s3dggj9mw/1

![Color axonometric drawing of the test rig: frequency inverter, current clamps, blue asynchronous motor with a cutaway showing the copper stator windings and the rotor bars, triaxial accelerometer with its h, a, and v axes, balance disc, key-phase sensor, torque sensor, parallel gearbox, magnetic powder brake, winding fault resistor, and the 8-channel data acquisition unit](demo/rig.svg)

*The test rig of Fig. 1 of the paper, drawn in color from simple 3D solids by [`demo/src/make_rig.py`](demo/src/make_rig.py). In the browser demo the drawing is interactive: the part carrying the selected fault glows red, hovering any part shows its role and channel number, and the shaft, rotor bars, and bearing balls turn at the simulated speed (slowed down 20 times), with the key-phase LED flashing once per turn. A "Photo" button shows the real rig, Fig. 1 of Chen et al., Data in Brief 65 (2026) 112583, [doi:10.1016/j.dib.2026.112583](https://doi.org/10.1016/j.dib.2026.112583), reproduced unmodified under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*

The project has three parts:

| Part | What it does |
|---|---|
| `motor_sim/` | Synthesizer of the 8 acquisition channels calibrated on the real recordings, order-tracked feature extractor, dataset generator with leakage-free splits, PyTorch MLP |
| `calibration/` | Summary statistics of the real MCC5-THU features and the script that compares the simulator with them |
| `train.py`, `simulate.py` | Train and evaluate the classifier; simulate a window or a full operating profile from the command line |
| `demo/` | Self-contained browser page (no server): synthesizes signals, extracts the 54 features, and runs the MLP in JavaScript, with scope traces, spectra with fault markers, a profile timeline, a live drawing of the network, and an MCU memory/latency budget |
| `mcu_profile.py`, `export_c.py`, `mcu/` | Memory and latency estimates for ESP32-S3, ESP32, RP2350, and nRF52840; weights exported as a C header with a minimal inference routine |

**The signals are synthetic, calibrated against the real recordings.** The first version of
this project was built from the paper alone. After the real dataset was downloaded and analyzed
(December 2026), the simulator was recalibrated: the healthy baseline is now measured on the
real healthy runs, and every fault amplitude is tuned so its feature changes match the real data
(see [Calibration against the real recordings](#calibration-against-the-real-recordings)). It is
meant for teaching and for prototyping a pipeline that can then be pointed at the real CSV files,
which share the same 9-column layout (time, key-phase, torque, 3 vibration axes, 3 phase
currents) and the same class names.

## What is reproduced from the dataset

- **Acquisition:** 12.8 kHz, 8 synchronous channels, raw sensor volts with the paper's
  sensitivities (torque 100 mV/Nm, vibration 100 mV/g, current 100 mV/A). Table 4 column order.
- **Motor and bearing:** **one pole pair** (measured: fe = 16.7, 33.4, 50.2 Hz at 1000, 2000,
  3000 rpm; Table 2 of the paper says 2, which is wrong), 0.5 mm air gap, SKF 6205 with
  dimensionless defect frequencies BPFO 3.585, BPFI 5.415, BSF 2.357 (Tables 2, 3, 7); the cage
  frequency FTF 0.398 is derived from the ball and pitch diameters in Table 3.
- **Fault catalog:** the 24 classes of the real recordings, keyed by the exact class names of
  the dataset files: healthy, bent shaft, static eccentricity (L and H), dynamic eccentricity,
  broken rotor bars, stator winding short (L and H), voltage unbalance (L; the H level of the
  paper is not in the data), bearing inner race, outer race, and rolling element (L and H each),
  outer + inner race, and eight compounds of {broken bars, dynamic eccentricity, static
  eccentricity H, winding short H} with {inner race H, outer race H}. See `motor_sim/config.py`.
- **Operating conditions:** the 12 conditions (constant speed 1000, 2000, 3000 rpm with a
  torque profile; constant torque 20 or 40 Nm with a speed profile), with the profiles **as
  measured**: the brake goes 0 → Tmax → 0.75 Tmax → Tmax → 0, and the speed goes up to P,
  down to P − 500 rpm, and back (not 0.75 P as Fig. 2 suggests). The 20 and 40 Nm are the
  brake setting; the torque sensor reads 0.7 to 6 Nm on the motor shaft.
- **Evaluation protocol:** run-level splitting before windowing, and an unknown-condition
  experiment, as recommended in the paper's usage notes.

## Calibration against the real recordings

The real MCC5-THU recordings (288 files of 90 s, 39,700 windows) were run through the same
54-feature extractor. `calibration/real_thu_reference.json` keeps only summary statistics:
for the healthy motor, the median of every feature in each operating condition and plateau;
for each fault, its *signature*, the median change of each feature relative to the healthy
motor in the same condition. `python calibration/compare.py` synthesizes the same conditions
and prints both comparisons side by side.

What was measured and is now built in (`motor_sim/config.py`, `motor_sim/signals.py`):

- **Drive and motor.** A variable-frequency drive sets fe (16.71 Hz at a 1000 rpm setpoint);
  the shaft lags by a slip frequency of 0.11 Hz per Nm of shaft torque; the stator current is
  √(1.55² + (0.30·T)²) A, so 1.6 A idle and 2.4 A at 6 Nm; the brake setting maps to shaft
  torque through a measured table (0 → 0.7 Nm, 20 → 2.3 Nm, 40 → 5.95 Nm). Current harmonics
  are the measured ones (0.3% 3rd, 0.7% 5th, 0.6% 7th), and the three phases are balanced to
  0.3%.
- **Vibration.** The real healthy vibration is 0.05 to 1.2 g, five to twenty times the first
  version's guess, and it is mostly a broadband structural response: resonances near 1.85 kHz
  (horizontal), 1.15 kHz (axial), and 4.3 kHz (vertical), plus the first-stage gear mesh at 29×,
  which becomes very strong axially around 2000 to 2500 rpm. Levels per axis are interpolated
  from the real healthy runs as a function of speed.
- **Faults.** Each amplitude is tuned to the real signature. Bearing defects raise the envelope
  line at BPFO, BPFI, or 2·BSF by about ten to twenty times, and on the real rig they do it as
  a periodic modulation of broadband noise, not as clean impacts: kurtosis barely moves. Voltage
  unbalance is the strongest electrical fault (negative-sequence current ×90, 3rd harmonic ×12).
  Static eccentricity raises the 3rd harmonic (×1.6 and ×2.4 for L and H). Broken bars show up
  as slow envelope modulation of the current, because 1.28 s windows cannot resolve the
  fe(1 ± 2s) sidebands. The winding short is nearly invisible, as on the real rig, and its two
  severities are almost identical.

What is deliberately **not** copied from the real data, because it looks like a property of a
particular recording session rather than of the fault: `bearing_ball_H` shows no ball signature
at all in the real files (it is modeled with a physical signature here); the broken-bar rotor
has four times the healthy axial 1× vibration; and the vibration level shifts from one session
to the next. In the real dataset every class is a single continuous recording session, so a
classifier trained on it can learn the session instead of the fault. The simulator has no such
shortcut.

Result of the calibration, from `python calibration/compare.py`:

| Check | Result |
|---|---|
| Healthy features, synthetic minus real (median over 24 operating points) | within 0.1 decade for vibration RMS, 1×, 2×, 2–6 kHz band, current RMS, unbalance, harmonics, torque features |
| Fault signatures, median error over 23 faults × 54 features | 0.12 decade |
| MLP trained **only on synthetic data**, tested on the real THU windows (24 classes, chance 4.2%) | **30.5%** of windows, 32.8% of files (first version: 3.8%) |
| Same model, voltage unbalance windows recognized | 97.5% |
| Same model, "has a bearing defect or not" | 78.7% |

## Signal model

Each fault mechanism adds a signature to the measured healthy baseline (`motor_sim/signals.py`):

| Mechanism | Signature |
|---|---|
| Bent shaft | 1× vibration, stronger axially |
| Static eccentricity | 3rd current harmonic, negative-sequence current, sidebands at fe ± fr, unbalanced magnetic pull at 2·fe |
| Dynamic eccentricity | 1× vibration, sidebands at fe ± fr, 2·fe torque ripple |
| Broken rotor bars | Current sidebands at fe(1 ± 2s) growing with load, seen as slow envelope modulation; 1× vibration sidebands at ± 2·s·fe |
| Winding short | Nearly invisible: a little 5th harmonic and 2·fe vibration |
| Voltage unbalance | Negative-sequence current, 3rd harmonic, 2·fe torque ripple and vibration |
| Bearing defects | Noise in a 3 to 4.5 kHz resonance, amplitude-modulated at BPFO, BPFI (also at 1×, load zone), or 2·BSF (also at FTF) |

With one pole pair, 2·fe and 2·fr are less than 1.5 Hz apart, so the 2× and 2·fe features read
the same spectral line, exactly as on the real rig. Every run draws its own sensor gains,
mounting (vibration level per axis), resonance frequency, harmonic phases, inherent
asymmetries, slow load fluctuation, and a ±15% fault-severity jitter, so two runs of the same
condition differ the way two real recordings do.

## Features and classifier

Windows are 16 384 samples (1.28 s) with 50% overlap. The shaft frequency fr is measured from
the key-phase pulses and the supply frequency fe from the current spectrum; every spectral
feature is then read at a multiple of fr or fe (order tracking), which is what lets a single
model work from 200 to 3000 rpm. The 54 features (`motor_sim/features.py`) cover:

- operating point: rpm, torque, fe, slip;
- per vibration axis: RMS, kurtosis, crest factor, amplitudes at 1×, 2×, 2·fe, 2 to 6 kHz band
  RMS, envelope-spectrum amplitudes at BPFO, BPFI, 2·BSF and their modulation sidebands;
- currents: per-phase RMS, unbalance, negative-sequence ratio, 3rd and 5th harmonics,
  sidebands at fe ± fr and fe(1 ± 2s), envelope modulation depth;
- torque: ripple, 2·fe and 1× components, 0.5 to 10 Hz band.

The MLP is 54 → 128 → 64 → 24 with ReLU and dropout 0.2, trained with Adam, cosine schedule,
and light label smoothing (`train.py`).

## Results

Dataset: 24 classes × 12 profiles × 4 runs of 30 s = 1152 runs, 51,840 windows. Windows with
a mean speed below 200 rpm are discarded. Full reports with per-class precision/recall and
per-condition accuracy are in `models/report.md` and `models/holdout_2000rpm/report.md`.

| Experiment | Test accuracy |
|---|---|
| Run-level split (2 runs train, 1 val, 1 test per condition) | 70.6% |
| Unknown condition: all four 2000 rpm profiles held out | 46.6% |
| Trained on synthetic, tested on the real MCC5-THU windows | 30.5% (chance 4.2%) |

These numbers are lower than the first version's 97%, and that is the point of the
recalibration. With fault amplitudes as small as on the real rig, some classes are hard to tell
apart from their signals alone: the two winding-short severities, a bent shaft versus dynamic
eccentricity versus healthy, broken bars versus healthy (the 1.28 s window cannot resolve the
sidebands), and the light versus high severity of the same defect. The kind of bearing defect
(none, outer, inner, ball, or outer + inner) is right in 98.6% of the windows, and voltage
unbalance in 100%; what goes wrong is mostly the severity, or a weak fault riding on top of a
bearing defect. Holding out a whole speed is harder still,
because the structure responds differently at every speed (the axial gear-mesh resonance sits
right around 2000 rpm), and the weak mechanical signatures are smaller than that variation.
Classifiers trained on the real files reach 93 to 99% partly because every real class is one
recording session; the simulator shows what the physics alone supports.

## Inside the demo: the network and the MCU budget

The **Neural network** panel draws the MLP (54 → 128 → 64 → 24) with the activations of the
window being diagnosed: input cells show the standardized features (blue above the training
mean, copper below), hidden cells light up in proportion to their ReLU output, and output cells
show the softmax probabilities. The 150 strongest weights of each layer are drawn as edges.
Below the drawing sit the training hyperparameters and the loss and validation-accuracy curves.

The **On a microcontroller** panel estimates RAM and latency for the whole pipeline (feature
extraction plus MLP) on four targets, from the numbers in `mcu/targets.json`. The same
computation runs from the command line:

```bash
python mcu_profile.py                         # all targets, 16 384-sample window
python mcu_profile.py --target esp32s3 --window 8192
```

For the trained model on an ESP32-S3 at 240 MHz:

| Item | Value |
|---|---|
| Parameters / MACs per inference | 16,856 / 16,640 |
| Weights in flash | 66 KB float32, 17 KB int8 |
| MLP latency | ~0.1 ms float32, ~0.03 ms int8 |
| Window buffer (16 384 × 8 channels) | 512 KB float32, 256 KB int16 |
| FFT working set | ~224 KB |
| Feature extraction (22 FFTs of 16 384 points) | ~60 ms |
| Total per window vs. 640 ms hop | ~60 ms, CPU duty ~9% |

The lesson for a student is that the MLP is not the problem. The window buffer and the FFTs
are: on an ESP32-S3 the full 8-channel window only fits with PSRAM (or as int16), and on a
256 KB part such as the nRF52840 the window must be shortened, which coarsens the frequency
resolution and calls for retraining. The cost constants (cycles per MAC, FFT constant) are
order-of-magnitude values for vendor-optimized kernels; measure on the board before trusting
them.

`export_c.py` writes the trained weights to `mcu/mlp_weights.h` together with a
dependency-free float32 inference routine (`mcu/mlp_infer.c`, about 1 KB of RAM) that
reproduces the Python probabilities to 1e-7. Only the 54-feature extractor remains to be
ported to the target, with an FFT library such as ESP-DSP or CMSIS-DSP.

## Quick start

```bash
pip install -r requirements.txt
python calibration/compare.py                           # synthetic vs real features, side by side
python -m motor_sim.dataset --runs 4 --duration 30      # ~1 min on 16 cores -> data/features.npz
python train.py                                          # -> models/mlp.pt, mlp.json, report.md
python train.py --out models/holdout_2000rpm --holdout torque_circulation_20Nm_2000rpm \
    torque_circulation_40Nm_2000rpm speed_circulation_20Nm_2000rpm speed_circulation_40Nm_2000rpm
python simulate.py --list
python simulate.py --fault bearing_outer_L --rpm 1000 --torque 20   # rpm setpoint, brake Nm
python simulate.py --fault broken_bar --condition torque_circulation_40Nm_2000rpm --run --csv run.csv
python demo/src/make_rig.py                              # -> demo/src/rig.svg (rig drawing)
python build_demo.py                                     # -> demo/index.html
python mcu_profile.py                                    # RAM and latency estimates per MCU
python export_c.py                                       # -> mcu/mlp_weights.h, mcu/mlp_infer.c
```

Open `demo/index.html` in a browser. Everything runs client-side: pick a fault, drag the speed
setpoint and brake load sliders, press **New sample** for a fresh run, or **Run profile** to
replay one of the 12 operating profiles and watch the diagnosis on the timeline.

## Checking the JavaScript port

The browser demo re-implements the synthesizer, the feature extractor, and the MLP forward
pass in JavaScript. `tests/check_js_port.mjs` compares them with the Python reference on
exported windows (feature agreement is within 1e-6 relative), checks that the synthesizer
constants are identical, and checks that JavaScript-synthesized windows have the same feature
medians as Python-synthesized ones:

```bash
python tests/export_vectors.py && node tests/check_js_port.mjs
```

## Using the real dataset

Download the archive from Mendeley Data, then load a CSV (9 columns, column 0 is time),
drop the time column, and pass `WINDOW`-sized slices to `extract_features`; the default
`MotorParams()` already has the measured single pole pair. The class names in `FAULT_NAMES`
are the ones in the file names (`health`, `bearing_inner_H`, `broken_bar_and_bearing_outer_H`,
and so on), so a model trained here can be scored on the real files directly. Two cautions
from the analysis: in each class all 12 files come from one recording session, so split by
condition or test on the sister ZZU-MCC5 dataset to see how much a model learned the session;
and `bearing_ball_H` shows no ball-defect signature in the real files.

## Credits

Conceived and directed by Marcelo Rovai. The simulator, feature extractor, training code,
and browser demo were generated by Claude Fable 5.1 (Anthropic) under his direction. The
analysis of the real recordings, the recalibration of the simulator against them, and the
color drawing of the test rig were generated by Claude Opus 5.5 (Anthropic), also under his
direction. The photo of the rig is Fig. 1 of Chen et al., used under CC BY 4.0. The fault catalog and test
rig specifications come from the paper by Chen et al. cited above; the motor model, operating
profiles, vibration levels, and fault amplitudes come from their dataset.

## License

MIT for the code in this repository. The paper and dataset it draws on are CC BY 4.0,
copyright of their authors.
