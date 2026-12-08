"""Partes comuns: roteiro.json, vozes, durações e horário das palavras."""
import json, os, re, subprocess, sys, unicodedata

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOZES = json.load(open(os.path.join(SKILL, "voices.json"), encoding="utf-8"))
LEAD, GAP, TAIL = 1.0, 0.8, 1.5     # silêncio antes da 1ª cena, entre cenas, depois da última


def pasta():
    """Pasta do projeto (onde está o roteiro.json): 1º argumento que não começa com --."""
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        raise SystemExit("uso: python <script> <pasta do projeto> [opções]")
    p = os.path.abspath(os.path.expanduser(args[0]))
    if not os.path.exists(os.path.join(p, "roteiro.json")):
        raise SystemExit(f"não há roteiro.json em {p}")
    return p


def roteiro(p):
    R = json.load(open(os.path.join(p, "roteiro.json"), encoding="utf-8"))
    R.setdefault("lingua", "pt")
    if R["lingua"] not in VOZES["linguas"]:
        raise SystemExit(f"língua {R['lingua']!r} sem referência de voz em voices.json")
    R.setdefault("tela", [1600, 900])
    R.setdefault("saida", "video")
    return R


def falas(R):
    """[(n, texto falado)]: 0 = abertura (se houver), 1..N = cenas."""
    out = []
    ab = R.get("abertura")
    if ab:
        out.append((0, ab.get("fala") or ab["texto"]))
    for i, c in enumerate(R["cenas"], 1):
        out.append((i, c.get("fala") or c["texto"]))
    return out


def dur(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "csv=p=0", f], capture_output=True, text=True).stdout)


def wav(p, n):
    return os.path.join(p, "narracao", f"c{n}.wav")


def tempos(p, R):
    """Início e duração de cada cena na gravação (a narração já tem de existir)."""
    durs = [dur(wav(p, i)) for i in range(1, len(R["cenas"]) + 1)]
    starts, t = [], LEAD
    for d in durs:
        starts.append(t); t += d + GAP
    return starts, durs, starts[-1] + durs[-1] + TAIL


NUMS = {"pt": "zero um dois tres quatro cinco seis sete oito nove dez",
        "en": "zero one two three four five six seven eight nine ten",
        "es": "cero uno dos tres cuatro cinco seis siete ocho nueve diez"}


_UN = {"en": "zero one two three four five six seven eight nine",
       "pt": "zero um dois tres quatro cinco seis sete oito nove",
       "es": "cero uno dos tres cuatro cinco seis siete ocho nueve"}
_TEENS = {"en": "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen",
          "pt": "dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove",
          "es": "diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve"}
_TENS = {"en": "twenty thirty forty fifty sixty seventy eighty ninety",
         "pt": "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa",
         "es": "veinte treinta cuarenta cincuenta sesenta setenta ochenta noventa"}
_EXTRA = {"pt": {"uma": 1, "duas": 2, "catorze": 14}, "es": {"una": 1}, "en": {}}
_E = {"pt": "e", "es": "y", "en": ""}
_PCT = {"percent", "porcento", "cento", "ciento"}


def numeros(toks, lingua="pt"):
    """Troca números por extenso por dígitos ("fifty two", "cinquenta e dois" -> "52") e
    tira "percent"/"por cento", para comparar a fala com o que o whisper escreve ("52 %")."""
    lg = lingua if lingua in _UN else "en"
    val = {w: i for i, w in enumerate(_UN[lg].split())}
    val.update({w: 10 + i for i, w in enumerate(_TEENS[lg].split())})
    val.update(_EXTRA[lg])
    dez = {w: 20 + 10 * i for i, w in enumerate(_TENS[lg].split())}
    out, i = [], 0
    while i < len(toks):
        w = toks[i]
        if w in dez:
            n = dez[w]; j = i + 1
            if j < len(toks) and _E[lg] and toks[j] == _E[lg] and j + 1 < len(toks) and val.get(toks[j + 1], 99) < 10:
                n += val[toks[j + 1]]; j += 2
            elif j < len(toks) and val.get(toks[j], 99) < 10 and toks[j] not in ("zero", "cero"):
                n += val[toks[j]]; j += 1
            out.append(str(n)); i = j; continue
        if w in val:
            out.append(str(val[w]))
        elif w == "por" and i + 1 < len(toks) and toks[i + 1] in _PCT:
            i += 1
        elif w not in _PCT:
            out.append(w)
        i += 1
    return out


def norm_palavra(w, lingua="pt"):
    """Minúsculas, sem acento nem pontuação; números de 0 a 10 em dígitos viram palavras."""
    w = unicodedata.normalize("NFD", w.lower())
    w = re.sub(r"[^a-z0-9]", "", "".join(c for c in w if unicodedata.category(c) != "Mn"))
    if w.isdigit() and int(w) <= 10:
        return NUMS.get(lingua, NUMS["en"]).split()[int(w)]
    return w


def texto_cena(R, n):
    if n == 0:
        return R["abertura"]["texto"]
    return R["cenas"][n - 1]["texto"]
