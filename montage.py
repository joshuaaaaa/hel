"""Video „Montáž FVE na střechu rodinného domu – HELEKTROS“ ze skutečných fotek z helektros.cz.

Spuštění:  python3 montage.py            -> helektros_montaz_fve_foto.mp4
           python3 montage.py --frames 5 20   (náhledy snímků)
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda f: os.path.join(HERE, "assets", f)

W, H, FPS = 1920, 1080, 60          # 60 fps = plynulý pohyb i na mobilu
XF = 0.7                                  # délka prolínačky (s)
RED = (204, 22, 32)
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
OUT = "helektros_montaz_fve_foto.mp4"


def F(path, size):
    return ImageFont.truetype(path, size)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ logo
_logo = Image.open(A("logo_bile.png")).convert("LA")
LOGO_W = Image.merge("RGBA", [_logo.getchannel("L")] * 3 + [_logo.getchannel("A")])


def logo(width, color=(255, 255, 255)):
    lg = LOGO_W.resize((width, round(width * LOGO_W.height / LOGO_W.width)), Image.LANCZOS)
    solid = Image.new("RGBA", lg.size, color + (255,))
    solid.putalpha(lg.getchannel("A"))
    return solid


def shadowed(img, blur=8, offset=(0, 4), alpha=140):
    pad = blur * 3
    out = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, alpha))
    sh.putalpha(img.getchannel("A").point(lambda a: a * alpha // 255))
    out.alpha_composite(sh, (pad + offset[0], pad + offset[1]))
    out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(img, (pad, pad))
    return out, pad


LOGO_BUG, LOGO_BUG_PAD = shadowed(logo(300), blur=6, alpha=170)


# ------------------------------------------------------------------ zdroje
def cover(path, scale=1.18):
    """Fotka oříznutá na 16:9 s rezervou pro pomalý zoom/posun."""
    im = Image.open(path).convert("RGB")
    tw, th = int(W * scale), int(H * scale)
    r = max(tw / im.width, th / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    l, t = (im.width - tw) // 2, (im.height - th) // 2
    return im.crop((l, t, l + tw, t + th))


def fit(path, scale=1.08):
    """Čtvercová / svislá fotka celá, za ní rozmazané pozadí."""
    im = Image.open(path).convert("RGB")
    tw, th = int(W * scale), int(H * scale)
    bg = cover(path, scale).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", bg.size, (0, 0, 0)), 0.35)
    r = th * 0.94 / im.height
    fg = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (tw - fg.width) // 2, (th - fg.height) // 2
    sh = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((x + 6, y + 14, x + fg.width + 6, y + fg.height + 14), fill=(0, 0, 0, 150))
    bg = Image.alpha_composite(bg.convert("RGBA"), sh.filter(ImageFilter.GaussianBlur(18))).convert("RGB")
    bg.paste(fg, (x, y))
    return bg


def device(screen, bg="solareye/desk.webp", scale=1.18):
    """7\" displej SolarEye: skutečný snímek obrazovky v rámečku na rozmazaném pozadí."""
    tw, th = int(W * scale), int(H * scale)
    base = cover(A(bg), scale).filter(ImageFilter.GaussianBlur(26))
    base = Image.blend(base, Image.new("RGB", base.size, (8, 10, 16)), 0.45).convert("RGBA")
    scr = Image.open(A(screen)).convert("RGB")
    sw = int(tw * 0.50)
    sh = round(sw * scr.height / scr.width)
    scr = scr.resize((sw, sh), Image.LANCZOS)
    bez = int(sw * 0.035)
    bw, bh = sw + 2 * bez, sh + 2 * bez
    x, y = (tw - bw) // 2, int(th * 0.40 - bh / 2)
    sh_l = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh_l).rounded_rectangle((x + 10, y + 40, x + bw + 10, y + bh + 50), radius=40, fill=(0, 0, 0, 190))
    base.alpha_composite(sh_l.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(base)
    # stojánek
    d.polygon([(x + bw * 0.30, y + bh - 10), (x + bw * 0.70, y + bh - 10),
               (x + bw * 0.76, y + bh + 46), (x + bw * 0.24, y + bh + 46)], fill=(22, 24, 28))
    d.rounded_rectangle((x, y, x + bw, y + bh), radius=34, fill=(14, 15, 18), outline=(60, 63, 70), width=3)
    base.paste(scr, (x + bez, y + bez))
    # jemný odlesk skla
    gl = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.polygon([(0, 0), (int(sw * 0.45), 0), (int(sw * 0.25), sh), (0, sh)], fill=(255, 255, 255, 14))
    base.alpha_composite(gl, (x + bez, y + bez))
    return base.convert("RGB")


def two_up(p1, p2, scale=1.08):
    tw, th = int(W * scale), int(H * scale)
    bg = cover(p1, scale).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", bg.size, (0, 0, 0)), 0.4)
    for i, p in enumerate((p1, p2)):
        im = Image.open(p).convert("RGB")
        r = th * 0.86 / im.height
        im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
        x = tw // 2 + (-im.width - 30 if i == 0 else 30)
        bg.paste(im, (x, (th - im.height) // 2))
    return bg


# ------------------------------------------------------------------ scénář
# (zdroj, délka, titulek, podtitulek, (zoom0, cx0, cy0), (zoom1, cx1, cy1))
SHOTS = [
    ("INTRO", 4.5, None, None, None, None),
    (lambda: cover(A("DSC_2681-kopie-scaled.jpg")), 4.6,
     "Vyrážíme na montáž", "Montážní četa HELEKTROS", (1.0, 0.45, 0.5), (1.12, 0.38, 0.5)),
    (lambda: cover(A("auta-vsechny.jpg")), 4.0,
     "Vlastní vozový park", "Působíme po celé jižní Moravě – Brno, Břeclav, Znojmo", (1.12, 0.5, 0.55), (1.0, 0.5, 0.5)),
    (lambda: cover(A("lidi.jpg")), 4.8,
     "Zkušená montážní parta", "Rodinná firma s více než 10 lety praxe", (1.0, 0.5, 0.5), (1.16, 0.5, 0.48)),
    (lambda: cover(A("WEB-uvod.jpg")), 4.6,
     "Příjezd na místo realizace", "Rodinný dům – fotovoltaika na klíč", (1.15, 0.35, 0.55), (1.0, 0.55, 0.5)),
    (lambda: cover(A("hromosvod.webp")), 4.2,
     "Příprava a zajištění pracoviště", "Bezpečná práce ve výškách – vlastní plošina", (1.0, 0.6, 0.5), (1.14, 0.7, 0.45)),
    (lambda: cover(A("petan-s-vrtackou-a-panelem.jpg")), 5.2,
     "Montáž panelů na střechu", "Panely Jinko · Longi · JA Solar", (1.0, 0.5, 0.5), (1.18, 0.55, 0.42)),
    (lambda: cover(A("2023_09_2.png")), 4.2,
     "Precizní uchycení každého panelu", "Záruka na FV panely až 25 let", (1.15, 0.6, 0.5), (1.0, 0.5, 0.5)),
    (lambda: cover(A("elektroinsta.jpg")), 4.6,
     "Zapojení střídače a rozvaděče", "Střídače a baterie GoodWe · Solax · Solinteg · Dyness", (1.0, 0.45, 0.5), (1.15, 0.5, 0.4)),
    (lambda: fit(A("5.jpg")), 4.4,
     "Hotovo – elektrárna vyrábí", "Realizace HELEKTROS na jižní Moravě", (1.0, 0.5, 0.5), (1.07, 0.5, 0.5)),
    (lambda: two_up(A("4.jpg"), A("2025_09_5.jpg")), 4.4,
     "Naše realizace v Jihomoravském kraji", None, (1.07, 0.5, 0.5), (1.0, 0.5, 0.5)),
    (lambda: cover(A("ladik-s-malym-1.jpg")), 5.2,
     "Vlastní elektřina ze slunce", "Spokojení zákazníci po celé jižní Moravě", (1.0, 0.5, 0.5), (1.15, 0.58, 0.42)),
    (lambda: device("solareye/page_1.webp"), 4.6,
     "SolarEye – chytrý displej k FVE", "7\" dotykový displej · 13 stránek · bez povinného předplatného",
     (1.0, 0.5, 0.5), (1.07, 0.5, 0.48)),
    (lambda: device("solareye/page_2.webp"), 4.4,
     "Tok energie v reálném čase", "Výroba, spotřeba, baterie a síť", (1.0, 0.5, 0.5), (1.07, 0.5, 0.48)),
    (lambda: device("solareye/page_4.webp"), 4.4,
     "Spotové ceny elektřiny", "Dnes i zítra, po hodinách nebo 15 minutách", (1.0, 0.5, 0.5), (1.07, 0.5, 0.48)),
    (lambda: device("solareye/page_7.webp"), 4.4,
     "Ovládání střídače z displeje", "Přetoky do sítě, režimy a profily měniče", (1.0, 0.5, 0.5), (1.07, 0.5, 0.48)),
    (lambda: device("solareye/page_5.webp"), 4.4,
     "Úspory v korunách", "Soběstačnost, bilance a ušetřeno za měsíc", (1.0, 0.5, 0.5), (1.07, 0.5, 0.48)),
    (lambda: cover(A("solareye/desk.webp")), 4.6,
     "SolarEye mini", "Bojler podle spotových cen · monitoring FVE v mobilu", (1.0, 0.55, 0.5), (1.15, 0.6, 0.5)),
    ("OUTRO", 6.5, None, None, None, None),
]

# délky záběrů podle mluveného slova (narration/durations.json z narration.py)
VOICE_DELAY = [0.9] + [0.45] * (len(SHOTS) - 2) + [0.9]
_nd = os.path.join(HERE, "narration", "durations.json")
if os.path.exists(_nd):
    import json
    _d = json.load(open(_nd))
    _d = _d + [0.0] * (len(SHOTS) - len(_d))      # chybějící nahrávky = výchozí délka záběru
    SHOTS = [(s[0], max(s[1], VOICE_DELAY[i] + _d[i] + XF + (1.6 if i == len(SHOTS) - 1 else 0.35)), *s[2:])
             for i, s in enumerate(SHOTS)]


def kenburns(src, p, kb0, kb1):
    z0, x0, y0 = kb0
    z1, x1, y1 = kb1
    e = p                # konstantní rychlost = plynulý pohyb bez zpomalování
    z = z0 + (z1 - z0) * e
    cx = x0 + (x1 - x0) * e
    cy = y0 + (y1 - y0) * e
    sw, sh = src.width, src.height
    vw = sw / z          # zoom 1 = celý zdroj (s rezervou), vyšší = detail
    vh = vw * H / W
    left = cx * sw - vw / 2
    top = cy * sh - vh / 2
    left = max(0, min(sw - vw, left))
    top = max(0, min(sh - vh, top))
    sx = vw / W
    return src.transform((W, H), Image.AFFINE, (sx, 0, left, 0, sx, top), resample=Image.BICUBIC)


def caption(frame, t, dur, title, sub, top=False):
    if not title:
        return frame
    a_in = ease((t - 0.35) / 0.6)
    a_out = 1 - ease((t - (dur - 0.75)) / 0.5)
    a = min(a_in, a_out)
    if a <= 0:
        return frame
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # jemný tmavý přechod dole kvůli čitelnosti
    grad = Image.linear_gradient("L").resize((W, 360)).point(lambda v: int(v * 0.55 * a))
    if top:
        ov.paste((0, 0, 0, 255), (0, 0), grad.transpose(Image.FLIP_TOP_BOTTOM))
    else:
        ov.paste((0, 0, 0, 255), (0, H - 360), grad)
    ft, fs = F(FB, 58), F(FR, 34)
    tw = d.textlength(title, font=ft)
    slide = (1 - a_in) * -60
    x, y = 110 + slide, (70 if top else H - 230)
    d.rectangle((x - 30, y - 18, x - 18, y + 74 + (52 if sub else 0)), fill=RED + (int(255 * a),))
    d.rounded_rectangle((x - 6, y - 14, x + tw + 34, y + 78), radius=8, fill=RED + (int(235 * a),))
    d.text((x + 14, y - 2), title, font=ft, fill=(255, 255, 255, int(255 * a)))
    if sub:
        d.text((x + 2, y + 98), sub, font=fs, fill=(255, 255, 255, int(240 * a)))
    return Image.alpha_composite(frame, ov)


def bug(frame, a=1.0):
    if a <= 0:
        return frame
    lg = LOGO_BUG
    if a < 1:
        lg = lg.copy()
        lg.putalpha(lg.getchannel("A").point(lambda v: int(v * a)))
    frame.alpha_composite(lg, (W - lg.width - 60 + LOGO_BUG_PAD, 50 - LOGO_BUG_PAD))
    return frame


def centered(d, y, text, font, fill):
    tw = d.textlength(text, font=font)
    d.text(((W - tw) / 2, y), text, font=font, fill=fill)


BG_INTRO = None
BG_OUTRO = None


def title_card(t, dur, outro):
    global BG_INTRO, BG_OUTRO
    if outro:
        # pozadí závěru: pomalá prolínačka tří fotek, aby obraz nestál
        if BG_OUTRO is None:
            BG_OUTRO = [cover(A(f), 1.18).filter(ImageFilter.GaussianBlur(3))
                        for f in ("lidi.jpg", "petan-s-vrtackou-a-panelem.jpg", "WEB-uvod.jpg")]
        seg = dur / 3
        k = min(2, int(t / seg))
        kb = [((1.0, 0.5, 0.5), (1.15, 0.5, 0.45)), ((1.15, 0.45, 0.5), (1.0, 0.55, 0.5)),
              ((1.0, 0.4, 0.5), (1.15, 0.6, 0.5))]
        def bgf(j):
            pj = (t - j * seg + XF) / (seg + XF)
            return kenburns(BG_OUTRO[j], max(0, min(1, pj)), *kb[j])
        fr = bgf(k)
        if k > 0 and t - k * seg < XF:
            fr = Image.blend(bgf(k - 1), fr, ease((t - k * seg) / XF))
        fr = fr.convert("RGBA")
    else:
        if BG_INTRO is None:
            BG_INTRO = cover(A("WEB-uvod.jpg"), 1.18)
        fr = kenburns(BG_INTRO, t / dur, (1.0, 0.4, 0.5), (1.18, 0.55, 0.45)).convert("RGBA")
    dark = 150 if not outro else 175
    tint = Image.new("RGBA", (W, H), (20, 8, 10, dark))
    fr = Image.alpha_composite(fr, tint)
    d = ImageDraw.Draw(fr)
    a1 = ease((t - 0.2) / 0.9)
    lw = 980
    lg = logo(lw)
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * a1)))
    ly = 300 if not outro else 230
    fr.alpha_composite(lg, ((W - lw) // 2, int(ly + (1 - a1) * 30)))
    # červená linka
    a2 = ease((t - 0.8) / 0.7)
    lw2 = int(520 * a2)
    d.rectangle(((W - lw2) // 2, ly + 250, (W + lw2) // 2, ly + 258), fill=RED)
    a3 = ease((t - 1.2) / 0.8)
    wa = lambda al: (255, 255, 255, int(255 * al))
    if not outro:
        centered(d, ly + 290, "Montáž fotovoltaické elektrárny na rodinný dům", F(FB, 52), wa(a3))
        centered(d, ly + 370, "Fotovoltaika na klíč · jižní Morava · přes 10 let zkušeností", F(FR, 36), wa(ease((t - 1.6) / 0.8)))
    else:
        centered(d, ly + 285, "Fotovoltaika na klíč", F(FB, 60), wa(a3))
        a4 = ease((t - 1.7) / 0.8)
        centered(d, ly + 385, "Poradna  +420 775 862 872", F(FB, 44), wa(a4))
        centered(d, ly + 450, "helektros.cz", F(FB, 44), (255, 90, 90, int(255 * a4)))
        centered(d, ly + 530, "Ivaň 64, Jihomoravský kraj  ·  Realizace · Servis FVE · Pronájem plošiny",
                 F(FR, 30), wa(ease((t - 2.2) / 0.8)))
    return fr


# ------------------------------------------------------------------ render
_cache = {}


def shot_frame(i, t):
    src, dur, title, sub, kb0, kb1 = SHOTS[i]
    if src in ("INTRO", "OUTRO"):
        return title_card(t, dur, src == "OUTRO")
    if i not in _cache:
        _cache.clear() if len(_cache) > 3 else None
        _cache[i] = src()
    fr = kenburns(_cache[i], t / dur, kb0, kb1).convert("RGBA")
    top = src.__code__.co_names[0] in ("fit", "two_up")
    fr = caption(fr, t, dur, title, sub, top=top)
    return fr if top else bug(fr)


STARTS = []
_acc = 0.0
for _s in SHOTS:
    STARTS.append(_acc)
    _acc += _s[1] - XF
TOTAL = _acc + XF


def frame_at(T):
    active = [i for i, s in enumerate(STARTS) if s <= T < s + SHOTS[i][1]]
    if not active:
        active = [len(SHOTS) - 1]
    i = active[-1]
    fr = shot_frame(i, T - STARTS[i])
    if len(active) > 1:
        j = active[0]
        prev = shot_frame(j, T - STARTS[j])
        a = ease((T - STARTS[i]) / XF)
        fr = Image.blend(prev, fr, a)
    # úvodní / závěrečné stmívání
    if T < 0.5:
        fr = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), fr, T / 0.5)
    if T > TOTAL - 0.8:
        fr = Image.blend(fr, Image.new("RGBA", (W, H), (0, 0, 0, 255)), min(1, (T - (TOTAL - 0.8)) / 0.8))
    return fr.convert("RGB")


def _frame_bytes(k):
    return frame_at(k / FPS).tobytes()


def main():
    n = int(TOTAL * FPS)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-profile:v", "high", "-level", "4.2",
         "-maxrate", "9M", "-bufsize", "18M", "-g", "120", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", os.path.join(HERE, OUT)],
        stdin=subprocess.PIPE)
    from multiprocessing import Pool
    with Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:      # snímky se počítají paralelně
        for k, buf in enumerate(pool.imap(_frame_bytes, range(n), chunksize=8)):
            ff.stdin.write(buf)
            if k % 300 == 0:
                print(f"{k}/{n}", flush=True)
    ff.stdin.close()
    ff.wait()
    print("hotovo:", OUT, f"{TOTAL:.1f}s")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--frames":
        for ts in sys.argv[2:]:
            frame_at(float(ts)).save(f"prev_{ts}.png")
    else:
        main()
