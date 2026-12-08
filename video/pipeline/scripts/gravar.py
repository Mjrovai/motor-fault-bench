#!/usr/bin/env python3
"""Grava o simulador sendo usado no tempo da narração.

Abre a página no Chrome instalado (Playwright, sem janela), mostra um cursor visível,
executa as ações de cada cena do roteiro.json no instante em que a narração diz a
palavra-âncora e captura a tela com o screencast do Chrome (cada frame com seu horário).

Uso:  python scripts/gravar.py <pasta> [--checar]
  --checar  não grava: confere se todos os seletores do roteiro existem e se as
            palavras-âncora aparecem na narração; salva work/checar.png.

Ações (campo "faz"; ver references/acoes.md):
  mover/apontar, clicar, deslizar, escolher, digitar, marcar, tecla, rolar,
  arrastar, destacar, esperar, js
"""
import asyncio, base64, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import pasta, roteiro, tempos, norm_palavra, TAIL
from playwright.async_api import async_playwright

P = pasta(); R = roteiro(P)
VW, VH = R["tela"]; DSF = 1920 / VW
WORK = os.path.join(P, "work"); FR = os.path.join(WORK, "frames")
CHECAR = "--checar" in sys.argv
PAG = R["pagina"]
URL = PAG if "://" in PAG else "file://" + os.path.abspath(os.path.join(P, os.path.expanduser(PAG)))
STARTS, DURS, END = tempos(P, R)
PAL = json.load(open(os.path.join(P, "narracao", "palavras.json"), encoding="utf-8"))

SEED_JS = """(() => { let s = %d; Math.random = () => { s |= 0; s = s + 0x6D2B79F5 | 0;
  let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
  return ((t ^ t >>> 14) >>> 0) / 4294967296; }; })();"""

CURSOR_JS = r"""
(() => {
  if (document.getElementById('__cursor')) return;
  const c = document.createElement('div'); c.id = '__cursor';
  c.innerHTML = '<svg width="34" height="34" viewBox="0 0 24 24"><path d="M4 2 L4 19 L8.5 14.8 L11.6 21.6 L14.4 20.4 L11.3 13.7 L17.5 13.7 Z" fill="#1B2029" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>';
  Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none',
    transform:'translate(-200px,-200px)', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.35))'});
  document.body.appendChild(c);
  const ring = document.createElement('div');
  Object.assign(ring.style, {position:'fixed', width:'44px', height:'44px', borderRadius:'50%',
    border:'4px solid #E8554E', zIndex:2147483646, pointerEvents:'none', opacity:0, left:0, top:0});
  document.body.appendChild(ring);
  document.addEventListener('mousemove', e => { c.style.transform = `translate(${e.clientX-4}px,${e.clientY-2}px)`; }, true);
  document.addEventListener('mousedown', e => {
    ring.animate([{transform:`translate(${e.clientX-22}px,${e.clientY-22}px) scale(.3)`, opacity:.9},
                  {transform:`translate(${e.clientX-22}px,${e.clientY-22}px) scale(1.3)`, opacity:0}],
                 {duration:450, easing:'ease-out'});
  }, true);
  window.__destacar = (r, ms) => {
    const d = document.createElement('div');
    Object.assign(d.style, {position:'fixed', left:(r.x-8)+'px', top:(r.y-8)+'px', width:(r.width+16)+'px',
      height:(r.height+16)+'px', border:'5px solid #E8554E', borderRadius:'12px', zIndex:2147483645,
      pointerEvents:'none', boxShadow:'0 0 18px rgba(232,85,78,.55)', opacity:0, transition:'opacity .3s'});
    document.body.appendChild(d); requestAnimationFrame(() => d.style.opacity = 1);
    setTimeout(() => { d.style.opacity = 0; setTimeout(() => d.remove(), 350); }, ms);
  };
})();
"""


def W(cena, alvo, nth=1, delta=0.0):
    """Segundos (dentro da cena) em que a palavra é dita. alvo = 'sobe|subir', nth = ocorrência."""
    lg = R["lingua"]
    opts = [norm_palavra(a, lg) for a in alvo.split("|")]
    ws = [(norm_palavra(w, lg), t) for w, t in PAL.get(str(cena), [])]
    hits = [t for w, t in ws if w in opts]
    if len(hits) < nth:
        # o whisper às vezes escreve a palavra errado ("Igola" por "igual"): aceita a mais parecida
        import difflib
        perto = [(t, w) for w, t in ws if len(w) >= 3 and
                 max(difflib.SequenceMatcher(None, w, o).ratio() for o in opts) >= 0.6]
        if len(perto) < nth:
            return None
        print(f"  aviso cena {cena}: âncora {alvo!r} casou com {perto[nth - 1][1]!r} (parecida)")
        hits = [t for t, _ in perto]
    return max(0.0, hits[nth - 1] + delta)


def instante(cena, a):
    """Instante da ação dentro da cena: número = segundos; texto = palavra-âncora ('palavra#2' = 2ª vez);
    'fim' = fim da fala. delta padrão −0,2 s para palavras."""
    em = a.get("em", 0)
    if isinstance(em, (int, float)):
        return float(em) + a.get("delta", 0)
    if em == "fim":
        return DURS[cena - 1] + a.get("delta", 0)
    nth = 1
    if "#" in em:
        em, n = em.rsplit("#", 1); nth = int(n)
    t = W(cena, em, nth, a.get("delta", -0.2))
    if t is None:
        raise SystemExit(f"cena {cena}: a palavra {em!r} (vez {nth}) não aparece na narração. "
                         f"Veja narracao/palavras.json e troque a âncora.")
    return t


class Rec:
    def __init__(self, page, cdp):
        self.page, self.cdp, self.n, self.meta = page, cdp, 0, []
        self.mx, self.my = VW / 2, VH * 0.8

    async def start(self):
        os.makedirs(FR, exist_ok=True)
        for f in os.listdir(FR):
            os.remove(os.path.join(FR, f))
        self.cdp.on("Page.screencastFrame", self.on_frame)
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92,
                            "maxWidth": 1920, "maxHeight": int(VH * DSF), "everyNthFrame": 1})

    async def on_frame(self, ev):
        self.n += 1
        name = f"f{self.n:06d}.jpg"
        open(os.path.join(FR, name), "wb").write(base64.b64decode(ev["data"]))
        self.meta.append([name, ev["metadata"]["timestamp"]])
        try:
            await self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
        except Exception:
            pass

    # ---------- posição ----------
    async def box(self, sel):
        loc = self.page.locator(sel).first
        await loc.wait_for(state="attached", timeout=5000)
        b = await loc.bounding_box()
        if not b:
            raise SystemExit(f"o elemento {sel!r} não está visível")
        return b

    async def ponto(self, alvo):
        """alvo: 'seletor' (centro) | {'sel','fx','fy'} (fração da caixa, fy de cima) | [x, y] na tela."""
        if isinstance(alvo, list):
            return alvo[0], alvo[1]
        if isinstance(alvo, dict):
            b = await self.box(alvo["sel"])
            return b["x"] + alvo.get("fx", .5) * b["width"], b["y"] + alvo.get("fy", .5) * b["height"]
        b = await self.box(alvo)
        return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2

    async def visivel(self, alvo):
        """Rola com suavidade se o alvo estiver fora da tela."""
        sel = alvo if isinstance(alvo, str) else alvo.get("sel") if isinstance(alvo, dict) else None
        if not sel:
            return
        b = await self.box(sel)
        if b["y"] < 10 or b["y"] + min(b["height"], VH * .6) > VH - 10:
            y = await self.page.evaluate("([s]) => document.querySelector(s).getBoundingClientRect().top + scrollY", [sel])
            await self.rolar(max(0, y - VH * 0.25), 1.0)

    # ---------- ações ----------
    async def mover(self, x, y, secs=0.7):
        # guiado pelo relógio: numa página pesada cada passo demora mais, então dá menos
        # passos em vez de esticar o movimento além de `secs`
        x0, y0 = self.mx, self.my
        t0 = time.monotonic()
        while True:
            t = min(1.0, (time.monotonic() - t0) / max(secs, 0.01)); e = t * t * (3 - 2 * t)
            await self.page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e)
            if t >= 1.0:
                break
            await asyncio.sleep(1 / 60)
        self.mx, self.my = x, y

    async def clique(self):
        await asyncio.sleep(0.12)
        await self.page.mouse.down(); await asyncio.sleep(0.08); await self.page.mouse.up()
        await asyncio.sleep(0.15)

    async def rolar(self, y, secs=1.2):
        await self.page.evaluate("""([y, ms]) => new Promise(res => {
            const y0 = scrollY, t0 = performance.now();
            const f = t => { const p = Math.min(1, (t - t0) / ms), e = p*p*(3-2*p);
              scrollTo(0, y0 + (y - y0) * e); p < 1 ? requestAnimationFrame(f) : res(); };
            requestAnimationFrame(f); })""", [y, secs * 1000])

    async def deslizar(self, sel, v, secs=1.0):
        mn, mx, cur = await self.page.evaluate(
            "s => { const e = document.querySelector(s); return [+e.min, +e.max, +e.value]; }", sel)
        b = await self.box(sel); cy = b["y"] + b["height"] / 2
        px = lambda val: b["x"] + 8 + (val - mn) / ((mx - mn) or 1) * (b["width"] - 16)
        await self.mover(px(cur), cy, 0.5); await self.page.mouse.down()
        await self.mover(px(v), cy, secs); await self.page.mouse.up()
        await self.page.evaluate("""([s, v]) => { const e = document.querySelector(s);
            if (+e.value !== v) { e.value = v; e.dispatchEvent(new Event('input', {bubbles:true}));
                                  e.dispatchEvent(new Event('change', {bubbles:true})); } }""", [sel, v])

    async def faz(self, a):
        f = a["faz"]; d = a.get("dur")
        alvo = a.get("alvo")
        if alvo is not None and f not in ("rolar", "js", "tecla", "esperar"):
            await self.visivel(alvo)
        if f in ("mover", "apontar"):
            await self.mover(*(await self.ponto(alvo)), d or 0.7)
        elif f == "clicar":
            await self.mover(*(await self.ponto(alvo)), d or 0.6); await self.clique()
        elif f == "deslizar":
            await self.deslizar(alvo, a["valor"], d or 1.0)
        elif f == "escolher":
            await self.mover(*(await self.ponto(alvo)), d or 0.6); await self.clique()
            await asyncio.sleep(0.3); await self.page.select_option(alvo, str(a["valor"]))
            await self.page.keyboard.press("Escape")
        elif f == "digitar":
            await self.mover(*(await self.ponto(alvo)), 0.6); await self.clique()
            if a.get("limpar", True):
                await self.page.locator(alvo).first.fill("")
            await self.page.keyboard.type(a["texto"], delay=a.get("ms", 45))
        elif f == "marcar":
            await self.mover(*(await self.ponto(alvo)), d or 0.6)
            if await self.page.locator(alvo).first.is_checked() != a.get("valor", True):
                await self.clique()
        elif f == "tecla":
            if a.get("segurar"):
                await self.page.keyboard.down(a["tecla"]); await asyncio.sleep(a["segurar"])
                await self.page.keyboard.up(a["tecla"])
            else:
                await self.page.keyboard.press(a["tecla"])
        elif f == "rolar":
            if isinstance(alvo, str):
                y = await self.page.evaluate("([s]) => document.querySelector(s).getBoundingClientRect().top + scrollY", [alvo])
                y -= a.get("margem", 14)
            else:
                y = alvo
            await self.rolar(max(0, y), d or 1.2)
        elif f == "arrastar":
            x0, y0 = await self.ponto(alvo); x1, y1 = await self.ponto(a["ate"])
            await self.mover(x0, y0, 0.5); await self.page.mouse.down()
            await self.mover(x1, y1, d or 1.0); await self.page.mouse.up()
        elif f == "destacar":
            b = await self.box(alvo if isinstance(alvo, str) else alvo["sel"])
            await self.page.evaluate("([r, ms]) => window.__destacar(r, ms)", [b, int((d or 2.5) * 1000)])
        elif f == "esperar":
            await asyncio.sleep(d or 0)
        elif f == "js":
            await self.page.evaluate(a["codigo"])
        else:
            raise SystemExit(f"ação desconhecida: {f!r}")


async def ate(t0, cena, rel):
    alvo = t0 + STARTS[cena - 1] + rel
    dt = alvo - time.time()
    if dt > 0:
        await asyncio.sleep(dt)
    elif dt < -0.3:
        print(f"  atraso de {-dt:.2f}s na cena {cena} (+{rel:.1f}s): ações demais para o tempo da fala?")


async def abrir(pw):
    br = await pw.chromium.launch(channel="chrome")
    ctx = await br.new_context(viewport={"width": VW, "height": VH}, device_scale_factor=DSF, color_scheme="light")
    page = await ctx.new_page()
    if "semente" in R:
        await page.add_init_script(SEED_JS % int(R["semente"]))
    await page.goto(URL)
    await page.wait_for_timeout(int(R.get("espera_inicial", 1.0) * 1000))
    await page.evaluate(CURSOR_JS)
    return br, ctx, page


async def checar():
    falhas = 0
    async with async_playwright() as pw:
        br, ctx, page = await abrir(pw)
        for i, c in enumerate(R["cenas"], 1):
            for a in c.get("acoes", []):
                try:
                    t = instante(i, a)
                    if t > DURS[i - 1] + 0.5:
                        print(f"  cena {i}: {a['faz']} em {t:.1f}s, depois do fim da fala ({DURS[i-1]:.1f}s)")
                except SystemExit as e:
                    print("  FALHA", e); falhas += 1
                for k in ("alvo", "ate"):
                    s = a.get(k)
                    s = s if isinstance(s, str) else s.get("sel") if isinstance(s, dict) else None
                    if s and a["faz"] not in ("js",) and await page.locator(s).count() == 0:
                        print(f"  FALHA cena {i}: seletor {s!r} não existe na página"); falhas += 1
        await page.screenshot(path=os.path.join(WORK, "checar.png"))
        await br.close()
    print(f"{len(R['cenas'])} cenas, {END:.1f}s de gravação; {falhas} falha(s)")
    sys.exit(1 if falhas else 0)


async def gravar():
    async with async_playwright() as pw:
        br, ctx, page = await abrir(pw)
        cdp = await ctx.new_cdp_session(page)
        r = Rec(page, cdp)
        await page.mouse.move(r.mx, r.my)
        for a in R.get("preparar", []):          # antes de gravar, sem horário
            await r.faz(a)
        await r.start(); await asyncio.sleep(0.3)
        t0 = time.time()
        for i, c in enumerate(R["cenas"], 1):
            acoes = sorted(c.get("acoes", []), key=lambda a: instante(i, a))
            for a in acoes:
                await ate(t0, i, instante(i, a))
                await r.faz(a)
        await ate(t0, len(R["cenas"]), DURS[-1] + TAIL)
        await cdp.send("Page.stopScreencast"); await asyncio.sleep(0.3)
        await br.close()
    json.dump({"t0": t0, "frames": r.meta, "starts": STARTS, "durs": DURS, "end": END},
              open(os.path.join(WORK, "frames.json"), "w"))
    print(f"ok: {r.n} frames, {END:.1f}s; 1º frame em t0{r.meta[0][1] - t0:+.2f}s")


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    asyncio.run(checar() if CHECAR else gravar())
