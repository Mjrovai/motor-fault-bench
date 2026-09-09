"""Memory and latency profile of the pipeline (features + MLP) on microcontrollers.

The model is analytic and deliberately simple: parameter and MAC counts come
from the trained network, buffer sizes from the window length, and time from
per-target cycle constants in mcu/targets.json. Treat the results as a first
sizing pass, then measure on the board.

  python mcu_profile.py                     # all targets, trained window
  python mcu_profile.py --window 8192 --target esp32s3
"""
import argparse, json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))


def model_stats(model):
    layers = [(len(l["W"][0]), len(l["W"])) for l in model["layers"]]
    params = sum(i * o + o for i, o in layers)
    macs = sum(i * o for i, o in layers)
    widths = [layers[0][0]] + [o for _, o in layers]
    return {"layers": layers, "widths": widths, "params": params, "macs": macs,
            "flash_f32": params * 4, "flash_i8": sum(i * o + 4 * o for i, o in layers),
            "activations_f32": max(i + o for i, o in layers) * 4}


def profile(model, target, window, pipeline):
    ms = model_stats(model)
    ch, fs, nfft = pipeline["channels"], pipeline["fs"], pipeline["ffts_per_window"]
    hop_s = window / 2 / fs
    clk = target["clock_mhz"] * 1e6
    fft_cycles = target["fft_k"] * window * math.log2(window) * nfft
    out = {
        "target": target["name"], "window": window, "hop_s": hop_s, "df_hz": fs / window,
        "params": ms["params"], "macs": ms["macs"],
        "flash_f32_kb": ms["flash_f32"] / 1024, "flash_i8_kb": ms["flash_i8"] / 1024,
        "arena_kb": (ms["activations_f32"] + 2048) / 1024 + target["runtime_overhead_kb"],
        "window_f32_kb": window * ch * 4 / 1024, "window_i16_kb": window * ch * 2 / 1024,
        "fft_work_kb": (window * 2 * 4 + (window // 2 + 1) * 4 + window * 4) / 1024,  # complex in-place + spectrum + envelope
        "mlp_f32_ms": ms["macs"] * target["cycles_per_mac_f32"] / clk * 1e3,
        "mlp_i8_ms": ms["macs"] * target["cycles_per_mac_i8"] / clk * 1e3,
        "fft_ms": fft_cycles / clk * 1e3,
        "stats_ms": window * ch * 12 / clk * 1e3,          # ~12 cycles/sample for RMS, kurtosis, crest, envelope smoothing
    }
    out["features_ms"] = out["fft_ms"] + out["stats_ms"]
    out["total_ms"] = out["features_ms"] + out["mlp_f32_ms"]
    out["duty"] = out["total_ms"] / (hop_s * 1e3)
    ram_i16 = out["window_i16_kb"] + out["fft_work_kb"] + out["arena_kb"]
    ram_f32 = out["window_f32_kb"] + out["fft_work_kb"] + out["arena_kb"]
    out["ram_i16_kb"], out["ram_f32_kb"] = ram_i16, ram_f32
    if ram_f32 <= target["sram_usable_kb"]:
        out["verdict"] = "fits in SRAM with a float32 window"
    elif ram_i16 <= target["sram_usable_kb"]:
        out["verdict"] = "fits in SRAM if the window is stored as int16"
    elif target["psram_kb"] and ram_f32 <= target["psram_kb"] + target["sram_usable_kb"]:
        out["verdict"] = "window must live in PSRAM"
    else:
        out["verdict"] = "does not fit: shorten the window or stream the FFTs"
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=os.path.join(HERE, "models", "mlp.json"))
    ap.add_argument("--window", type=int, default=None)
    ap.add_argument("--target", default=None)
    a = ap.parse_args()
    model = json.load(open(a.model))
    cfg = json.load(open(os.path.join(HERE, "mcu", "targets.json")))
    window = a.window or model["window"]
    ms = model_stats(model)
    print(f"MLP {' -> '.join(map(str, ms['widths']))}: {ms['params']:,} parameters, {ms['macs']:,} MACs per inference, "
          f"{ms['flash_f32'] / 1024:.1f} KB float32 / {ms['flash_i8'] / 1024:.1f} KB int8\n")
    for t in cfg["targets"]:
        if a.target and t["key"] != a.target:
            continue
        p = profile(model, t, window, cfg["pipeline"])
        print(f"== {p['target']} @ {t['clock_mhz']} MHz, SRAM {t['sram_kb']} KB (~{t['sram_usable_kb']} usable), "
              f"PSRAM {t['psram_kb'] // 1024 if t['psram_kb'] else 0} MB")
        print(f"   window {window} samples x 8 ch: {p['window_f32_kb']:.0f} KB float32 / {p['window_i16_kb']:.0f} KB int16, "
              f"FFT working set {p['fft_work_kb']:.0f} KB, tensor arena ~{p['arena_kb']:.0f} KB")
        print(f"   RAM total ~{p['ram_i16_kb']:.0f} KB (int16 window) / {p['ram_f32_kb']:.0f} KB (float32) -> {p['verdict']}")
        print(f"   latency: features {p['features_ms']:.0f} ms ({cfg['pipeline']['ffts_per_window']} FFTs of {window}) + MLP "
              f"{p['mlp_f32_ms']:.2f} ms float32 ({p['mlp_i8_ms']:.2f} ms int8) = {p['total_ms']:.0f} ms per window; "
              f"hop {p['hop_s'] * 1e3:.0f} ms -> CPU duty {p['duty'] * 100:.0f}%\n")


if __name__ == "__main__":
    main()
