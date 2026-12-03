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
GAP = 0.22                         # pauza mezi větami (s)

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


def trim(a, sr, thr=0.012):
    idx = np.nonzero(np.abs(a) > thr * np.max(np.abs(a)) * 3)[0]
    if len(idx) == 0:
        return a
    pad = int(0.04 * sr)
    return a[max(0, idx[0] - pad): idx[-1] + pad]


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
    tts = TTSModel.load_model(config=CFG, temp=0.3)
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
            a = trim(tts.generate_audio(state, sentence).numpy(), sr)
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
    state = tts.get_state_for_audio_prompt(ref_sk)
    for rnd in range(2):                     # dvě kola: přízvuk se postupně počeští
        parts = []
        for s in sentences(BOOTSTRAP):
            parts += [say(state, s)[1], np.zeros(int(GAP * sr))]
        ref_cs = os.path.join(TMP, f"ref_cs{rnd}.wav")
        save(ref_cs, np.concatenate(parts), sr)
        state = tts.get_state_for_audio_prompt(ref_cs)

    # 2) jednotlivé řádky
    durs = []
    for i, line in enumerate(LINES):
        parts, scores = [], []
        for s in sentences(line):
            sc, a = say(state, s)
            scores.append(sc)
            parts += [a, np.zeros(int(GAP * sr))]
        a = np.concatenate(parts[:-1])
        path = os.path.join(OUTDIR, f"{i:02d}.wav")
        save(path, a, sr)
        durs.append(round(len(a) / sr, 3))
        print(f"{i:02d} {durs[-1]:5.2f}s  shoda {min(scores):.2f}  {line}", flush=True)
    with open(os.path.join(OUTDIR, "durations.json"), "w") as f:
        json.dump(durs, f)
    for f in os.listdir(TMP):
        os.remove(os.path.join(TMP, f))
    os.rmdir(TMP)


if __name__ == "__main__":
    main(sys.argv[1])
