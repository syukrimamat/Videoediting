"""Original synthesized trailer soundtrack + sound design for GOLDMAP EA — ONE TRADING DAY.
Everything here is generated from scratch (no samples), so it is free for commercial use.
Usage: python3 audio.py out.wav
"""
import sys
import numpy as np
from scipy import signal
from scipy.io import wavfile
from cues import *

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


# Atmosphere bed (whole video, ducked in the silence)
d = drone(DUR)
mplace(d, 0, 0.3)

# --- Scene 1: hook
place(whoosh(1.2, rev=True), 0.0, 0.25)
for i, th in enumerate(HOOK_HITS):
    big = 1.0 + 0.4 * i
    place(impact(2.5, big), th, 0.85 + 0.1 * i)
    place(braam(2.2, 55 if i < 2 else 49), th, 0.32 + 0.1 * i)
place(crackle(0.5), 2.30, 0.25, 0.4)
place(whoosh(0.7, rev=True), S2 - 0.62, 0.55)

# --- Scene 2: clock / riser
tt = S2_CLOCK[0]
step = 0.16
while tt < S2_CLOCK[1]:
    place(tick(), tt, 0.25, pan=0.2 if int(tt * 10) % 2 else -0.2)
    step = max(step * 0.93, 0.035)
    tt += step
for k in range(5):
    place(mech_click(), S2 + 0.3 + k * 0.55, 0.35)
place(riser(2.9), S2 + 0.1, 0.45)
mplace(lp(rng.standard_normal(int(3 * SR)), 120) * np.linspace(0.2, 1, int(3 * SR)), S2, 0.5)
place(impact(2.2, 1.0), S3, 0.8)

# --- Scenes 3–5: pulse groove, building
BPM = 120
beat = 60 / BPM
groove_start, groove_end = S3, S6 + 0.4
t = groove_start
b = 0
bass_pat = [55, 55, 0, 55, 65.4, 0, 55, 49]
while t < groove_end:
    inten = 0.6 if t < S4 else (0.85 if t < S5 else 1.0)
    mplace(kick(), t, 0.65 * inten)
    if t >= S4 and b % 2 == 1:
        mplace(snare_hit(), t, 0.25 * inten)
    if t >= S4 and b % 4 == 3:
        mplace(tom(85), t + beat / 2, 0.4)
    for e in range(2):
        f = bass_pat[(b * 2 + e) % len(bass_pat)]
        if f:
            mplace(bass_note(f, beat / 2), t + e * beat / 2, 0.42 * inten)
    for q in range(4):
        mplace(hat(), t + q * beat / 4, (0.07 if q % 2 else 0.11) * inten, pan=0.3)
    t += beat
    b += 1
mplace(pad(S6 + 1 - S3, [110, 130.8, 164.8]), S3, 0.18)
mplace(pad(S6 + 1 - S5, [73.4, 110, 146.8]), S5, 0.14)  # darker after dusk

for (a, e) in (COUNT1, COUNT2, COUNT3):
    tt = a
    while tt < e:
        p = (tt - a) / (e - a)
        place(tick(hi=True), tt, 0.16)
        tt += 0.03 + 0.12 * p ** 2
    place(impact(2.2, 1.1), e, 0.8)
    place(braam(1.8, 55), e, 0.22)
for tw in (S4 - 0.45, S5 - 0.45):
    place(whoosh(0.8), tw, 0.5)
for (a, e) in (ROLL2, ROLL3):
    tt = a
    while tt < e:
        place(tick(hi=False), tt, 0.22)
        place(mech_click(), tt, 0.12)
        tt += 0.06
for k in PHONE_IN:
    if k in (2, 3):
        place(whoosh(0.6), PHONE_IN[k] - 0.2, 0.45)
place(riser(1.6, 400, 3000), S5 - 1.6, 0.25)

# --- Scene 6: silence, heartbeat, suspense
tt = ROLL4[0]
while tt < ROLL4[1]:
    place(tick(hi=False), tt, 0.12)
    tt += 0.11 + (tt - ROLL4[0]) * 0.12
for hb in HEARTBEATS:
    place(heartbeat(), hb, 1.0)
place(sub_boom(1.5, 60, 30, 0.5), FINAL_TEXT, 0.35)
place(riser(REVEAL - FINAL_TEXT - 0.4, 250, 6000), FINAL_TEXT + 0.4, 0.55)
place(whoosh(0.5, rev=True), REVEAL - 0.5, 0.7)

# --- Scene 7: reveal + drop
place(impact(3.0, 1.6), REVEAL, 1.0)
place(braam(2.6, 46.25), REVEAL, 0.45)
place(crackle(1.0, 400), REVEAL, 0.4, 0.5)
tt = COUNT4[0]
while tt < COUNT4[1]:
    p = (tt - COUNT4[0]) / (COUNT4[1] - COUNT4[0])
    place(tick(), tt, 0.18)
    tt += 0.025 + 0.1 * p ** 2
place(riser(COUNT4[1] - COUNT4[0], 300, 5000), COUNT4[0], 0.4)
place(impact(3.5, 2.0), DROP, 1.15)
place(braam(3.2, 41.2), DROP, 0.55)
place(crackle(1.4, 500), DROP, 0.5, -0.4)
place(sub_boom(3.0, 90, 28, 1.6), DROP, 0.7)
t = DROP + beat
b = 0
while t < S8 - 0.2:
    mplace(kick(), t, 0.8)
    if b % 2 == 1:
        mplace(snare_hit(), t, 0.35)
    for e in range(2):
        mplace(bass_note(41.2 if b % 4 < 2 else 49, beat / 2), t + e * beat / 2, 0.5)
    for q in range(4):
        mplace(hat(), t + q * beat / 4, 0.1, pan=-0.3)
    t += beat
    b += 1
mplace(pad(S8 - DROP + 0.5, [82.4, 123.5, 164.8, 196]), DROP, 0.16)
place(tom(80), S7 + 3.2, 0.35)

# --- Scene 8: brand sting
place(whoosh(0.7), S8 - 0.45, 0.6)
place(impact(3.5, 1.3), STING, 0.9)
place(shimmer(4.0), STING, 0.35)
place(crackle(1.5, 260), STING + 0.05, 0.35, 0.3)
place(sub_boom(1.6, 70, 32, 0.6), TAG1, 0.45)
place(sub_boom(1.6, 70, 32, 0.6), TAG2, 0.5)
place(braam(2.0, 55), TAG2, 0.18)
place(tick(), BENEFITS, 0.2)
place(tick(), BENEFITS + 0.15, 0.2)
place(tick(), BENEFITS + 0.3, 0.2)
place(impact(2.5, 0.8), CTA, 0.55)
place(crackle(0.6, 200), CTA, 0.25, -0.3)
mplace(pad(DUR - STING, [55, 82.4, 110, 164.8]), STING, 0.2)

# Music automation: groove fades to total silence before the reveal, returns at drop.
g = automation([(0, 1), (MUSIC_FADE[0], 1), (MUSIC_FADE[1], 0.0), (REVEAL - 0.01, 0.0),
                (REVEAL, 0.9), (DROP, 1), (S8, 0.9), (DUR - 1.5, 0.8), (DUR, 0)])
music_L *= g
music_R *= g
# subtle stereo width on music
dl = int(0.012 * SR)
music_R = np.concatenate([np.zeros(dl), music_R[:-dl]]) * 0.9 + music_R * 0.1

MUSIC_GAIN = 2.0   # music sits clearly above the sound design
mixL = L * 0.85 + music_L * MUSIC_GAIN
mixR = R * 0.85 + music_R * MUSIC_GAIN
fade = automation([(0, 1), (DUR - 0.8, 1), (DUR, 0)])
mixL *= fade
mixR *= fade

# master: gentle glue + soft clip + normalize
st = np.stack([mixL, mixR])
st = hp(st, 25)
peak = np.max(np.abs(st))
st = st / peak * 1.6
st = np.tanh(st) / np.tanh(1.6)
st *= 10 ** (-1.0 / 20)
out = sys.argv[1] if len(sys.argv) > 1 else 'soundtrack.wav'
wavfile.write(out, SR, (st.T * 32767).astype(np.int16))
print('wrote', out, st.shape[1] / SR, 's')
