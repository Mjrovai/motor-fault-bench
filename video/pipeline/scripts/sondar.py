#!/usr/bin/env python3
"""Sonda o simulador antes de escrever o roteiro: língua da página, títulos, texto e
todos os controles (seletor CSS, rótulo, valores, posição), mais capturas de tela.

Uso:  python scripts/sondar.py <arquivo .html ou URL> <pasta do projeto> [--tela 1600x900]
Saída na pasta: work/sonda.json, work/sonda.png (tela inicial), work/sonda-inteira.png
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

JS = r"""
() => {
  const sel = el => {
    if (el.id) return '#' + CSS.escape(el.id);
    const parts = [];
    let e = el;
    while (e && e.nodeType === 1 && e !== document.body) {
      if (e.id) { parts.unshift('#' + CSS.escape(e.id)); break; }
      let s = e.tagName.toLowerCase(), i = 1, p = e;
      while ((p = p.previousElementSibling)) if (p.tagName === e.tagName) i++;
      parts.unshift(s + ':nth-of-type(' + i + ')');
      e = e.parentElement;
    }
    return parts.join(' > ');
  };
  const rotulo = el => {
    if (el.labels && el.labels.length) return el.labels[0].innerText.trim();
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
    if (el.title) return el.title;
    const t = (el.innerText || el.value || '').trim();
    if (t) return t.slice(0, 80);
    const prev = el.previousElementSibling; return prev ? prev.innerText.trim().slice(0, 80) : '';
  };
  const q = 'input, select, textarea, button, summary, [role=button], [onclick], canvas, svg, a[href], [contenteditable=true]';
  const out = [];
  // também elementos clicáveis só por JavaScript (interruptores, cartões): cursor de mão
  const els = new Set(document.querySelectorAll(q));
  for (const el of document.querySelectorAll('body *'))
    if (getComputedStyle(el).cursor === 'pointer' && !(el.parentElement && getComputedStyle(el.parentElement).cursor === 'pointer')) els.add(el);
  for (const el of els) {
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;
    if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;
    const o = {tag: el.tagName.toLowerCase(), tipo: el.type || '', seletor: sel(el), rotulo: rotulo(el),
      caixa: [Math.round(r.x), Math.round(r.y + scrollY), Math.round(r.width), Math.round(r.height)],
      visivel: getComputedStyle(el).visibility !== 'hidden' && getComputedStyle(el).display !== 'none'};
    if (el.type === 'range' || el.type === 'number') Object.assign(o, {min: +el.min, max: +el.max, passo: el.step, valor: +el.value});
    if (el.tagName === 'SELECT') o.opcoes = [...el.options].map(x => x.value + ' = ' + x.text);
    if (el.type === 'checkbox' || el.type === 'radio') o.marcado = el.checked;
    out.push(o);
  }
  const h = [...document.querySelectorAll('h1,h2,h3,legend,.title,.titulo')].map(e => e.innerText.trim()).filter(Boolean).slice(0, 40);
  return {lingua: document.documentElement.lang || '', titulo: document.title, cabecalhos: h,
          altura_pagina: document.documentElement.scrollHeight, controles: out,
          texto: document.body.innerText.replace(/\n{2,}/g, '\n').slice(0, 6000)};
}
"""


async def main(pag, outdir, vw, vh):
    url = pag if "://" in pag else "file://" + os.path.abspath(os.path.expanduser(pag))
    os.makedirs(os.path.join(outdir, "work"), exist_ok=True)
    async with async_playwright() as pw:
        br = await pw.chromium.launch(channel="chrome")
        ctx = await br.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1, color_scheme="light")
        pg = await ctx.new_page()
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        await pg.goto(url); await pg.wait_for_timeout(1500)
        info = await pg.evaluate(JS)
        info["url"] = url; info["tela"] = [vw, vh]; info["erros_js"] = erros
        await pg.screenshot(path=os.path.join(outdir, "work", "sonda.png"))
        await pg.screenshot(path=os.path.join(outdir, "work", "sonda-inteira.png"), full_page=True)
        await br.close()
    json.dump(info, open(os.path.join(outdir, "work", "sonda.json"), "w"), ensure_ascii=False, indent=1)
    print(f"língua da página: {info['lingua'] or '(sem lang)'} · título: {info['titulo']}")
    print(f"{len(info['controles'])} controles · altura da página {info['altura_pagina']} px (tela {vh})")
    for c in info["controles"]:
        extra = f" [{c.get('min')}..{c.get('max')}] = {c.get('valor')}" if "min" in c else ""
        print(f"  {c['tag']:8} {c['seletor'][:48]:48} {c['rotulo'][:40]!r}{extra}  @{c['caixa']}")
    if info["erros_js"]:
        print("ERROS JS:", info["erros_js"])


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) < 2:
        raise SystemExit(__doc__)
    w, h = 1600, 900
    if "--tela" in sys.argv:
        w, h = map(int, sys.argv[sys.argv.index("--tela") + 1].split("x"))
    asyncio.run(main(a[0], os.path.abspath(os.path.expanduser(a[1])), w, h))
