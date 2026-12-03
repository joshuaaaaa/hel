"""Mluvené slovo k videu – český hlas Piper (cs_CZ-jirka-medium), offline.

Spuštění:  python3 narration.py /cesta/k/cs_CZ-jirka-medium.onnx
Vytvoří narration/NN.wav pro každý záběr a narration/durations.json.
Texty jsou psané foneticky tam, kde by hlas cizí názvy přečetl špatně.
"""
import json
import os
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, "narration")

# jeden řádek na záběr (stejné pořadí jako SHOTS v montage.py)
LINES = [
    "Helektros. Montáž fotovoltaiky na rodinný dům. Fotovoltaika na klíč na jižní Moravě.",
    "Vyrážíme na montáž.",
    "Vlastní vozový park. Působíme po celé jižní Moravě.",
    "Zkušená montážní parta, s více než desetiletou praxí.",
    "Příjezd na místo realizace.",
    "Příprava a zajištění pracoviště.",
    "Montáž panelů na střechu. Panely Džinko, Longi a Džej Ej Solar.",
    "Precizní uchycení každého panelu.",
    "Zapojení střídače a rozvaděče.",
    "Hotovo. Elektrárna vyrábí.",
    "Naše realizace v Jihomoravském kraji.",
    "Vlastní elektřina ze slunce. Spokojení zákazníci po celé jižní Moravě.",
    "A na závěr náš výrobek Solar Aj. Chytrý dotykový displej k vaší fotovoltaice.",
    "Výroba, spotřeba, baterie i tok energie, přehledně a v reálném čase.",
    "Spotové ceny elektřiny po hodinách, i nejlevnější hodiny na dnešek a zítřek.",
    "Ovládání střídače přímo z displeje. Přetoky do sítě, režimy i profily.",
    "Úspory uvidíte v korunách, den po dni i za celý měsíc.",
    "A Solar Aj mini. Malá krabička, která zapne bojler, když je elektřina nejlevnější.",
    "Helektros. Fotovoltaika na klíč. Poradna: sedm sedm pět, osm šest dva, osm sedm dva. "
    "Helektros tečka cé zet.",
]


def trim(path, thr=0.01):
    import numpy as np
    with wave.open(path) as w:
        p = w.getparams()
        x = np.frombuffer(w.readframes(p.nframes), dtype=np.int16)
    idx = np.nonzero(np.abs(x) > thr * 32768)[0]
    pad = int(0.05 * p.framerate)
    x = x[max(0, idx[0] - pad): idx[-1] + pad]
    with wave.open(path, "wb") as w:
        w.setparams(p)
        w.writeframes(x.tobytes())


def main(model):
    os.makedirs(OUTDIR, exist_ok=True)
    durs = []
    for i, text in enumerate(LINES):
        path = os.path.join(OUTDIR, f"{i:02d}.wav")
        subprocess.run([sys.executable, "-m", "piper", "-m", model, "-f", path,
                        "--length-scale", "0.9", "--sentence-silence", "0.2"],
                       input=text.encode("utf-8"), check=True, capture_output=True)
        trim(path)
        with wave.open(path) as w:
            d = w.getnframes() / w.getframerate()
        durs.append(round(d, 3))
        print(f"{i:02d} {d:5.2f}s  {text}")
    with open(os.path.join(OUTDIR, "durations.json"), "w") as f:
        json.dump(durs, f)


if __name__ == "__main__":
    main(sys.argv[1])
