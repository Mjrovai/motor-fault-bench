#!/usr/bin/env python3
"""Confere se a máquina está pronta: ffmpeg, Chrome, Playwright, faster-whisper,
Voice Studio (OmniVoice) e as amostras da voz.

Uso:  python scripts/checar.py
"""
import importlib, os, shutil, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import VOZES

ok = True
def item(nome, cond, dica=""):
    global ok
    print(("ok   " if cond else "FALTA"), nome, "" if cond else f"→ {dica}")
    ok &= bool(cond)

def chrome():
    """O Playwright usa o Chrome instalado (channel="chrome"): procura nos lugares de cada sistema."""
    if sys.platform == "darwin":
        return os.path.exists("/Applications/Google Chrome.app")
    if sys.platform.startswith("win"):
        bases = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        return any(os.path.exists(os.path.join(b, "Google", "Chrome", "Application", "chrome.exe")) for b in bases if b)
    return any(shutil.which(n) for n in ("google-chrome", "google-chrome-stable")) or os.path.exists("/opt/google/chrome/chrome")

FFMPEG = {"darwin": "brew install ffmpeg", "win32": "winget install Gyan.FFmpeg"}.get(sys.platform, "sudo apt install ffmpeg")
item("ffmpeg/ffprobe", shutil.which("ffmpeg") and shutil.which("ffprobe"), FFMPEG)
item("Google Chrome", chrome(), "instale o Google Chrome (ou: python -m playwright install chrome)")
for m in ["playwright", "faster_whisper", "numpy", "PIL"]:
    try:
        importlib.import_module(m); item(f"python: {m}", True)
    except ImportError:
        item(f"python: {m}", False, f"use o Python do ambiente virtual do vídeo (ou pip install {m})")
try:
    with urllib.request.urlopen(VOZES["servidor"].rsplit("/", 1)[0] + "/openapi.json", timeout=5) as r:
        item("Voice Studio (OmniVoice) em localhost:3900", r.status == 200)
except Exception as e:
    item("Voice Studio (OmniVoice) em localhost:3900", False, "abra o Voice Studio e tente de novo")
d = os.path.expanduser(VOZES["ref_dir"])
for lg, v in VOZES["linguas"].items():
    base = os.path.join(d, v["ref"])
    existe = all(os.path.exists(base + e) for e in (".wav", ".txt"))
    item(f"amostra da voz ({lg})", existe, f"{base}.wav + .txt")
    if existe:
        # o Voice Studio recusa amostra com transcrição acima de 20 s
        s = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                  base + ".wav"], capture_output=True, text=True).stdout or 0)
        item(f"  duração da amostra ({lg}): {s:.1f}s", s <= 20,
             "corte áudio e .txt no fim de uma frase (até 20 s, de preferência 8 a 12 s)")
print("\npronto" if ok else "\nresolva o que falta antes de seguir")
sys.exit(0 if ok else 1)
