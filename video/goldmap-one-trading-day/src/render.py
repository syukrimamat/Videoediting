"""GOLDMAP EA — ONE TRADING DAY. Frame renderer (numpy + OpenCV + Pillow).
Usage:
  python3 render.py frame <t> <out.png>          # preview one frame
  python3 render.py chunk <f0> <f1> <out.mp4>    # render frames [f0,f1) to a video chunk
"""
import os
import sys
import json
import math
import subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from cues import *

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT_DIR = os.path.join(ROOT, 'assets', 'fonts')
BUILD = os.path.join(ROOT, 'build')
LOGO_PATH = os.path.join(ROOT, '..', '..', 'assets', 'brand', 'goldmap-ea-logo.png')
PANTHER_PATH = os.path.join(ROOT, 'assets', 'panther.png')  # optional licensed asset

# LAYOUT=push (default): camera pushes in on the MT5 Profit row.
# LAYOUT=full: the whole phone screen stays visible (status-bar clock included).
FULL = os.environ.get('LAYOUT', 'push') == 'full'

ANTON = os.path.join(FONT_DIR, 'Anton-Regular.ttf')
BEBAS = os.path.join(FONT_DIR, 'BebasNeue-Regular.ttf')
INTER_SB = os.path.join(FONT_DIR, 'Inter-SemiBold.otf')
INTER_M = os.path.join(FONT_DIR, 'Inter-Medium.otf')


def hexc(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


NAVY = hexc('091F58')
EBLUE = hexc('007BFF')
RED = hexc('E52F35')
BLACK = hexc('05070D')
SILVER = hexc('C9CED6')
WHITE = np.array([1, 1, 1], np.float32)
GREEN = hexc('2BE38A')

# ------------------------------------------------------------------ easing


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= a)


def eo3(x):
    return 1 - (1 - x) ** 3


def eo5(x):
    return 1 - (1 - x) ** 5


def eio(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eob(x, s=1.6):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def lerp(a, b, x):
    return a + (b - a) * x


def window(t, a, b, fin=0.25, fout=0.25):
    """1 inside [a,b] with fades"""
    return min(prog(t, a, a + fin), 1 - prog(t, b - fout, b)) if fin or fout else float(a <= t < b)


# ------------------------------------------------------------------ compositing
def blend(dst, rgb, alpha, x, y):
    """alpha-blend sprite rgb (h,w,3) with alpha (h,w) at integer x,y onto dst"""
    x, y = int(round(x)), int(round(y))
    h, w = alpha.shape
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    a = alpha[y0 - y:y1 - y, x0 - x:x1 - x, None]
    s = rgb[y0 - y:y1 - y, x0 - x:x1 - x] if rgb.ndim == 3 else rgb
    d = dst[y0:y1, x0:x1]
    d *= (1 - a)
    d += s * a


def add(dst, rgb, x=0, y=0, k=1.0):
    x, y = int(round(x)), int(round(y))
    h, w = rgb.shape[:2]
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    dst[y0:y1, x0:x1] += rgb[y0 - y:y1 - y, x0 - x:x1 - x] * k


def screen(dst, rgb, k=1.0):
    np.subtract(1, (1 - dst) * (1 - np.clip(rgb * k, 0, 1)), out=dst)


# ------------------------------------------------------------------ text
_font_cache = {}


def font(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


_text_cache = {}


def text_mask(txt, fpath, size, tracking=0.0):
    """Return float alpha mask (h,w) for text, with letter tracking in em."""
    key = (txt, fpath, size, tracking)
    if key in _text_cache:
        return _text_cache[key]
    f = font(fpath, size)
    asc, desc = f.getmetrics()
    pad = int(size * 0.25)
    widths = [f.getlength(c) for c in txt]
    total = sum(widths) + tracking * size * (len(txt) - 1)
    img = Image.new('L', (int(total) + 2 * pad, asc + desc + 2 * pad), 0)
    d = ImageDraw.Draw(img)
    x = pad
    if tracking == 0:
        d.text((pad, pad), txt, font=f, fill=255)
    else:
        for c, wdt in zip(txt, widths):
            d.text((x, pad), c, font=f, fill=255)
            x += wdt + tracking * size
    m = np.asarray(img, np.float32) / 255
    # trim vertical empty rows but keep pad
    rows = np.where(m.max(1) > 0)[0]
    cols = np.where(m.max(0) > 0)[0]
    if len(rows):
        m = m[max(rows[0] - pad // 2, 0):rows[-1] + pad // 2 + 1, max(cols[0] - pad // 2, 0):cols[-1] + pad // 2 + 1]
    _text_cache[key] = m
    return m


def fill_for(mask, fill):
    h, w = mask.shape
    if isinstance(fill, str) and fill == 'metal':
        yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        g = np.interp(yy, [0, 0.42, 0.5, 0.78, 1.0], [1.0, 0.93, 0.80, 0.90, 1.0]).astype(np.float32)
        tint = np.array([0.97, 0.98, 1.0], np.float32)
        return np.repeat(g[:, :, None], 3, 2) * tint * np.ones((h, w, 1), np.float32)
    return np.broadcast_to(np.asarray(fill, np.float32), (h, w, 3))


def draw_text(dst, txt, fpath, size, fill, cx=None, cy=None, x=None, y=None, alpha=1.0, scale=1.0,
              tracking=0.0, glow=None, glow_k=0.6, glow_r=18, blur=0.0, dy=0, maxw=None, anchor='c'):
    """Draw text centered at (cx, cy) or with left/top at (x,y). Returns (w,h) drawn."""
    if alpha <= 0.003:
        return 0, 0
    m = text_mask(txt, fpath, size, tracking)
    if maxw and m.shape[1] > maxw:
        s2 = maxw / m.shape[1]
        size2 = int(size * s2)
        m = text_mask(txt, fpath, size2, tracking)
    if scale != 1.0:
        m = cv2.resize(m, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR if scale > 1 else cv2.INTER_AREA)
    if blur > 0.3:
        k = int(blur * 3) * 2 + 1
        m = cv2.GaussianBlur(m, (k, k), blur)
    h, w = m.shape
    if cx is not None:
        if anchor == 'c':
            x = int(round(cx - w / 2))
        elif anchor == 'r':
            x = int(round(cx - w))
        else:
            x = int(round(cx))
    if cy is not None:
        y = int(round(cy - h / 2))
    x = int(round(x))
    y = int(round(y + dy))
    if glow is not None:
        pad = glow_r * 3
        gm = cv2.copyMakeBorder(m, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
        k = glow_r * 2 * 2 + 1
        gm = cv2.GaussianBlur(gm, (k, k), glow_r)
        add(dst, gm[:, :, None] * np.asarray(glow, np.float32) * (glow_k * alpha), x - pad, y - pad)
    blend(dst, fill_for(m, fill), m * alpha, x, y)
    return w, h


def num_fmt(v, plus=True):
    s = f"{v:,.2f}"
    return ('+' if plus else '') + s


_digit_w = {}


def draw_number(dst, s, fpath, size, fill, right, cy, alpha=1.0, glow=None, glow_k=0.5, scale=1.0):
    """Fixed-advance digits so a rolling counter never jitters. Right-aligned at `right`."""
    if alpha <= 0.003:
        return 0
    key = (fpath, size)
    if key not in _digit_w:
        f = font(fpath, size)
        _digit_w[key] = max(f.getlength(str(d)) for d in range(10))
    dw = _digit_w[key] * scale
    f = font(fpath, size)
    x = right
    for c in reversed(s):
        adv = dw if c.isdigit() else f.getlength(c) * scale
        m = text_mask(c, fpath, size)
        if scale != 1:
            m = cv2.resize(m, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        h, w = m.shape
        xx = int(round(x - adv / 2 - w / 2))
        yy = int(round(cy - h / 2))
        if c in ',.':
            yy = int(round(cy - h / 2 + size * scale * 0.30))
        if glow is not None:
            r = 16
            gm = cv2.copyMakeBorder(m, 48, 48, 48, 48, cv2.BORDER_CONSTANT, value=0)
            gm = cv2.GaussianBlur(gm, (65, 65), r)
            add(dst, gm[:, :, None] * np.asarray(glow, np.float32) * (glow_k * alpha), xx - 48, yy - 48)
        blend(dst, fill_for(m, fill), m * alpha, xx, yy)
        x -= adv
    return right - x


def number_width(s, fpath, size, scale=1.0):
    f = font(fpath, size)
    key = (fpath, size)
    if key not in _digit_w:
        _digit_w[key] = max(f.getlength(str(d)) for d in range(10))
    return sum(_digit_w[key] * scale if c.isdigit() else f.getlength(c) * scale for c in s)


# ------------------------------------------------------------------ shapes
def rrect_mask(w, h, r, ss=2):
    img = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(img).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=255)
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255


def rrect_outline(w, h, r, th, ss=2):
    img = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(img).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, outline=255, width=th * ss)
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255


def radial(w, h, cx, cy, rx, ry, power=2.0):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    return np.clip(1 - d, 0, 1) ** power


def gblur(img, sigma):
    k = int(sigma * 3) * 2 + 1
    return cv2.GaussianBlur(img, (k, k), sigma)


# ------------------------------------------------------------------ background
rng0 = np.random.default_rng(3)


def make_smoke(seed, w=300, h=900):
    r = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32)
    for s, a in ((60, 1.0), (30, 0.6), (14, 0.35), (6, 0.2)):
        n = r.standard_normal((h, w)).astype(np.float32)
        n = cv2.GaussianBlur(n, (0, 0), s, borderType=cv2.BORDER_WRAP if False else cv2.BORDER_REFLECT)
        acc += a * n / (n.std() + 1e-6)
    acc = (acc - acc.min()) / (acc.max() - acc.min())
    return np.clip((acc - 0.45) * 2.2, 0, 1) ** 1.5


SMOKE_A = make_smoke(11)
SMOKE_B = make_smoke(23)

# small half-res grids for glows
QW, QH = W // 4, H // 4
YYq, XXq = np.mgrid[0:QH, 0:QW].astype(np.float32)


def qglow(cx, cy, r, ry=None):
    ry = ry or r
    d = ((XXq - cx / 4) / (r / 4)) ** 2 + ((YYq - cy / 4) / (ry / 4)) ** 2
    return np.exp(-d * 2.2)


PARTS = rng0.random((170, 6)).astype(np.float32)  # x, y, depth, speed, phase, size


def background(t, night=0.0, red=1.0, blue=1.0, dark=0.0, smoke_k=1.0, parts_k=1.0):
    """night: 0 day-ish (slightly lifted navy) -> 1 deep night. dark: 0..1 overall blackout."""
    q = np.zeros((QH, QW, 3), np.float32)
    base_top = lerp(hexc('0B1430'), hexc('03050B'), night)
    base_bot = lerp(hexc('060912'), BLACK, night)
    yy = (YYq / QH)[:, :, None]
    q += base_top * (1 - yy) + base_bot * yy
    # drifting light pools
    rx = 540 + 260 * math.sin(t * 0.35)
    q += qglow(rx, 420 + 80 * math.sin(t * 0.21), 820, 620)[:, :, None] * RED * (0.20 * red)
    q += qglow(1080 - rx * 0.6, 1500 + 100 * math.cos(t * 0.27), 900, 700)[:, :, None] * EBLUE * (0.13 * blue * (0.6 + 0.6 * night))
    q += qglow(540, 980, 700, 900)[:, :, None] * NAVY * 0.55
    # smoke
    off_a = int(t * 9) % (SMOKE_A.shape[0] - QH)
    off_b = int(t * 5 + 200) % (SMOKE_B.shape[0] - QH)
    sa = cv2.resize(SMOKE_A[off_a:off_a + QH, :], (QW, QH))
    sb = cv2.resize(SMOKE_B[off_b:off_b + QH, :], (QW, QH))
    q += sa[:, :, None] * (RED * 0.10 + SILVER * 0.03) * smoke_k
    q += sb[:, :, None] * (EBLUE * 0.06 + SILVER * 0.035) * smoke_k
    frame = cv2.resize(q, (W, H), interpolation=cv2.INTER_CUBIC)
    # particles
    if parts_k > 0:
        layer = np.zeros((H, W, 3), np.float32)
        for (px, py, pz, sp, ph, sz) in PARTS.tolist():
            depth = 0.3 + 0.7 * pz
            x = (px * W + 30 * math.sin(t * 0.7 + ph * 6)) % W
            y = (py * H - t * (25 + 70 * sp) * depth) % H
            tw = 0.5 + 0.5 * math.sin(t * (1.5 + 3 * sp) + ph * 10)
            b = (0.25 + 0.75 * tw) * depth * parts_k
            col = RED if ph < 0.55 else (SILVER if ph < 0.85 else EBLUE)
            r = 1 + int(sz * 2.2 * depth)
            cv2.circle(layer, (int(x), int(y)), r, tuple(float(c) * b for c in col), -1, cv2.LINE_AA)
        glow = cv2.resize(cv2.GaussianBlur(cv2.resize(layer, (QW, QH), interpolation=cv2.INTER_AREA), (0, 0), 2.2), (W, H))
        frame += layer * 0.9 + glow * 5.0
    # vignette
    frame *= VIGNETTE
    if dark > 0:
        frame *= (1 - dark)
    return frame


VIGNETTE = (0.35 + 0.65 * cv2.resize(radial(QW, QH, QW / 2, QH * 0.48, QW * 0.95, QH * 0.75, 0.8), (W, H)))[:, :, None]


# ------------------------------------------------------------------ lightning
def bolt_points(seed, p0, p1, depth=7, rough=0.28):
    r = np.random.default_rng(seed)
    pts = [np.array(p0, float), np.array(p1, float)]
    disp = rough * np.linalg.norm(np.subtract(p1, p0))
    for _ in range(depth):
        new = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            m = (a + b) / 2
            d = b - a
            n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-6)
            m = m + n * r.uniform(-disp, disp)
            new += [m, b]
        pts = new
        disp *= 0.55
    return np.array(pts, np.int32)


_bolt_cache = {}


def bolt_layer(seed, p0, p1, branches=3, th=3):
    key = (seed, p0, p1)
    if key in _bolt_cache:
        return _bolt_cache[key]
    core = np.zeros((H, W), np.float32)
    pts = bolt_points(seed, p0, p1)
    cv2.polylines(core, [pts], False, 1.0, th, cv2.LINE_AA)
    r = np.random.default_rng(seed + 1)
    for b in range(branches):
        i = r.integers(len(pts) // 5, len(pts) * 3 // 4)
        a = pts[i]
        end = (int(a[0] + r.uniform(-260, 260)), int(a[1] + r.uniform(120, 380)))
        bp_ = bolt_points(seed + 10 + b, tuple(a), end, depth=6)
        cv2.polylines(core, [bp_], False, 0.6, max(th - 1, 1), cv2.LINE_AA)
    glow_small = cv2.GaussianBlur(cv2.resize(core, (QW, QH), interpolation=cv2.INTER_AREA), (0, 0), 3)
    glow = cv2.resize(glow_small, (W, H))
    lay = core[:, :, None] * hexc('FFE3E3') + glow[:, :, None] * RED * 9.0
    _bolt_cache[key] = lay
    return lay


def lightning(dst, t, t0, seed, p0, p1, k=1.0, dur=0.32):
    if not (t0 <= t < t0 + dur):
        return
    p = (t - t0) / dur
    flick = [1.0, 0.25, 0.9, 0.5, 0.15, 0.05]
    a = flick[min(int(p * len(flick)), len(flick) - 1)] * (1 - p * 0.5) * k
    add(dst, bolt_layer(seed, p0, p1), 0, 0, a)
    # sky flash
    dst += cv2.resize(qglow(p0[0], p0[1] + 300, 1200, 900), (W, H))[:, :, None] * RED * (0.18 * a)


# ------------------------------------------------------------------ panther (eyes motif)
def _smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def make_eye(side=1, w=184, h=84, ss=4, seed=1):
    """Photographic-style big-cat eye, built procedurally.
    side=+1: inner corner (tear duct) on the left of the sprite; -1 mirrors the shape.
    Catchlights are not mirrored, so both eyes read as lit by the same light.
    Returns straight RGB, alpha, emissive (for bloom)."""
    r_ = np.random.default_rng(seed)
    W2, H2 = w * ss, h * ss
    pad = 40 * ss
    cw, ch = W2 + 2 * pad, H2 + 2 * pad
    cy = pad + H2 * 0.5
    xs = np.linspace(-1, 1, 600)
    xe = xs * side                                   # shape coordinate: inner corner at xe=-1
    dip = 0.24 * H2 * ((1 - xe) / 2) ** 3            # tear duct dips down/in
    lift = -0.07 * H2 * ((1 + xe) / 2) ** 2          # outer corner lifts
    top = cy - (H2 / 2) * 0.88 * (1 - xe ** 2) ** 0.6 * (1 + 0.14 * xe) + dip + lift
    bot = cy + (H2 / 2) * 0.60 * (1 - xe ** 2) ** 0.85 + dip * 0.55 + lift
    px = pad + (xs + 1) / 2 * W2
    poly = np.array(list(zip(px, top)) + list(zip(px[::-1], bot[::-1])), np.int32)
    m = np.zeros((ch, cw), np.float32)
    cv2.fillPoly(m, [poly], 1.0, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), 0.8 * ss)
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    # iris fills the opening (big cats show almost no sclera)
    icx, icy = pad + W2 * (0.5 + 0.03 * side), cy + 0.05 * H2
    R = 0.40 * W2
    dx, dy = xx - icx, yy - icy
    r = np.sqrt(dx ** 2 + dy ** 2) / R
    th = np.arctan2(dy, dx)
    # iris fibres: noise in polar space, smeared along the radius
    NA, NR = 1440, 160
    pol = r_.random((NR, NA)).astype(np.float32)
    pol = cv2.GaussianBlur(pol, (0, 0), sigmaX=1.2, sigmaY=9, borderType=cv2.BORDER_WRAP if False else cv2.BORDER_REFLECT)
    pol = (pol - pol.mean()) / (pol.std() + 1e-6)
    crypt = cv2.GaussianBlur(r_.random((NR, NA)).astype(np.float32), (0, 0), 6)
    crypt = (crypt - crypt.mean()) / (crypt.std() + 1e-6)
    mx = ((th + np.pi) / (2 * np.pi) * (NA - 1)).astype(np.float32)
    my = (np.clip(r, 0, 1) * (NR - 1)).astype(np.float32)
    fib = cv2.remap(pol, mx, my, cv2.INTER_LINEAR)
    cr = cv2.remap(crypt, mx, my, cv2.INTER_LINEAR)
    # dilated, slightly tall round pupil (panthers have round pupils)
    rp_shape = np.sqrt((dx / 0.92) ** 2 + (dy / 1.08) ** 2) / R
    rp = 0.33
    tt = np.clip((r - rp) / (1 - rp), 0, 1)
    stops = [0.0, 0.07, 0.24, 0.60, 0.86, 1.0]
    cols = [hexc('FFB060'), hexc('FF5A2C'), hexc('EE2A2C'), hexc('C0121C'), hexc('5E070E'), hexc('200304')]
    col = np.zeros((ch, cw, 3), np.float32)
    for c in range(3):
        col[..., c] = np.interp(tt, stops, [k[c] for k in cols])
    bright = 1 + 0.22 * fib + 0.12 * cr
    collar = np.exp(-((tt - 0.16 - 0.025 * cr) / 0.035) ** 2) * 0.35   # jagged collarette ring
    col *= (bright + collar)[..., None]
    limbal = _smooth(0.82, 1.02, r)                     # dark limbal ring
    col *= (1 - 0.75 * limbal)[..., None]
    col[r > 1.02] = hexc('1C0405')
    pm = _smooth(rp + 0.015, rp - 0.02, rp_shape)
    col *= (1 - 0.97 * pm)[..., None]
    col += pm[..., None] * hexc('2A0306') * 0.6           # faint tapetum glow in the pupil
    emiss = col.copy()
    # upper-lid occlusion shadow and lower-lid shade
    top_line = np.interp(xx[0], px, top)[None, :]
    bot_line = np.interp(xx[0], px, bot)[None, :]
    d_top = np.maximum(yy - top_line, 0)
    d_bot = np.maximum(bot_line - yy, 0)
    shade = (1 - 0.72 * np.exp(-d_top / (0.26 * H2))) * (1 - 0.35 * np.exp(-d_bot / (0.10 * H2)))
    col *= shade[..., None]
    emiss *= shade[..., None]
    # lid rim
    er = cv2.erode(m, np.ones((int(3 * ss), int(3 * ss)), np.uint8))
    rim = np.clip(m - er, 0, 1)
    col *= (1 - 0.85 * rim)[..., None]
    # catchlights (same position in both eyes)
    cl = np.zeros((ch, cw), np.float32)
    lx, ly = icx - 0.20 * R, icy - 0.26 * R
    cv2.ellipse(cl, (int(lx), int(ly)), (int(0.085 * R), int(0.062 * R)), -25, 0, 360, 1.0, -1, cv2.LINE_AA)
    cv2.circle(cl, (int(icx + 0.22 * R), int(icy + 0.16 * R)), int(0.028 * R), 0.45, -1, cv2.LINE_AA)
    cl = cv2.GaussianBlur(cl, (0, 0), 0.7 * ss)
    soft = np.exp(-(((xx - (icx - 0.3 * R)) / (0.35 * R)) ** 2 + ((yy - (icy - 0.35 * R)) / (0.18 * R)) ** 2)) * 0.10
    wet = np.exp(-(d_bot / (0.04 * H2))) * 0.10
    col = col + (cl * 0.95 + soft + wet)[..., None] * m[..., None]
    out = (cw // ss, ch // ss)
    rgb = cv2.resize(col, out, interpolation=cv2.INTER_AREA)
    a = cv2.resize(m, out, interpolation=cv2.INTER_AREA)
    em = cv2.resize(emiss * m[..., None], out, interpolation=cv2.INTER_AREA)
    return np.clip(rgb, 0, 1.5), a, em


def make_bloom(em, pad=110):
    e = cv2.copyMakeBorder(em, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    lum = e.max(2)
    b1 = cv2.GaussianBlur(lum, (0, 0), 6)
    b2 = cv2.GaussianBlur(lum, (0, 0), 22)
    b3 = cv2.GaussianBlur(lum, (0, 0), 55)
    return (b1[..., None] * hexc('FF5A3A') * 1.1 + b2[..., None] * RED * 2.0 + b3[..., None] * hexc('B5121B') * 2.2), pad


def rot_img(img, deg):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR)


EYES = []
for side, deg, seed in ((-1, -7, 4), (1, 7, 9)):   # viewer-left eye has its tear duct on the right
    rgb, a, em = make_eye(side=side, seed=seed)
    rgb, a, em = rot_img(rgb, deg), rot_img(a, deg), rot_img(em, deg)
    bloom, bpad = make_bloom(em)
    EYES.append((rgb, a, bloom, bpad))


def make_face(w=1080, h=760, sep=330, seed=5):
    """Dark fur mass around the eyes: streaky fur flowing out from the muzzle, lit only by the eyes' red
    bounce and a faint blue rim. Very low key so it reads as a presence in the dark."""
    r_ = np.random.default_rng(seed)
    cx, cy = w / 2, h * 0.42
    noise = r_.standard_normal((h, w)).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = np.arctan2(yy - (cy + 210), xx - cx)          # fur grows away from the muzzle
    bins = 12
    acc = np.zeros((h, w), np.float32)
    wsum = np.zeros((h, w), np.float32)
    for b in range(bins):
        a0 = -np.pi + (b + 0.5) * 2 * np.pi / bins
        k = np.zeros((15, 15), np.float32)
        cv2.line(k, (int(7 - 6 * np.cos(a0)), int(7 - 6 * np.sin(a0))),
                 (int(7 + 6 * np.cos(a0)), int(7 + 6 * np.sin(a0))), 1.0, 1)
        k /= k.sum()
        sm = cv2.filter2D(noise, -1, k)
        d = np.angle(np.exp(1j * (ang - a0)))
        wgt = np.exp(-(d / (np.pi / bins)) ** 2)
        acc += sm * wgt
        wsum += wgt
    fur = acc / (wsum + 1e-6)
    fur = (fur - fur.min()) / (fur.max() - fur.min())
    fur = cv2.GaussianBlur(np.clip((fur - 0.42) * 2.0, 0, 1), (0, 0), 0.8)
    # head mass: soft oval + brow ridges, fades out
    head = np.exp(-(((xx - cx) / (w * 0.42)) ** 2 + ((yy - cy - 40) / (h * 0.46)) ** 2) * 1.6)
    # lighting: red bounce under/around each eye, rim light on the brow
    light = np.zeros((h, w), np.float32)
    for s in (-1, 1):
        ex = cx + s * sep / 2
        light += np.exp(-(((xx - ex) / 150) ** 2 + ((yy - cy - 40) / 95) ** 2)) * 1.0
        light += np.exp(-(((xx - ex) / 180) ** 2 + ((yy - cy + 60) / 45) ** 2)) * 0.55   # brow
    light += np.exp(-(((xx - cx) / 60) ** 2 + ((yy - cy - 10) / 160) ** 2)) * 0.35      # nose bridge
    blue = np.exp(-(((np.abs(xx - cx) - 360) / 90) ** 2 + ((yy - cy + 80) / 230) ** 2)) * 0.6
    light *= head
    rgb = (fur * light)[..., None] * hexc('C2262B') * 0.22 + (fur * blue * head)[..., None] * EBLUE * 0.12 \
        + (fur * head)[..., None] * hexc('3A3F4A') * 0.035
    return rgb.astype(np.float32), head.astype(np.float32)


FACE_RGB, FACE_A = make_face()

PANTHER = None
if os.path.exists(PANTHER_PATH):
    PANTHER = cv2.imread(PANTHER_PATH, cv2.IMREAD_UNCHANGED)


def lid(a, o):
    """Close the eye from the top: o=1 open, 0 closed (soft lid edge)."""
    if o >= 0.999:
        return a
    h = a.shape[0]
    rows = np.where(a.max(1) > 0.02)[0]
    if not len(rows):
        return a
    y0, y1 = rows[0], rows[-1]
    cut = lerp(y1, y0, o)
    yy = np.arange(h, dtype=np.float32)
    return a * np.clip((yy - cut) / 3.0, 0, 1)[:, None]


def panther(dst, t, cy, open_t, alpha=1.0, scale=1.0, sep=330, blinks=()):
    """The brand's panther in the dark: a lit fur mass and two realistic glowing eyes.
    If assets/panther.png (a licensed, transparent image) exists it is composited instead of the fur mass."""
    if alpha <= 0.003:
        return
    op = eo3(prog(t, open_t, open_t + 0.55))
    for b in blinks:
        if b <= t < b + 0.22:
            p = (t - b) / 0.22
            op *= abs(1 - 2 * p) ** 0.7
    drift_x = 5 * math.sin(t * 0.6)
    drift_y = 3 * math.sin(t * 0.43 + 1)
    cx0 = W / 2 + drift_x
    cy0 = cy + drift_y
    if PANTHER is not None:
        ph = PANTHER
        s = 1000 / ph.shape[1] * scale
        img = cv2.resize(ph, None, fx=s, fy=s, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        blend(dst, img[:, :, 2::-1], img[:, :, 3] * alpha * 0.9, int(cx0 - img.shape[1] / 2), int(cy0 - img.shape[0] * 0.42))
    else:
        fs = scale * sep / 330
        frgb = cv2.resize(FACE_RGB, None, fx=fs, fy=fs)
        fa = cv2.resize(FACE_A, None, fx=fs, fy=fs)
        fx_, fy_ = int(cx0 - frgb.shape[1] / 2), int(cy0 - frgb.shape[0] * 0.42)
        lit = alpha * (0.35 + 0.65 * op)
        blend(dst, np.zeros_like(frgb), fa * 0.7 * alpha, fx_, fy_)     # head occludes the smoke
        add(dst, frgb, fx_, fy_, lit)
    if op <= 0.01:
        return
    pulse = 0.92 + 0.08 * math.sin(t * 2.1)
    for i, (rgb, a, bloom, bpad) in enumerate(EYES):
        s = scale
        rgb2 = cv2.resize(rgb, None, fx=s, fy=s)
        a2 = lid(cv2.resize(a, None, fx=s, fy=s), op)
        b2 = cv2.resize(bloom, None, fx=s, fy=s)
        h, w = a2.shape
        ex = cx0 + (i * 2 - 1) * sep / 2 * scale
        x, y = int(ex - w / 2), int(cy0 - h / 2)
        add(dst, b2, int(ex - b2.shape[1] / 2), int(cy0 - b2.shape[0] / 2), alpha * pulse * op)
        blend(dst, rgb2, a2 * alpha, x, y)


# ------------------------------------------------------------------ logo
_logo = cv2.imread(LOGO_PATH, cv2.IMREAD_UNCHANGED)
LOGO_RGB = _logo[:, :, 2::-1].astype(np.float32) / 255
LOGO_A = _logo[:, :, 3].astype(np.float32) / 255


def draw_logo(dst, cx, cy, width, alpha=1.0, sheen=None):
    s = width / LOGO_A.shape[1]
    interp = cv2.INTER_AREA
    rgb = cv2.resize(LOGO_RGB, None, fx=s, fy=s, interpolation=interp)
    a = cv2.resize(LOGO_A, None, fx=s, fy=s, interpolation=interp)
    h, w = a.shape
    x, y = int(cx - w / 2), int(cy - h / 2)
    blend(dst, rgb, a * alpha, x, y)
    if sheen is not None and 0 < sheen < 1:
        xx = np.arange(w)[None, :] + np.arange(h)[:, None] * 0.5
        c = lerp(-200, w + 200, sheen)
        band = np.exp(-((xx - c) / 40) ** 2) * a * alpha * 0.55
        add(dst, band[:, :, None] * np.ones(3, np.float32), x, y)
    return w, h


# ------------------------------------------------------------------ phone mockup
SCR_W, SCR_H = 904, 1966
BZ = 30  # bezel
PH_W, PH_H = SCR_W + 2 * BZ, SCR_H + 2 * BZ
SCR_R = 118
PH_R = SCR_R + BZ
ANCHOR = (PH_W / 2, BZ + 1566)  # MT5 "Profit" row centre (world coords)


def build_phone_template():
    body = rrect_mask(PH_W, PH_H, PH_R)
    inner = np.zeros_like(body)
    inner[BZ:BZ + SCR_H, BZ:BZ + SCR_W] = rrect_mask(SCR_W, SCR_H, SCR_R)
    rim = rrect_outline(PH_W, PH_H, PH_R, 7)
    rim2 = np.zeros_like(body)
    rim2[3:-3, 3:-3] = rrect_outline(PH_W - 6, PH_H - 6, PH_R - 3, 2)
    # titanium frame colour: dark graphite with brushed vertical gradient
    yy = np.linspace(0, 1, PH_H, dtype=np.float32)[:, None, None]
    xx = np.linspace(0, 1, PH_W, dtype=np.float32)[None, :, None]
    frame_col = hexc('15171C') * (0.8 + 0.4 * np.abs(np.sin(xx * 3.1))) * np.ones((PH_H, PH_W, 1), np.float32)
    rim_col = lerp(hexc('6B707A'), hexc('C7CCD4'), 0.5 + 0.5 * np.cos(yy * 6.28 + xx * 2))
    rgb = frame_col * body[..., None]
    rgb = rgb * (1 - rim[..., None]) + rim_col * rim[..., None]
    rgb += rim2[..., None] * 0.25
    # glass reflection mask (static)
    glare = np.clip(1 - np.abs((xx[..., 0] * PH_W * 0.9 + yy[..., 0] * PH_H * 0.35) - 650) / 380, 0, 1) ** 2 * 0.07
    return rgb.astype(np.float32), body.astype(np.float32), inner.astype(np.float32), glare.astype(np.float32)


PH_RGB, PH_A, PH_SCR, PH_GLARE = build_phone_template()
TRACK = json.load(open(os.path.join(BUILD, 'track.json')))
_frame_cache = {}


def src_frame(rec, idx):
    key = (rec, idx)
    if key not in _frame_cache:
        if len(_frame_cache) > 40:
            _frame_cache.clear()
        p = os.path.join(BUILD, 'frames', f'r{rec}_{idx:04d}.jpg')
        _frame_cache[key] = cv2.imread(p)[:, :, ::-1].astype(np.float32) / 255
    return _frame_cache[key]


HL_OUT = rrect_outline(SCR_W - 24, 64, 20, 5)
HL_GLOW = cv2.GaussianBlur(cv2.copyMakeBorder(HL_OUT, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=0), (0, 0), 12)


CLK_X, CLK_Y, CLK_W, CLK_H = BZ + 56, BZ + 34, 140, 74   # status-bar clock (world coords)
CLK_OUT = rrect_outline(CLK_W, CLK_H, 22, 4)
CLK_GLOW = cv2.GaussianBlur(cv2.copyMakeBorder(CLK_OUT, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=0), (0, 0), 10)


def phone_canvas(rec, idx, hl=0.0, dim=0.0, hlc=0.0):
    """Phone RGB (premultiplied) + alpha in world coordinates with the original recording on screen.
    hl: highlight strength for the tracked MT5 Profit row."""
    scr = src_frame(rec, idx)
    rgb = PH_RGB.copy()
    a = PH_SCR[..., None]
    rgb[BZ:BZ + SCR_H, BZ:BZ + SCR_W] = rgb[BZ:BZ + SCR_H, BZ:BZ + SCR_W] * (1 - a[BZ:BZ + SCR_H, BZ:BZ + SCR_W]) + \
        scr * (1 - dim) * a[BZ:BZ + SCR_H, BZ:BZ + SCR_W]
    if hl > 0:
        lab = TRACK.get(f'{rec}_{idx}')
        if lab is not None:
            y = BZ + (lab - 1553) + 1534
            x = BZ + 12
            h, w = HL_OUT.shape
            g = HL_GLOW
            region = rgb[y - 40:y - 40 + g.shape[0], x - 40:x - 40 + g.shape[1]]
            region += g[..., None] * RED * (1.4 * hl)
            reg2 = rgb[y:y + h, x:x + w]
            reg2 *= (1 - HL_OUT[..., None] * hl)
            reg2 += HL_OUT[..., None] * RED * hl
    if hlc > 0:
        g = CLK_GLOW
        rgb[CLK_Y - 40:CLK_Y - 40 + g.shape[0], CLK_X - 40:CLK_X - 40 + g.shape[1]] += g[..., None] * RED * (1.3 * hlc)
        reg = rgb[CLK_Y:CLK_Y + CLK_H, CLK_X:CLK_X + CLK_W]
        reg *= (1 - CLK_OUT[..., None] * hlc)
        reg += CLK_OUT[..., None] * RED * hlc
    rgb += PH_GLARE[..., None] * PH_SCR[..., None]
    return rgb, PH_A


def cam_matrix(s, ax, ay, rotz=0.0, roty=0.0, f=1600.0):
    """world -> output homography. Anchor (MT5 Profit row) lands at (ax, ay)."""
    T0 = np.array([[1, 0, -ANCHOR[0]], [0, 1, -ANCHOR[1]], [0, 0, 1]], np.float64)
    S = np.diag([s, s, 1.0])
    c, si = math.cos(math.radians(rotz)), math.sin(math.radians(rotz))
    Rz = np.array([[c, -si, 0], [si, c, 0], [0, 0, 1]])
    cy_, sy_ = math.cos(math.radians(roty)), math.sin(math.radians(roty))
    P = np.array([[cy_, 0, 0], [0, 1, 0], [-sy_ / f, 0, 1]])
    T1 = np.array([[1, 0, ax], [0, 1, ay], [0, 0, 1]], np.float64)
    return T1 @ P @ Rz @ S @ T0


def draw_phone(dst, rec, idx, s, ax, ay, rotz=0.0, roty=0.0, alpha=1.0, hl=0.0, blur=0.0, rim=1.0, dim=0.0, hlc=0.0):
    if alpha <= 0.003:
        return None
    rgb, a = phone_canvas(rec, idx, hl, dim, hlc)
    M = cam_matrix(s, ax, ay, rotz, roty)
    prem = np.dstack([rgb * a[..., None], a])
    out = cv2.warpPerspective(prem, M, (W, H), flags=cv2.INTER_AREA if s < 0.8 else cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if blur > 0.5:
        out = gblur(out, blur)
    oa = out[..., 3:4] * alpha
    # shadow + rim light
    sm = cv2.resize(out[..., 3], (QW, QH), interpolation=cv2.INTER_AREA)
    shadow = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 10), (W, H))[..., None]
    dst *= (1 - shadow * 0.6 * alpha)
    if rim > 0:
        edge = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 4) - sm * 0.85, (W, H))
        edge = np.clip(edge, 0, 1)[..., None]
        ramp = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
        col = RED * (1 - ramp) * 1.8 + EBLUE * ramp * 1.2
        dst += edge * col * (rim * alpha)
    dst *= (1 - oa)
    dst += out[..., :3] * alpha
    return M


# ------------------------------------------------------------------ HUD pieces
def top_shade(dst, k=0.9, y0=330, y1=700):
    yy = np.arange(H, dtype=np.float32)
    m = np.clip((y1 - yy) / (y1 - y0), 0, 1) ** 1.3 * k
    dst *= (1 - m[:, None, None])


def bottom_shade(dst, k=0.9, y0=1330, y1=1640):
    yy = np.arange(H, dtype=np.float32)
    m = np.clip((yy - y0) / (y1 - y0), 0, 1) ** 1.2 * k
    dst *= (1 - m[:, None, None])


def label(dst, txt, cy, alpha, col=RED, size=44, lines=True, cx=W / 2, tracking=0.16):
    if alpha <= 0:
        return
    w, h = draw_text(dst, txt, BEBAS, size, col, cx=cx, cy=cy, alpha=alpha, tracking=tracking, glow=col, glow_k=0.35, glow_r=10)
    if lines:
        L = int(70 * alpha)
        y = int(cy)
        for sgn in (-1, 1):
            x0 = int(cx + sgn * (w / 2 + 18))
            x1 = int(cx + sgn * (w / 2 + 18 + L))
            cv2.line(dst, (x0, y), (x1, y), tuple(float(c) * alpha for c in col), 2, cv2.LINE_AA)


def slam(t, t0, dur=0.22):
    """returns (alpha, scale, blur) for a hard slam-in"""
    p = prog(t, t0, t0 + dur)
    if p <= 0:
        return 0.0, 1.0, 0.0
    e = eo5(p)
    return min(p * 2.5, 1.0), lerp(1.35, 1.0, e), (1 - e) * 10


def rise(t, t0, dur=0.4, dist=40):
    p = prog(t, t0, t0 + dur)
    e = eo3(p)
    return p, (1 - e) * dist


def flash(dst, t, t0, k=0.35, dur=0.12, col=WHITE):
    p = prog(t, t0, t0 + dur)
    if 0 < p < 1 or (t >= t0 and p == 0):
        dst += np.asarray(col, np.float32) * (k * (1 - p) ** 2)


def shake(t, t0, amp=10, dur=0.4):
    p = prog(t, t0, t0 + dur)
    if p <= 0 or p >= 1:
        return 0, 0
    a = amp * (1 - p) ** 2
    return int(a * math.sin(t * 91)), int(a * math.cos(t * 77))


def fmt_clock(mins):
    mins = int(mins) % (24 * 60)
    h, m = divmod(mins, 60)
    ap = 'AM' if h < 12 else 'PM'
    h12 = h % 12
    h12 = 12 if h12 == 0 else h12
    return f"{h12:02d}:{m:02d}", ap


def draw_clock(dst, mins, cy, size, alpha, col='metal', ap_col=RED, blur_v=0.0, glow=None, scale=1.0, show_ap=True):
    hm, ap = fmt_clock(mins)
    # fixed-width digits: draw with draw_number (right-aligned), centre the whole group
    wn = number_width(hm.replace(':', '0'), ANTON, size, scale) - number_width('0', ANTON, size, scale) + font(ANTON, size).getlength(':') * scale
    wap = font(BEBAS, int(size * 0.42)).getlength(ap) * scale if show_ap else 0
    gap = size * 0.08 * scale
    total = wn + (gap + wap if show_ap else 0)
    left = W / 2 - total / 2
    tmp = dst if blur_v <= 0 else np.zeros_like(dst)
    draw_number(tmp, hm, ANTON, size, col, left + wn, cy, alpha=alpha if blur_v <= 0 else 1.0, glow=glow, glow_k=0.35, scale=scale)
    if blur_v > 0:
        k = int(blur_v) * 2 + 1
        tmp = cv2.blur(tmp, (1, k))
        msk = np.clip(tmp.max(2, keepdims=True) * 1.2, 0, 1)
        dst *= (1 - msk * alpha)
        dst += tmp * alpha
    if show_ap:
        draw_text(dst, ap, BEBAS, int(size * 0.42), ap_col, x=left + wn + gap, cy=cy - size * 0.18 * scale, alpha=alpha,
                  scale=scale, glow=ap_col, glow_k=0.4, glow_r=10)


# ------------------------------------------------------------------ counter panel + graph
PANEL_X, PANEL_Y, PANEL_W, PANEL_H = (60, 1530, 900, 150) if FULL else (60, 1386, 900, 200)
PANEL_MASK = rrect_mask(PANEL_W, PANEL_H, 34)
PANEL_EDGE = rrect_outline(PANEL_W, PANEL_H, 34, 2)
_ramp = np.linspace(0, 1, PANEL_W, dtype=np.float32)[None, :, None]
PANEL_EDGE_COL = (RED * (1 - _ramp) + EBLUE * _ramp * 0.8)

HOURS = [(c[1] - CHECKPOINTS[0][1]) / 60 for c in CHECKPOINTS]
VALS = [c[2] for c in CHECKPOINTS]


def counter_value(t):
    v = 0.0
    for (a, b), val, prev in ((COUNT1, VALS[0], 0.0), (COUNT2, VALS[1], VALS[0]), (COUNT3, VALS[2], VALS[1]), (COUNT4, VALS[3], VALS[2])):
        if t >= a:
            v = lerp(prev, val, eo3(prog(t, a, b)))
    return round(v, 2)


def revealed_points(t):
    return sum(t >= b for (a, b) in (COUNT1, COUNT2, COUNT3, COUNT4))


def draw_graph(dst, t, x0, y0, w, h, alpha):
    n = revealed_points(t)
    draw_text(dst, 'RECORDED CHECKPOINTS', BEBAS, 22, SILVER, x=x0, y=y0 - 6, alpha=alpha * 0.75, tracking=0.12)
    gy0, gy1 = y0 + 34, y0 + h - 30
    pts = [(int(x0 + 10 + (w - 20) * hh / HOURS[-1]), int(gy1 - (gy1 - gy0) * v / VALS[-1])) for hh, v in zip(HOURS, VALS)]
    # baseline
    cv2.line(dst, (x0, gy1 + 10), (x0 + w, gy1 + 10), tuple(float(c) * 0.35 * alpha for c in SILVER), 1, cv2.LINE_AA)
    for i in range(4):
        cv2.line(dst, (pts[i][0], gy1 + 6), (pts[i][0], gy1 + 14), tuple(float(c) * 0.5 * alpha for c in SILVER), 1, cv2.LINE_AA)
    # dashed connectors only between recorded points (no implied path)
    for i in range(1, n):
        p, q = np.array(pts[i - 1], float), np.array(pts[i], float)
        L_ = np.linalg.norm(q - p)
        steps = max(int(L_ / 9), 1)
        for k in range(0, steps, 2):
            a_ = p + (q - p) * k / steps
            b_ = p + (q - p) * min(k + 1, steps) / steps
            cv2.line(dst, tuple(a_.astype(int)), tuple(b_.astype(int)), tuple(float(c) * 0.55 * alpha for c in SILVER), 2, cv2.LINE_AA)
    for i in range(n):
        b = (COUNT1, COUNT2, COUNT3, COUNT4)[i][1]
        pop = eob(prog(t, b, b + 0.3)) if t < b + 0.3 else 1.0
        r = max(int(7 * pop), 1)
        col = GREEN if i == n - 1 else SILVER
        cv2.circle(dst, pts[i], r + 6, tuple(float(c) * 0.25 * alpha for c in col), -1, cv2.LINE_AA)
        cv2.circle(dst, pts[i], r, tuple(float(c) * alpha for c in col), -1, cv2.LINE_AA)


def draw_counter_panel(dst, t, alpha, slide=0.0):
    if alpha <= 0.003:
        return
    y = int(PANEL_Y + slide)
    # glass
    dst_reg = dst[y:y + PANEL_H, PANEL_X:PANEL_X + PANEL_W]
    blurred = cv2.GaussianBlur(dst_reg, (0, 0), 14)
    m = PANEL_MASK[..., None] * alpha
    dst_reg *= (1 - m)
    dst_reg += (blurred * 0.35 + hexc('0A0F1C') * 0.55) * m
    dst_reg += PANEL_EDGE[..., None] * PANEL_EDGE_COL * (0.9 * alpha)
    v = counter_value(t)
    draw_text(dst, 'CLOSED PROFIT · CUMULATIVE', BEBAS, 26, SILVER, x=PANEL_X + 40, y=y + (14 if FULL else 22), alpha=alpha * 0.85, tracking=0.12)
    # pulse on impacts
    pk = 0.0
    for (a, b) in (COUNT1, COUNT2, COUNT3):
        pk = max(pk, 1 - prog(t, b, b + 0.5)) if t >= b else pk
    sc = 1.0 + 0.06 * pk
    right = PANEL_X + 470
    ny = y + (92 if FULL else 122)
    draw_number(dst, num_fmt(v), ANTON, 88 if FULL else 96, 'metal', right, ny, alpha=alpha, glow=GREEN, glow_k=0.25 + 0.6 * pk, scale=sc)
    draw_text(dst, 'USC', BEBAS, 50, RED, x=right + 14, cy=ny + 14, alpha=alpha, tracking=0.05)
    draw_graph(dst, t, PANEL_X + 600, y + (16 if FULL else 26), 270, PANEL_H - 36, alpha)


# ------------------------------------------------------------------ micro disclaimer
def micro(dst, alpha=1.0, txt=None):
    txt = txt or 'Original MT5 screen recordings · Times shown are recording times · Trades dated 3 Dec 2026'
    y0 = 1712 if FULL else 1650
    draw_text(dst, txt, INTER_M, 22, SILVER, cx=W / 2, cy=y0, alpha=0.6 * alpha)
    draw_text(dst, 'USC cent account (100 USC = USD 1) · Past performance does not guarantee future results.', INTER_M, 22,
              SILVER, cx=W / 2, cy=y0 + 32, alpha=0.6 * alpha)


# ================================================================== SCENES
def scene1(t):
    f = background(t, night=0.6, red=0.8, blue=0.5, dark=max(0, 0.6 - t * 1.2), parts_k=min(1, t * 1.5))
    lightning(f, t, 0.15, 5, (180, 0), (330, 760), k=0.35)
    lightning(f, t, HOOK_HITS[2] - 0.02, 9, (870, 0), (700, 900), k=0.9)
    out = prog(t, 3.45, 4.0)
    zoom = 1 + 0.35 * eio(out)
    a_all = 1 - eo3(out)
    panther(f, t, 560, 0.2, alpha=a_all, scale=1.0 + 0.04 * t, blinks=(3.05,))
    lines = [("ONE EA.", 'metal', 820), ("ONE TRADING DAY.", 'metal', 990), ("WHAT'S THE RESULT?", RED, 1160)]
    for (txt, col, y), th in zip(lines, HOOK_HITS):
        a, sc, bl = slam(t, th)
        if a <= 0:
            continue
        sx, sy = shake(t, th, 7, 0.25)
        glow = RED if col is RED else SILVER
        draw_text(f, txt, ANTON, 132, col, cx=W / 2 + sx, cy=lerp(y, 960, 1 - 1 / zoom) + sy,
                  alpha=a * a_all, scale=sc * zoom, blur=bl, glow=glow, glow_k=0.35 if col is RED else 0.18, glow_r=22, maxw=960)
    for th in HOOK_HITS:
        flash(f, t, th, 0.10, 0.12, RED)
    return f


def scene2(t):
    lt = t - S2
    f = background(t, night=0.55, red=0.7, blue=0.9, parts_k=0.8)
    fin = eo3(prog(t, S2, S2 + 0.35))
    out = prog(t, S3 - 0.45, S3)
    a_all = fin * (1 - eo3(out))
    # HUD rings
    cx, cy = W // 2, 900
    hud = np.zeros_like(f)
    rot = lt * 40
    for r, th, k in ((340, 2, 0.5), (300, 1, 0.3), (380, 1, 0.18)):
        cv2.circle(hud, (cx, cy), r, tuple(float(c) * k for c in SILVER), th, cv2.LINE_AA)
    for i in range(60):
        ang = math.radians(i * 6 + rot)
        r0, r1 = (318, 340) if i % 5 == 0 else (328, 340)
        col = RED if i % 15 == 0 else SILVER
        kk = 0.9 if i % 5 == 0 else 0.4
        cv2.line(hud, (int(cx + r0 * math.cos(ang)), int(cy + r0 * math.sin(ang))),
                 (int(cx + r1 * math.cos(ang)), int(cy + r1 * math.sin(ang))), tuple(float(c) * kk for c in col), 2, cv2.LINE_AA)
    # sweeping arc
    a0 = (lt * 220) % 360
    cv2.ellipse(hud, (cx, cy), (360, 360), 0, a0, a0 + 70, tuple(float(c) for c in RED), 4, cv2.LINE_AA)
    add(f, gblur(hud, 6), 0, 0, 1.2 * a_all)
    add(f, hud, 0, 0, a_all)
    # clock spin 12:00 AM -> 12:15 PM
    p = eio(prog(t, *S2_CLOCK))
    mins = lerp(0, CHECKPOINTS[0][1], p)
    speed = abs(eio(min(prog(t + 0.03, *S2_CLOCK), 1)) - p) * 735
    sc = 1 + 0.25 * eio(out)
    draw_clock(f, mins, cy, 210, a_all, blur_v=min(speed * 1.4, 18), glow=SILVER, scale=sc)
    # red scan line
    sy = int(lerp(520, 1300, (lt * 0.9) % 1.0))
    scan = np.zeros((40, W, 3), np.float32)
    scan[:, :] = RED
    m = np.exp(-((np.arange(40) - 20) / 6.0) ** 2)[:, None, None]
    add(f, scan * m * np.exp(-((np.arange(W) - W / 2) / 420) ** 2)[None, :, None], 0, sy - 20, 0.5 * a_all)
    # texts
    a, d = rise(t, S2 + 0.15, 0.45, 30)
    label(f, '03 DECEMBER 2026', 470 + d, a * a_all, col=SILVER, size=58, tracking=0.22)
    a2, sc2, bl2 = slam(t, S2 + 0.7)
    draw_text(f, 'ONE AUTOMATED SYSTEM.', ANTON, 92, 'metal', cx=W / 2, cy=1360, alpha=a2 * a_all, scale=sc2, blur=bl2,
              glow=SILVER, glow_k=0.15, maxw=960)
    a3, sc3, bl3 = slam(t, S2 + 1.45)
    draw_text(f, 'FOUR RECORDED CHECKPOINTS.', ANTON, 74, RED, cx=W / 2, cy=1470, alpha=a3 * a_all, scale=sc3, blur=bl3,
              glow=RED, glow_k=0.35, maxw=960)
    # light sweep into scene 3
    if out > 0:
        xs = lerp(-400, W + 400, eio(out))
        band = np.exp(-((np.arange(W) - xs) / 160) ** 2)[None, :, None] * np.ones((H, 1, 1), np.float32)
        f += band * (RED * 0.25 + WHITE * 0.18)
    return f


def checkpoint_header_full(f, t, t0, n, time_txt, sub, sub_red_last=False, a_all=1.0):
    a, d = rise(t, t0, 0.4, 24)
    label(f, f'CHECKPOINT 0{n}', 142 + d, a * a_all, col=RED, size=42)
    draw_text(f, 'SCREEN RECORDED', INTER_SB, 18, SILVER, cx=W / 2, cy=177 + d, alpha=a * a_all * 0.7, tracking=0.2)
    a2, sc2, bl2 = slam(t, t0 + 0.15, 0.24)
    draw_text(f, time_txt, ANTON, 112, 'metal', cx=W / 2, cy=250, alpha=a2 * a_all, scale=sc2, blur=bl2, glow=SILVER, glow_k=0.18)
    # sub-lines on one row
    gap = 16
    ws = [text_mask(x, BEBAS, 44, 0.08).shape[1] for x in sub]
    x = W / 2 - (sum(ws) + gap * (len(sub) - 1)) / 2
    for i, (txt, w_) in enumerate(zip(sub, ws)):
        a3, d3 = rise(t, t0 + 0.45 + i * 0.3, 0.4, 16)
        col = RED if (sub_red_last and i == len(sub) - 1) else SILVER
        draw_text(f, txt, BEBAS, 44, col, x=x, cy=334 + d3, alpha=a3 * a_all, tracking=0.08,
                  glow=col if col is RED else None, glow_k=0.3)
        x += w_ + gap


def checkpoint_header(f, t, t0, n, time_txt, sub, sub_red_last=False, a_all=1.0):
    if FULL:
        return checkpoint_header_full(f, t, t0, n, time_txt, sub, sub_red_last, a_all)
    a, d = rise(t, t0, 0.4, 24)
    label(f, f'CHECKPOINT 0{n}', 258 + d, a * a_all, col=RED, size=46)
    draw_text(f, 'SCREEN RECORDED', INTER_SB, 20, SILVER, cx=W / 2, cy=298 + d, alpha=a * a_all * 0.7, tracking=0.2)
    a2, sc2, bl2 = slam(t, t0 + 0.15, 0.24)
    hm, ap = time_txt.split(' ')
    draw_text(f, time_txt, ANTON, 150, 'metal', cx=W / 2, cy=400, alpha=a2 * a_all, scale=sc2, blur=bl2, glow=SILVER, glow_k=0.18)
    for i, s in enumerate(sub):
        a3, d3 = rise(t, t0 + 0.45 + i * 0.3, 0.4, 20)
        col = RED if (sub_red_last and i == len(sub) - 1) else SILVER
        draw_text(f, s, BEBAS, 54, col, cx=W / 2, cy=515 + i * 56 + d3, alpha=a3 * a_all, tracking=0.08,
                  glow=col if col is RED else None, glow_k=0.3)


def clock_tag(dst, M, alpha):
    """Callout pointing at the phone's own status-bar clock."""
    if M is None or alpha <= 0.01:
        return
    p = M @ np.array([CLK_X - 4, CLK_Y + CLK_H / 2, 1.0])
    px, py = p[0] / p[2], p[1] / p[2]
    L_ = 46 * alpha
    cv2.line(dst, (int(px - 6), int(py)), (int(px - 6 - L_), int(py)), tuple(float(c) * alpha for c in RED), 2, cv2.LINE_AA)
    draw_text(dst, 'PHONE CLOCK', BEBAS, 32, RED, cx=px - 62, cy=py - 1, anchor='r', alpha=alpha, tracking=0.1,
              glow=RED, glow_k=0.3, glow_r=8)


def phone_move(t, t_in, t_push0, t_push1, s0=0.5, s1=1.0, ay0=1390, ay1=1135, enter='rise'):
    pin = eo3(prog(t, t_in, t_in + 0.7))
    pp = eio(prog(t, t_push0, t_push1))
    s = lerp(s0, s1, pp)
    ay = lerp(ay0, ay1, pp)
    rotz = roty = 0.0
    if enter == 'rise':
        ay += (1 - pin) * 900
        rotz = (1 - pin) * -6
    elif enter == 'rotate':
        roty = (1 - pin) * 38
        rotz = (1 - pin) * 7
        s *= lerp(0.8, 1.0, pin)
    elif enter == 'depth':
        s *= lerp(0.35, 1.0, pin)
        rotz = (1 - pin) * 4
    return s, ay, rotz, roty, min(prog(t, t_in, t_in + 0.25), 1.0)


FULL_TOP = 372
FS0, FS1 = 0.548, 0.562


def full_move(t, t_in, t0, t1, enter):
    return phone_move(t, t_in, t0, t1, FS0, FS1, FULL_TOP + FS0 * ANCHOR[1], FULL_TOP + FS1 * ANCHOR[1], enter)


def scene3(t):
    f = background(t, night=0.25, red=1.0, blue=0.7)
    out = prog(t, S4 - 0.4, S4)
    idx = min(192 + int((t - S3) * FPS), 285)
    if FULL:
        s, ay, rz, ry, pa = full_move(t, PHONE_IN[1], S3 + 0.8, S4 - 0.5, 'rise')
    else:
        s, ay, rz, ry, pa = phone_move(t, PHONE_IN[1], S3 + 0.8, S4 - 0.5, 0.5, 1.0, 1390, 1135, 'rise')
    ay -= eio(out) * 1600
    hl = eo3(prog(t, S3 + 1.5, S3 + 1.9))
    hlc = eo3(prog(t, S3 + 0.9, S3 + 1.3)) * (1 - prog(t, S4 - 0.5, S4 - 0.3)) if FULL else 0.0
    M = draw_phone(f, 1, idx, s, W / 2, ay, rz, ry, alpha=pa, hl=hl * (0.75 + 0.25 * math.sin(t * 6)), blur=eio(out) * 12, hlc=hlc)
    clock_tag(f, M, hlc)
    if not FULL:
        top_shade(f, 0.97, 610, 790)
        bottom_shade(f, 0.75)
    a_all = 1 - eo3(prog(t, S4 - 0.35, S4))
    checkpoint_header(f, t, S3 + 0.25, 1, '12:15 PM', ['THE SYSTEM IS RUNNING'], a_all=a_all)
    pa2, d2 = rise(t, COUNT1[0] - 0.4, 0.45, 60)
    draw_counter_panel(f, t, pa2, d2)
    flash(f, t, COUNT1[1], 0.12, 0.15, GREEN)
    micro(f, prog(t, S3 + 0.5, S3 + 1.0))
    return f


def clock_roll(f, t, a, b, m0, m1, cy=900, size=230):
    if not (a - 0.05 <= t < b + 0.35):
        return
    p = eio(prog(t, a, b))
    mins = lerp(m0, m1, p)
    sp = abs(eio(prog(t + 0.033, a, b)) - p) * abs(m1 - m0)
    al = min(prog(t, a - 0.05, a + 0.1), 1 - prog(t, b + 0.05, b + 0.35))
    draw_clock(f, mins, cy, size, al, blur_v=min(sp * 0.8, 20), glow=RED, scale=1 + 0.08 * p)


def scene4(t):
    f = background(t, night=0.3, red=1.1, blue=0.8)
    lightning(f, t, COUNT2[1] - 0.02, 31, (120, 380), (330, 1200), k=0.6)
    clock_roll(f, t, ROLL2[0], ROLL2[1], CHECKPOINTS[0][1], CHECKPOINTS[1][1])
    idx = min(135 + max(int((t - PHONE_IN[2]) * FPS), 0), 219)
    if t >= PHONE_IN[2]:
        if FULL:
            s, ay, rz, ry, pa = full_move(t, PHONE_IN[2], PHONE_IN[2] + 0.7, S5 - 0.5, 'rotate')
        else:
            s, ay, rz, ry, pa = phone_move(t, PHONE_IN[2], PHONE_IN[2] + 0.7, S5 - 0.5, 0.52, 1.02, 1380, 1135, 'rotate')
        out = prog(t, S5 - 0.4, S5)
        s *= lerp(1, 0.4, eio(out))
        pa *= 1 - eo3(out)
        hl = eo3(prog(t, 13.55, 13.9))
        hlc = eo3(prog(t, 13.45, 13.85)) * (1 - eo3(out)) if FULL else 0.0
        M = draw_phone(f, 2, idx, s, W / 2, ay, rz, ry, alpha=pa, hl=hl * (0.75 + 0.25 * math.sin(t * 6)), blur=eio(out) * 8, hlc=hlc)
        clock_tag(f, M, hlc * (1 - prog(t, S5 - 0.5, S5 - 0.3)))
    if not FULL:
        top_shade(f, 0.97, 610, 790)
        bottom_shade(f, 0.75)
    a_all = 1 - eo3(prog(t, S5 - 0.35, S5))
    checkpoint_header(f, t, ROLL2[1] - 0.05, 2, '02:50 PM', ['THE MARKET MOVES.', 'THE SYSTEM EXECUTES.'], True, a_all)
    draw_counter_panel(f, t, 1.0)
    flash(f, t, COUNT2[1], 0.14, 0.15, GREEN)
    sx, sy = shake(t, COUNT2[1], 8, 0.3)
    if sx or sy:
        f = np.roll(f, (sy, sx), (0, 1))
    micro(f)
    return f


def electric_arcs(f, t, seed_base, k=0.5):
    # occasional small red arcs at the sides
    period = 0.9
    i = int(t / period)
    lt = t - i * period
    if lt < 0.18:
        side = i % 2
        x = 90 if side == 0 else W - 90
        lightning(f, t, i * period, seed_base + i, (x, 650 + (i * 137) % 400), (x + (60 if side == 0 else -60), 980 + (i * 71) % 300), k=k, dur=0.18)


def scene5(t):
    night = 0.3 + 0.7 * eio(prog(t, S5, S5 + 1.2))
    f = background(t, night=night, red=0.9, blue=1.4)
    electric_arcs(f, t, 50, 0.45)
    clock_roll(f, t, ROLL3[0], ROLL3[1], CHECKPOINTS[1][1], CHECKPOINTS[2][1])
    fade_out = prog(t, S6 - 0.9, S6)
    if t >= PHONE_IN[3]:
        if FULL:
            s, ay, rz, ry, pa = full_move(t, PHONE_IN[3], PHONE_IN[3] + 0.6, S6 - 0.6, 'depth')
        else:
            s, ay, rz, ry, pa = phone_move(t, PHONE_IN[3], PHONE_IN[3] + 0.6, S6 - 0.6, 0.55, 1.0, 1380, 1135, 'depth')
        pa *= 1 - eio(fade_out)
        hl = eo3(prog(t, 18.3, 18.7))
        hlc = eo3(prog(t, 18.2, 18.6)) if FULL else 0.0
        M = draw_phone(f, 3, 2, s, W / 2, ay, rz, ry, alpha=pa, hl=hl * (0.75 + 0.25 * math.sin(t * 6)), rim=1.3, hlc=hlc * pa)
        clock_tag(f, M, hlc * pa)
    if not FULL:
        top_shade(f, 0.97, 610, 790)
        bottom_shade(f, 0.75)
    a_all = 1 - eio(fade_out)
    checkpoint_header(f, t, ROLL3[1] - 0.05, 3, '07:37 PM', ['HOURS LATER.', 'STILL RUNNING.'], True, a_all)
    draw_counter_panel(f, t, a_all)
    flash(f, t, COUNT3[1], 0.12, 0.15, GREEN)
    micro(f, a_all)
    f *= 1 - 0.85 * eio(fade_out)
    return f


def scene6(t):
    lt = t - S6
    f = background(t, night=1.0, red=0.35, blue=0.5, dark=0.55, smoke_k=0.7, parts_k=0.45)
    # heartbeat pulses
    hbk = 0.0
    for hb in HEARTBEATS:
        if t >= hb:
            hbk = max(hbk, math.exp(-(t - hb) * 6))
        if t >= hb + 0.19:
            hbk = max(hbk, 0.7 * math.exp(-(t - hb - 0.19) * 6))
    if hbk > 0:
        ring = 1 - VIGNETTE
        f += ring * RED * (0.35 * hbk)
    out = prog(t, REVEAL - 0.45, REVEAL)
    a_all = 1 - eo3(out)
    slow = 1 + 0.06 * (lt / 6) + 0.04 * hbk
    # clock: 07:37 PM -> 02:43 AM (slows to a stop)
    p = eo5(prog(t, *ROLL4))
    mins = lerp(CHECKPOINTS[2][1], CHECKPOINTS[3][1], p)
    ca = eo3(prog(t, S6 + 0.15, S6 + 1.0))
    draw_clock(f, mins, 860, 250, ca * a_all, glow=RED, scale=slow * (1 + 0.6 * eio(out)))
    a, d = rise(t, ROLL4[1] - 0.1, 0.8, 20)
    label(f, '04 DECEMBER 2026', 1060 + d, a * a_all, col=SILVER, size=56, tracking=0.22)
    draw_text(f, 'SCREEN RECORDED', INTER_SB, 20, SILVER, cx=W / 2, cy=1110 + d, alpha=a * a_all * 0.7, tracking=0.2)
    a2, d2 = rise(t, FINAL_TEXT, 0.9, 16)
    draw_text(f, 'AND THE FINAL RESULT IS...', ANTON, 84, 'metal', cx=W / 2, cy=1290 + d2, alpha=a2 * a_all, glow=SILVER,
              glow_k=0.15, maxw=940)
    panther(f, t, 520, S6 + 2.6, alpha=0.55 * (1 - prog(t, 26.0, 27.2)) * a_all, scale=0.8, sep=300)
    flash(f, t, REVEAL - 0.02, 0.9, 0.2)
    return f


def scene7(t):
    f = background(t, night=0.8, red=1.4, blue=1.0)
    # big lightning on reveal + drop
    lightning(f, t, REVEAL, 71, (140, 0), (360, 1100), k=1.0)
    lightning(f, t, DROP, 77, (950, 0), (720, 1150), k=1.0, dur=0.4)
    lightning(f, t, DROP + 0.12, 83, (90, 200), (300, 1000), k=0.8, dur=0.3)
    idx = min(141 + int((t - REVEAL) * FPS), 237)
    pin = eo5(prog(t, REVEAL, REVEAL + 0.45))
    if FULL:
        s = lerp(0.75, 0.50, pin)
        ay = 410 + s * ANCHOR[1]
    else:
        s = lerp(1.35, 0.93, pin)
        ay = 1050
    hl = eo3(prog(t, 28.95, 29.3))
    sx, sy = shake(t, REVEAL, 14, 0.35)
    sx2, sy2 = shake(t, DROP, 16, 0.45)
    out = prog(t, S8 - 0.35, S8)
    hlc = eo3(prog(t, 28.6, 29.0)) * (1 - out) if FULL else 0.0
    M = draw_phone(f, 4, idx, s * (1 + (0.0 if FULL else 0.04) * prog(t, DROP, S8)), W / 2 + sx + sx2, ay + sy + sy2,
                   alpha=pin * (1 - out), hl=hl * (0.8 + 0.2 * math.sin(t * 7)), rim=1.5, blur=(1 - pin) * 10, hlc=hlc)
    clock_tag(f, M, hlc)
    if not FULL:
        top_shade(f, 0.95, 560, 860)
        bottom_shade(f, 0.97, 1212, 1300)
    # layout of the texts
    if FULL:
        y_lab, size, y_num, usc_size, y_usd, usd_size = 150, 136, 248, 62, 338, 50
        y_st, st_size, y_date, date_size = (1476, 1550), 64, 1618, 38
    else:
        y_lab, size, y_num, usc_size, y_usd, usd_size = 250, 172, 410, 76, 548, 60
        y_st, st_size, y_date, date_size = (1395, 1480), 78, 1560, 42
    a_all = 1 - eo3(out)
    # hero counter
    a, d = rise(t, REVEAL + 0.15, 0.35, 20)
    label(f, 'THE FINAL RESULT', y_lab + d, a * a_all, col=RED, size=46 if FULL else 50, tracking=0.2)
    v = counter_value(t) if t < COUNT4[1] else VALS[3]
    pk = 1 - prog(t, DROP, DROP + 0.6) if t >= DROP else 0
    sc = 1 + 0.12 * eob(1 - pk) * pk + 0.0
    final_s = num_fmt(VALS[3])
    wfinal = number_width(final_s, ANTON, size) + 14 + font(ANTON, usc_size).getlength('USC')
    right = W / 2 - wfinal / 2 + number_width(final_s, ANTON, size)
    a2 = prog(t, COUNT4[0] - 0.2, COUNT4[0])
    draw_number(f, num_fmt(v), ANTON, size, 'metal', right, y_num, alpha=a2 * a_all, glow=GREEN, glow_k=0.3 + 0.9 * pk,
                scale=1 + 0.05 * pk)
    draw_text(f, 'USC', ANTON, usc_size, RED, x=right + 14, cy=y_num + size * 0.15, alpha=a2 * a_all, glow=RED, glow_k=0.3)
    a3, d3 = rise(t, DROP + 0.1, 0.45, 18)
    rest = 'USD 42.04 IN CLOSED PROFIT'
    wr = text_mask(rest, BEBAS, usd_size, 0.08).shape[1]
    wa = text_mask('≈', INTER_SB, int(usd_size * 0.87)).shape[1]
    x0 = W / 2 - (wa + 12 + wr) / 2
    draw_text(f, '≈', INTER_SB, int(usd_size * 0.87), SILVER, x=x0, cy=y_usd - 2 + d3, alpha=a3 * a_all)
    draw_text(f, rest, BEBAS, usd_size, SILVER, x=x0 + wa + 12, cy=y_usd + d3, alpha=a3 * a_all, tracking=0.08)
    # closing statements
    for i, (txt, col, y) in enumerate((('ONE EA. ONE TRADING DAY.', 'metal', y_st[0]), ('LOSSES INCLUDED.', RED, y_st[1]))):
        a4, sc4, bl4 = slam(t, 30.6 + i * 0.45)
        draw_text(f, txt, ANTON, st_size, col, cx=W / 2, cy=y, alpha=a4 * a_all, scale=sc4, blur=bl4,
                  glow=RED if col is RED else SILVER, glow_k=0.3 if col is RED else 0.12, maxw=960)
    a5, d5 = rise(t, 31.55, 0.4, 14)
    label(f, '03 DECEMBER 2026', y_date + d5, a5 * a_all, col=SILVER, size=date_size, tracking=0.22)
    flash(f, t, REVEAL, 0.5, 0.25)
    flash(f, t, DROP, 0.35, 0.25, (1.0, 0.9, 0.9))
    micro(f, a_all * prog(t, 29.8, 30.3), 'Original MT5 screen recording, 02:43 AM 4 Dec · Closed profit for trades dated 3 Dec 2026')
    return f


def scene8(t):
    lt = t - S8
    f = background(t, night=0.95, red=0.9, blue=1.0, smoke_k=1.1)
    fin = eo3(prog(t, S8, S8 + 0.3))
    f *= fin
    # panther eyes behind the logo plate
    panther(f, t, 440, S8 + 0.15, alpha=0.95 * fin, scale=0.95, sep=320, blinks=(36.9,))
    # light plate behind logo (keeps the navy logo legible without recolouring it)
    lp = eo3(prog(t, STING - 0.15, STING + 0.45))
    plate = cv2.resize(qglow(540, 720, 760, 330), (W, H))[..., None]
    f = f * (1 - plate * 0.92 * lp) + plate * hexc('F2F4F8') * 0.92 * lp
    la = eo3(prog(t, STING, STING + 0.4))
    sc = lerp(1.12, 1.0, eo5(prog(t, STING, STING + 0.6)))
    draw_logo(f, W / 2, 720, int(640 * sc), alpha=la, sheen=prog(t, STING + 0.7, STING + 1.5))
    # tagline
    a1, s1, b1 = slam(t, TAG1)
    draw_text(f, 'GOLD MOVES.', ANTON, 104, 'metal', cx=W / 2, cy=985, alpha=a1, scale=s1, blur=b1, glow=SILVER, glow_k=0.15)
    a2, s2, b2 = slam(t, TAG2)
    draw_text(f, 'GOLDMAP EXECUTES.', ANTON, 104, RED, cx=W / 2, cy=1100, alpha=a2, scale=s2, blur=b2, glow=RED, glow_k=0.4, maxw=960)
    for i, txt in enumerate(('FULLY AUTOMATED EXECUTION', 'BUILT FOR XAUUSD', 'RUNS ON METATRADER 5')):
        a, d = rise(t, BENEFITS + i * 0.15, 0.35, 14)
        y = 1215 + i * 52 + d
        draw_text(f, txt, BEBAS, 46, SILVER, cx=W / 2, cy=y, alpha=a, tracking=0.12)
    # compact CTA
    ca, cs, cb = slam(t, CTA, 0.25)
    if ca > 0:
        bw, bh = int(560 * cs), int(100 * cs)
        m = rrect_mask(bw, bh, bh // 2)
        x0, y0 = int(W / 2 - bw / 2), int(1430 - bh / 2)
        g = gblur(cv2.copyMakeBorder(m, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=0), 16)
        add(f, g[..., None] * RED * 0.8, x0 - 40, y0 - 40, ca)
        yy = np.linspace(0, 1, bh, dtype=np.float32)[:, None, None]
        btn = lerp(hexc('F0464B'), hexc('C8222A'), yy) * np.ones((bh, bw, 1), np.float32)
        blend(f, btn, m * ca, x0, y0)
        draw_text(f, 'DISCOVER GOLDMAP EA', BEBAS, int(54 * cs), WHITE, cx=W / 2, cy=1432, alpha=ca, tracking=0.08)
        draw_text(f, 't.me/EAgoldmap', INTER_SB, 34, SILVER, cx=W / 2, cy=1530, alpha=ca)
    da = prog(t, CTA + 0.2, CTA + 0.6)
    draw_text(f, 'Past performance does not guarantee future results. Trading involves risk.', INTER_M, 25, SILVER,
              cx=W / 2, cy=1618, alpha=0.8 * da)
    draw_text(f, 'Results shown: USC cent account, 100 USC = USD 1. Figures from original MT5 recordings.', INTER_M, 22,
              SILVER, cx=W / 2, cy=1652, alpha=0.6 * da)
    flash(f, t, STING, 0.45, 0.25)
    f *= 1 - prog(t, DUR - 0.5, DUR)
    return f


SCENES = [(S1, scene1), (S2, scene2), (S3, scene3), (S4, scene4), (S5, scene5), (S6, scene6), (S7, scene7), (S8, scene8)]


def render(t):
    fn = None
    for start, f in SCENES:
        if t >= start:
            fn = f
    img = fn(t)
    # film grain + subtle chromatic finish
    g = GRAIN[int(t * FPS) % len(GRAIN)]
    img += g
    np.clip(img, 0, 1, out=img)
    # gentle filmic curve
    img = img ** 0.98
    return (img * 255 + 0.5).astype(np.uint8)


GRAIN = [cv2.resize(np.random.default_rng(i).standard_normal((H // 2, W // 2)).astype(np.float32), (W, H))[..., None] * 0.012
         for i in range(6)]

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'frame':
        t = float(sys.argv[2])
        cv2.imwrite(sys.argv[3], render(t)[:, :, ::-1])
    elif mode == 'chunk':
        f0, f1, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                              '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '14',
                              '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', out],
                             stdin=subprocess.PIPE)
        for i in range(f0, f1):
            p.stdin.write(render(i / FPS).tobytes())
            if (i - f0) % 60 == 0:
                print(f'chunk {f0}-{f1}: frame {i}', flush=True)
        p.stdin.close()
        p.wait()
