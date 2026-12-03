"""Mluvené slovo – ženský hlas (Pocket TTS, český model vvolhejn/pocket-tts-czech, CC-BY 4.0).

Barva hlasu se přebírá z ukázky. Jako ukázku používáme syntetický ženský hlas
Piper sk_SK-lili (žádná skutečná osoba se nenapodobuje). Nejdřív se z něj vytvoří
český vzorek (aby zmizel slovenský přízvuk) a ten slouží jako ukázka pro všechny věty.

Každá věta se generuje zvlášť v několika variantách a vybere se ta, kterou
rozpoznávání řeči (faster-whisper) přepíše nejpřesněji.

Spuštění:  HF_HUB_DISABLE_XET=1 python3 narration_zena.py /cesta/k/sk_SK-lili-medium.onnx
Výstup:    narration/NN.wav a narration/durations.json (stejně jako narration.py)
"""
import difflib
import json
import os
import re
import subprocess
import sys
import unicodedata
import wave

import numpy as np
import torch

from narration import LINES, OUTDIR

CFG = "hf://vvolhejn/pocket-tts-czech/czech.yaml@7c1fbd0acba765617749dd17f3dbddc2be791cc7"
TMP = os.path.join(OUTDIR, "_tmp")
CANDIDATES = 8
GAP = 0.30                         # pauza mezi větami (s)

BOOTSTRAP = ("Dobrý den, vítejte. Na střeše řada panelů vyrábí čistou energii. "
             "Přijedeme, připravíme a zapojíme střídač. Řekněte nám, co potřebujete. "
             "Těšíme se na spolupráci.")


def norm(s):
    # diakritika se počítá (ř vs. r rozhoduje o výběru varianty)
    s = s.lower().replace("helektros", "elektros")
    return re.sub(r"[^\w ]", "", s).split()


def score(text, heard):
    a, b = " ".join(norm(text)), " ".join(norm(heard))
    return difflib.SequenceMatcher(None, a, b).ratio()


def sentences(text):
    parts = re.split(r"(?<=[.!?:])\s+", text.strip())
    return [p for p in parts if p]


def trim(a, sr):
    """Ořízne ticho, ale konec nechá doznít (žádné useknuté hlásky) a jemně ho stáhne."""
    peak = np.max(np.abs(a)) + 1e-9
    head = np.nonzero(np.abs(a) > 0.03 * peak)[0]
    tail = np.nonzero(np.abs(a) > 0.004 * peak)[0]
    if len(head) == 0:
        return a
    a = a[max(0, head[0] - int(0.04 * sr)): min(len(a), tail[-1] + int(0.30 * sr))].copy()
    f = min(len(a), int(0.15 * sr))
    a[-f:] *= np.linspace(1, 0, f) ** 2
    return a


def room(a, sr):
    """Lehký prostor (krátký dozvuk) a hloubkový filtr – hlas zní méně „suše“ a strojově."""
    rng = np.random.default_rng(3)
    n = int(0.45 * sr)
    t = np.arange(n) / sr
    ir = rng.normal(0, 1, n) * np.exp(-t * 11)
    ir[: int(0.012 * sr)] = 0
    ir /= np.sqrt(np.sum(ir ** 2))
    pad = np.concatenate([a, np.zeros(int(0.35 * sr))])
    size = 1 << int(np.ceil(np.log2(len(pad) + n)))
    wet = np.fft.irfft(np.fft.rfft(pad, size) * np.fft.rfft(ir, size), size)[: len(pad)]
    out = pad + 0.10 * wet
    # horní propust ~80 Hz (odstraní dunění)
    k = np.exp(-2 * np.pi * 80 / sr)
    y = np.empty_like(out)
    prev_x = prev_y = 0.0
    for i, x in enumerate(out):
        prev_y = k * (prev_y + x - prev_x)
        prev_x = x
        y[i] = prev_y
    return y


def save(path, a, sr):
    a = np.clip(a / max(1e-9, np.max(np.abs(a))) * 0.9, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((a * 32767).astype(np.int16).tobytes())


def main(lili_model):
    from faster_whisper import WhisperModel
    from pocket_tts import TTSModel

    os.makedirs(TMP, exist_ok=True)
    tts = TTSModel.load_model(config=CFG, temp=0.45)
    sr = tts.sample_rate
    asr = WhisperModel("small", device="cpu", compute_type="int8")

    def hear(a):
        x = torch.tensor(a, dtype=torch.float32)
        if sr != 16000:
            x = torch.nn.functional.interpolate(x[None, None], scale_factor=16000 / sr, mode="linear")[0, 0]
        segs, _ = asr.transcribe(x.numpy(), language="cs", beam_size=5)
        return " ".join(s.text.strip() for s in segs)

    def say(state, sentence):
        best = None
        for k in range(CANDIDATES):
            torch.manual_seed(1000 + k)
            a = trim(tts.generate_audio(state, sentence, max_tokens=120, frames_after_eos=6).numpy(), sr)
            sc = score(sentence, hear(a))
            if best is None or sc > best[0]:
                best = (sc, a)
            if sc > 0.985:
                break
        return best

    # 1) ukázka: syntetický ženský hlas (slovensky) -> český vzorek
    ref_sk = os.path.join(TMP, "ref_sk.wav")
    subprocess.run([sys.executable, "-m", "piper", "-m", lili_model, "-f", ref_sk],
                   input="Dobrý deň. Vitajte pri našej prezentácii. Slnečná energia je čistá, "
                         "lacná a dostupná pre každú domácnosť. Ďakujeme, že ste si našli čas.".encode(),
                   check=True, capture_output=True)
    ref_keep = os.path.join(OUTDIR, "vzorek_hlasu_zena.wav")
    if os.path.exists(ref_keep):
        state = tts.get_state_for_audio_prompt(ref_keep)
    else:
        state = tts.get_state_for_audio_prompt(ref_sk)
    for rnd in range(0 if os.path.exists(ref_keep) else 2):                     # dvě kola: přízvuk se postupně počeští
        parts = []
        for s in sentences(BOOTSTRAP):
            parts += [say(state, s)[1], np.zeros(int(GAP * sr))]
        ref_cs = os.path.join(TMP, f"ref_cs{rnd}.wav")
        save(ref_cs, np.concatenate(parts), sr)
        state = tts.get_state_for_audio_prompt(ref_cs)
        if rnd == 1:
            os.replace(ref_cs, ref_keep)
            state = tts.get_state_for_audio_prompt(ref_keep)

    # 2) jednotlivé řádky
    only = {int(x) for x in os.environ.get("ONLY", "").split(",") if x.strip()}
    dfile = os.path.join(OUTDIR, "durations.json")
    durs = json.load(open(dfile)) if only and os.path.exists(dfile) else []
    durs += [0.0] * (len(LINES) - len(durs))
    for i, line in enumerate(LINES):
        if only and i not in only:
            continue
        # celý řádek najednou (věty spojené čárkou) = plynulejší intonace
        whole = re.sub(r"[.:](?=\s)", ",", line.strip())
        digits_like = "sedm" in line or "tečka" in line      # čísla/adresa: raději po větách
        sc, a = (0.0, None) if digits_like else say(state, whole)
        scores = [sc]
        if (sc < 0.9 or a is None) and len(sentences(line)) > 1:     # záloha: věta po větě
            parts, scores = [], []
            for s in sentences(line):
                sc2, a2 = say(state, s)
                scores.append(sc2)
                parts += [a2, np.zeros(int(GAP * sr))]
            if a is None or min(scores) > sc:
                a = np.concatenate(parts[:-1])
            else:
                scores = [sc]
        a = room(a, sr)
        path = os.path.join(OUTDIR, f"{i:02d}.wav")
        save(path, a, sr)
        durs[i] = round(len(a) / sr, 3)
        print(f"{i:02d} {durs[i]:5.2f}s  shoda {min(scores):.2f}  {line}", flush=True)
    with open(os.path.join(OUTDIR, "durations.json"), "w") as f:
        json.dump(durs, f)
    for f in os.listdir(TMP):
        os.remove(os.path.join(TMP, f))
    os.rmdir(TMP)


if __name__ == "__main__":
    main(sys.argv[1])
