# Motor Fault Bench

[![Open the live demo](https://img.shields.io/badge/%E2%96%B6%20Open%20the%20live%20demo-0A7FB0?style=for-the-badge&logoColor=white)](https://mjrovai.github.io/motor-fault-bench/demo/)

**Live demo:** [mjrovai.github.io/motor-fault-bench/demo](https://mjrovai.github.io/motor-fault-bench/demo/) (runs entirely in the browser, nothing to install)

A fault-detection simulator for a three-phase asynchronous (induction) motor, with a
multi-layer perceptron (MLP) classifier trained on synthetic signals that follow the
specifications of the MCC5-THU dataset paper:

> S. Chen, Z. Liu, C. Li, D. Zou, X. He, D. Zhou, "Multi-mode fault diagnosis datasets of
> three-phase asynchronous motor under variable working conditions," *Data in Brief* 65
> (2026) 112583. https://doi.org/10.1016/j.dib.2026.112583 (CC BY 4.0).
> Dataset: https://data.mendeley.com/datasets/6s3dggj9mw/1

![Side view of the test rig: supply and drive, current clamps, motor cutaway with stator, rotor, and bearings, accelerometer, key-phase sensor, torque sensor, two-stage gearbox, magnetic powder brake, and the 8-channel DAQ](demo/rig.svg)

*The test rig of Fig. 1 of the paper, redrawn as a schematic. In the browser demo the drawing is interactive: the component carrying the selected fault is highlighted, and hovering any part shows its role and channel number.*

The project has three parts:

| Part | What it does |
|---|---|
| `motor_sim/` | Physics-inspired synthesizer of the 8 acquisition channels, order-tracked feature extractor, dataset generator with leakage-free splits, PyTorch MLP |
| `train.py`, `simulate.py` | Train and evaluate the classifier; simulate a window or a full operating profile from the command line |
| `demo/` | Self-contained browser page (no server): synthesizes signals, extracts the 54 features, and runs the MLP in JavaScript, with scope traces, spectra with fault markers, a profile timeline, a live drawing of the network, and an MCU memory/latency budget |
| `mcu_profile.py`, `export_c.py`, `mcu/` | Memory and latency estimates for ESP32-S3, ESP32, RP2350, and nRF52840; weights exported as a C header with a minimal inference routine |

**The signals are synthetic.** The real dataset is a 9.5 GB archive, so this project
reproduces its *structure* (channels, sampling rate, fault catalog, operating profiles) and
adds textbook fault signatures. It is meant for teaching and for prototyping a pipeline that
can later be pointed at the real CSV files, which share the same 9-column layout (time,
key-phase, torque, 3 vibration axes, 3 phase currents).

## What is reproduced from the paper

- **Acquisition:** 12.8 kHz, 8 synchronous channels, raw sensor volts with the paper's
  sensitivities (torque 100 mV/Nm, vibration 100 mV/g, current 100 mV/A). Table 4 column order.
- **Motor and bearing:** 2 pole pairs, 0.5 mm air gap, SKF 6205 with dimensionless defect
  frequencies BPFO 3.585, BPFI 5.415, BSF 2.357 (Tables 2, 3, 7); the cage frequency
  FTF 0.398 is derived from the ball and pitch diameters in Table 3.
- **Fault catalog:** 22 conditions the paper describes explicitly (it lists 24 in total without
  enumerating all of them): healthy, rotor unbalance, bent shaft, static eccentricity
  (0.125 and 0.250 mm), dynamic eccentricity, broken rotor bars, stator winding short (5% and
  10%), voltage unbalance (4% and 8%), bearing inner/outer race (0.2 and 0.6 mm notches),
  rolling element, bearing compound, and five mechanical-electrical compound faults
  (outer race + static eccentricity / unbalance / broken bars, winding short + outer race,
  winding short + inner race). See `motor_sim/config.py`.
- **Operating conditions:** the 12 profiles of Fig. 2: constant speed (1000, 2000, 3000 rpm)
  with a 0 → Tmax → 0.75 Tmax → Tmax → 0 torque profile (Tmax 20 or 40 Nm), and constant torque
  (20 or 40 Nm) with the same shape applied to speed.
- **Evaluation protocol:** run-level splitting before windowing, and an unknown-condition
  experiment, as recommended in the paper's usage notes.

Everything else (baseline vibration levels, fault amplitudes, slip model, structural
resonance, noise) is a modeling assumption and is marked as such in the code.

## Signal model

Each fault mechanism adds a signature to a healthy baseline (`motor_sim/signals.py`):

| Mechanism | Signature |
|---|---|
| Rotor unbalance | 1× radial vibration, grows with speed squared |
| Bent shaft | 1× and 2× vibration with a strong axial component |
| Static eccentricity | Unbalanced magnetic pull at 2·fe, weak current sidebands at fe ± fr |
| Dynamic eccentricity | 1× vibration, current sidebands at fe ± fr |
| Broken rotor bars | Current sidebands at fe(1 ± 2s), torque ripple at 2·s·fe, both proportional to slip |
| Winding short | Faulted phase draws more current, negative sequence, 3rd harmonic, 2·fe vibration and torque ripple |
| Voltage unbalance | Resisted phase draws less current, negative sequence, 2·fe torque ripple, no 3rd harmonic |
| Bearing defects | Impulse trains at BPFO, BPFI (modulated at 1×), 2·BSF (modulated at FTF) exciting a 3 to 4.5 kHz resonance |

Every run draws its own sensor gains, noise level, resonance frequency, inherent asymmetries,
and a ±15% fault-severity jitter, so two runs of the same condition differ the way two real
recordings do.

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

The MLP is 54 → 128 → 64 → 22 with ReLU and dropout 0.2, trained with Adam, cosine schedule,
and light label smoothing (`train.py`).

## Results

Dataset: 22 conditions × 12 profiles × 4 runs of 30 s = 1056 runs, 47 344 windows. Windows with
a mean speed below 200 rpm are discarded. Full reports with per-class precision/recall and
per-condition accuracy are in `models/report.md` and `models/holdout_2000rpm/report.md`.

| Experiment | Test accuracy |
|---|---|
| Run-level split (2 runs train, 1 val, 1 test per condition) | 96.95% |
| Unknown condition: all four 2000 rpm profiles held out | 96.86% |

The confusions are the ones you would expect on a real bench: light versus high severity of the
same fault, and light bearing defects at low speed drifting toward "healthy." Accuracy per
condition is lowest around 1000 rpm and during speed ramps.

## Inside the demo: the network and the MCU budget

The **Neural network** panel draws the MLP (54 → 128 → 64 → 22) with the activations of the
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
| Parameters / MACs per inference | 16,726 / 16,512 |
| Weights in flash | 65 KB float32, 17 KB int8 |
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
python -m motor_sim.dataset --runs 4 --duration 30      # ~1 min on 16 cores -> data/features.npz
python train.py                                          # -> models/mlp.pt, mlp.json, report.md
python train.py --out models/holdout_2000rpm --holdout torque_circulation_20Nm_2000rpm \
    torque_circulation_40Nm_2000rpm speed_circulation_20Nm_2000rpm speed_circulation_40Nm_2000rpm
python simulate.py --list
python simulate.py --fault bearing_outer_L --rpm 1000 --torque 20
python simulate.py --fault broken_bar --condition torque_circulation_40Nm_2000rpm --run --csv run.csv
python build_demo.py                                     # -> demo/index.html
python mcu_profile.py                                    # RAM and latency estimates per MCU
python export_c.py                                       # -> mcu/mlp_weights.h, mcu/mlp_infer.c
```

Open `demo/index.html` in a browser. Everything runs client-side: pick a fault, drag the speed
and torque sliders, press **New sample** for a fresh run, or **Run profile** to replay one of
the 12 operating profiles and watch the diagnosis on the timeline.

## Checking the JavaScript port

The browser demo re-implements the synthesizer, the feature extractor, and the MLP forward
pass in JavaScript. `tests/check_js_port.mjs` compares them with the Python reference on
exported windows (feature agreement is within 1e-6 relative):

```bash
python tests/export_vectors.py && node tests/check_js_port.mjs
```

## Using the real dataset

Download the archive from Mendeley Data, then load a CSV (9 columns, column 0 is time),
drop the time column, and pass `WINDOW`-sized slices to `extract_features`. Train with the
same `train.py` after saving features in the `features.npz` layout (see `motor_sim/dataset.py`).
Expect to re-tune nothing in the extractor but everything in the classifier: the synthetic
signatures are idealized.

## Credits

Conceived and directed by Marcelo Rovai. The simulator, feature extractor, training code,
and browser demo were generated by Claude Fable 5.1 (Anthropic) under his direction.
The fault catalog, test rig specifications, and operating profiles come from the paper by
Chen et al. cited above.

## License

MIT for the code in this repository. The paper and dataset it draws on are CC BY 4.0,
copyright of their authors.
