#!/usr/bin/env python3
"""Narra o roteiro com a voz clonada do Marcelo (OmniVoice, Voice Studio local).

Cada cena é sintetizada frase por frase; cada frase em N tomadas, e o faster-whisper
escolhe a melhor (fidelidade ao texto, sem pausas longas nem palavras esticadas).
Saídas em <pasta>/narracao/: c0.wav (abertura), c1..cN.wav, palavras.json (horário de
cada palavra, usado pelo gravar.py) e conferencia.txt (o que o whisper ouviu).

Uso:  python scripts/narrar.py <pasta> [--tomadas 3] [--cenas 2 5] [--refazer]
Cenas cujo texto não mudou desde a última vez são puladas (a não ser com --refazer).
"""
import difflib, hashlib, json, os, re, subprocess, sys, uuid, urllib.error, urllib.request
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import VOZES, pasta, roteiro, falas, dur, wav, texto_cena, numeros

P = pasta(); R = roteiro(P)
LG = R["lingua"]; V = VOZES["linguas"][LG]
REF = os.path.join(os.path.expanduser(VOZES["ref_dir"]), V["ref"])
REF_WAV = open(REF + ".wav", "rb").read()
REF_TXT = open(REF + ".txt", encoding="utf-8").read().strip()
OUT = os.path.join(P, "narracao"); os.makedirs(OUT, exist_ok=True)
TMP = os.path.join(P, "work", "tomadas")


def opt(nome, padrao):
    return sys.argv[sys.argv.index(nome) + 1] if nome in sys.argv else padrao


def synth(txt, out):
    b = uuid.uuid4().hex
    fields = {"text": txt, "language": LG, "ref_text": REF_TXT, "speed": "1.0",
              "num_step": str(V["num_step"]), "engine": "omnivoice"}
    if V.get("instruct"):
        fields["instruct"] = V["instruct"]
    body = b""
    for k, v in fields.items():
        body += f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    body += (f"--{b}\r\nContent-Disposition: form-data; name=\"ref_audio\"; filename=\"ref.wav\"\r\n"
             f"Content-Type: audio/wav\r\n\r\n").encode() + REF_WAV + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(VOZES["servidor"], data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Voice Studio recusou ({e.code}): {e.read()[:400].decode(errors='replace')}")
    if data[:4] != b"RIFF":
        raise SystemExit(f"Voice Studio não devolveu áudio: {data[:200]!r}")
    open(out, "wb").write(data)


def words_of(model, f):
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    segs, _ = model.transcribe(np.frombuffer(pcm, dtype=np.float32), language=V["whisper"],
                               beam_size=5, word_timestamps=True)
    return [(w.word.strip(), w.start, w.end) for s in segs for w in s.words]


def norm(t):
    """Palavras sem acento e em minúsculas, com números como dígitos dos dois lados
    (a fala diz "fifty-two percent", o whisper escreve "52 %")."""
    import unicodedata
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return numeros(re.findall(r"[a-z0-9]+", t), LG)


def semelhanca(refs, ouvido):
    """Quanto o que o whisper ouviu bate com o texto. Compara com a fala (grafia para a voz)
    e com o texto escrito e fica com o melhor: o whisper escreve "A e B", não "á e bê"."""
    o = norm(ouvido)
    return max(difflib.SequenceMatcher(None, norm(r), o).ratio() for r in refs if r)


def score(txt, ws, d, escrito=None):
    """Fidelidade ao texto menos penalidades por pausa longa, palavra esticada e ritmo estranho."""
    sim = semelhanca([txt, escrito], " ".join(w for w, _, _ in ws))
    gaps = [b[1] - a[2] for a, b in zip(ws, ws[1:])] or [0]
    # palavra esticada: tempo por letra (palavras curtas como "á", "e" contam como 3 letras)
    longw = max((e - s) / max(3, len(w.strip(".,;:!?"))) for w, s, e in ws) if ws else 1
    rate = len(txt) / max(d, 0.1)
    return sim * 15 - max(0, max(gaps) - 0.55) * 6 - max(0, longw - 0.16) * 25 - abs(rate - 15) * 0.15


def trim(src, dst):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                    "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.12,areverse,"
                    "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.15,areverse,"
                    "apad=pad_dur=0.05", "-ar", "24000", "-ac", "1", dst], check=True)


def silencio(f, s):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                    "-t", str(s), f], check=True)


def frases_de(t):
    return [f.strip() for f in re.split(r"(?<=[.?!…])\s+", t) if f.strip()]


def cena(model, n, txt, tomadas):
    frases = frases_de(txt)
    escritas = frases_de(texto_cena(R, n))
    if len(escritas) != len(frases):
        escritas = [None] * len(frases)
    tmp = os.path.join(TMP, f"c{n}"); os.makedirs(tmp, exist_ok=True)
    lst = os.path.join(tmp, "lista.txt")
    with open(lst, "w", encoding="utf-8") as L:
        for k, fr in enumerate(frases):
            best = None
            for t in range(tomadas):
                raw = os.path.join(tmp, f"f{k}_t{t}.wav"); cut = raw[:-4] + "_c.wav"
                synth(fr, raw); trim(raw, cut)
                ws = words_of(model, cut); sc = score(fr, ws, dur(cut), escritas[k])
                print(f"  c{n} frase {k} tomada {t}: nota {sc:5.2f} | {' '.join(w for w, _, _ in ws)}", flush=True)
                if best is None or sc > best[0]:
                    best = (sc, cut)
            L.write(f"file '{best[1]}'\n")
            if k < len(frases) - 1:
                sil = os.path.join(tmp, f"sil{k}.wav"); silencio(sil, 0.5 if fr.endswith("?") else 0.32)
                L.write(f"file '{sil}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c:a", "pcm_s16le", wav(P, n)], check=True)


def main():
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    tomadas = int(opt("--tomadas", "3"))
    so = None
    if "--cenas" in sys.argv:
        so = []
        for x in sys.argv[sys.argv.index("--cenas") + 1:]:
            if x.startswith("--"): break
            so.append(int(x))
    est_f = os.path.join(OUT, "estado.json")
    est = json.load(open(est_f)) if os.path.exists(est_f) else {}
    todas = falas(R)
    for n, txt in todas:
        h = hashlib.sha1(f"{LG}|{V}|{txt}".encode()).hexdigest()[:16]
        if so is not None and n not in so:
            continue
        if so is None and est.get(str(n)) == h and os.path.exists(wav(P, n)) and "--refazer" not in sys.argv:
            print(f"c{n}: sem mudança, pulando"); continue
        cena(model, n, txt, tomadas)
        est[str(n)] = h; json.dump(est, open(est_f, "w"), indent=1)
        print(f"=== c{n} pronta ({dur(wav(P, n)):.1f}s)", flush=True)
    # horário das palavras e conferência de todas as cenas
    pal, linhas = {}, []
    for n, txt in todas:
        if not os.path.exists(wav(P, n)):
            continue
        ws = words_of(model, wav(P, n))
        pal[str(n)] = [[w, round(s, 2)] for w, s, _ in ws]
        ouvido = " ".join(w for w, _, _ in ws)
        sim = semelhanca([txt, texto_cena(R, n)], ouvido)
        linhas.append(f"c{n} ({sim:.2f}){'  <-- conferir' if sim < 0.85 else ''}\n  texto:  {txt}\n  ouvido: {ouvido}\n")
    json.dump(pal, open(os.path.join(OUT, "palavras.json"), "w"), ensure_ascii=False)
    open(os.path.join(OUT, "conferencia.txt"), "w", encoding="utf-8").write("\n".join(linhas))
    print("\n".join(l.split("\n")[0] for l in linhas))
    print("ok: narracao/palavras.json e narracao/conferencia.txt")


if __name__ == "__main__":
    main()
