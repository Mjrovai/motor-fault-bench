"""Generate demo/src/rig.svg: a colored axonometric drawing of the MCC5-THU test rig
(Chen et al., Data in Brief 65 (2026) 112583, Fig. 1), projected from simple 3D
solids. Parts that rotate carry data attributes that the page's script uses to
spin them at a slowed-down copy of the simulated shaft speed.

World axes: x along the shaft (fan end to brake), y toward the back, z up.
Run:  python demo/src/make_rig.py   (then build_demo.py inlines the result)
"""
import math, os

TH, EL = math.radians(24), math.radians(24)        # camera azimuth and elevation
AX_DEFAULT = 95
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rig.svg")


def proj(p):
    x, y, z = p
    yr = -x * math.sin(TH) + y * math.cos(TH)
    u = x * math.cos(TH) + y * math.sin(TH)
    v = z * math.cos(EL) + yr * math.sin(EL)
    return (u, -v)


def depth(vec):
    """Depth component of a direction (negative = facing the viewer)."""
    x, y, z = vec
    yr = -x * math.sin(TH) + y * math.cos(TH)
    return yr * math.cos(EL) - z * math.sin(EL)


def pvec(vec):
    a, b = proj(vec), proj((0, 0, 0))
    return (a[0] - b[0], a[1] - b[1])


def f(n):
    s = f"{n:.1f}"
    return s[:-2] if s.endswith(".0") else s


def pts(ps):
    return " ".join(f"{f(a)},{f(b)}" for a, b in ps)


def hull(points):
    P = sorted(set((round(a, 2), round(b, 2)) for a, b in points))
    if len(P) < 3:
        return P
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def shade(hexc, k):
    """k > 0 lightens toward white, k < 0 darkens toward black."""
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    if k >= 0:
        r, g, b = (c + (255 - c) * k for c in (r, g, b))
    else:
        r, g, b = (c * (1 + k) for c in (r, g, b))
    return "#%02X%02X%02X" % tuple(int(round(c)) for c in (r, g, b))


# x-axis frame for cylinders: n1 = up, n2 = toward the viewer side (-y)
N1, N2 = (0, 0, 1), (0, -1, 0)


def ring(x, yc, zc, r, n=72, a0=0.0, a1=2 * math.pi):
    out = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        out.append(proj((x, yc + r * (math.cos(a) * N1[1] + math.sin(a) * N2[1]),
                         zc + r * (math.cos(a) * N1[2] + math.sin(a) * N2[2]))))
    return out


grad_id = [0]
defs = []


def cyl(x1, x2, r, color, yc=0.0, zc=0.0, cap=True, cls="pt", extra=""):
    """Cylinder along x. The +x end cap faces the viewer at this azimuth."""
    body = hull(ring(x1, yc, zc, r) + ring(x2, yc, zc, r))
    grad_id[0] += 1
    gid = f"rg{grad_id[0]}"
    # gradient across the body, perpendicular to the projected axis
    c = proj(((x1 + x2) / 2, yc, zc))
    ax = pvec((1, 0, 0)); L = math.hypot(*ax); px, py = -ax[1] / L, ax[0] / L
    rr = r * 1.05
    defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{f(c[0] - px * rr)}" y1="{f(c[1] - py * rr)}" '
                f'x2="{f(c[0] + px * rr)}" y2="{f(c[1] + py * rr)}">'
                f'<stop offset="0" stop-color="{shade(color, 0.35)}"/><stop offset=".35" stop-color="{shade(color, 0.12)}"/>'
                f'<stop offset=".75" stop-color="{shade(color, -0.18)}"/><stop offset="1" stop-color="{shade(color, -0.38)}"/></linearGradient>')
    s = f'<polygon class="{cls}" points="{pts(body)}" fill="url(#{gid})"{extra}/>'
    if cap:
        s += f'<polygon class="{cls}" points="{pts(ring(x2, yc, zc, r, 48))}" fill="{shade(color, -0.06)}"/>'
    return s


def box(x1, x2, y1, y2, z1, z2, color, cls="pt", rx=False):
    top = [proj(p) for p in ((x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2))]
    front = [proj(p) for p in ((x1, y1, z1), (x2, y1, z1), (x2, y1, z2), (x1, y1, z2))]
    right = [proj(p) for p in ((x2, y1, z1), (x2, y2, z1), (x2, y2, z2), (x2, y1, z2))]
    return (f'<polygon class="{cls}" points="{pts(front)}" fill="{color}"/>'
            f'<polygon class="{cls}" points="{pts(right)}" fill="{shade(color, -0.22)}"/>'
            f'<polygon class="{cls}" points="{pts(top)}" fill="{shade(color, 0.22)}"/>')


def spin_attrs(r, k=1.0, face=False, phase=0.0):
    """Screen vectors of r*n1 and r*n2 plus their depth signs, for the spinning script."""
    p1, p2 = pvec(tuple(r * c for c in N1)), pvec(tuple(r * c for c in N2))
    return (f' data-spin="1" data-p1="{f(p1[0])},{f(p1[1])}" data-p2="{f(p2[0])},{f(p2[1])}"'
            f' data-d="{depth(N1):.3f},{depth(N2):.3f}" data-k="{k}"' + (' data-face="1"' if face else "")
            + (f' data-ph="{phase:.3f}"' if phase else ""))


def stripes(x1, x2, n, color, width=1.4, cls="sp", start=0.0, mark=None, zc=AX_DEFAULT):
    """Axial lines drawn on the axis; the script offsets each by its angle."""
    a, b = proj((x1, 0, zc)), proj((x2, 0, zc))
    out = []
    for i in range(n):
        ang = start + 2 * math.pi * i / n
        col = color
        w = width
        if mark is not None and i == 0:
            col, w = mark, width * 2.2
        out.append(f'<line class="{cls}" data-a="{ang:.4f}" x1="{f(a[0])}" y1="{f(a[1])}" x2="{f(b[0])}" y2="{f(b[1])}" '
                   f'stroke="{col}" stroke-width="{w}" stroke-linecap="round"/>')
    return "".join(out)


def path3d(points, color, width, extra=""):
    P = [p if len(p) == 2 else proj(p) for p in points]
    d = f"M{f(P[0][0])},{f(P[0][1])}"
    for i in range(len(P) - 1):
        p0 = P[i - 1] if i > 0 else P[i]; p1, p2 = P[i], P[i + 1]; p3 = P[i + 2] if i + 2 < len(P) else P[i + 1]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{f(c1[0])},{f(c1[1])} {f(c2[0])},{f(c2[1])} {f(p2[0])},{f(p2[1])}"
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"{extra}/>'


def at(p):
    return proj(p)


def group(content, gid=None, info=None, title=None, extra=""):
    attrs = ""
    if gid:
        attrs += f' id="{gid}"'
    if info:
        attrs += f' data-info="{info}" tabindex="0"'
    t = f"<title>{title}</title>" if title else ""
    return f"<g{attrs}{extra}>{t}{content}</g>"


# ------------------------------------------------------------------ geometry
AX = 95                    # shaft height above the plate top
MOTOR = dict(x1=70, x2=300, r=70)
BLUE, STEEL, ALU, DARK = "#3F6F9F", "#9AA4AE", "#C3CAD1", "#2B3036"
COPPER, RED, YELLOW, WHITE = "#C8742B", "#B03A48", "#F2C230", "#E7EBEE"

parts = []
labels = []                # (text, sub, anchor3d, label_xy, align)

# table plate
parts.append(box(-10, 960, -120, 120, -16, 0, "#8C96A0", cls="plate"))
# bolt slots on the plate
slots = []
for y in (-80, -20, 40, 100):
    a, b = proj((10, y, 0.2)), proj((940, y, 0.2))
    slots.append(f'<line x1="{f(a[0])}" y1="{f(a[1])}" x2="{f(b[0])}" y2="{f(b[1])}" stroke="#6E7882" stroke-width="2.2" stroke-linecap="round" opacity=".55"/>')
parts.append("".join(slots))

# frequency inverter on a post behind the motor
inv = box(-40, 30, 150, 175, 0, 120, "#7E8790") + box(-55, 45, 130, 150, 120, 300, "#D8DDE2")
pnl = [proj(p) for p in ((-40, 130, 175), (30, 130, 175), (30, 130, 270), (-40, 130, 270))]
inv += f'<polygon points="{pts(pnl)}" fill="#23282E"/>'
d1 = [proj(p) for p in ((-30, 130, 245), (10, 130, 245), (10, 130, 262), (-30, 130, 262))]
inv += f'<polygon points="{pts(d1)}" fill="#0E1114"/>'
t = proj((-10, 130, 250))
inv += f'<text x="{f(t[0])}" y="{f(t[1])}" text-anchor="middle" fill="#FF5A4E" font-family="IBM Plex Mono, monospace" font-size="9" transform="skewY(-10) translate(0,{f(t[0] * math.tan(math.radians(10)))})">F 50.0</text>'
for i, yy in enumerate((200, 215)):
    for j, xx in enumerate((-30, -12, 6)):
        bp = proj((xx + 6, 130, yy))
        inv += f'<ellipse cx="{f(bp[0])}" cy="{f(bp[1])}" rx="4" ry="3.2" fill="#3C434B"/>'
parts.append(group(inv, info="Frequency inverter (variable-speed drive) feeding the motor: sets the shaft speed from 1000 to 3000 rpm and plays the measured speed and torque profiles of the paper's Fig. 2.",
                   title="Frequency inverter"))
labels.append(("Frequency inverter", "3-phase supply", (-10, 130, 300), "top", 0))

# three phase leads from the inverter to the terminal box, current clamps, series resistor
def lead(x0, y0, z0, x1, y1, z1, sag):
    a, b = proj((x0, y0, z0)), proj((x1, y1, z1))
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + sag)
    return a, m, b

wires = ""
LEADS = []
for i, (col, dy) in enumerate((("#6B4423", -12), ("#1E2226", 0), ("#8E979F", 12))):
    a, m, b = lead(25 + i * 4, 130, 150 + dy, 165 + dy, 20, 192, 40)
    LEADS.append((a, m, b))
    wires += f'<path d="M{f(a[0])},{f(a[1])} Q{f(m[0])},{f(m[1])} {f(b[0])},{f(b[1])}" fill="none" stroke="{col}" stroke-width="3" stroke-linecap="round" class="wire"/>'
parts.append(wires)


def on_quad(a, m, b, t):
    return ((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * m[0] + t * t * b[0],
            (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * m[1] + t * t * b[1])


clamps = ""
for i, L in enumerate(LEADS):
    c = on_quad(*L, 0.38)
    clamps += (f'<rect class="pt" x="{f(c[0] - 7)}" y="{f(c[1] - 9)}" width="14" height="18" rx="3" fill="{YELLOW}"/>'
               f'<rect x="{f(c[0] - 7)}" y="{f(c[1] + 3)}" width="14" height="6" rx="2" fill="#3A3F45"/>')
CLAMP_PT = on_quad(*LEADS[1], 0.38)
parts.append(group(clamps, info="Three Fluke i30s current clamps on the motor leads, 100 mV/A: phase A, B, and C currents, channels 6 to 8.",
                   title="Current clamps, channels 6–8"))
rc = on_quad(*LEADS[1], 0.68)
parts.append(group(f'<rect class="pt" x="{f(rc[0] - 9)}" y="{f(rc[1] - 5)}" width="18" height="10" rx="2" fill="#E9E2CF"/>'
                   + "".join(f'<rect x="{f(rc[0] - 6 + 4 * k)}" y="{f(rc[1] - 5)}" width="1.6" height="10" fill="{c}"/>'
                             for k, c in enumerate(("#8B5A2B", "#1E2226", "#C0392B", "#D4A017"))),
                   gid="f-supply", info="Voltage unbalance controller (Fig. 9): a series resistor in one supply phase, set to 4% or 8% unbalance.",
                   title="Series resistor, voltage unbalance controller"))

# ---- motor
m = MOTOR
mot = ""
# feet
for xf in (95, 245):
    mot += box(xf, xf + 40, -78, 78, 0, 30, shade(BLUE, -0.25))
# fan cover (fan end, left)
mot += cyl(36, m["x1"], 62, shade(BLUE, -0.05), zc=AX, cap=False)
# housing
mot += cyl(m["x1"], m["x2"], m["r"], BLUE, zc=AX, cap=True)
# cooling fins on the visible side
fins = ""
for k in range(-6, 7):
    a = math.radians(-12 + k * 15)
    if depth((0, math.cos(a) * N1[1] + math.sin(a) * N2[1], math.cos(a) * N1[2] + math.sin(a) * N2[2])) >= -0.08:
        continue
    yy = m["r"] * (math.cos(a) * N1[1] + math.sin(a) * N2[1])
    zz = AX + m["r"] * (math.cos(a) * N1[2] + math.sin(a) * N2[2])
    p, q = proj((m["x1"] + 6, yy, zz)), proj((m["x2"] - 6, yy, zz))
    fins += f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="{shade(BLUE, -0.4)}" stroke-width="1.1" opacity=".55"/>'
mot += fins
# terminal box on top
parts.append(group(mot, info="QABP-90L2 three-phase asynchronous motor, 2.2 kW, one pole pair (2-pole, measured from the current spectrum), 0.5 mm air gap, SKF 6205-2Z C3 bearings at both ends.",
                   title="2.2 kW asynchronous motor"))

# cutaway window on the front-top of the housing, showing stator and rotor
W_X1, W_X2 = 105, 268
a_front = math.atan2(-1, 0)              # placeholder, refined below
best, a_best = 1, 0
for i in range(360):
    a = math.radians(i)
    d = depth((0, math.cos(a) * N1[1] + math.sin(a) * N2[1], math.cos(a) * N1[2] + math.sin(a) * N2[2]))
    if d < best:
        best, a_best = d, a
WA0, WA1 = a_best - math.radians(62), a_best + math.radians(48)
win = []
for i in range(25):
    a = WA0 + (WA1 - WA0) * i / 24
    win.append(proj((W_X1, m["r"] * (math.cos(a) * N1[1] + math.sin(a) * N2[1]), AX + m["r"] * (math.cos(a) * N1[2] + math.sin(a) * N2[2]))))
for i in range(25):
    a = WA1 - (WA1 - WA0) * i / 24
    win.append(proj((W_X2, m["r"] * (math.cos(a) * N1[1] + math.sin(a) * N2[1]), AX + m["r"] * (math.cos(a) * N1[2] + math.sin(a) * N2[2]))))
defs.append(f'<clipPath id="rig-cut"><polygon points="{pts(win)}"/></clipPath>')
cut = f'<polygon points="{pts(win)}" fill="#2A2F35"/>'
# stator core laminations, inner bore
stat = ""
for xl in range(W_X1 + 4, W_X2, 5):
    arc = ring(xl, 0, AX, 60, 40, WA0 - 0.6, WA1 + 0.6)
    stat += f'<polyline points="{pts(arc)}" fill="none" stroke="#5F6871" stroke-width="1.2"/>'
# copper end windings at both ends of the stator core
for xe in (W_X1 + 12, W_X2 - 12):
    stat += f'<polyline class="cu" points="{pts(ring(xe, 0, AX, 54, 60))}" fill="none" stroke="{COPPER}" stroke-width="9" stroke-linejoin="round"/>'
    stat += f'<polyline points="{pts(ring(xe, 0, AX, 54, 60))}" fill="none" stroke="{shade(COPPER, 0.35)}" stroke-width="2.5" opacity=".8"/>'
stator = group(stat, gid="f-stator", info="Stator windings (copper) in the laminated core: inter-turn short circuits raise the faulted phase current and create a negative-sequence component.",
               title="Stator windings")
rot = cyl(W_X1 + 28, W_X2 - 28, 42, "#8F9AA5", zc=AX, cap=False)
bars = group(stripes(W_X1 + 30, W_X2 - 30, 22, "#D7C08A", width=2.2), gid="f-rotor-bars",
             extra=spin_attrs(42))
rotor = group(rot + bars, gid="f-rotor", info="Squirrel-cage rotor with aluminum bars: three consecutive bars were removed for the broken-bar fault (end ring rebalanced); dynamic eccentricity makes it whirl in the air gap.",
              title="Rotor and rotor bars")
parts.append(f'<g clip-path="url(#rig-cut)">{cut}{stator}{rotor}</g>')
parts.append(f'<polygon points="{pts(win)}" fill="none" stroke="#D5DEE7" stroke-width="2" stroke-linejoin="round" opacity=".9"/>')
tbx = box(150, 215, -32, 32, AX + 64, AX + 100, shade(BLUE, 0.05))
lp = proj((182, -32, AX + 82))
tbx += f'<text x="{f(lp[0])}" y="{f(lp[1] + 3)}" text-anchor="middle" font-size="8" fill="#DCE6F0" font-weight="600" class="nolbl">ABB</text>'
parts.append(group(tbx, info="Motor terminal box: the three supply leads enter here, and the winding fault controller is wired to two taps of one phase.", title="Terminal box"))
labels.append(("Asynchronous motor", "2.2 kW · 2-pole · cutaway", (175, -30, AX + 30), "bottom", 0))

# drive-end shield with bearing, screws
de = cyl(m["x2"], m["x2"] + 16, 60, shade(BLUE, 0.06), zc=AX, cap=True)
parts.append(group(de, info="Drive-end shield of the motor, carrying the drive-end bearing.", title="Drive-end shield"))
XF = m["x2"] + 16                       # face of the drive-end shield
brg = (f'<polygon class="pt" points="{pts(ring(XF + 0.5, 0, AX, 24, 48))}" fill="#B9C2CA"/>'
       f'<polygon points="{pts(ring(XF + 0.5, 0, AX, 19, 48))}" fill="#3B4249"/>'
       f'<polygon class="pt" points="{pts(ring(XF + 0.5, 0, AX, 12.5, 48))}" fill="#C9D0D6"/>')
c0 = proj((XF + 0.6, 0, AX))
balls = "".join(f'<circle class="sp pt" data-a="{2 * math.pi * i / 9:.4f}" cx="{f(c0[0])}" cy="{f(c0[1])}" r="2.6" fill="#E9EEF2"/>' for i in range(9))
brg += f'<g{spin_attrs(15.8, k=0.4, face=True)}>{balls}</g>'
parts.append(group(brg, gid="f-bearing-de",
                   info="Drive-end bearing, SKF 6205-2Z C3 (9 balls): raceway notches (0.2 or 0.6 mm) and ball pitting are introduced here. BPFO 3.585, BPFI 5.415, BSF 2.357 times shaft speed.",
                   title="Drive-end bearing"))
labels.append(("Drive-end bearing", "SKF 6205", (XF, 0, AX - 20), "bottom", 0))
scr = ""
for zz in (AX + 44, AX - 44):
    p = proj((XF + 1, 0, zz))
    scr += f'<circle class="pt" cx="{f(p[0])}" cy="{f(p[1])}" r="4.2" fill="#D6DCE1"/><path d="M{f(p[0] - 2.6)},{f(p[1])} h5.2" stroke="#2B3036" stroke-width="1.2"/>'
parts.append(group(scr, gid="f-endshield",
                   info="Static-eccentricity screws (Fig. 4): two opposed fine-adjustment screws on the end shield offset the stator by 0.125 or 0.250 mm, one turn = 0.250 mm.",
                   title="End-shield adjustment screws"))

# accelerometer on top of the drive-end housing, with h/a/v axes
AC = (m["x2"] - 6, 0, AX + 60)
acc = box(AC[0] - 10, AC[0] + 10, -10, 10, AC[2], AC[2] + 20, "#C7CED5")
cp = proj((AC[0], 0, AC[2] + 20))
acc += f'<ellipse cx="{f(cp[0])}" cy="{f(cp[1] - 4)}" rx="5" ry="3" fill="#2B3036"/>'
o = (AC[0], -10, AC[2] + 10)
AXES = (("h", (0, -1, 0), "#E07A1F", "horizontal radial · ch 3"), ("a", (1, 0, 0), "#2A9D8F", "axial · ch 4"),
        ("v", (0, 0, 1), "#7B61FF", "vertical radial · ch 5"))
arrows = ""
for name, d, col, _ in AXES:
    start = (AC[0] + 10 * d[0], AC[1] + 10 * d[1] * (1 if d[1] else 0), AC[2] + 10 + 10 * d[2])
    end = tuple(s + 54 * c for s, c in zip(start, d))
    p, q = proj(start), proj(end)
    arrows += (f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="{col}" stroke-width="2.4" marker-end="url(#rig-ah-{name})"/>'
               f'<text x="{f(q[0] + {"h": -9, "a": 9, "v": 0}[name])}" y="{f(q[1] + {"h": 9, "a": 4, "v": -6}[name])}" text-anchor="middle" fill="{col}" font-weight="700" font-size="12" class="axl">{name}</text>')
    defs.append(f'<marker id="rig-ah-{name}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>')
parts.append(group(acc + arrows, info="TES001V triaxial accelerometer on the drive-end housing, 100 mV/g: h horizontal radial (ch 3), a axial along the shaft (ch 4), and v vertical radial (ch 5).",
                   title="Triaxial accelerometer, channels 3–5"))
labels.append(("Triaxial accelerometer", "h · a · v → ch 3–5", (AC[0], 0, AC[2] + 20), "top", 0))

# ---- shaft line: helpers for spinning shaft segments
SH = 10


def shaft_seg(x1, x2, n=6, mark=None, cls_extra=""):
    s = cyl(x1, x2, SH, "#AEB7BF", zc=AX, cap=False, cls="pt shaft")
    dy = proj((0, 0, AX))[1] - proj((0, 0, 0))[1]
    s += f'<g{spin_attrs(SH)}>{stripes(x1 + 1, x2 - 1, n, "#6F7A84", 1.3, mark=mark)}</g>'
    return s


def coupling(x1, x2, r=22):
    s = cyl(x1, x2, r, ALU, zc=AX, cap=True)
    dy = proj((0, 0, AX))[1] - proj((0, 0, 0))[1]
    s += f'<g{spin_attrs(r)}>{stripes(x1 + 2, x2 - 2, 8, "#7D8790", 1.6)}</g>'
    mid = (x1 + x2) / 2
    a, b = proj((mid, 0, AX)), None
    s += f'<g{spin_attrs(r)}>{stripes(mid - 1.2, mid + 1.2, 8, "#E0A23B", 2.6, start=0.39)}</g>'
    return s


shaft_all = shaft_seg(XF, 400, n=6)
# balance disc with the imbalance mass
DISC = (352, 362)
shaft_all_b = cyl(DISC[0], DISC[1], 20, "#B8C0C8", zc=AX, cap=True)
cf = proj((DISC[1] + 0.5, 0, AX))
mass = f'<g{spin_attrs(14, face=True)}><circle class="sp pt mass" data-a="0.6" cx="{f(cf[0])}" cy="{f(cf[1])}" r="4" fill="#E24E42"/></g>'
key = shaft_seg(430, 470, n=6, mark="#F4D35E")
parts.append(group(shaft_all, gid="f-shaft",
                   info="Motor shaft: bent by 0.2 mm in a four-point bending test for the bent-shaft fault. It spins here at the simulated speed, slowed down 20 times.",
                   title="Shaft"))
parts.append(group(shaft_all_b + mass, gid="f-mass", info="Balance disc on the shaft with the imbalance mass (red) for the rotor unbalance fault.",
                   title="Imbalance mass"))
parts.append(group(coupling(400, 430), info="Jaw coupling between the motor and the torque sensor.", title="Coupling"))

# key-phase sensor on a bracket, beam to the reflective mark on the shaft
kp = box(442, 452, -60, -50, 0, AX + 50, "#A9B2BB")            # post
kp += box(442, 452, -50, 6, AX + 40, AX + 50, "#A9B2BB")        # arm
kp += box(441, 453, -6, 6, AX + 18, AX + 40, "#2F6E91")         # sensor head
b0, b1 = proj((447, 0, AX + 18)), proj((447, 0, AX + SH))
kp += f'<line class="beam" x1="{f(b0[0])}" y1="{f(b0[1])}" x2="{f(b1[0])}" y2="{f(b1[1])}" stroke="#F4D35E" stroke-width="1.6" stroke-dasharray="2 2"/>'
led = proj((453, -6, AX + 34))
kp += f'<circle id="rig-led" cx="{f(led[0] + 1)}" cy="{f(led[1])}" r="2.6" fill="#5A1E1E"/>'
parts.append(group(key, gid="f-shaft2", info="Shaft between the coupling and the torque sensor, with the reflective key-phase mark (yellow).", title="Shaft and key-phase mark"))
parts.append(group(kp, info="Key-phase (speed) sensor: one pulse per revolution from the reflective mark on the shaft, channel 1. Its LED flashes once per turn of the slowed-down shaft.",
                   title="Key-phase sensor, channel 1"))
labels.append(("Speed sensor", "key-phase → ch 1", (447, 0, AX + 50), "top", 0))

# torque sensor on its stand
ts = box(470, 560, -40, 40, 0, 22, "#C5CCD3")                     # stand base
ts += box(478, 552, -30, 30, 22, AX - 22, "#D3D9DE")              # stand body
ts += cyl(478, 552, 30, "#D7DDE2", zc=AX, cap=True)               # sensor body
ts += cyl(470, 478, 26, "#B5BEC6", zc=AX, cap=True)
ts += cyl(552, 562, 26, "#B5BEC6", zc=AX, cap=True)
cn = box(508, 522, -8, 8, AX + 28, AX + 44, "#2B3036")             # connector
for ff in (472, 552):
    for yy in (-30, 30):
        p = proj((ff + 3, yy, 22))
        ts += f'<rect x="{f(p[0] - 5)}" y="{f(p[1] - 3)}" width="10" height="6" fill="{RED}"/>'
lab = proj((515, -30, AX - 6))
ts += cn + f'<text x="{f(lab[0])}" y="{f(lab[1])}" text-anchor="middle" font-size="7.5" fill="#3B4249" font-family="IBM Plex Mono, monospace" class="nolbl">S2001</text>'
parts.append(group(ts, info="S2001 torque sensor on the gearbox input shaft, ±0.5% F.S., 100 mV/Nm, channel 2. It reads 0.7 to 6 Nm on the motor shaft (the 20 and 40 Nm of the profiles are brake settings).",
                   title="Torque sensor, channel 2"))
labels.append(("Torque sensor", "S2001 → ch 2", (515, 0, AX + 44), "top", 0))

parts.append(group(shaft_seg(562, 640, n=6) + coupling(590, 616), info="Coupling to the gearbox input shaft.", title="Coupling"))

# two-stage parallel gearbox
gb = box(640, 790, -95, 95, 0, 235, "#A7B0B9")
gb += box(650, 780, -80, 80, 235, 246, "#B7C0C8")
hd = [proj(p) for p in ((690, -20, 246), (740, -20, 246), (740, -20, 262), (690, -20, 262))]
gb += box(690, 740, -6, 6, 246, 262, "#8D97A1")
sight = proj((715, -95, 70))
gb += f'<ellipse cx="{f(sight[0])}" cy="{f(sight[1])}" rx="14" ry="13" fill="#2E343A" stroke="#C3CAD1" stroke-width="3" transform="skewY(-11) translate(0,{f(sight[0] * math.tan(math.radians(11)))})"/>'
lbl_p = [proj(p) for p in ((672, -95, 120), (758, -95, 120), (758, -95, 175), (672, -95, 175))]
gb += f'<polygon points="{pts(lbl_p)}" fill="#EEF0EA" opacity=".9"/>'
for k in range(5):
    l1, l2 = proj((678, -95, 162 - 9 * k)), proj((750 - 14 * (k % 2), -95, 162 - 9 * k))
    gb += f'<line x1="{f(l1[0])}" y1="{f(l1[1])}" x2="{f(l2[0])}" y2="{f(l2[1])}" stroke="#8A939B" stroke-width="1.2"/>'
for (yy, zz) in ((-95, 12), (-95, 222)):
    for xx in (650, 780):
        p = proj((xx, yy, zz))
        gb += f'<circle cx="{f(p[0])}" cy="{f(p[1])}" r="2.6" fill="#59626B"/>'
gb += cyl(790, 808, 40, "#B9C1C9", zc=AX, cap=True)
parts.append(group(gb, info="Two-stage parallel gearbox (planetary stage removed) between the torque sensor and the brake. Its gear-mesh frequency, 29 times the shaft speed, shows up in the vibration spectrum.",
                   title="Two-stage parallel gearbox"))
labels.append(("Parallel gearbox", "mesh at 29× shaft speed", (715, 0, 246), "top", 0))

# magnetic powder brake
br = shaft_seg(808, 850, n=6)
br += box(838, 930, -70, 70, 0, 30, RED)                          # stand
br += cyl(850, 868, 86, RED, zc=AX + 20, cap=True)                 # flange
br += cyl(868, 935, 92, WHITE, zc=AX + 20, cap=True)               # drum
fc = proj((935.5, 0, AX + 20))
for k in range(18):
    a = 2 * math.pi * k / 18
    p = proj((935.5, 70 * math.sin(a) * -1, AX + 20 + 70 * math.cos(a)))
    q = proj((935.5, 84 * math.sin(a) * -1, AX + 20 + 84 * math.cos(a)))
    br += f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(q[0])}" y2="{f(q[1])}" stroke="#9AA4AE" stroke-width="2"/>'
br += f'<polygon points="{pts(ring(936, 0, AX + 20, 26, 40))}" fill="#C9D0D6"/>'
parts.append(group(br, info="Magnetic powder brake acting as the load, set from 0 to 20 Nm or 0 to 40 Nm along the torque profiles; after the gearbox this is 0.7 to 6 Nm on the motor shaft.",
                   title="Magnetic powder brake (load)"))
labels.append(("Magnetic powder brake", "load", (900, 0, AX + 112), "top", 0))

# winding fault controller near the terminal box (two taps, variable shunt)
wc_base = (205, -110, 0)
wcb = box(-4, 50, -150, -112, 0, 24, "#3A4048")
kn = proj((35, -150, 12))
wcb += f'<circle cx="{f(kn[0])}" cy="{f(kn[1])}" r="5.5" fill="#D9DEE3" stroke="#2B3036"/><line x1="{f(kn[0])}" y1="{f(kn[1])}" x2="{f(kn[0] + 3)}" y2="{f(kn[1] - 4)}" stroke="#2B3036" stroke-width="1.4"/>'
rf = proj((12, -150, 14))
wcb += f'<text x="{f(rf[0])}" y="{f(rf[1] + 3)}" text-anchor="middle" font-size="8" fill="#E7EBEE" font-weight="700" class="nolbl">Rf</text>'
wcb_l = (path3d([(160, -32, AX + 80), (90, -70, AX + 70), (40, -100, 60), (20, -112, 22)], "#A33A3A", 1.6)
         + path3d([(166, -32, AX + 76), (96, -74, AX + 64), (46, -102, 56), (30, -112, 18)], "#2B3036", 1.6))
parts.append(group(wcb_l + wcb, gid="f-winding-ctrl",
                   info="Stator winding fault controller (Fig. 3): a variable shunt resistor Rf across two taps of one phase, tuned to 5% or 10% circulating current.",
                   title="Winding fault controller"))

# data acquisition unit in front, with sensor cables
DQ = (-150, -60, -260, -190, 0, 70)
dq = box(*DQ, "#2B3036")
for k in range(4):
    p = proj((DQ[1], -250 + 16 * k, 46))
    dq += f'<circle cx="{f(p[0])}" cy="{f(p[1])}" r="3" fill="#9AA4AE"/>'
for k in range(4):
    p = proj((DQ[1], -250 + 16 * k, 28))
    dq += f'<circle cx="{f(p[0])}" cy="{f(p[1])}" r="3" fill="#9AA4AE"/>'
sc = [proj(p) for p in ((-140, -260, 30), (-75, -260, 30), (-75, -260, 60), (-140, -260, 60))]
dq += f'<polygon points="{pts(sc)}" fill="#11161B"/>'
tx = proj((-107, -260, 42))
dq += f'<text x="{f(tx[0])}" y="{f(tx[1] + 3)}" text-anchor="middle" font-size="8" fill="#5FD38D" font-family="IBM Plex Mono, monospace" class="nolbl">12.8 kHz</text>'
parts_daq = group(dq, info="Multi-channel data acquisition, 12.8 kHz on all eight channels, 90 s per run, raw sensor volts saved as CSV (ch 1 key-phase, ch 2 torque, ch 3–5 vibration h·a·v, ch 6–8 currents A·B·C).",
                  title="Data acquisition")
labels.append(("Winding fault resistor", "Rf across two taps", (25, -150, 24), "bottom", 0))
labels.append(("Current clamps", "i30s → ch 6–8", "CLAMP", "top", 0))
labels.append(("Data acquisition", "8 ch · 12.8 kHz → CSV", (-105, -225, 70), "bottom", 0))

# sensor cables (drawn before the DAQ, after the rig)
PL = lambda k: (DQ[1] - 0.5, -250 + 16 * (k % 4), 46 if k < 4 else 28)
CBL = [[(452, -6, AX + 34), (452, -62, AX + 32), (452, -64, 40), (452, -66, 3), (430, -100, 1), (60, -104, 1), (-30, -150, 1), PL(0)],
       [(515, -8, AX + 36), (515, -42, AX + 30), (515, -46, 30), (512, -70, 2), (490, -104, 1), (60, -108, 1), (-34, -158, 1), PL(1)],
       [(AC[0] - 4, 6, AC[2] + 16), (AC[0] - 30, 50, AC[2] + 26), (150, 78, 178), (40, 90, 168), (-20, 70, 140), (-36, -30, 64), (-38, -100, 2), (-46, -170, 1), PL(2)],
       [CLAMP_PT, (-10, 80, 160), (-30, -20, 70), (-32, -96, 2), (-42, -176, 1), PL(4)]]
cab = "".join(path3d(c, "#1E2226", 1.6, ' class="cable" opacity=".8"') for c in CBL)

# ------------------------------------------------------------------ labels
all_pts = []
for ptxt in parts + [parts_daq]:
    for tok in ptxt.split('points="')[1:]:
        for pr in tok.split('"')[0].split():
            a, b = pr.split(","); all_pts.append((float(a), float(b)))
minx = min(p[0] for p in all_pts); maxx = max(p[0] for p in all_pts)
miny = min(p[1] for p in all_pts); maxy = max(p[1] for p in all_pts)
TOP_Y, BOT_Y = miny - 52, maxy + 40
lab_svg = ""
def anchor(l):
    return CLAMP_PT if l[2] == "CLAMP" else proj(l[2])


tops = sorted([l for l in labels if l[3] == "top"], key=lambda l: anchor(l)[0])
bots = sorted([l for l in labels if l[3] == "bottom"], key=lambda l: anchor(l)[0])


def place(row, gap=168):
    """Spread label x positions to a minimum gap, staying close to the anchors."""
    xs = [anchor(l)[0] for l in row]
    for _ in range(200):
        moved = False
        for i in range(len(xs) - 1):
            d = xs[i + 1] - xs[i]
            if d < gap:
                sh = (gap - d) / 2
                xs[i] -= sh; xs[i + 1] += sh; moved = True
        hw = [max(len(l[0]) * 4.4, len(l[1]) * 3.6) + 4 for l in row]   # half label widths
        lo, hi = minx + hw[0], maxx - hw[-1]
        if xs[0] < lo:
            xs = [x + lo - xs[0] for x in xs]
        if xs[-1] > hi:
            xs = [x - (xs[-1] - hi) for x in xs]
            moved = True
        if not moved:
            break
    return xs


for row, y, up in ((tops, TOP_Y, True), (bots, BOT_Y, False)):
    for l, x in zip(row, place(row)):
        a = anchor(l)
        ty = y if up else y + 6
        ly = y + 22 if up else y - 12
        lab_svg += (f'<path d="M{f(x)},{f(ly)} L{f(a[0])},{f(a[1])}" fill="none" stroke="currentColor" stroke-width=".8" opacity=".45" class="lead"/>'
                    f'<circle cx="{f(a[0])}" cy="{f(a[1])}" r="2.2" fill="currentColor" opacity=".7"/>'
                    f'<text x="{f(x)}" y="{f(ty)}" text-anchor="middle" class="lbl-t" fill="#16202A" font-weight="600" font-size="14.5">{l[0]}</text>'
                    f'<text x="{f(x)}" y="{f(ty + 16)}" text-anchor="middle" class="lbl2" fill="#6F7C89" font-family="IBM Plex Mono, monospace" font-size="11.5">{l[1]}</text>')

pad = 14
vx, vy = minx - pad, TOP_Y - 16
vw, vh = (maxx + pad) - vx, (BOT_Y + 30) - vy

defs.append('<filter id="rig-glow" x="-30%" y="-30%" width="160%" height="160%"><feMorphology in="SourceAlpha" operator="dilate" radius="3.5" result="d"/>'
            '<feFlood flood-color="#FF2D3A"/><feComposite in2="d" operator="in" result="o"/><feGaussianBlur in="o" stdDeviation="5" result="g"/>'
            '<feMerge><feMergeNode in="g"/><feMergeNode in="g"/><feMergeNode in="o"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')

defs.append('<filter id="rig-hover" x="-30%" y="-30%" width="160%" height="160%"><feMorphology in="SourceAlpha" operator="dilate" radius="1.6" result="d"/>'
            '<feFlood flood-color="#2FA0C4"/><feComposite in2="d" operator="in" result="o"/><feGaussianBlur in="o" stdDeviation="1.6" result="g"/>'
            '<feMerge><feMergeNode in="g"/><feMergeNode in="o"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')

aria = ("Axonometric color drawing of the MCC5-THU test rig: a frequency inverter feeds a blue 2.2 kW asynchronous motor through "
        "three leads with yellow current clamps; a cutaway in the motor housing shows the copper stator windings and the rotor bars; "
        "a triaxial accelerometer on the drive end shows its h, a, and v axes; the shaft runs through a balance disc, a coupling, a key-phase "
        "sensor, a torque sensor, a second coupling, a two-stage parallel gearbox, and into a white and red magnetic powder brake; "
        "sensor cables run to a black 12.8 kHz data acquisition unit in front.")
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{f(vx)} {f(vy)} {f(vw)} {f(vh)}" role="img" aria-label="{aria}" '
       f'font-family="IBM Plex Sans, system-ui, sans-serif" font-size="11" class="rig3d">\n'
       f'<defs>{"".join(defs)}</defs>\n'
       f'<rect class="rig-bg" x="{f(vx)}" y="{f(vy)}" width="{f(vw)}" height="{f(vh)}" rx="8" fill="#FFFFFF"/>\n'
       + "\n".join(parts) + "\n" + f'<g class="cables">{cab}</g>\n' + parts_daq + "\n" + f'<g class="labels">{lab_svg}</g>\n</svg>\n')
import re


def place_spinners(svg, phi=0.35):
    """Give each spinning element its offset at angle phi, so the file looks right without the script."""
    def grp(m):
        head, body = m.group(1), m.group(2)
        p1 = [float(v) for v in re.search(r'data-p1="([^"]+)"', head).group(1).split(",")]
        p2 = [float(v) for v in re.search(r'data-p2="([^"]+)"', head).group(1).split(",")]
        d = [float(v) for v in re.search(r'data-d="([^"]+)"', head).group(1).split(",")]
        face = 'data-face="1"' in head
        k = float(re.search(r'data-k="([^"]+)"', head).group(1))
        def el(e):
            a = float(re.search(r'data-a="([^"]+)"', e.group(0)).group(1)) + phi * k
            c, s_ = math.cos(a), math.sin(a)
            ox, oy = c * p1[0] + s_ * p2[0], c * p1[1] + s_ * p2[1]
            vis = 1.0 if face else max(0.0, min(1.0, -(c * d[0] + s_ * d[1]) * 4))
            return e.group(0)[:-2] + f' transform="translate({ox:.1f},{oy:.1f})" opacity="{vis:.2f}"/>'
        return head + re.sub(r'<(?:line|circle)[^>]*data-a="[^"]+"[^>]*/>', el, body)
    return re.sub(r'(<g[^>]*data-spin="1"[^>]*>)(.*?)(?=</g>)', grp, svg, flags=re.S)


svg = place_spinners(svg)
with open(OUT, "w") as fh:
    fh.write(svg)
print(f"wrote {OUT} ({len(svg) / 1024:.0f} KB), viewBox {f(vx)} {f(vy)} {f(vw)} {f(vh)}")
