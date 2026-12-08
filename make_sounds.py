"""Cut the real-recording sound clips of the browser demo from the MCC5-THU dataset.

For the healthy motor and the six single mechanical faults, at 1000, 2000, and 3000 rpm
(torque profile, 20 Nm brake), take 4 s of the horizontal drive-end accelerometer from the
constant-load stretch (14 to 18 s), normalize to a 0.95 peak, and encode a 16 kHz MP3 with
ffmpeg. demo/sounds/real.json keeps the gain that restores the level in g, the source file,
the measured speed, and the RMS level. Usage:

    python make_sounds.py "/path/to/MCC5-THU Motor"
"""
import glob, itertools, json, os, subprocess, sys, tempfile
import numpy as np

FS, T0, T1, SENS_VIB = 12800, 14, 18, 0.1          # Hz, s, s, V/g
CLASSES = ["health", "bearing_outer_H", "bearing_inner_H", "bearing_ball_H", "bend", "dynamic_eccentricity", "broken_bar"]
HERE = os.path.dirname(os.path.abspath(__file__))

def main(root):
    out_dir = os.path.join(HERE, "demo", "sounds"); os.makedirs(out_dir, exist_ok=True)
    manifest = {}
    for cls in CLASSES:
        for rpm in (1000, 2000, 3000):
            path, = glob.glob(os.path.join(root, "*torque_circulation", f"{cls}_torque_circulation_20Nm_{rpm}rpm_*.csv"))
            with open(path) as fh:                                   # columns: time, key, torque, vib h/a/v, currents
                A = np.array([l.split(",") for l in itertools.islice(fh, T0 * FS, T1 * FS)], dtype=float)
            v = (A[:, 3] - A[:, 3].mean()) / SENS_VIB
            kp = A[:, 1] > 2; e = np.where(kp[1:] & ~kp[:-1])[0]; fr = (len(e) - 1) * FS / (e[-1] - e[0])
            gain = float(np.abs(v).max()) * SENS_VIB / 0.95             # file sample * gain = volts; / 0.1 = g
            key = f"{cls}_{rpm}"
            with tempfile.NamedTemporaryFile(suffix=".f32") as tmp:
                (v * SENS_VIB / gain).astype(np.float32).tofile(tmp.name)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(FS), "-ac", "1", "-i", tmp.name,
                                "-af", "aresample=16000:filter_size=64", "-c:a", "libmp3lame", "-b:a", "64k",
                                os.path.join(out_dir, key + ".mp3")], check=True)
            manifest[key] = {"file": os.path.basename(path), "rpm": round(fr * 60),
                             "rms": round(float(np.sqrt((v ** 2).mean())), 3), "gain": round(gain, 5)}
            print(key, manifest[key])
    with open(os.path.join(out_dir, "real.json"), "w") as fh:
        json.dump(manifest, fh, separators=(",", ":"))

if __name__ == "__main__":
    main(sys.argv[1])
