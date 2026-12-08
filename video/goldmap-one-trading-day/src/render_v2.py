"""GOLDMAP EA — ONE TRADING DAY · V2 (high-energy commercial rebuild), 1080x1920 @ 60fps.
All scene compositions are new. Low-level helpers (text masks, phone mockup, compositing) come from render.py.
Usage:
  python3 render_v2.py frame <t> <out.png>
  python3 render_v2.py chunk <f0> <f1> <out.mp4>
"""
import os
import sys
import json
import math
import subprocess
import numpy as np
import cv2
import render as R
from render import (text_mask, draw_number, number_width, font, rrect_mask, rrect_outline, gblur, qglow,
                    QW, QH, hexc, clamp, prog, eo3, eo5, eio, eob, lerp, num_fmt)
from cues_v2 import *

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FD = os.path.join(ROOT, 'assets', 'fonts')
BUILD = os.path.join(ROOT, 'build')
XB = os.path.join(FD, 'Archivo-ExpandedBlack.ttf')    # headlines
CB = os.path.join(FD, 'Archivo-CondensedBlack.ttf')   # oversized numerals
NB = os.path.join(FD, 'Archivo-Black.ttf')            # labels
SB = os.path.join(FD, 'Archivo-SemiBold.ttf')         # small copy

INK = hexc('F4F5F7')
RED = hexc('E52F35')
RED_D = hexc('8E0F14')
BLUE = hexc('007BFF')
NAVY = hexc('091F58')
BLACK = hexc('05070D')
DIM = hexc('9AA1AE')
GREEN = hexc('2BE38A')
DARK_INK = hexc('0B0D12')

# ---------------------------------------------------------------- footage (60 fps)
TRACK60 = json.load(open(os.path.join(BUILD, 'track60.json')))
_fc = {}


def src60(rec, idx):
    key = (rec, idx)
    if key not in _fc:
        if len(_fc) > 30:
            _fc.clear()
        _fc[key] = cv2.imread(os.path.join(BUILD, 'frames60', f'r{rec}_{idx:04d}.jpg'))[:, :, ::-1].astype(np.float32) / 255
    return _fc[key]


R.src_frame = src60      # phone_canvas() looks these up at call time
R.TRACK = TRACK60

# ---------------------------------------------------------------- small helpers
def _clip(dst, x, y, h, w):
    x, y = int(round(x)), int(round(y))
    Hd, Wd = dst.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, Wd), min(y + h, Hd)
    return x, y, x0, y0, x1, y1


def blend(dst, rgb, alpha, x, y):
    h, w = alpha.shape
    x, y, x0, y0, x1, y1 = _clip(dst, x, y, h, w)
    if x1 <= x0 or y1 <= y0:
        return
    a = alpha[y0 - y:y1 - y, x0 - x:x1 - x, None]
    sp = rgb[y0 - y:y1 - y, x0 - x:x1 - x]
    d = dst[y0:y1, x0:x1]
    d *= (1 - a)
    d += sp * a


def add(dst, rgb, x=0, y=0, k=1.0):
    h, w = rgb.shape[:2]
    x, y, x0, y0, x1, y1 = _clip(dst, x, y, h, w)
    if x1 <= x0 or y1 <= y0:
        return
    dst[y0:y1, x0:x1] += rgb[y0 - y:y1 - y, x0 - x:x1 - x] * k



def fit(txt, fpath, width, tracking=0.0):
    f = font(fpath, 100)
    w = f.getlength(txt) + tracking * 100 * (len(txt) - 1)
    return max(int(100 * width / w), 8)


def dir_blur(img, dx, dy):
    L = int(math.hypot(dx, dy))
    if L < 2:
        return img
    k = np.zeros((L * 2 + 1, L * 2 + 1), np.float32)
    ux, uy = dx / math.hypot(dx, dy), dy / math.hypot(dx, dy)
    cv2.line(k, (int(L - ux * L), int(L - uy * L)), (int(L + ux * L), int(L + uy * L)), 1.0, 1)
    k /= k.sum()
    return cv2.filter2D(img, -1, k)


def T(dst, txt, fpath, size, col, cx=None, cy=None, x=None, alpha=1.0, scale=1.0, mb=(0, 0), tracking=0.0,
      anchor='c', glow=None, glow_k=0.4, glow_r=16):
    """Solid text with optional directional motion blur and soft glow."""
    if alpha <= 0.004 or size < 6:
        return (0, 0)
    if len(R._text_cache) > 300:
        R._text_cache.clear()
    m = text_mask(txt, fpath, int(size), tracking)
    if scale > 2.0 and mb == (0, 0) and glow is None:
        # zoom-through: warp straight onto a frame-sized canvas instead of building a huge mask
        h0, w0 = m.shape
        w, h = w0 * scale, h0 * scale
        if x is None:
            x = cx - w / 2 if anchor == 'c' else (cx - w if anchor == 'r' else cx)
        y = cy - h / 2
        A = np.float32([[scale, 0, x], [0, scale, y]])
        mm = cv2.warpAffine(m, A, (dst.shape[1], dst.shape[0]), flags=cv2.INTER_LINEAR, borderValue=0)
        blend(dst, np.broadcast_to(np.asarray(col, np.float32), mm.shape + (3,)), mm * alpha, 0, 0)
        return (int(w), int(h))
    if scale != 1.0:
        m = cv2.resize(m, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR if scale > 1 else cv2.INTER_AREA)
    h, w = m.shape
    if mb != (0, 0):
        pad = int(abs(mb[0]) + abs(mb[1])) + 2
        m = dir_blur(cv2.copyMakeBorder(m, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0), *mb)
    else:
        pad = 0
    if x is None:
        x = cx - w / 2 if anchor == 'c' else (cx - w if anchor == 'r' else cx)
    y = cy - h / 2
    if glow is not None:
        gp = glow_r * 3
        g = cv2.GaussianBlur(cv2.copyMakeBorder(m, gp, gp, gp, gp, cv2.BORDER_CONSTANT, value=0), (0, 0), glow_r)
        add(dst, g[..., None] * np.asarray(glow, np.float32) * (glow_k * alpha), x - pad - gp, y - pad - gp)
    blend(dst, np.broadcast_to(np.asarray(col, np.float32), m.shape + (3,)), m * alpha, x - pad, y - pad)
    return (w, h)


def text_w(txt, fpath, size, tracking=0.0):
    return text_mask(txt, fpath, int(size), tracking).shape[1]


def number_layer(s, fpath, size, right, cy, col, alpha=1.0, vblur=0.0, scale=1.0, glow=None, glow_k=0.5, dst=None):
    """Fixed-advance number; vertical motion blur for rolling digits."""
    if vblur < 1.5:
        draw_number(dst, s, fpath, size, col, right, cy, alpha=alpha, glow=glow, glow_k=glow_k, scale=scale)
        return
    tmp = np.zeros((H, W, 3), np.float32)
    draw_number(tmp, s, fpath, size, (1, 1, 1), right, cy, alpha=1.0, scale=scale)
    a = dir_blur(tmp[..., 0], 0, vblur)
    if glow is not None:
        add(dst, gblur(a, 18)[..., None] * np.asarray(glow, np.float32) * glow_k * alpha)
    blend(dst, np.broadcast_to(np.asarray(col, np.float32), (H, W, 3)), a * alpha, 0, 0)


def flash(dst, t, t0, k=0.4, dur=0.12, col=(1, 1, 1)):
    if t0 <= t < t0 + dur:
        p = (t - t0) / dur
        dst += np.asarray(col, np.float32) * k * (1 - p) ** 2


def shake(t, t0, amp, dur=0.35):
    if not (t0 <= t < t0 + dur):
        return 0, 0
    a = amp * (1 - (t - t0) / dur) ** 2
    return int(a * math.sin(t * 97)), int(a * math.cos(t * 83))


def vgrad(k, y0, y1, top=True):
    yy = np.arange(H, dtype=np.float32)
    m = np.clip((y1 - yy) / (y1 - y0), 0, 1) if top else np.clip((yy - y0) / (y1 - y0), 0, 1)
    return (m ** 1.4 * k)[:, None, None]


def scrim(dst, k, y0, y1, top=True):
    dst *= (1 - vgrad(k, y0, y1, top))


# ---------------------------------------------------------------- environment
YQ, XQ = np.mgrid[0:QH, 0:QW].astype(np.float32)
VIG = (0.30 + 0.70 * cv2.resize(np.clip(1 - (((XQ - QW / 2) / (QW * 0.9)) ** 2 + ((YQ - QH * 0.47) / (QH * 0.7)) ** 2), 0, 1) ** 0.7,
                                (W, H)))[..., None]


def make_beams(n=9, seed=2):
    r = np.random.default_rng(seed)
    img = np.zeros((QH * 2, QW * 2), np.float32)
    ox, oy = QW, -QH * 0.15
    for i in range(n):
        ang = math.radians(90 + r.uniform(-34, 34))
        wid = math.radians(r.uniform(1.2, 4.5))
        L = QH * 3
        p1 = (ox + L * math.cos(ang - wid), oy + L * math.sin(ang - wid))
        p2 = (ox + L * math.cos(ang + wid), oy + L * math.sin(ang + wid))
        cv2.fillPoly(img, [np.array([(ox, oy), p1, p2], np.int32)], float(r.uniform(0.35, 1.0)))
    img = cv2.GaussianBlur(img, (0, 0), 3.5)
    fall = np.clip(1 - (np.arange(QH * 2) / (QH * 1.9)), 0, 1)[:, None] ** 1.3
    return img * fall


BEAMS = make_beams()


def beams(dst, t, k, col=RED, ang=0.0, cx=540, cy=-120, sc=1.0):
    if k <= 0:
        return
    M = cv2.getRotationMatrix2D((QW, 0), ang + 6 * math.sin(t * 0.8), sc)
    M[0, 2] += cx / 4 - QW
    M[1, 2] += (cy + 120) / 4
    b = cv2.warpAffine(BEAMS, M, (QW, QH))
    add(dst, cv2.resize(b, (W, H))[..., None] * np.asarray(col, np.float32) * k)


TRAILS = np.random.default_rng(5).random((46, 5)).astype(np.float32)   # y, len, speed, phase, colour


def trails(dst, t, k, speed=1.0, direction=1, ycenter=None, spread=1.0):
    if k <= 0:
        return
    lay = np.zeros((H, W), np.float32)
    lay_r = np.zeros((H, W), np.float32)
    for y, ln, sp, ph, c in TRAILS.tolist():
        yy = int((ycenter + (y - 0.5) * H * spread) if ycenter is not None else y * H)
        L = int(120 + ln * 520)
        v = (900 + sp * 2600) * speed
        x = ((ph * (W + L) + direction * v * t) % (W + 2 * L)) - L
        target = lay_r if c < 0.7 else lay
        b = 0.35 + 0.65 * sp
        cv2.line(target, (int(x), yy), (int(x + L), yy), b, 1 + int(c * 2), cv2.LINE_AA)
    g = cv2.resize(cv2.GaussianBlur(cv2.resize(lay_r, (QW, QH), interpolation=cv2.INTER_AREA), (0, 0), 1.5), (W, H))
    add(dst, (lay_r[..., None] * hexc('FF6A6A') + g[..., None] * RED * 3 + lay[..., None] * INK * 0.8) * k)


def environment(t, red=1.0, blue=0.4, base=0.0, smoke=1.0):
    """Dark, red-dominant world with volumetric smoke. base lifts the black slightly."""
    q = np.zeros((QH, QW, 3), np.float32) + BLACK * (1 + base)
    q += qglow(540 + 180 * math.sin(t * 0.5), 1500, 1100, 700)[..., None] * RED_D * (0.55 * red)
    q += qglow(160, 300 + 100 * math.sin(t * 0.3), 600, 900)[..., None] * BLUE * (0.10 * blue)
    q += qglow(960, 1100, 500, 900)[..., None] * BLUE * (0.06 * blue)
    oa = int(t * 14) % (R.SMOKE_A.shape[0] - QH)
    ob = int(t * 8 + 300) % (R.SMOKE_B.shape[0] - QH)
    q += cv2.resize(R.SMOKE_A[oa:oa + QH], (QW, QH))[..., None] * RED * (0.10 * smoke * red)
    q += cv2.resize(R.SMOKE_B[ob:ob + QH], (QW, QH))[..., None] * (BLUE * 0.05 * blue + INK * 0.025) * smoke
    return cv2.resize(q, (W, H), interpolation=cv2.INTER_CUBIC) * VIG


# ---------------------------------------------------------------- screen layers (card = bezel-less, phone = mockup)
CARD_R = 56
CARD_A = rrect_mask(R.SCR_W, R.SCR_H, CARD_R)
CARD_EDGE = rrect_outline(R.SCR_W, R.SCR_H, CARD_R, 3)
PROFIT_W = (R.SCR_W / 2, 1566.0)            # card world coords
NUMBER_W = (800.0, 1566.0)
CLOCK_W = (R.CLK_X - R.BZ + R.CLK_W / 2, R.CLK_Y - R.BZ + R.CLK_H / 2)


def card_canvas(rec, idx, hl=0.0, hlc=0.0):
    rgb = src60(rec, idx).copy()
    if hl > 0:
        lab = TRACK60.get(f'{rec}_{idx}')
        if lab is not None:
            y, x = (lab - 1553) + 1534, 12
            add(rgb, R.HL_GLOW[..., None] * RED * (1.4 * hl), x - 40, y - 40)
            blend(rgb, np.broadcast_to(RED, R.HL_OUT.shape + (3,)), R.HL_OUT * hl, x, y)
    if hlc > 0:
        cx, cy = R.CLK_X - R.BZ, R.CLK_Y - R.BZ
        add(rgb, R.CLK_GLOW[..., None] * RED * (1.3 * hlc), cx - 40, cy - 40)
        blend(rgb, np.broadcast_to(RED, R.CLK_OUT.shape + (3,)), R.CLK_OUT * hlc, cx, cy)
    return rgb, CARD_A


def cam(s, anchor, out, rotz=0.0, roty=0.0, rotx=0.0, f=1700.0):
    T0 = np.array([[1, 0, -anchor[0]], [0, 1, -anchor[1]], [0, 0, 1]], np.float64)
    S = np.diag([s, s, 1.0])
    c, si = math.cos(math.radians(rotz)), math.sin(math.radians(rotz))
    Rz = np.array([[c, -si, 0], [si, c, 0], [0, 0, 1]])
    cy_, sy_ = math.cos(math.radians(roty)), math.sin(math.radians(roty))
    cx_, sx_ = math.cos(math.radians(rotx)), math.sin(math.radians(rotx))
    P = np.array([[cy_, 0, 0], [0, cx_, 0], [-sy_ / f, -sx_ / f, 1]])
    T1 = np.array([[1, 0, out[0]], [0, 1, out[1]], [0, 0, 1]], np.float64)
    return T1 @ P @ Rz @ S @ T0


def screen(dst, kind, rec, idx, M, alpha=1.0, hl=0.0, hlc=0.0, mb=(0, 0), rim=(1.0, 0.6), shadow=0.65, edge=0.0,
           blur=0.0):
    """Composite a card or phone with homography M. Returns M."""
    if alpha <= 0.004:
        return M
    if kind == 'phone':
        rgb, a = R.phone_canvas(rec, idx, hl, 0.0, hlc)
    else:
        rgb, a = card_canvas(rec, idx, hl, hlc)
    prem = np.dstack([rgb * a[..., None], a])
    s_est = math.sqrt(abs(np.linalg.det(M[:2, :2])))
    out = cv2.warpPerspective(prem, M, (W, H), flags=cv2.INTER_AREA if s_est < 0.9 else cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if mb != (0, 0):
        out = dir_blur(out, *mb)
    if blur > 0.5:
        out = gblur(out, blur)
    al = out[..., 3:4] * alpha
    sm = cv2.resize(out[..., 3], (QW, QH), interpolation=cv2.INTER_AREA)
    if shadow > 0:
        sh = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 12), (W, H))[..., None]
        dst *= (1 - sh * shadow * alpha)
    if rim[0] > 0 or rim[1] > 0:
        e = np.clip(cv2.GaussianBlur(sm, (0, 0), 3.5) - sm * 0.8, 0, 1)
        e = cv2.resize(e, (W, H))[..., None]
        ramp = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
        dst += e * (RED * (1 - ramp) * 2.2 * rim[0] + BLUE * ramp * 1.6 * rim[1]) * alpha
    dst *= (1 - al)
    dst += out[..., :3] * alpha
    if edge > 0:
        e2 = np.clip(cv2.dilate(out[..., 3], np.ones((3, 3), np.uint8)) - cv2.erode(out[..., 3], np.ones((3, 3), np.uint8)), 0, 1)
        dst += e2[..., None] * RED * edge * alpha
    return M


def wpt(M, p):
    v = M @ np.array([p[0], p[1], 1.0])
    return v[0] / v[2], v[1] / v[2]


def clock_tag(dst, M, kind, alpha, side='below'):
    """Red tag pointing at the phone's own status-bar clock."""
    if alpha <= 0.01 or M is None:
        return
    if kind == 'phone':
        p = wpt(M, (R.CLK_X + R.CLK_W / 2, R.CLK_Y + R.CLK_H))
    else:
        p = wpt(M, (CLOCK_W[0], CLOCK_W[1] + R.CLK_H / 2))
    x, y = p
    tw = text_w('PHONE CLOCK', NB, 22, 0.12)
    bw, bh = tw + 28, 40
    m = rrect_mask(bw, bh, 20)
    x0 = int(x - 30)
    y0 = int(y + 14)
    blend(dst, np.broadcast_to(RED, (bh, bw, 3)), m * alpha, x0, y0)
    cv2.line(dst, (int(x), int(y + 2)), (int(x), y0), tuple(float(c) * alpha for c in RED), 2, cv2.LINE_AA)
    T(dst, 'PHONE CLOCK', NB, 22, INK, x=x0 + 14, cy=y0 + bh / 2, alpha=alpha, tracking=0.12)


# ---------------------------------------------------------------- telemetry (consistent counter system)
CP_TIMES = ['12:15', '14:50', '19:37', '02:43']
COUNTS = [COUNT1, COUNT2, COUNT3, COUNT4]
VALS = [c[2] for c in CHECKPOINTS]


def counter_value(t):
    v = 0.0
    prev = 0.0
    for (a, b), val in zip(COUNTS, VALS):
        if t >= a:
            v = lerp(prev, val, eo3(prog(t, a, b)))
        prev = val
    return round(v, 2)


def count_speed(t):
    for (a, b), val, prev in zip(COUNTS, VALS, [0.0] + VALS[:-1]):
        if a <= t < b:
            return abs(val - prev) * (eo3(prog(t + 1 / FPS, a, b)) - eo3(prog(t, a, b)))
    return 0.0


def telemetry(dst, t, x, y, w, cp, size=112, alpha=1.0, accent=RED):
    """F1-style counter: label row, big number + USC, 4 checkpoint sectors with recording times, delta."""
    if alpha <= 0.004:
        return
    # label row
    cv2.rectangle(dst, (int(x), int(y)), (int(x + 8), int(y + 26)), tuple(float(c) * alpha for c in accent), -1)
    T(dst, 'CLOSED PROFIT', NB, 26, INK, x=x + 22, cy=y + 13, alpha=alpha * 0.9, tracking=0.14)
    lw_ = text_w('CLOSED PROFIT', NB, 26, 0.14)
    T(dst, f'·  CP 0{cp} / 04', NB, 26, accent, x=x + 40 + lw_, cy=y + 13, alpha=alpha * 0.9, tracking=0.1)
    # number
    v = counter_value(t)
    target = num_fmt(VALS[cp - 1])
    right = x + number_width(target, XB, size)
    ny = y + 40 + size * 0.62
    a, b = COUNTS[cp - 1]
    pk = math.exp(-(t - b) * 5) if t >= b else 0.0
    number_layer(num_fmt(v), XB, size, right, ny, INK, alpha, vblur=min(count_speed(t) * 0.9, 26),
                 glow=accent, glow_k=0.25 + 0.7 * pk, dst=dst)
    T(dst, 'USC', XB, size * 0.36, accent, x=right + 16, cy=ny + size * 0.17, alpha=alpha)
    # sectors
    sy = ny + size * 0.62
    gap = 10
    sw = (w - 3 * gap) / 4
    for i in range(4):
        sx = x + i * (sw + gap)
        a_i, b_i = COUNTS[i]
        fill = 1.0 if t >= b_i else (prog(t, a_i, b_i) if i == cp - 1 else 0.0)
        cv2.rectangle(dst, (int(sx), int(sy)), (int(sx + sw), int(sy + 7)), tuple(float(c) * 0.22 * alpha for c in INK), -1)
        if fill > 0:
            col = accent if i < cp - 1 or (i == cp - 1) else INK
            cv2.rectangle(dst, (int(sx), int(sy)), (int(sx + sw * fill), int(sy + 7)), tuple(float(c) * alpha for c in col), -1)
        cur = (i == cp - 1)
        T(dst, CP_TIMES[i], NB if cur else SB, 22, INK if cur else DIM, x=sx, cy=sy + 30, alpha=alpha * (1.0 if cur else 0.8),
          tracking=0.06)
    # delta vs previous checkpoint (derived from the recorded figures)
    if cp > 1 and t >= b:
        d = VALS[cp - 1] - VALS[cp - 2]
        da = alpha * prog(t, b + 0.1, b + 0.4)
        T(dst, f'+{d:,.2f} USC SINCE {CHECKPOINTS[cp - 2][0]}', SB, 22, GREEN, cx=x + w, cy=y + 13, anchor='r', alpha=da,
          tracking=0.04)


# ---------------------------------------------------------------- clock helpers
def fmt_hm(mins):
    mins = int(mins) % (24 * 60)
    h, m = divmod(mins, 60)
    ap = 'AM' if h < 12 else 'PM'
    h12 = h % 12 or 12
    return f'{h12:02d}:{m:02d}', ap


# ================================================================ SCENES
def scene_hook(t):
    q3 = 1 - 0.55 * prog(t, HITS[2], HITS[2] + 0.1)      # darker world behind the red question
    f = environment(t, red=0.8 * q3, blue=0.3, smoke=1.0)
    beams(f, t, (0.26 + 0.4 * sum(math.exp(-(t - h) * 5) for h in HITS if t >= h)) * q3, RED, ang=8 * math.sin(t * 1.3))
    trails(f, t, 0.75 * q3, speed=1.2)
    zoom_p = prog(t, *RED_WIPE)
    Z = math.exp(eio(zoom_p) * 4.2) if zoom_p > 0 else 1.0           # zoom-through factor
    zc = (540, 1010)

    def zpos(x, y):
        return zc[0] + (x - zc[0]) * Z, zc[1] + (y - zc[1]) * Z

    # phrase 1: "ONE EA."
    s1 = fit('ONE EA.', XB, 980)
    p_in = prog(t, 0.0, 0.16)
    up = eo5(prog(t, HITS[1], HITS[1] + 0.28))
    y1 = lerp(900, 330, up)
    sc1 = lerp(1.0, 0.52, up) * lerp(1.22, 1.0, eo5(p_in))
    vy = (eo5(prog(t + 1 / FPS, HITS[1], HITS[1] + 0.28)) - up) * -570 * 2
    x, y = zpos(540, y1)
    T(f, 'ONE EA.', XB, s1, INK, cx=x, cy=y, scale=sc1 * Z, alpha=min(p_in * 3, 1), mb=(0, vy))
    # phrase 2: "ONE TRADING" / "DAY." big, then compact single line
    if t >= HITS[1]:
        pin2 = eo5(prog(t, HITS[1], HITS[1] + 0.22))
        up2 = eo5(prog(t, HITS[2], HITS[2] + 0.28))
        big_a = 0.0 if t >= HITS[2] else 1.0
        s2a = fit('ONE TRADING', XB, 980)
        s2b = fit('DAY.', XB, 860)
        dy = (1 - pin2) * 420 - up2 * 700
        vy2 = -420 * 4 * (1 - pin2) ** 2 if pin2 < 1 else 0
        for txt, sz, yy in (('ONE TRADING', s2a, 830), ('DAY.', s2b, 1090)):
            x, y = zpos(540, yy + dy)
            T(f, txt, XB, sz, INK, cx=x, cy=y, scale=Z, alpha=big_a * min(pin2 * 2, 1), mb=(0, vy2))
        small_a = prog(t, HITS[2], HITS[2] + 0.12)
        x, y = zpos(540, 440)
        T(f, 'ONE TRADING DAY.', XB, fit('ONE TRADING DAY.', XB, 860), INK, cx=x, cy=y, scale=Z, alpha=small_a)
    # phrase 3: red question, massive
    if t >= HITS[2]:
        p3 = eo5(prog(t, HITS[2], HITS[2] + 0.2))
        sc3 = lerp(1.3, 1.0, p3)
        for txt, wd, yy in (("WHAT'S THE", 980, 700), ('RESULT?', 1010, 960)):
            x, y = zpos(540, yy)
            T(f, txt, XB, fit(txt, XB, wd), RED, cx=x, cy=y, scale=sc3 * Z, alpha=min(p3 * 3, 1), glow=RED if Z < 1.5 else None, glow_k=0.35,
              glow_r=26)
        # light bar under the question
        bw = int(980 * eo5(prog(t, HITS[2] + 0.1, HITS[2] + 0.45)))
        if bw > 4 and Z < 3:
            yb = int(zpos(540, 1150)[1])
            cv2.rectangle(f, (540 - bw // 2, yb - 3), (540 + bw // 2, yb + 3), tuple(float(c) for c in RED), -1)
            glow = np.zeros((H, W), np.float32)
            cv2.rectangle(glow, (540 - bw // 2, yb - 10), (540 + bw // 2, yb + 10), 1.0, -1)
            add(f, cv2.resize(cv2.GaussianBlur(cv2.resize(glow, (QW, QH)), (0, 0), 6), (W, H))[..., None] * RED * 2.0)
        T(f, '03 DECEMBER 2026  ·  XAUUSD  ·  MT5 SCREEN RECORDINGS', SB, 26, DIM, cx=540, cy=zpos(540, 1215)[1],
          alpha=prog(t, HITS[2] + 0.3, HITS[2] + 0.6) * (1 - zoom_p), tracking=0.12)
    for h in HITS:
        flash(f, t, h, 0.35 if h else 0.5, 0.1)
        flash(f, t, h + 0.02, 0.25, 0.18, RED)
    sx, sy = shake(t, HITS[2], 10, 0.3)
    if sx or sy:
        f = np.roll(f, (sy, sx), (0, 1))
    # red flood at the end of the zoom
    if zoom_p > 0.55:
        k = eio(prog(zoom_p, 0.55, 1.0))
        f = f * (1 - k) + RED * k
    return f


def scene_cp1(t):
    f = environment(t, red=1.0, blue=0.5)
    beams(f, t, 0.35, RED, ang=-10)
    pan = eio(prog(t, *CP1_PAN))
    pan_v = (eio(prog(t + 1 / FPS, *CP1_PAN)) - pan)
    whip = eio(prog(t, *CP1_WHIP))
    whip_v = eio(prog(t + 1 / FPS, *CP1_WHIP)) - whip
    xoff = -1250 * whip
    # card: full-bleed screen recording
    s_in = eo5(prog(t, CP1, CP1 + 0.45))
    s = lerp(1.65, 1000 / R.SCR_W, s_in)
    top = lerp(205, 960 - PROFIT_W[1] * (1000 / R.SCR_W), pan)
    rz = lerp(5, 0, s_in)
    idx = int(min(max(372 + (t - CP1) * FPS, 372), 574))
    hlc = eo3(prog(t, 3.55, 3.85)) * (1 - prog(t, 4.35, 4.5))
    hl = eo3(prog(t, COUNT1[0], COUNT1[0] + 0.3))
    M = cam(s, (R.SCR_W / 2, 0), (540 + xoff, top), rotz=rz)
    screen(f, 'card', 1, idx, M, hl=hl * (0.8 + 0.2 * math.sin(t * 7)), hlc=hlc, mb=(whip_v * -1250 * 0.5, pan_v * -1300 * 0.3),
           rim=(1.2, 0.5), shadow=0.0)
    clock_tag(f, M, 'card', hlc)
    # phase 1 type: lower third over a scrim
    p1 = 1 - eo3(prog(t, CP1_PAN[0] - 0.05, CP1_PAN[0] + 0.25))
    scrim(f, 0.97 * p1, 1020, 1240, top=False)
    if p1 > 0:
        pin = eo5(prog(t, CP1_TEXT, CP1_TEXT + 0.3))
        vx = (eo5(prog(t + 1 / FPS, CP1_TEXT, CP1_TEXT + 0.3)) - pin) * -700
        exitx = -900 * (1 - p1)
        T(f, 'CHECKPOINT 01', NB, 36, RED, x=60 + exitx, cy=1300, alpha=pin * p1, tracking=0.2)
        T(f, '12:15 PM', XB, fit('12:15 PM', XB, 960), INK, x=60 + (1 - pin) * 700 + exitx, cy=1440, alpha=min(pin * 2, 1) * p1,
          mb=(vx * 2, 0))
        T(f, 'THE SYSTEM IS RUNNING', SB, 36, INK, x=60 + exitx, cy=1572, alpha=prog(t, CP1_TEXT + 0.25, CP1_TEXT + 0.5) * p1,
          tracking=0.12)
    # phase 2: top chip + telemetry
    p2 = eo3(prog(t, CP1_PAN[0] + 0.25, CP1_PAN[1] + 0.1))
    if p2 > 0:
        scrim(f, 0.96 * p2, 270, 400, top=True)
        scrim(f, 0.97 * p2, 1400, 1460, top=False)
        T(f, '12:15 PM', XB, 58, INK, x=60 + xoff, cy=168, alpha=p2)
        T(f, 'CHECKPOINT 01  ·  THE SYSTEM IS RUNNING', NB, 24, RED, x=62 + xoff, cy=222, alpha=p2, tracking=0.14)
        tin = eo5(prog(t, 4.75, 5.05))
        telemetry(f, t, 60 + xoff, 1478 + (1 - tin) * 60, 960, 1, size=132, alpha=tin)
    flash(f, t, COUNT1[1], 0.12, 0.15, RED)
    # whip: red light sweep
    if whip > 0:
        xs = lerp(W + 300, -300, whip)
        band = np.exp(-((np.arange(W, dtype=np.float32) - xs) / 130) ** 2)[None, :, None]
        f += band * (RED * 0.9 + INK * 0.25)
    # entry: red flood recedes
    k = 1 - eo3(prog(t, CP1, CP1 + 0.32))
    if k > 0:
        f = f * (1 - k) + RED * k
    return f


def scene_cp2(t):
    f = environment(t, red=1.25, blue=0.35, smoke=1.1)
    beams(f, t, 0.5, RED, ang=-18, cx=760, cy=-200)
    # background giant time (parallax)
    bg_a = prog(t, ROLL2[1] - 0.05, ROLL2[1] + 0.35)
    gx = 540 - (t - CP2) * 22
    T(f, '02:50', CB, fit('02:50', CB, 1180), RED * 0.55, cx=gx, cy=880, alpha=bg_a * 0.55)
    # rolling clock (time passing)
    if t < ROLL2[1] + 0.35:
        p = eio(prog(t, *ROLL2))
        mins = lerp(CHECKPOINTS[0][1], CHECKPOINTS[1][1], p)
        sp = abs(eio(prog(t + 1 / FPS, *ROLL2)) - p) * 155
        hm, ap = fmt_hm(mins)
        a = 1 - prog(t, ROLL2[1] + 0.05, ROLL2[1] + 0.35)
        sc = lerp(1.0, 1.3, prog(t, ROLL2[1], ROLL2[1] + 0.35))
        size = fit('00:00', CB, 900)
        right = 540 + number_width('00:00', CB, size) / 2
        number_layer(hm, CB, size, right, 880, INK, a, vblur=min(sp * 4, 40), scale=sc, dst=f)
        T(f, ap, XB, 70, RED, cx=540, cy=1180, alpha=a)
    trails(f, t, 0.7 * (1 - prog(t, 8.0, 8.6)) + 0.2, speed=1.6, direction=-1)
    # angled phone
    push = eio(prog(t, *CP2_PUSH))
    if t >= PHONE2_IN[0]:
        pin = eo5(prog(t, *PHONE2_IN))
        idx = int(min(max(401 + (t - 8.0) * FPS, 322), 441))
        s = lerp(0.50, 0.70, pin)
        roty = lerp(42, 13, pin) - 3 * prog(t, 8.0, 10.5)
        rotz = lerp(8, -2, pin)
        ox = lerp(1100, 575, pin)
        oy = 1515
        # push into the Profit number -> match cut to CP3 macro
        s = lerp(s, 2.6, push)
        anchor = (lerp(R.PH_W / 2, R.BZ + NUMBER_W[0], push), R.BZ + 1566)
        ox, oy = lerp(ox, 700, push), lerp(oy, 960, push)
        roty, rotz = lerp(roty, 0, push), lerp(rotz, 0, push)
        hl = eo3(prog(t, 8.15, 8.45))
        hlc = eo3(prog(t, 8.2, 8.5)) * (1 - push)
        vx = (eo5(prog(t + 1 / FPS, *PHONE2_IN)) - pin) * -525
        M = cam(s, anchor, (ox, oy), rotz, roty)
        screen(f, 'phone', 2, idx, M, hl=hl * (0.8 + 0.2 * math.sin(t * 7)), hlc=hlc, mb=(vx * 1.2, 0), rim=(1.4, 0.7))
        clock_tag(f, M, 'phone', hlc)
        # impact: light burst behind the phone
        if t >= COUNT2[1]:
            k = math.exp(-(t - COUNT2[1]) * 3)
            f += cv2.resize(qglow(575, 1000, 900, 1100), (W, H))[..., None] * RED * 0.45 * k
    a_ui = 1 - eo3(prog(t, CP2_PUSH[0], CP2_PUSH[0] + 0.25))
    # side chip (time + checkpoint), F1-style vertical block on the left
    cin = eo5(prog(t, 7.75, 8.1))
    if cin > 0:
        xx = 46 - (1 - cin) * 300
        T(f, '02:50', XB, 52, INK, x=xx, cy=560, alpha=cin * a_ui)
        T(f, 'PM', XB, 52, RED, x=xx, cy=622, alpha=cin * a_ui)
        cv2.rectangle(f, (int(xx), 664), (int(xx + 60), 668), tuple(float(c) * cin * a_ui for c in RED), -1)
        T(f, 'CHECK', NB, 22, INK, x=xx, cy=700, alpha=cin * a_ui, tracking=0.15)
        T(f, 'POINT', NB, 22, INK, x=xx, cy=728, alpha=cin * a_ui, tracking=0.15)
        T(f, '02', XB, 44, RED, x=xx, cy=772, alpha=cin * a_ui)
    # oversized telemetry at the top
    scrim(f, 0.96 * a_ui, 330, 470, top=True)
    tin = eo5(prog(t, 7.7, 8.05))
    telemetry(f, t, 60, 112 - (1 - tin) * 80, 960, 2, size=132, alpha=tin * a_ui)
    flash(f, t, COUNT2[1], 0.16, 0.15, RED)
    sx, sy = shake(t, COUNT2[1], 9, 0.3)
    if sx or sy:
        f = np.roll(f, (sy, sx), (0, 1))
    # match-cut flash into night
    flash(f, t, CP2_PUSH[1] - 0.08, 0.0)
    if push > 0.7:
        k = prog(push, 0.7, 1.0)
        f = f * (1 - 0.25 * k) + BLUE * 0.0
    return f


def scene_cp3(t):
    f = environment(t, red=0.55, blue=1.6, smoke=1.0)
    beams(f, t, 0.28, BLUE, ang=22, cx=180, cy=-200)
    beams(f, t, 0.18, RED, ang=-25, cx=980, cy=-260)
    pull = eio(prog(t, *CP3_PULL))
    pull_v = eio(prog(t + 1 / FPS, *CP3_PULL)) - pull
    # giant background words scrolling (behind phone)
    ga = prog(t, 12.6, 13.2)
    T(f, 'STILL RUNNING', CB, fit('STILL RUNNING', CB, 1500), INK * 0.10 + BLUE * 0.08, cx=820 - (t - CP3) * 70, cy=1000,
      alpha=ga)
    # phone: macro on the Profit number, then pull back to a tilted full phone
    s = lerp(2.6 + 0.12 * prog(t, CP3, CP3_PULL[0]), 0.56, pull)
    anchor = (lerp(R.BZ + NUMBER_W[0], R.PH_W / 2, pull), R.BZ + 1566)
    out = (lerp(700, 560, pull), lerp(960, 1250, pull))
    rotz = lerp(0, -5, pull)
    off = prog(t, *CP3_OFF)
    hl = 1.0 if t < CP3_PULL[0] else eo3(prog(t, 13.2, 13.5))
    hlc = eo3(prog(t, 13.25, 13.55)) * (1 - off)
    M = cam(s, anchor, out, rotz=rotz)
    screen(f, 'phone', 3, 4, M, hl=hl * (0.85 + 0.15 * math.sin(t * 6)), hlc=hlc, mb=(0, pull_v * 900), rim=(0.7, 1.6),
           shadow=0.7 * pull)
    clock_tag(f, M, 'phone', hlc * prog(t, 13.25, 13.55))
    # macro-phase typography over a top scrim
    ma = 1 - eo3(prog(t, CP3_PULL[0], CP3_PULL[0] + 0.35))
    if ma > 0:
        scrim(f, 0.995 * ma, 560, 760, top=True)
        pin = eo5(prog(t, CP3, CP3 + 0.3))
        T(f, 'CHECKPOINT 03', NB, 36, RED, cx=540, cy=200, alpha=pin * ma, tracking=0.2)
        T(f, '07:37 PM', XB, fit('07:37 PM', XB, 960), INK, cx=540, cy=330, scale=lerp(1.15, 1, pin), alpha=min(pin * 2, 1) * ma)
        T(f, 'HOURS LATER.', XB, 44, BLUE * 0.5 + INK * 0.6, cx=540, cy=468, alpha=prog(t, CP3 + 0.3, CP3 + 0.55) * ma,
          tracking=0.06)
    # settled layout: header top-left, glass telemetry card bottom
    sa = eo3(prog(t, CP3_PULL[1] - 0.25, CP3_PULL[1] + 0.15)) * (1 - off)
    if sa > 0:
        scrim(f, 0.9 * sa, 250, 380, top=True)
        T(f, '07:37 PM', XB, 58, INK, x=60, cy=168, alpha=sa)
        T(f, 'CHECKPOINT 03  ·  STILL RUNNING', NB, 24, BLUE * 0.4 + INK * 0.7, x=62, cy=222, alpha=sa, tracking=0.14)
        y0 = 1528
        gh = 232
        reg = f[y0:y0 + gh, 40:1040]
        m = rrect_mask(1000, gh, 28)[..., None] * sa
        reg[:] = reg * (1 - m * 0.82) + gblur(reg, 10) * 0.0 + hexc('070B16') * m * 0.82
        reg += rrect_outline(1000, gh, 28, 2)[..., None] * (BLUE * 0.9) * sa
        telemetry(f, t, 76, y0 + 26, 928, 3, size=96, alpha=sa, accent=RED)
    flash(f, t, COUNT3[1], 0.12, 0.15, BLUE * 0.6 + RED * 0.4)
    # entry from the CP2 push: blue flash
    flash(f, t, CP3, 0.45, 0.18, BLUE * 0.6 + INK * 0.4)
    # power-off: squeeze to a line, then to a dot
    if off > 0:
        sy_ = max(1 - eo5(prog(off, 0, 0.6)), 0.004)
        sx_ = max(1 - eio(prog(off, 0.55, 1.0)), 0.001)
        g = cv2.resize(f, (max(int(W * sx_), 1), max(int(H * sy_), 1)), interpolation=cv2.INTER_AREA)
        g = g * (1 + 3 * prog(off, 0.3, 0.7))
        out_ = np.zeros_like(f)
        y0, x0 = (H - g.shape[0]) // 2, (W - g.shape[1]) // 2
        out_[y0:y0 + g.shape[0], x0:x0 + g.shape[1]] = g
        line = np.zeros((H, W), np.float32)
        lw = int(W * sx_ / 2)
        cv2.line(line, (540 - lw, 960), (540 + lw, 960), 1.0, 2)
        glow = cv2.resize(cv2.GaussianBlur(cv2.resize(line, (QW, QH)), (0, 0), 4), (W, H))
        out_ += line[..., None] * INK * prog(off, 0.4, 0.6) + glow[..., None] * RED * 4 * prog(off, 0.4, 0.7) * (1 - prog(off, 0.9, 1.0))
        f = out_
    return f


def scene_sus(t):
    f = environment(t, red=0.4, blue=0.25, smoke=0.6) * 0.45
    hb = 0.0
    for h in HEARTBEATS:
        if t >= h:
            hb = max(hb, math.exp(-(t - h) * 7))
        if t >= h + 0.19:
            hb = max(hb, 0.7 * math.exp(-(t - h - 0.19) * 7))
    col = prog(t, *COLLAPSE)
    sy_ = 1 - eio(col)
    # red slit light across the frame
    lw = eo5(prog(t, SUS, SUS + 0.35))
    line = np.zeros((QH, QW), np.float32)
    cv2.line(line, (int(QW / 2 - QW / 2 * lw), QH // 2), (int(QW / 2 + QW / 2 * lw), QH // 2), 1.0, 1)
    gl = cv2.resize(cv2.GaussianBlur(line, (0, 0), 6), (W, H))
    f += gl[..., None] * RED * (2.5 + 4 * hb + 6 * col)
    cv2.line(f, (int(540 - 540 * lw), 960), (int(540 + 540 * lw), 960), tuple(float(c) * (0.6 + 0.4 * hb + col) for c in hexc('FF8A8A')), 2,
             cv2.LINE_AA)
    push = 1 + 0.06 * prog(t, SUS, COLLAPSE[0]) + 0.025 * hb
    # text layer (squeezed into the slit on collapse)
    tl = np.zeros_like(f)
    ap = eo3(prog(t, SUS + 0.1, SUS + 0.45))
    size = fit('02:43', CB, 680)
    w_num = text_w('02:43', CB, size)
    w_am = text_w('AM', XB, 92)
    gx = 540 - (w_num + 24 + w_am) / 2
    T(tl, '02:43', CB, size, INK, x=gx, cy=760, alpha=ap, scale=1.0)
    T(tl, 'AM', XB, 92, RED, x=gx + w_num + 24, cy=650, alpha=ap)
    T(tl, '04 DECEMBER 2026', NB, 40, INK, cx=540, cy=1050, alpha=prog(t, SUS + 0.35, SUS + 0.7), tracking=0.28)
    T(tl, 'SCREEN RECORDED  ·  TRADES DATED 3 DEC 2026', SB, 22, DIM, cx=540, cy=1100, alpha=prog(t, SUS + 0.5, SUS + 0.8),
      tracking=0.14)
    full = 'THE FINAL RESULT...'
    n = int(len(full) * prog(t, *TYPE_ON) + 0.999) if t >= TYPE_ON[0] else 0
    if n > 0:
        sz = fit(full, XB, 980)
        x0 = 540 - text_w(full, XB, sz) / 2
        T(tl, full[:n], XB, sz, INK, x=x0, cy=1250)
    if push != 1 or sy_ != 1:
        h2 = max(int(H * push * sy_), 1)
        w2 = int(W * push)
        g = cv2.resize(tl, (w2, h2), interpolation=cv2.INTER_LINEAR)
        tl = np.zeros_like(f)
        y0, x0 = (H - h2) // 2, (W - w2) // 2
        ys, xs = max(-y0, 0), max(-x0, 0)
        gg = g[ys:ys + H, xs:xs + W]
        tl[max(y0, 0):max(y0, 0) + gg.shape[0], max(x0, 0):max(x0, 0) + gg.shape[1]] = gg
    np.maximum(f, tl, out=f)
    if hb > 0:
        f += (1 - VIG) * RED * 0.5 * hb
    flash(f, t, END if False else COLLAPSE[1] - 0.06, 1.0, 0.06)
    return f


def scene_fin(t):
    f = environment(t, red=0.75, blue=0.3, smoke=0.9)
    dropk = math.exp(-(t - DROP) * 2.2) if t >= DROP else 0.0
    beams(f, t, 0.22 + 0.7 * dropk, RED, ang=0, cx=540, cy=2300, sc=1.15)   # light from below
    beams(f, t, 0.15 + 0.4 * dropk, RED, ang=5, cx=540, cy=-200)
    f += cv2.resize(qglow(540, 900, 1100, 900), (W, H))[..., None] * RED * (0.10 + 0.5 * dropk)
    trails(f, t, 0.35 + 1.0 * dropk, speed=2.2, ycenter=960, spread=0.9)
    mv = eio(prog(t, *FIN_MOVE))
    # shockwave ring at the drop
    if DROP <= t < DROP + 0.6:
        p = (t - DROP) / 0.6
        ring = np.zeros((QH, QW), np.float32)
        cv2.circle(ring, (QW // 2, int(900 / 4)), int(20 + 320 * eo3(p)), 1.0, 2)
        f += cv2.resize(cv2.GaussianBlur(ring, (0, 0), 2), (W, H))[..., None] * (RED * 3 + INK) * (1 - p)
    # phone evidence rises in
    if t >= FIN_MOVE[0]:
        pin = eo5(prog(t, FIN_MOVE[0] + 0.1, FIN_MOVE[1]))
        s = 0.66
        idx = int(min(max(336 + (t - 20.8) * FPS, 336), 476))
        oy = lerp(2600, 432 + s * 1596, pin)
        hl = eo3(prog(t, 21.45, 21.75))
        hlc = eo3(prog(t, 21.55, 21.85)) * (1 - prog(t, *FIN_OUT))
        vy = (eo5(prog(t + 1 / FPS, FIN_MOVE[0] + 0.1, FIN_MOVE[1])) - pin) * -2000
        M = cam(s, (R.PH_W / 2, R.BZ + 1566), (540, oy), rotz=lerp(-6, 0, pin), rotx=lerp(-25, 0, pin))
        screen(f, 'phone', 4, idx, M, hl=hl * (0.8 + 0.2 * math.sin(t * 7)), hlc=hlc, mb=(0, vy), rim=(1.6, 0.6))
        clock_tag(f, M, 'phone', hlc)
        T(f, 'Recorded closed profit for one trading day. Not a guaranteed or typical return.', SB, 23, DIM, cx=540, cy=1815,
          alpha=prog(t, 21.6, 22.0))
    # hero number block: centre -> top
    roll_v = count_speed(t)
    size_big = fit('+4,204.00', CB, 1010)
    sc_num = lerp(1.0, 0.5, mv)
    v = counter_value(t)
    pk = 1 + 0.09 * math.exp(-(t - DROP) * 9) if t >= DROP else 1.0
    num_cy = lerp(800, 190, mv)
    right_big = 540 + number_width('+4,204.00', CB, size_big) / 2
    right = lerp(right_big, 540 + number_width('+4,204.00', CB, size_big) * 0.5 / 2 - 95, mv)
    a_num = eo3(prog(t, REVEAL, REVEAL + 0.1))
    if t >= DROP:
        f += cv2.resize(qglow(540, num_cy, 900 * sc_num, 260 * sc_num), (W, H))[..., None] * RED * 0.3 * (0.3 + dropk)
    number_layer(num_fmt(v), CB, size_big, right, num_cy, INK, a_num, vblur=min(roll_v * 0.35, 46), scale=sc_num * pk,
                 glow=RED, glow_k=0.35 + 0.8 * dropk, dst=f)
    usc_size = lerp(fit('USC', XB, 520), 74, mv)
    usc_x = lerp(540, right + 18 + text_w('USC', XB, 74) / 2, mv)
    usc_y = lerp(1060, 212, mv)
    T(f, 'USC', XB, usc_size, RED, cx=usc_x, cy=usc_y, alpha=prog(t, DROP - 0.05, DROP + 0.05), glow=RED, glow_k=0.4)
    a_usd = prog(t, DROP + 0.3, DROP + 0.6)
    usd = 'USD 42.04 IN CLOSED PROFIT'
    usd_size = lerp(52, 38, mv)
    wa = text_w('≈', R.INTER_SB, usd_size)
    wu = text_w(usd, NB, usd_size, 0.06)
    uy = lerp(1210, 300, mv)
    x0 = 540 - (wa + 12 + wu) / 2
    T(f, '≈', R.INTER_SB, usd_size, INK, x=x0, cy=uy, alpha=a_usd)
    T(f, usd, NB, usd_size, INK, x=x0 + wa + 12, cy=uy, alpha=a_usd, tracking=0.06)
    # supporting lines
    a_lab = prog(t, REVEAL + 0.05, REVEAL + 0.25) * (1 - prog(t, FIN_MOVE[0], FIN_MOVE[0] + 0.2))
    T(f, 'THE FINAL RESULT', NB, 40, RED, cx=540, cy=560, alpha=a_lab, tracking=0.3)
    a_sup = prog(t, 19.8, 20.1)
    sup_y = lerp(1330, 360, mv)
    sup_size = lerp(34, 26, mv)
    T(f, 'ONE EA.  ONE TRADING DAY.  03 DECEMBER 2026', NB, sup_size, DIM, cx=540, cy=sup_y, alpha=a_sup, tracking=0.12)
    flash(f, t, REVEAL, 0.9, 0.18)
    flash(f, t, DROP, 0.55, 0.22, (1.0, 0.85, 0.85))
    sx, sy = shake(t, DROP, 18, 0.4)
    if sx or sy:
        f = np.roll(f, (sy, sx), (0, 1))
    # out: diagonal white light sweep
    po = prog(t, *FIN_OUT)
    if po > 0:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)[:, ::4, ::4] if False else (None, None)
        d = (np.arange(W, dtype=np.float32)[None, :] * 0.6 + np.arange(H, dtype=np.float32)[:, None] * 0.35)
        edge = lerp(-200, 1500, eio(po))
        m = np.clip((edge - d) / 140, 0, 1)[..., None]
        f = f * (1 - m) + hexc('F2F4F7') * m
        band = np.exp(-((d - edge) / 60) ** 2)[..., None]
        f += band * (INK * 0.6 + RED * 0.4)
    return f


# brand studio background (light, premium)
_yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
STUDIO = (hexc('F5F6F8') * (1 - _yy) + hexc('C3C8D0') * _yy) * np.ones((1, W, 1), np.float32)
STUDIO = STUDIO * 0.9 + cv2.resize(qglow(540, 700, 900, 700), (W, H))[..., None] * 0.12


def scene_brand(t):
    f = STUDIO.copy()
    # red horizon light + floor reflection line
    hz = 1240
    lt = eo5(prog(t, BRAND + 0.05, BRAND + 0.5))
    line = np.zeros((QH, QW), np.float32)
    cv2.line(line, (int(QW / 2 - QW / 2 * lt), hz // 4), (int(QW / 2 + QW / 2 * lt), hz // 4), 1.0, 1)
    g = cv2.resize(cv2.GaussianBlur(line, (0, 0), 5), (W, H))[..., None]
    f = f * (1 - g * 0.35) + g * RED * 0.6
    cv2.line(f, (int(540 - 540 * lt), hz), (int(540 + 540 * lt), hz), tuple(float(c) for c in RED), 2, cv2.LINE_AA)
    # logo wipe reveal with electric edge
    wp = eio(prog(t, *LOGO_WIPE))
    lw = 800
    s = lw / R.LOGO_A.shape[1]
    rgb = cv2.resize(R.LOGO_RGB, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    a = cv2.resize(R.LOGO_A, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    h, w = a.shape
    lx, ly = int(540 - w / 2), int(720 - h / 2)
    edge_x = lerp(-60, w + 60, wp)
    xs = np.arange(w, dtype=np.float32)[None, :]
    mask = np.clip((edge_x - xs) / 24, 0, 1)
    # soft shadow under the logo for depth
    sh = gblur(cv2.copyMakeBorder(a * mask, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=0), 18)
    f[ly - 60 + 24:ly - 60 + 24 + sh.shape[0], lx - 60:lx - 60 + sh.shape[1]] *= (1 - sh[..., None] * 0.18)
    blend(f, rgb, a * mask, lx, ly)
    if 0 < wp < 1:
        ex = int(lx + edge_x)
        bl = np.zeros((H, W), np.float32)
        cv2.line(bl, (ex, ly - 70), (ex, ly + h + 70), 1.0, 4, cv2.LINE_AA)
        gl = cv2.resize(cv2.GaussianBlur(cv2.resize(bl, (QW, QH)), (0, 0), 5), (W, H)) * 3
        m = np.clip(bl + gl, 0, 1)
        blend(f, np.broadcast_to(RED, (H, W, 3)), m, 0, 0)
    if t > LOGO_WIPE[1] + 0.3:
        sp = prog(t, LOGO_WIPE[1] + 0.3, LOGO_WIPE[1] + 1.1)
        if sp < 1:
            band = np.exp(-((xs + np.arange(h, dtype=np.float32)[:, None] * 0.4 - lerp(-200, w + 200, sp)) / 50) ** 2) * a * 0.45
            add(f, band[..., None] * np.ones(3, np.float32), lx, ly)
    # tagline
    for txt, col, yy, t0, wd in (('GOLD MOVES.', DARK_INK, 985, TAG1, 820), ('GOLDMAP EXECUTES.', RED, 1100, TAG2, 980)):
        p = eo5(prog(t, t0, t0 + 0.22))
        if p > 0:
            T(f, txt, XB, fit(txt, XB, wd), col, cx=540, cy=yy + (1 - p) * 40, alpha=min(p * 2.5, 1), scale=lerp(1.12, 1, p))
    # technical signature
    T(f, 'BUILT FOR XAUUSD  ·  METATRADER 5', NB, 25, hexc('5A606B'), cx=540, cy=1300, alpha=prog(t, SIG, SIG + 0.3), tracking=0.28)
    # compact CTA
    cp = eo5(prog(t, CTA, CTA + 0.3))
    if cp > 0:
        bw, bh = int(430 * lerp(0.9, 1, cp)), 74
        m = rrect_mask(bw, bh, bh // 2)
        x0, y0 = int(540 - bw / 2), int(1395 - bh / 2)
        blend(f, np.broadcast_to(RED, (bh, bw, 3)), m * cp, x0, y0)
        T(f, 'DISCOVER GOLDMAP EA', NB, 26, INK, cx=540, cy=1395, alpha=cp, tracking=0.14)
        T(f, 't.me/EAgoldmap', NB, 30, DARK_INK, cx=540, cy=1475, alpha=cp)
    T(f, 'Trading involves risk. Past performance does not guarantee future results.', SB, 25, hexc('3E444E'), cx=540, cy=1565,
      alpha=prog(t, TAG1, TAG1 + 0.4))
    T(f, 'Figures: original MT5 screen recordings, USC cent account (100 USC = USD 1).', SB, 21, hexc('5A606B'), cx=540, cy=1602,
      alpha=prog(t, TAG1 + 0.2, TAG1 + 0.6))
    flash(f, t, BRAND, 0.6, 0.25)
    return f


SCENES = [(HOOK, scene_hook), (CP1, scene_cp1), (CP2, scene_cp2), (CP3, scene_cp3), (SUS, scene_sus), (FIN, scene_fin),
          (BRAND, scene_brand)]
GRAIN = [cv2.resize(np.random.default_rng(i).standard_normal((H // 2, W // 2)).astype(np.float32), (W, H))[..., None] * 0.010
         for i in range(8)]


def render(t):
    fn = None
    for s0, fn_ in SCENES:
        if t >= s0:
            fn = fn_
    img = fn(t)
    img += GRAIN[int(t * FPS) % len(GRAIN)]
    np.clip(img, 0, 1, out=img)
    return (img * 255 + 0.5).astype(np.uint8)


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'frame':
        cv2.imwrite(sys.argv[3], render(float(sys.argv[2]))[:, :, ::-1])
    elif mode == 'chunk':
        f0, f1, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                              '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '15', '-pix_fmt', 'yuv420p',
                              '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', out], stdin=subprocess.PIPE)
        for i in range(f0, f1):
            p.stdin.write(render(i / FPS).tobytes())
            if (i - f0) % 120 == 0:
                print(f'v2 chunk {f0}-{f1}: {i}', flush=True)
        p.stdin.close()
        p.wait()
