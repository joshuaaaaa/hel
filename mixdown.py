"""Smíchá mluvené slovo (narration/NN.wav) s hudbou a vloží zvuk do videa.

Spuštění:  python3 mixdown.py
Potřebuje: helektros_montaz_fve_foto.mp4 (z montage.py), narration/ (z narration.py).
Hudbu vygeneruje music.py na přesnou délku videa; pod hlasem se ztiší (ducking).
"""
import os
import subprocess
import sys
import wave

import numpy as np

import montage as M

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
VIDEO = os.path.join(HERE, M.OUT)
TMP = os.path.join(HERE, "_tmp_audio")
os.makedirs(TMP, exist_ok=True)


def read_wav(path):
    with wave.open(path) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
    x = x.reshape(-1, ch).mean(axis=1) if ch > 1 else x
    if sr != SR:                                     # lineární převzorkování
        t = np.arange(int(len(x) * SR / sr)) / SR
        x = np.interp(t, np.arange(len(x)) / sr, x)
    return x


def write_wav(path, stereo):
    pcm = (np.clip(stereo, -1, 1).T * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


total = M.TOTAL
n = int(total * SR)

# hlas
voice = np.zeros(n)
for i, start in enumerate(M.STARTS):
    clip = read_wav(os.path.join(HERE, "narration", f"{i:02d}.wav"))
    k = int((start + M.VOICE_DELAY[i]) * SR)
    clip = clip[: max(0, n - k)]
    voice[k:k + len(clip)] += clip
voice *= 0.5 / max(1e-9, np.max(np.abs(voice)))

# úprava hlasu (ffmpeg): pryč dunění a ostré „robotické“ výšky, teplejší barva, sykavky, vyrovnaná dynamika
VOICE_FX = ",".join([
    "highpass=f=85",                                   # dunění / ruch
    "equalizer=f=220:t=q:w=1.0:g=2.5",                 # teplo a plnost
    "equalizer=f=3200:t=q:w=1.4:g=-3.5",               # ostrý, plechový pás
    "equalizer=f=6500:t=q:w=2.0:g=-3",                 # kovové / syntetické artefakty
    "deesser=i=0.5:m=0.5:f=0.5",                       # sykavky
    "lowpass=f=10500",                                 # nejvyšší syntetické šumy
    "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2",
    "alimiter=limit=0.89:attack=3:release=60:level=disabled",         # špičky
])
_vin, _vout = os.path.join(TMP, "voice.wav"), os.path.join(TMP, "voice_fx.wav")
write_wav(_vin, np.stack([voice, voice]))
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", _vin, "-af", VOICE_FX,
                "-ar", str(SR), _vout], check=True)
voice = read_wav(_vout)[:n]
voice = np.pad(voice, (0, n - len(voice)))
voice *= 0.5 / max(1e-9, np.max(np.abs(voice)))

# obálka hlasu pro ztlumení hudby
win = int(0.03 * SR)
env = np.sqrt(np.convolve(voice ** 2, np.ones(win) / win, mode="same"))
active = (env > 0.01).astype(float)
# rozšíření a vyhlazení (náběh 0.15 s, doběh 0.5 s)
grow = int(0.35 * SR)
active = np.convolve(active, np.ones(grow), mode="same") > 0
duck = active.astype(float)
smooth = int(0.25 * SR)
duck = np.convolve(duck, np.hanning(smooth) / np.hanning(smooth).sum(), mode="same")
music_gain = 1.0 - 0.72 * duck                       # pod hlasem cca −11 dB

# hudba
music_wav = os.path.join(TMP, "music.wav")
subprocess.run([sys.executable, os.path.join(HERE, "music.py"), f"{total:.3f}", music_wav], check=True)
with wave.open(music_wav) as w:
    m = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64).reshape(-1, 2).T / 32768
m = np.pad(m, ((0, 0), (0, max(0, n - m.shape[1]))))[:, :n]
m *= 0.45 * music_gain

mix = m + np.stack([voice, voice])
mix /= max(1.0, np.max(np.abs(mix)) / 0.95)
mix_wav = os.path.join(TMP, "mix.wav")
write_wav(mix_wav, mix)

out = os.path.join(TMP, "out.mp4")
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", VIDEO, "-i", mix_wav,
                "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                "-af", "acompressor=threshold=-16dB:ratio=2:attack=20:release=250,"
                "loudnorm=I=-16:TP=-1.5:LRA=9,alimiter=limit=0.84:attack=2:release=50:level=disabled", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", out], check=True)
os.replace(out, VIDEO)
for f in os.listdir(TMP):
    os.remove(os.path.join(TMP, f))
os.rmdir(TMP)
print("hotovo:", VIDEO)
