"""Original synthesized soundtrack for GOLDMAP EA — ONE TRADING DAY V2 (28 s, 128 BPM, dark hybrid electronic).
Every sound is generated from scratch here (no samples or third-party audio), so it is free for commercial use.
Usage: python3 audio_v2.py out.wav
"""
import sys
import numpy as np
from scipy import signal
from scipy.io import wavfile
from cues_v2 import *

SR = 48000
N = int(DUR * SR)
rng = np.random.default_rng(7)
L = np.zeros(N)
R = np.zeros(N)

def t_arr(dur):
    return np.arange(int(dur * SR)) / SR


def lp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'low', fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'high', fs=SR, output='sos'), x)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, hi], 'band', fs=SR, output='sos'), x)


def place(x, t0, gain=1.0, pan=0.0):
    """Mix mono/stereo x into the bus at t0. pan -1..1"""
    i0 = int(t0 * SR)
    if i0 >= N:
        return
    if x.ndim == 1:
        xl, xr = x * (1 - max(pan, 0)), x * (1 + min(pan, 0))
    else:
        xl, xr = x[0], x[1]
    n = min(len(xl), N - i0)
    if i0 < 0:
        xl, xr, n, i0 = xl[-i0:], xr[-i0:], min(len(xl) + i0, N), 0
    L[i0:i0 + n] += gain * xl[:n]
    R[i0:i0 + n] += gain * xr[:n]


def env_exp(n, decay):
    return np.exp(-np.arange(n) / SR / decay)


def saw(freq_arr):
    ph = np.cumsum(freq_arr) / SR
    return 2 * (ph % 1.0) - 1


def sine(freq_arr):
    return np.sin(2 * np.pi * np.cumsum(freq_arr) / SR)


# ---------------------------------------------------------------- elements
def sub_boom(dur=2.2, f0=72, f1=32, decay=0.9):
    t = t_arr(dur)
    f = f1 + (f0 - f1) * np.exp(-t / 0.12)
    x = sine(f) * env_exp(len(t), decay)
    x = np.tanh(2.2 * x) * 0.9
    return x


def impact(dur=2.5, big=1.0):
    """Cinematic hit: sub boom + noise crack + low metallic body."""
    t = t_arr(dur)
    n = len(t)
    boom = sub_boom(dur, 80, 30, 0.7 + 0.5 * big)
    crack = hp(rng.standard_normal(n), 900) * env_exp(n, 0.05)
    body = lp(rng.standard_normal(n), 400) * env_exp(n, 0.35) * 2.0
    metal = sum(np.sin(2 * np.pi * f * t) * env_exp(n, 0.5) / (k + 1)
                for k, f in enumerate([233, 351, 547, 812]))
    x = boom * 1.0 + crack * 0.35 * big + body * 0.25 + metal * 0.06 * big
    return x


def braam(dur=2.4, root=55.0, open_t=0.15):
    t = t_arr(dur)
    n = len(t)
    voices = []
    for det in (-0.12, -0.05, 0.0, 0.06, 0.13):
        voices.append(saw(np.full(n, root * (1 + det / 100 * 6))))
        voices.append(0.6 * saw(np.full(n, root * 2 * (1 + det / 100 * 5))))
    x = sum(voices) / len(voices)
    # filter envelope: open quick, close slow (done in blocks)
    out = np.zeros(n)
    blk = 1024
    zi = None
    for i in range(0, n, blk):
        tt = i / SR
        fc = 120 + 2400 * (np.exp(-max(tt - open_t, 0) / 0.5) * min(tt / open_t, 1))
        sos = signal.butter(2, fc, 'low', fs=SR, output='sos')
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        seg, zi = signal.sosfilt(sos, x[i:i + blk], zi=zi)
        out[i:i + blk] = seg
    amp = np.minimum(t / 0.04, 1) * np.exp(-t / (dur * 0.45))
    return np.tanh(3 * out * amp) * 0.8


def riser(dur, f0=200, f1=4000):
    t = t_arr(dur)
    n = len(t)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    blk = 1024
    zi = None
    for i in range(0, n, blk):
        p = i / n
        fc = f0 * (f1 / f0) ** (p ** 1.5)
        sos = signal.butter(2, [fc * 0.7, min(fc * 1.4, SR / 2 - 100)], 'band', fs=SR, output='sos')
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        seg, zi = signal.sosfilt(sos, noise[i:i + blk], zi=zi)
        out[i:i + blk] = seg
    tone = sine(110 * 2 ** (3 * (t / dur) ** 2)) * 0.25
    amp = (t / dur) ** 2.2
    return (out * 1.2 + tone) * amp * 0.6


def whoosh(dur=0.7, rev=False):
    t = t_arr(dur)
    n = len(t)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    blk = 512
    zi = None
    for i in range(0, n, blk):
        p = i / n
        fc = 250 + 1500 * np.sin(np.pi * p)
        sos = signal.butter(2, [fc * 0.6, fc * 1.6], 'band', fs=SR, output='sos')
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        seg, zi = signal.sosfilt(sos, noise[i:i + blk], zi=zi)
        out[i:i + blk] = seg
    amp = np.sin(np.pi * t / dur) ** 2
    x = lp(out * amp, 2500) * 0.35   # kept deliberately subtle
    return x[::-1] if rev else x


def tick(hi=True):
    t = t_arr(0.04)
    n = len(t)
    f = 2600 if hi else 1500
    x = np.sin(2 * np.pi * f * t) * env_exp(n, 0.004)
    x += hp(rng.standard_normal(n), 3000) * env_exp(n, 0.002) * 0.5
    return x


def mech_click():
    t = t_arr(0.08)
    n = len(t)
    x = bp(rng.standard_normal(n), 600, 3000) * env_exp(n, 0.01)
    x += np.sin(2 * np.pi * 180 * t) * env_exp(n, 0.02) * 0.6
    return x


def heartbeat():
    def thump(f0, dec):
        t = t_arr(0.5)
        f = 38 + f0 * np.exp(-t / 0.03)
        return sine(f) * env_exp(len(t), dec)
    a = thump(60, 0.09)
    b = thump(45, 0.12) * 0.75
    x = np.zeros(int(0.8 * SR))
    x[:len(a)] += a
    o = int(0.19 * SR)
    x[o:o + len(b)] += b
    return np.tanh(2.5 * x)


def kick():
    t = t_arr(0.45)
    f = 45 + 110 * np.exp(-t / 0.035)
    x = sine(f) * env_exp(len(t), 0.16)
    x += hp(rng.standard_normal(len(t)), 2000) * env_exp(len(t), 0.004) * 0.3
    return np.tanh(2 * x)


def tom(f=95):
    t = t_arr(0.5)
    fr = f + 40 * np.exp(-t / 0.05)
    x = sine(fr) * env_exp(len(t), 0.18)
    x += lp(rng.standard_normal(len(t)), 1500) * env_exp(len(t), 0.06) * 0.4
    return np.tanh(1.6 * x)


def snare_hit():
    t = t_arr(0.4)
    n = len(t)
    x = bp(rng.standard_normal(n), 1200, 7000) * env_exp(n, 0.09)
    x += np.sin(2 * np.pi * 190 * t) * env_exp(n, 0.05) * 0.5
    return x


def hat():
    t = t_arr(0.06)
    return hp(rng.standard_normal(len(t)), 7000) * env_exp(len(t), 0.012)


def bass_note(f, dur):
    t = t_arr(dur)
    x = saw(np.full(len(t), f)) + 0.5 * saw(np.full(len(t), f * 1.005))
    x = lp(x, 260, 4)
    amp = np.minimum(t / 0.005, 1) * np.exp(-t / (dur * 0.7))
    return np.tanh(2.0 * x * amp) * 0.8


def shimmer(dur=3.0):
    t = t_arr(dur)
    n = len(t)
    x = sum(np.sin(2 * np.pi * f * t + k) for k, f in enumerate([880, 1318.5, 1760, 2637, 3520]))
    x *= (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t)) * np.minimum(t / 0.05, 1) * env_exp(n, 0.9)
    return x / 5


def crackle(dur=1.2, density=220):
    n = int(dur * SR)
    x = np.zeros(n)
    idx = rng.integers(0, n, int(density * dur))
    x[idx] = rng.standard_normal(len(idx)) * (1 - idx / n)
    x = hp(x, 1500)
    k = np.exp(-np.arange(int(0.003 * SR)) / (0.0006 * SR))
    return np.convolve(x, k)[:n] * 1.5


def drone(dur):
    t = t_arr(dur)
    n = len(t)
    x = (np.sin(2 * np.pi * 55 * t) * 0.5 + np.sin(2 * np.pi * 82.4 * t) * 0.25 +
         np.sin(2 * np.pi * 110 * t + 0.3 * np.sin(2 * np.pi * 0.2 * t)) * 0.15)
    wind = lp(rng.standard_normal(n), 500) * 0.6
    lfo = 0.75 + 0.25 * np.sin(2 * np.pi * 0.13 * t)
    return (x + wind) * lfo


def pad(dur, notes):
    t = t_arr(dur)
    x = np.zeros(len(t))
    for f in notes:
        for d in (-0.003, 0.0, 0.004):
            x += saw(np.full(len(t), f * (1 + d)))
    x = lp(x / (3 * len(notes)), 900, 2)
    return x


# ---------------------------------------------------------------- arrangement
def automation(points):
    """piecewise-linear gain curve over the whole timeline"""
    ts = np.arange(N) / SR
    xs, ys = zip(*points)
    return np.interp(ts, xs, ys)


music_L = np.zeros(N)
music_R = np.zeros(N)


def mplace(x, t0, gain=1.0, pan=0.0):
    i0 = int(t0 * SR)
    if i0 >= N:
        return
    n = min(len(x), N - i0)
    music_L[i0:i0 + n] += gain * x[:n] * (1 - max(pan, 0))
    music_R[i0:i0 + n] += gain * x[:n] * (1 + min(pan, 0))


def reese(f, dur):
    """detuned saw bass, low-passed — the aggressive hybrid bass layer"""
    tt = t_arr(dur)
    x = saw(np.full(len(tt), f)) + saw(np.full(len(tt), f * 1.007)) + 0.6 * saw(np.full(len(tt), f * 0.5))
    x = lp(x, 420, 4) * 0.35
    a = np.minimum(1, tt / 0.008) * np.minimum(1, (dur - tt) / 0.02).clip(0, 1)
    return x * a


def pluck(f, dur=0.25):
    tt = t_arr(dur)
    x = saw(np.full(len(tt), f)) + saw(np.full(len(tt), f * 2.002)) * 0.4
    return lp(x, 2600, 2) * env_exp(len(tt), 0.07) * 0.25


def stab(notes, dur=0.4):
    tt = t_arr(dur)
    x = sum(saw(np.full(len(tt), n)) + saw(np.full(len(tt), n * 1.005)) for n in notes)
    return lp(x, 1800, 2) * env_exp(len(tt), 0.12) * 0.12


def power_down(dur=0.5):
    tt = t_arr(dur)
    f = 900 * np.exp(-tt * 9) + 40
    return sine(f) * env_exp(len(tt), 0.18) * 0.6 + lp(rng.standard_normal(len(tt)), 900) * env_exp(len(tt), 0.08) * 0.2


def groove(t0, t1, inten, bass_root, hats16=True, snare=True, reese_on=False, pl=None):
    beat = 60 / 128
    t = t0
    b = 0
    pat = [1, 0, 1, 1, 0, 1, 0, 1]
    while t < t1 - 1e-6:
        mplace(kick(), t, 0.75 * inten)
        if snare and b % 2 == 1:
            mplace(snare_hit(), t, 0.32 * inten)
        for e in range(2):
            if pat[(b * 2 + e) % 8]:
                fn = reese if reese_on else bass_note
                mplace(fn(bass_root, beat / 2 * 0.95), t + e * beat / 2, 0.5 * inten)
        steps = 4 if hats16 else 2
        for q in range(steps):
            mplace(hat(), t + q * beat / steps, (0.08 if q % 2 else 0.12) * inten, pan=0.3 if q % 2 else -0.2)
        if pl is not None:
            for q in range(4):
                if pl[(b * 4 + q) % len(pl)] < 1:
                    continue
                mplace(pluck(pl[(b * 4 + q) % len(pl)]), t + q * beat / 4, 0.18 * inten, pan=0.35 if q % 2 else -0.35)
        t += beat
        b += 1


# ---------------- atmosphere bed
mplace(drone(DUR), 0, 0.28)

# ---------------- HOOK 0–3: immediate impact, three hits, pulse from frame 0
for i, th in enumerate(HITS):
    place(impact(2.4, 1.2 + 0.3 * i), th, 0.9)
    place(braam(1.6, 55 if i < 2 else 46.25), th, 0.4 + 0.08 * i)
    place(sub_boom(1.4, 80, 30, 0.6), th, 0.5)
beat = 60 / 128
for k in range(int(3.0 / (beat / 2))):              # driving 8th pulse under the hook
    tk = k * beat / 2
    mplace(reese(55 if tk < 1.9 else 46.25, beat / 2 * 0.9), tk, 0.42)
    mplace(hat(), tk, 0.07, pan=0.2)
place(crackle(0.4), HITS[2], 0.2, 0.4)
place(riser(0.75, 300, 5000), RED_WIPE[0] - 0.35, 0.35)
place(whoosh(0.4, rev=True), RED_WIPE[1] - 0.4, 0.12)

# ---------------- CP1 3–7
place(impact(2.2, 1.2), CP1, 0.75)
groove(CP1, CP2, 0.8, 55, pl=[220, 0, 261.6, 220])
for (a, e) in (COUNT1, COUNT2, COUNT3):
    tt = a
    while tt < e:
        p = (tt - a) / (e - a)
        place(tick(hi=True), tt, 0.13)
        tt += 0.03 + 0.1 * p ** 2
    place(impact(2.0, 1.1), e, 0.7)
    place(stab([220, 261.6, 329.6]), e, 0.6)
place(whoosh(0.45), CP1_PAN[0] - 0.05, 0.1)
place(whoosh(0.4), CP1_WHIP[0], 0.12)

# ---------------- CP2 7–11
place(impact(2.0, 1.0), CP2, 0.6)
tt = ROLL2[0]
while tt < ROLL2[1]:
    place(tick(hi=False), tt, 0.2)
    place(mech_click(), tt, 0.1)
    tt += 0.05
groove(CP2, CP3, 0.95, 49, reese_on=True, pl=[196, 233.1, 293.7, 233.1])
place(whoosh(0.5), PHONE2_IN[0], 0.1)
place(riser(CP2_PUSH[1] - CP2_PUSH[0] + 0.3, 400, 6000), CP2_PUSH[0] - 0.3, 0.3)

# ---------------- CP3 11–15 (night: darker, half-time feel then building)
place(impact(2.4, 1.3), CP3, 0.8)
place(braam(2.0, 41.2), CP3, 0.3)
groove(CP3, CP3_OFF[0], 1.0, 41.2, reese_on=True, pl=[164.8, 196, 246.9, 196])
place(riser(CP3_OFF[0] - 12.6, 250, 4000), 12.6, 0.25)
place(power_down(0.55), CP3_OFF[0], 0.7)

# ---------------- SUSPENSE 15–18: near silence, heartbeat, ticking
place(sub_boom(2.0, 50, 28, 1.2), SUS, 0.35)
for hb in HEARTBEATS:
    place(heartbeat(), hb, 1.0)
tt = SUS + 0.2
while tt < COLLAPSE[0]:
    place(tick(hi=False), tt, 0.1)
    tt += 0.5
n_chars = len('THE FINAL RESULT...')
for k in range(n_chars):
    place(tick(hi=True), TYPE_ON[0] + (TYPE_ON[1] - TYPE_ON[0]) * k / n_chars, 0.09)
place(riser(COLLAPSE[1] - TYPE_ON[0], 200, 7000), TYPE_ON[0], 0.5)
place(whoosh(0.3, rev=True), COLLAPSE[1] - 0.3, 0.2)

# ---------------- FINAL 18–24
place(impact(3.0, 1.6), REVEAL, 1.0)
place(braam(2.4, 46.25), REVEAL, 0.45)
tt = COUNT4[0]
while tt < COUNT4[1]:
    p = (tt - COUNT4[0]) / (COUNT4[1] - COUNT4[0])
    place(tick(), tt, 0.15)
    tt += 0.022 + 0.09 * p ** 2
place(riser(DROP - REVEAL, 300, 6000), REVEAL, 0.35)
place(impact(3.5, 2.2), DROP, 1.2)
place(braam(3.0, 41.2), DROP, 0.6)
place(sub_boom(3.0, 95, 26, 1.6), DROP, 0.8)
place(crackle(1.2, 500), DROP, 0.4, -0.4)
groove(DROP, FIN_OUT[1] - 0.1, 1.15, 41.2, reese_on=True, pl=[164.8, 246.9, 329.6, 246.9])
mplace(pad(FIN_OUT[1] - DROP, [82.4, 123.5, 164.8, 196]), DROP, 0.18)
place(whoosh(0.4), FIN_MOVE[0], 0.1)
place(stab([164.8, 196, 246.9]), FIN_MOVE[1], 0.5)
place(whoosh(0.35), FIN_OUT[0], 0.12)

# ---------------- BRAND 24–28
place(impact(3.0, 1.2), LOGO_WIPE[0], 0.8)
place(crackle(0.7, 300), LOGO_WIPE[0], 0.3, 0.2)
place(shimmer(3.5), LOGO_WIPE[0], 0.35)
place(sub_boom(1.4, 70, 32, 0.6), TAG1, 0.5)
place(sub_boom(1.4, 70, 32, 0.6), TAG2, 0.55)
place(stab([220, 261.6, 329.6], 0.6), TAG2, 0.5)
place(tick(), SIG, 0.15)
place(impact(2.2, 0.8), CTA, 0.5)
mplace(pad(DUR - BRAND, [55, 82.4, 110, 164.8]), BRAND, 0.22)

# ---------------- music automation: silence in the suspense, full at the drop
g = automation([(0, 1), (CP3_OFF[0], 1), (CP3_OFF[1], 0.0), (REVEAL - 0.01, 0.0), (REVEAL, 0.85), (DROP, 1.0),
                (FIN_OUT[1], 1.0), (BRAND + 0.05, 0.8), (DUR - 1.2, 0.8), (DUR, 0)])
music_L *= g
music_R *= g
dl = int(0.012 * SR)
music_R = np.concatenate([np.zeros(dl), music_R[:-dl]]) * 0.9 + music_R * 0.1

MUSIC_GAIN = 2.0
mixL = L * 0.8 + music_L * MUSIC_GAIN
mixR = R * 0.8 + music_R * MUSIC_GAIN
fade = automation([(0, 1), (DUR - 0.6, 1), (DUR, 0)])
mixL *= fade
mixR *= fade
st = np.stack([mixL, mixR])
st = hp(st, 25)
st = st / np.max(np.abs(st)) * 1.6
st = np.tanh(st) / np.tanh(1.6)
st *= 10 ** (-1.0 / 20)
out = sys.argv[1] if len(sys.argv) > 1 else 'soundtrack_v2.wav'
wavfile.write(out, SR, (st.T * 32767).astype(np.int16))
print('wrote', out, st.shape[1] / SR, 's')
