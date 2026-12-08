#!/usr/bin/env python3
"""Monta o vídeo: abertura (título + fala c0) + gravação + cartão final + narração,
legendas .srt e .vtt (opcionais no player) e uma folha de contato para conferir.

Uso:  python scripts/montar.py <pasta>
Saída: <pasta>/<saida>.mp4, .srt, .vtt e work/folha.jpg
"""
import asyncio, html, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import VOZES, pasta, roteiro, dur, wav, texto_cena
from playwright.async_api import async_playwright

P = pasta(); R = roteiro(P)
WORK = os.path.join(P, "work"); FR = os.path.join(WORK, "frames")
OUT = os.path.join(P, R["saida"])
T = VOZES["textos"][R["lingua"]]
M = json.load(open(os.path.join(WORK, "frames.json")))
C0 = wav(P, 0) if R.get("abertura") else None
OPEN_AT, CARD_SECS = 0.9, 5.0
OPEN_SECS = max(4.5, OPEN_AT + dur(C0) + 1.2) if C0 and os.path.exists(C0) else 4.5

STYLE = """<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;width:1920px;height:1080px;background:#F4F1EA;display:flex;flex-direction:column;
justify-content:center;align-items:center;font-family:Arial,sans-serif;color:#3A404B;text-align:center}
.k{font-size:30px;letter-spacing:.14em;text-transform:uppercase;color:#9A4F1F;font-weight:700;margin-bottom:24px}
h1{font-family:Cambria,Georgia,serif;font-size:104px;color:#1B2029;margin:0 40px 40px;line-height:1.1}
p{font-size:40px;margin:8px 0;max-width:1500px;line-height:1.35}
.by{font-size:32px;color:#5B6270;margin-top:56px}
.s{font-size:30px;color:#5B6270;margin-top:30px}
</style></head><body>"""


def e(t):
    return html.escape(t).replace("\n", "<br>")


def cartoes():
    k = f'<div class="k">{e(R["rotulo"])}</div>' if R.get("rotulo") else ""
    abre = STYLE + k + f'<h1>{e(R["titulo"])}</h1>' + (f'<p>{e(R["subtitulo"])}</p>' if R.get("subtitulo") else "") \
        + f'<p class="by">{e(R.get("por", T["por"]))}</p></body></html>'
    cred = R.get("credito") or [T["credito"].format(modelo=R.get("modelo", "?"))]
    fim = STYLE + k + f'<h1>{e(R["titulo"])}</h1>' + "".join(f"<p>{e(c)}</p>" for c in cred) \
        + f'<p class="s">{e(T["voz"])}</p>' + (f'<p class="s">{e(R["link"])}</p>' if R.get("link") else "") + "</body></html>"
    return abre, fim


async def fotos(pares):
    async with async_playwright() as pw:
        br = await pw.chromium.launch(channel="chrome")
        pg = await br.new_page(viewport={"width": 1920, "height": 1080})
        for h, p in pares:
            await pg.set_content(h); await pg.wait_for_timeout(200); await pg.screenshot(path=p)
        await br.close()


def run(cmd):
    subprocess.run(cmd, check=True)


def ts(s, sep=","):
    h, s = divmod(s, 3600); m, s = divmod(s, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}{sep}{int(round((s % 1) * 1000)) % 1000:03d}"


def wrap(t, n=46):
    words, lines, cur = t.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    if len(lines) > 2:
        mid = len(t) // 2; cut = t.rfind(" ", 0, mid + 10)
        lines = [t[:cut], t[cut + 1:]]
    return "\n".join(lines)


def legendas():
    """Legendas com o texto escrito (não a grafia fonética da fala), divididas por frase
    e no tempo proporcional ao tamanho de cada pedaço."""
    cues = []
    if C0:
        cues.append((OPEN_AT, OPEN_AT + dur(C0), texto_cena(R, 0)))
    for i in range(len(R["cenas"])):
        st, du = OPEN_SECS + M["starts"][i], M["durs"][i]
        sents = [s.strip() for s in re.split(r"(?<=[.?!…])\s+", texto_cena(R, i + 1)) if s.strip()]
        parts, buf = [], ""
        for s in sents:
            if buf and len(buf) + len(s) < 80:
                buf += " " + s
            else:
                if buf: parts.append(buf)
                buf = s
        parts.append(buf)
        tot = sum(len(p) for p in parts); t = st
        for p in parts:
            d = du * len(p) / tot
            cues.append((t, t + d - 0.05, p)); t += d
    with open(OUT + ".srt", "w", encoding="utf-8") as f:
        for k, (a, b, p) in enumerate(cues, 1):
            f.write(f"{k}\n{ts(a)} --> {ts(b)}\n{wrap(p)}\n\n")
    with open(OUT + ".vtt", "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n")
        for a, b, p in cues:
            f.write(f"{ts(a, '.')} --> {ts(b, '.')}\n{wrap(p)}\n\n")
    return len(cues)


def main():
    t0, end, frames = M["t0"], M["end"], M["frames"]
    rows = [(n, t - t0) for n, t in frames]
    first = max(i for i, (_, t) in enumerate(rows) if t <= 0) if rows[0][1] <= 0 else 0
    rows = rows[first:]; rows[0] = (rows[0][0], 0.0)
    lst = os.path.join(WORK, "frames.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for i, (n, t) in enumerate(rows):
            nxt = rows[i + 1][1] if i + 1 < len(rows) else end
            if nxt <= t: continue
            f.write(f"file '{os.path.join(FR, n)}'\nduration {nxt - t:.4f}\n")
        f.write(f"file '{os.path.join(FR, rows[-1][0])}'\n")
    rec = os.path.join(WORK, "rec.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-vf",
         "scale=1920:1080:force_original_aspect_ratio=decrease:flags=lanczos,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0xF4F1EA,"
         "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-t", f"{end:.3f}", rec])
    abre, fim = cartoes()
    opng, cpng = os.path.join(WORK, "abertura.png"), os.path.join(WORK, "cartao.png")
    asyncio.run(fotos([(abre, opng), (fim, cpng)]))
    omp4, cmp4 = os.path.join(WORK, "abertura.mp4"), os.path.join(WORK, "cartao.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", opng, "-t", f"{OPEN_SECS:.3f}", "-vf",
         f"fps=30,format=yuv420p,fade=t=in:st=0:d=0.8,fade=t=out:st={OPEN_SECS - 0.6:.3f}:d=0.6",
         "-c:v", "libx264", "-crf", "18", omp4])
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", cpng, "-t", str(CARD_SECS),
         "-vf", "fps=30,format=yuv420p,fade=t=in:st=0:d=0.6", "-c:v", "libx264", "-crf", "18", cmp4])
    total = OPEN_SECS + end + CARD_SECS
    ins, flt, k = [], [], 0
    pares = [(wav(P, i + 1), OPEN_SECS + M["starts"][i]) for i in range(len(R["cenas"]))]
    if C0:
        pares.append((C0, OPEN_AT))
    for f, at in pares:
        ins += ["-i", f]; ms = int(at * 1000)
        flt.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=mono,adelay={ms}|{ms}[a{k}]"); k += 1
    flt.append("".join(f"[a{i}]" for i in range(k)) +
               f"amix=inputs={k}:normalize=0,apad,atrim=0:{total:.3f},loudnorm=I=-16:TP=-1.5:LRA=11[out]")
    aud = os.path.join(WORK, "audio.m4a")
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(flt), "-map", "[out]",
         "-ar", "48000", "-c:a", "aac", "-b:a", "192k", aud])
    run(["ffmpeg", "-v", "error", "-y", "-i", omp4, "-i", rec, "-i", cmp4, "-i", aud, "-filter_complex",
         "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map", "[v]", "-map", "3:a", "-c:v", "libx264", "-crf", "18",
         "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", "-shortest", OUT + ".mp4"])
    n = legendas()
    step = max(2, int(total / 30))
    rows = min(5, -(-int(total / step + 1) // 6))
    run(["ffmpeg", "-v", "error", "-y", "-i", OUT + ".mp4", "-vf", f"fps=1/{step},scale=320:-1,tile=6x{rows}",
         "-frames:v", "1", os.path.join(WORK, "folha.jpg")])
    mb = os.path.getsize(OUT + ".mp4") / 1e6
    print(f"ok: {OUT}.mp4 · {total:.1f}s · {mb:.0f} MB · {n} legendas · folha de contato em work/folha.jpg")


if __name__ == "__main__":
    main()
