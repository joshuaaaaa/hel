"""Animované video: montáž FVE na střechu rodinného domu – Helektros.

Spuštění:  python3 render.py   -> vytvoří helektros_montaz_fve.mp4
"""
import math
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1280, 720
SS = 2                       # supersampling pro vyhlazení hran
FPS = 30
DUR = 27.0
OUT = sys.argv[1] if len(sys.argv) > 1 else "helektros_montaz_fve.mp4"

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

BRAND = (0, 92, 170)         # modrá
ACCENT = (255, 196, 0)       # žlutá (slunce / energie)


def font(path, size):
    return ImageFont.truetype(path, int(size * SS))


def S(v):
    return v * SS


def P(pts):
    return [(x * SS, y * SS) for x, y in pts]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def prog(t, a, b):
    return clamp((t - a) / (b - a))


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


# ---------------------------------------------------------------- pozadí
def make_sky():
    img = Image.new("RGB", (W * SS, H * SS))
    d = ImageDraw.Draw(img)
    top, bot = (70, 140, 215), (190, 225, 250)
    for y in range(H * SS):
        d.line([(0, y), (W * SS, y)], fill=mix(top, bot, y / (H * SS)))
    return img


SKY = make_sky()

# střecha (pohled zepředu na sklonitou plochu – lichoběžník)
RB_L, RB_R = (520, 390), (1040, 390)     # spodní hrana
RT_L, RT_R = (600, 235), (960, 235)      # hřeben


def roof_pt(u, v):
    bx, by = lerp(RB_L[0], RB_R[0], u), RB_L[1]
    tx, ty = lerp(RT_L[0], RT_R[0], u), RT_L[1]
    return (lerp(bx, tx, v), lerp(by, ty, v))


COLS, ROWS = 6, 2
PANELS = []
for r in range(ROWS):
    for c in range(COLS):
        u0 = 0.08 + c * (0.84 / COLS) + 0.006
        u1 = 0.08 + (c + 1) * (0.84 / COLS) - 0.006
        v0 = 0.12 + r * 0.38 + 0.01
        v1 = 0.12 + (r + 1) * 0.38 - 0.01
        PANELS.append((u0, u1, v0, v1))


def draw_clouds(d, t):
    for i, (x0, y0, s) in enumerate([(100, 90, 1.0), (520, 60, 0.7), (900, 120, 0.85), (1250, 80, 1.1)]):
        x = (x0 + t * (8 + 4 * i)) % 1500 - 150
        for dx, dy, r in [(0, 0, 32), (35, -14, 38), (75, 0, 30), (38, 10, 30)]:
            rr = r * s
            d.ellipse(P([(x + dx * s - rr, y0 + dy * s - rr), (x + dx * s + rr, y0 + dy * s + rr)]),
                      fill=(255, 255, 255))


def draw_sun(img, t, power):
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = 1150, 95
    for i in range(12):
        a = i * math.pi / 6 + t * 0.3
        l1, l2 = 55, 80 + 18 * power + 6 * math.sin(t * 3 + i)
        d.line(P([(cx + math.cos(a) * l1, cy + math.sin(a) * l1),
                  (cx + math.cos(a) * l2, cy + math.sin(a) * l2)]),
               fill=ACCENT + (200,), width=S(5))
    glow = 30 * power
    if glow > 1:
        d.ellipse(P([(cx - 45 - glow, cy - 45 - glow), (cx + 45 + glow, cy + 45 + glow)]),
                  fill=(255, 230, 120, 70))
    d.ellipse(P([(cx - 45, cy - 45), (cx + 45, cy + 45)]), fill=(255, 210, 40))


def draw_ground(d):
    d.rectangle(P([(0, 560), (W, H)]), fill=(96, 160, 72))
    d.rectangle(P([(0, 600), (W, 668)]), fill=(85, 85, 90))
    for x in range(0, W, 80):
        d.rectangle(P([(x + 10, 632), (x + 50, 636)]), fill=(235, 235, 235))
    # chodník k domu
    d.polygon(P([(760, 600), (820, 600), (810, 560), (770, 560)]), fill=(170, 160, 150))
    # keře / strom
    d.rectangle(P([(330, 430), (346, 565)]), fill=(110, 75, 45))
    d.ellipse(P([(270, 330), (410, 470)]), fill=(60, 130, 60))
    d.ellipse(P([(300, 300), (390, 400)]), fill=(70, 145, 65))
    for x in (1060, 1110):
        d.ellipse(P([(x, 530), (x + 50, 570)]), fill=(55, 120, 55))


def draw_house(d):
    # tělo domu
    d.rectangle(P([(560, 390), (1000, 565)]), fill=(240, 232, 215))
    d.rectangle(P([(560, 555), (1000, 565)]), fill=(150, 140, 130))
    # okna
    for x in (600, 880):
        d.rectangle(P([(x, 420), (x + 80, 490)]), fill=(255, 255, 255))
        d.rectangle(P([(x + 6, 426), (x + 74, 484)]), fill=(150, 200, 235))
        d.line(P([(x + 40, 426), (x + 40, 484)]), fill=(255, 255, 255), width=S(4))
        d.line(P([(x + 6, 455), (x + 74, 455)]), fill=(255, 255, 255), width=S(4))
    # dveře
    d.rectangle(P([(755, 455), (825, 560)]), fill=(120, 80, 50))
    d.ellipse(P([(812, 505), (820, 513)]), fill=(230, 200, 80))
    # komín
    d.rectangle(P([(880, 200), (915, 270)]), fill=(160, 70, 55))
    d.rectangle(P([(874, 194), (921, 204)]), fill=(120, 55, 45))
    # střecha – tašky
    d.polygon(P([RB_L, RB_R, RT_R, RT_L]), fill=(170, 60, 45))
    for i in range(1, 9):
        v = i / 9
        a, b = roof_pt(0, v), roof_pt(1, v)
        d.line(P([a, b]), fill=(140, 48, 38), width=S(2))
    d.line(P([RT_L, RT_R]), fill=(120, 40, 30), width=S(6))
    d.line(P([RB_L, RB_R]), fill=(110, 40, 30), width=S(5))


def quad(u0, u1, v0, v1):
    return [roof_pt(u0, v0), roof_pt(u1, v0), roof_pt(u1, v1), roof_pt(u0, v1)]


def draw_rails(d, p):
    if p <= 0:
        return
    for v in (0.2, 0.42, 0.58, 0.8):
        a = roof_pt(0.08, v)
        b = roof_pt(0.08 + 0.84 * ease(p), v)
        d.line(P([a, b]), fill=(200, 205, 210), width=S(4))
    # kotvy (háky)
    for k in range(7):
        u = 0.08 + k * 0.14
        if u <= 0.08 + 0.84 * ease(p) + 1e-6:
            for v in (0.2, 0.42, 0.58, 0.8):
                x, y = roof_pt(u, v)
                d.rectangle(P([(x - 3, y - 3), (x + 3, y + 3)]), fill=(120, 125, 130))


def draw_panel(d, q, shine):
    d.polygon(P(q), fill=(25, 40, 75))
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = q
    # buňky
    for i in range(1, 6):
        t = i / 6
        d.line(P([(lerp(x0, x1, t), lerp(y0, y1, t)), (lerp(x3, x2, t), lerp(y3, y2, t))]),
               fill=(70, 95, 150), width=S(1))
    for i in range(1, 4):
        t = i / 4
        d.line(P([(lerp(x0, x3, t), lerp(y0, y3, t)), (lerp(x1, x2, t), lerp(y1, y2, t))]),
               fill=(70, 95, 150), width=S(1))
    d.polygon(P(q), outline=(210, 215, 225), width=S(2))
    if shine > 0:
        dd = d
        cx = lerp(x0, x1, shine)
        dd.polygon(P([(cx - 10, y0), (cx + 8, y0), (cx + 26, y3), (cx + 8, y3)]), fill=(200, 220, 255, 150))


def draw_worker(d, x, y, walk=0.0, face=1, carry_panel=False, climb=False, kneel=False):
    """x,y = pozice chodidel."""
    sw = math.sin(walk * math.pi * 2) * (0 if kneel else 1)
    vest, pants, skin, helmet = (255, 120, 20), (40, 55, 85), (235, 190, 150), (255, 255, 255)
    hip = (x, y - 42)
    if kneel:
        hip = (x, y - 26)
        d.line(P([hip, (x + 14 * face, y - 26), (x + 14 * face, y)]), fill=pants, width=S(9))
        d.line(P([hip, (x - 4 * face, y)]), fill=pants, width=S(9))
    elif climb:
        d.line(P([hip, (x - 6, y - 20 + 8 * sw), (x - 6, y + 4 * sw)]), fill=pants, width=S(9))
        d.line(P([hip, (x + 6, y - 20 - 8 * sw), (x + 6, y - 4 * sw)]), fill=pants, width=S(9))
    else:
        d.line(P([hip, (x + 12 * sw, y)]), fill=pants, width=S(9))
        d.line(P([hip, (x - 12 * sw, y)]), fill=pants, width=S(9))
    # boty
    sh = hip[1] - 42
    # trup – reflexní vesta
    d.rounded_rectangle(P([(hip[0] - 12, sh), (hip[0] + 12, hip[1] + 4)]), radius=S(5), fill=vest)
    d.rectangle(P([(hip[0] - 12, sh + 18), (hip[0] + 12, sh + 22)]), fill=(230, 230, 230))
    d.rectangle(P([(hip[0] - 12, sh + 28), (hip[0] + 12, sh + 32)]), fill=(230, 230, 230))
    # ruce
    if carry_panel:
        d.line(P([(hip[0], sh + 6), (hip[0] + 18 * face, sh - 10)]), fill=vest, width=S(7))
        d.polygon(P([(hip[0] - 5 * face, sh - 30), (hip[0] + 40 * face, sh - 30),
                     (hip[0] + 44 * face, sh - 8), (hip[0] - 1 * face, sh - 8)]), fill=(25, 40, 75),
                  outline=(210, 215, 225))
    elif climb:
        d.line(P([(hip[0] - 4, sh + 6), (hip[0] - 8, sh - 16 - 6 * sw)]), fill=vest, width=S(7))
        d.line(P([(hip[0] + 4, sh + 6), (hip[0] + 8, sh - 16 + 6 * sw)]), fill=vest, width=S(7))
    elif kneel:
        a = math.sin(walk * math.pi * 6)
        d.line(P([(hip[0], sh + 6), (hip[0] + 22 * face, sh + 14 + 4 * a)]), fill=vest, width=S(7))
        d.ellipse(P([(hip[0] + 19 * face - 4, sh + 11 + 4 * a), (hip[0] + 19 * face + 4, sh + 19 + 4 * a)]),
                  fill=(60, 60, 60))
    else:
        d.line(P([(hip[0], sh + 6), (hip[0] - 14 * sw, sh + 34)]), fill=vest, width=S(7))
        d.line(P([(hip[0], sh + 6), (hip[0] + 14 * sw, sh + 34)]), fill=vest, width=S(7))
    # hlava + helma
    hx, hy = hip[0], sh - 14
    d.ellipse(P([(hx - 11, hy - 11), (hx + 11, hy + 11)]), fill=skin)
    d.chord(P([(hx - 13, hy - 17), (hx + 13, hy + 7)]), 180, 360, fill=helmet)
    d.rectangle(P([(hx - 15, hy - 6), (hx + 15, hy - 3)]), fill=helmet)


def draw_van(img, x, t_wheel, doors_open):
    d = ImageDraw.Draw(img, "RGBA")
    y = 650  # spodní hrana kol
    # stín
    d.ellipse(P([(x - 10, y - 8), (x + 330, y + 8)]), fill=(0, 0, 0, 60))
    # karoserie
    d.rounded_rectangle(P([(x, y - 140), (x + 250, y - 25)]), radius=S(10), fill=(250, 250, 250))
    d.polygon(P([(x + 250, y - 140), (x + 285, y - 140), (x + 320, y - 85), (x + 320, y - 25), (x + 250, y - 25)]),
              fill=(250, 250, 250))
    d.polygon(P([(x + 258, y - 132), (x + 283, y - 132), (x + 310, y - 90), (x + 258, y - 90)]), fill=(120, 170, 210))
    # modrý pruh + logo
    d.rectangle(P([(x, y - 60), (x + 320, y - 45)]), fill=BRAND)
    d.rectangle(P([(x, y - 45), (x + 320, y - 40)]), fill=ACCENT)
    draw_logo(d, x + 22, y - 125, 0.62)
    d.text((S(x + 24), S(y - 82)), "Fotovoltaika na klíč", font=font(FONT_R, 13), fill=(40, 40, 40))
    # světla, nárazník
    d.rectangle(P([(x + 310, y - 70), (x + 320, y - 60)]), fill=(255, 230, 150))
    d.rectangle(P([(x + 300, y - 30), (x + 324, y - 20)]), fill=(70, 70, 70))
    d.rectangle(P([(x - 4, y - 30), (x + 10, y - 20)]), fill=(70, 70, 70))
    # zadní dveře otevřené
    if doors_open > 0:
        w = 40 * doors_open
        d.rectangle(P([(x - w, y - 138), (x, y - 28)]), fill=(225, 225, 225), outline=(180, 180, 180))
    # žebřík na střeše
    d.rectangle(P([(x + 20, y - 150), (x + 230, y - 140)]), fill=(90, 90, 95))
    if doors_open < 0.5:
        d.rectangle(P([(x + 30, y - 160), (x + 220, y - 152)]), fill=(190, 190, 195))
        for k in range(10):
            d.line(P([(x + 35 + k * 20, y - 160), (x + 35 + k * 20, y - 152)]), fill=(150, 150, 155), width=S(2))
    # kola
    for wx in (x + 65, x + 260):
        d.ellipse(P([(wx - 26, y - 52), (wx + 26, y)]), fill=(30, 30, 30))
        d.ellipse(P([(wx - 13, y - 39), (wx + 13, y - 13)]), fill=(170, 170, 175))
        for k in range(3):
            a = t_wheel + k * 2 * math.pi / 3
            d.line(P([(wx, y - 26), (wx + math.cos(a) * 12, y - 26 + math.sin(a) * 12)]),
                   fill=(90, 90, 95), width=S(3))


def draw_logo(d, x, y, s=1.0, color=BRAND, text_color=None):
    """Zástupné logo – nápis HELEKTROS s bleskem a slunce. Skutečné logo firmy nebylo k dispozici."""
    text_color = text_color or color
    r = 18 * s
    cx, cy = x + r, y + r
    d.ellipse(P([(cx - r, cy - r), (cx + r, cy + r)]), fill=ACCENT)
    d.polygon(P([(cx + 3 * s, cy - 14 * s), (cx - 8 * s, cy + 2 * s), (cx - 1 * s, cy + 2 * s),
                 (cx - 4 * s, cy + 14 * s), (cx + 8 * s, cy - 3 * s), (cx + 1 * s, cy - 3 * s)]), fill=color)
    d.text((S(x + 2 * r + 10 * s), S(y - 4 * s)), "HELEKTROS", font=font(FONT_B, 34 * s), fill=text_color)


def draw_ladder(d, p):
    if p <= 0:
        return
    bx, by, tx, ty = 1060, 600, 1030, 380
    tx2, ty2 = lerp(bx, tx, p), lerp(by, ty, p)
    for off in (-12, 12):
        d.line(P([(bx + off, by), (tx2 + off, ty2 - 10)]), fill=(185, 185, 190), width=S(5))
    n = int(12 * p)
    for k in range(1, n + 1):
        t = k / 12
        xx, yy = lerp(bx, tx, t), lerp(by, ty, t)
        d.line(P([(xx - 12, yy), (xx + 12, yy)]), fill=(185, 185, 190), width=S(3))


def caption(img, text, alpha):
    if alpha <= 0:
        return
    d = ImageDraw.Draw(img, "RGBA")
    f = font(FONT_B, 28)
    tw = d.textlength(text, font=f) / SS
    x = (W - tw) / 2
    d.rounded_rectangle(P([(x - 24, 672), (x + tw + 24, 712)]), radius=S(10), fill=(0, 40, 90, int(200 * alpha)))
    d.text((S(x), S(676)), text, font=f, fill=(255, 255, 255, int(255 * alpha)))


def corner_logo(img):
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle(P([(16, 16), (250, 66)]), radius=S(10), fill=(255, 255, 255, 220))
    draw_logo(d, 26, 23, 0.7)


def energy(d, t, p):
    if p <= 0:
        return
    # proud energie ze střechy do domu
    for k in range(6):
        ph = (t * 0.8 + k / 6) % 1
        x, y = lerp(780, 780, ph), lerp(300, 470, ph)
        a = int(255 * p * math.sin(ph * math.pi))
        d.polygon(P([(x - 7, y - 10), (x + 7, y - 10), (x, y + 2)]), fill=ACCENT + (a,))
    # svítící okna
    for x in (600, 880):
        d.rectangle(P([(x + 6, 426), (x + 74, 484)]), fill=(255, 235, 140, int(150 * p)))


# ---------------------------------------------------------------- scéna
CAPTIONS = [
    (0.6, 5.0, "1. Příjezd montážní čety HELEKTROS"),
    (5.0, 10.0, "2. Příprava, zajištění a výstup na střechu"),
    (10.0, 12.6, "3. Kotvení a montáž nosné konstrukce"),
    (12.6, 19.6, "4. Pokládka fotovoltaických panelů"),
    (19.6, 22.6, "5. Zapojení střídače a spuštění FVE"),
]


def render(t):
    img = SKY.copy()
    d = ImageDraw.Draw(img, "RGBA")
    power = ease(prog(t, 19.6, 21.0))
    draw_clouds(d, t)
    draw_sun(img, t, power)
    draw_ground(d)
    draw_house(d)

    # konstrukce + panely
    draw_rails(d, prog(t, 10.2, 12.4))
    pan_t0, pan_dt = 12.6, 0.56
    placed = 0
    for i, (u0, u1, v0, v1) in enumerate(PANELS):
        a = pan_t0 + i * pan_dt
        p = prog(t, a, a + 0.4)
        if p <= 0:
            continue
        placed = i + 1
        drop = (1 - ease(p)) * 40
        q = [(x, y - drop) for x, y in quad(u0, u1, v0, v1)]
        sweep = prog(t, 20.0 + i * 0.05, 21.6 + i * 0.05)
        draw_panel(d, q, sweep if 0 < sweep < 1 else 0)
    energy(d, t, power if t < 23 else 1)

    draw_ladder(d, prog(t, 6.5, 7.6))

    # dodávka
    vp = ease(prog(t, 0.0, 4.0))
    vx = lerp(-420, 120, vp)
    draw_van(img, vx, -vx / 26, ease(prog(t, 4.6, 5.3)))
    d = ImageDraw.Draw(img, "RGBA")

    # montér A – nese žebřík, leze na střechu, montuje
    # montér B – podává panely u paty žebříku
    if t >= 5.0:
        wp = prog(t, 5.0, 6.5)
        ax = lerp(120, 1080, ease(wp))
        if t < 7.8:
            draw_worker(d, ax, 600, walk=t * 1.6 if wp < 1 else 0)
        elif t < 9.6:                                   # stoupání po žebříku
            cp = ease(prog(t, 7.8, 9.6))
            draw_worker(d, lerp(1062, 1030, cp), lerp(600, 380, cp), walk=t * 2, climb=True)
        else:                                           # na střeše
            if t < 12.6:
                rp = prog(t, 9.6, 12.4)
                u = lerp(0.9, 0.1, rp)
                x, y = roof_pt(u, 0.1)
                draw_worker(d, x, y + 4, walk=t * 1.5, face=-1, kneel=t > 10.2)
            else:
                idx = min(len(PANELS) - 1, int((t - pan_t0) / pan_dt))
                u0, u1, v0, v1 = PANELS[idx]
                x, y = roof_pt((u0 + u1) / 2, max(v0 - 0.08, 0.02))
                if t > 19.4:
                    x, y = roof_pt(0.95, 0.05)
                draw_worker(d, x, y + 6, walk=t, face=1, kneel=t < 19.4)

        bp = prog(t, 5.3, 7.0)
        bx = lerp(90, 1110, ease(bp))
        if 12.4 < t < 19.4:
            # nosí panely od dodávky k žebříku
            cyc = ((t - 12.4) / pan_dt) % 1
            bx = 1110 - 40 * math.sin(cyc * math.pi)
            draw_worker(d, bx, 602, walk=t * 1.6, face=1, carry_panel=cyc < 0.5)
        else:
            draw_worker(d, bx, 602, walk=t * 1.6 if 0 < bp < 1 else 0, face=1 if bp < 1 else -1)

    corner_logo(img)
    # titulky
    for a, b, txt in CAPTIONS:
        if a <= t < b:
            al = min(prog(t, a, a + 0.4), 1 - prog(t, b - 0.4, b))
            caption(img, txt, al)

    # úvodní fade
    if t < 0.6:
        ov = Image.new("RGBA", img.size, (0, 0, 0, int(255 * (1 - t / 0.6))))
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

    # závěrečná karta
    ep = ease(prog(t, 22.6, 23.6))
    if ep > 0:
        ov = Image.new("RGBA", img.size, (0, 30, 70, int(225 * ep)))
        img = Image.alpha_composite(img.convert("RGBA"), ov)
        d = ImageDraw.Draw(img, "RGBA")
        sc = 2.0
        lw = (2 * 18 + 10 + 200) * sc
        draw_logo(d, (W - lw) / 2 - 20, 250, sc, color=BRAND, text_color=(255, 255, 255, int(255 * ep)))
        for txt, y, sz, fnt in [("Fotovoltaické elektrárny na klíč", 360, 34, FONT_B),
                                ("Návrh  •  Montáž  •  Zapojení  •  Servis", 415, 24, FONT_R),
                                ("helektros.cz", 480, 30, FONT_B)]:
            f = font(fnt, sz)
            tw = d.textlength(txt, font=f) / SS
            col = ACCENT if txt == "helektros.cz" else (255, 255, 255)
            d.text((S((W - tw) / 2), S(y)), txt, font=f, fill=col + (int(255 * ep),))
        img = img.convert("RGB")
        fo = prog(t, DUR - 0.8, DUR)
        if fo > 0:
            ov = Image.new("RGBA", img.size, (0, 0, 0, int(255 * fo)))
            img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

    return img.resize((W, H), Image.LANCZOS)


def main():
    n = int(DUR * FPS)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", OUT],
        stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(render(i / FPS).tobytes())
        if i % 90 == 0:
            print(f"{i}/{n}", flush=True)
    ff.stdin.close()
    ff.wait()
    print("hotovo:", OUT)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--frames":
        for ts in sys.argv[2:]:
            render(float(ts)).save(f"frame_{ts}.png")
    else:
        main()
