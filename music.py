"""Vlastní podkresová hudba k videu (syntéza v numpy, bez autorských práv třetích stran).

Spuštění:  python3 music.py [délka_s] [výstup.wav]
"""
import sys
import wave

import numpy as np

SR = 44100
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 52.8
OUT = sys.argv[2] if len(sys.argv) > 2 else "hudba.wav"
BPM = 100
BEAT = 60 / BPM
BAR = 4 * BEAT
rng = np.random.default_rng(7)

N = int(SR * (DUR + 4))
L = np.zeros(N)
R = np.zeros(N)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def add(sig, t0, pan=0.0, gain=1.0):
    i = int(t0 * SR)
    if i >= N:
        return
    sig = sig[: N - i] * gain
    L[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 - pan))
    R[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 + pan))


def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for k in range(len(x)):          # krátké signály – stačí prostá smyčka
        acc = (1 - a) * x[k] + a * acc
        y[k] = acc
    return y


def env_adsr(n, a, d, s, r, sustain_len):
    a, d, r = int(a * SR), int(d * SR), int(r * SR)
    sl = max(0, int(sustain_len * SR) - a - d)
    e = np.concatenate([np.linspace(0, 1, a, endpoint=False),
                        np.linspace(1, s, d, endpoint=False),
                        np.full(sl, s),
                        np.linspace(s, 0, r)])
    return e[:n] if len(e) >= n else np.pad(e, (0, n - len(e)))


# ------------------------------------------------------------ nástroje
def piano(m, length=1.2, vel=1.0):
    n = int(SR * (length + 0.8))
    t = np.arange(n) / SR
    f = hz(m)
    sig = np.zeros(n)
    for h, amp in [(1, 1.0), (2, 0.45), (3, 0.22), (4, 0.12), (5, 0.06)]:
        detune = 1 + 0.0007 * h * h
        sig += amp * np.sin(2 * np.pi * f * h * detune * t) * np.exp(-t * (1.6 + h * 0.9))
    hammer = np.exp(-t * 60) * rng.normal(0, 0.05, n)
    return (sig + hammer) * vel * 0.32


def pad(m, length):
    n = int(SR * (length + 1.5))
    t = np.arange(n) / SR
    f = hz(m)
    sig = np.zeros(n)
    for det in (-0.08, 0.0, 0.08):           # mírně rozladěné hlasy = šířka
        ff = f * 2 ** (det / 12)
        for h, amp in [(1, 1.0), (2, 0.35), (3, 0.15), (4, 0.06)]:
            sig += amp * np.sin(2 * np.pi * ff * h * t + rng.uniform(0, 6.28))
    sig *= 1 + 0.15 * np.sin(2 * np.pi * 0.25 * t)
    return sig * env_adsr(n, 0.9, 0.5, 0.8, 1.4, length) * 0.035


def bass(m, length):
    n = int(SR * (length + 0.2))
    t = np.arange(n) / SR
    f = hz(m)
    sig = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) + 0.1 * np.sin(2 * np.pi * 3 * f * t)
    return sig * env_adsr(n, 0.01, 0.15, 0.7, 0.15, length) * 0.22


def kick():
    n = int(SR * 0.45)
    t = np.arange(n) / SR
    f = 50 + 90 * np.exp(-t * 30)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 9) * 0.55


def hat(open_=False):
    n = int(SR * (0.25 if open_ else 0.06))
    t = np.arange(n) / SR
    x = rng.normal(0, 1, n)
    x = x - lowpass(x, 6000)                 # horní propust
    return x * np.exp(-t * (18 if open_ else 70)) * 0.07


def clap():
    n = int(SR * 0.3)
    t = np.arange(n) / SR
    x = rng.normal(0, 1, n)
    x = lowpass(x, 3500) - lowpass(x, 900)
    e = np.exp(-t * 18) + 0.6 * np.exp(-((t - 0.012) * 400) ** 2) + 0.5 * np.exp(-((t - 0.024) * 400) ** 2)
    return x * e * 0.25


def shaker():
    n = int(SR * 0.08)
    t = np.arange(n) / SR
    x = rng.normal(0, 1, n)
    x = x - lowpass(x, 4000)
    return x * np.sin(np.pi * t / 0.08) ** 2 * 0.035


# ------------------------------------------------------------ harmonie
# I – V – vi – IV v D dur (D, A, Bm, G), posledních pár taktů IV – V – I
PROG = [
    (50, [62, 66, 69, 74]),        # D
    (45, [61, 64, 69, 73]),        # A
    (47, [62, 66, 71, 74]),        # Bm
    (43, [62, 67, 71, 74]),        # G
]
ARP = [0, 1, 2, 3, 2, 1, 2, 3]
MELODY = [                          # (takt v cyklu, doba, nota, délka v dobách)
    (0, 0, 78, 1.5), (0, 1.5, 76, 0.5), (0, 2, 74, 2),
    (1, 0, 73, 1.5), (1, 1.5, 74, 0.5), (1, 2, 76, 2),
    (2, 0, 78, 1), (2, 1, 81, 1), (2, 2, 78, 1.5), (2, 3.5, 76, 0.5),
    (3, 0, 74, 3), (3, 3, 76, 1),
]

bars = int(np.ceil(DUR / BAR))
kick_s, clap_s = kick(), clap()
for b in range(bars):
    t0 = b * BAR
    root, chord = PROG[b % 4]
    last = b >= bars - 1
    if last:
        root, chord = 50, [62, 66, 69, 74, 78]
    # plocha
    for m in chord[:4]:
        add(pad(m - 12 if m > 70 else m, BAR * (2 if last else 1)), t0, pan=rng.uniform(-0.4, 0.4))
    if last:
        for m in chord:
            add(piano(m, 3.0, 0.8), t0 + 0.02 * chord.index(m), pan=0.1)
        add(bass(root - 12, BAR * 1.5), t0)
        add(kick_s, t0)
        break
    # arpeggio (piano) – od začátku, jemně
    vel = 0.55 if b < 2 else 0.75
    for k, idx in enumerate(ARP):
        add(piano(chord[idx] + 12, 0.6, vel * (1.0 if k % 2 == 0 else 0.8)), t0 + k * BEAT / 2,
            pan=-0.35 + 0.1 * idx)
    # rytmika od 3. taktu
    if b >= 2:
        for k in range(4):
            add(kick_s, t0 + k * BEAT, gain=1.0 if k in (0, 2) else 0.55)
            add(hat(), t0 + k * BEAT + BEAT / 2, pan=0.3)
            for s in range(4):
                add(shaker(), t0 + k * BEAT + s * BEAT / 4, pan=-0.3, gain=1.0 if s == 2 else 0.6)
        add(clap_s, t0 + BEAT)
        add(clap_s, t0 + 3 * BEAT)
        if b % 4 == 3:
            add(hat(True), t0 + 3.5 * BEAT, pan=0.3)
        # basa
        for k, (beat, ln) in enumerate([(0, 1.5), (1.5, 0.5), (2, 1.5), (3.5, 0.5)]):
            add(bass(root - 12 + (12 if k == 1 else 0), ln * BEAT * 0.95), t0 + beat * BEAT)
    # melodie od 7. taktu (po dvou kolech)
    if 6 <= b < bars - 3:
        for mb, beat, note, ln in MELODY:
            if mb == b % 4:
                add(piano(note, ln * BEAT + 0.3, 0.9), t0 + beat * BEAT, pan=0.15)

# ------------------------------------------------------------ dozvuk a mastering
mix = np.stack([L, R])


def reverb(x, seconds=2.2, wet=0.22):
    n = int(SR * seconds)
    t = np.arange(n) / SR
    out = np.empty_like(x)
    for ch in range(2):
        ir = rng.normal(0, 1, n) * np.exp(-t * 3.2)
        ir = lowpass(ir, 5000)
        ir /= np.sqrt(np.sum(ir ** 2))
        m = len(x[ch]) + n
        size = 1 << int(np.ceil(np.log2(m)))
        y = np.fft.irfft(np.fft.rfft(x[ch], size) * np.fft.rfft(ir, size), size)[: len(x[ch])]
        out[ch] = x[ch] + wet * y
    return out


mix = reverb(mix)
mix = mix[:, : int(SR * DUR)]
# náběh a doznění
fi, fo = int(SR * 1.0), int(SR * 3.0)
mix[:, :fi] *= np.linspace(0, 1, fi)
mix[:, -fo:] *= np.linspace(1, 0, fo) ** 1.5
# jemná komprese/saturace a normalizace
mix = np.tanh(mix * 1.3) / np.tanh(1.3)
mix *= 0.89 / np.max(np.abs(mix))

pcm = (mix.T * 32767).astype(np.int16)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("hotovo:", OUT)
