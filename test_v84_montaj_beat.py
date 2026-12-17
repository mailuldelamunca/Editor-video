"""
Test v8.4.0 — montajul pe beat: rețeaua de tăieturi (pe cadre la 25p, pe beat-uri, ultimul plan = sfârșitul melodiei),
fără beat clar (secunde pe secțiuni), Speech-uri (fraze întregi, la început de măsură, pe părți liniștite) și ducking.
Fără ffmpeg, fără Resolve.  Rulare:  python test_v84_montaj_beat.py
"""
import random
import numpy as np
import muzica_beats as mb
import montaj_beat as mt
from dataclasses import dataclass
from test_drona_durata import check
from test_v84_muzica import song


@dataclass
class S:
    start: float
    end: float
    text: str
    source: str = "lav1"


def on_frame(x, fps=25.0):
    return abs(x * fps - round(x * fps)) < 1e-3


def main() -> int:
    ok = True
    plan = [0] * 8 + [1] * 4 + [2] * 8 + [0] * 6 + [2] * 8 + [0] * 4
    y, beats_true, _, total = song(124, plan)
    a = mb.analyze_audio(y)
    rng = random.Random(5)
    avail = [rng.uniform(1.5, 7.0) for _ in range(400)]
    g = mt.build_cut_grid(a, avail)
    cuts = g["cuts"]
    print(f"  {len(cuts)} planuri, mod {g['mode']}, sfârșit {g['end']:.2f} s, sărite {len(g['skipped'])}")
    ok &= check("modul „beat” (melodia are beat clar)", g["mode"] == "beat")
    ok &= check("încep la 0 și sunt lipite, fără goluri", abs(cuts[0]["start"]) < 1e-9 and all(abs(c["start"] + c["length"] - d["start"]) < 1e-6 for c, d in zip(cuts, cuts[1:])))
    ok &= check("toate începuturile și lungimile pe cadre (25p)", all(on_frame(c["start"]) and on_frame(c["length"]) for c in cuts))
    ok &= check(f"ultimul plan se termină odată cu melodia ({cuts[-1]['start'] + cuts[-1]['length']:.2f} vs {g['end']:.2f})",
                g["reached_end"] and abs(cuts[-1]["start"] + cuts[-1]["length"] - g["end"]) < 1e-6)
    ok &= check("niciun plan peste cât se poate lua din clip", all(c["length"] <= avail[c["clip"]] + 1e-6 for c in cuts))
    ok &= check("niciun plan sub 0,4 s (în afară de ultimul)", all(c["length"] >= mt.MIN_SHOT - 1e-6 for c in cuts[:-1]))
    bt = np.array(beats_true)
    inner = [c["start"] for c in cuts[1:]]
    near = [float(np.min(np.abs(bt - t))) <= 1.5 / 25 for t in inner]
    ok &= check(f"≥ 90% din tăieturi cad pe beat-urile reale (±1,5 cadre): {np.mean(near) * 100:.0f}%", np.mean(near) >= 0.9)

    by = {}
    for c in cuts:
        by.setdefault(c["section"], []).append(c["length"])
    print("  durata medie pe secțiune:", {k: round(float(np.mean(v)), 2) for k, v in by.items()})
    ok &= check("refrenul (drop) are planuri mai scurte decât intro / outro", np.mean(by["drop"]) < np.mean(by["intro"]) and np.mean(by["drop"]) < np.mean(by["outro"]))
    b = [c for c in cuts if c["section"] == "build"]
    ok &= check("în build-up planurile se scurtează (accelerare)", len(b) >= 3 and b[-1]["length"] < b[0]["length"])
    ok &= check("planurile lungi se termină la început de măsură (majoritatea)", np.mean([c["on_beat"] for c in cuts]) >= 0.9)

    print("\nclipuri prea scurte și rămase fără clipuri")
    g2 = mt.build_cut_grid(a, [0.1] + avail[:50])
    ok &= check("clipul de 0,1 s (sub un beat) e sărit, nu întins", 0 in g2["skipped"] and all(c["clip"] != 0 for c in g2["cuts"]))
    g3 = mt.build_cut_grid(a, avail[:5])
    ok &= check("prea puține clipuri: filmul se oprește, spune că nu a ajuns la capăt", not g3["reached_end"] and len(g3["cuts"]) == 5)
    g4 = mt.build_cut_grid(a, avail, total=30.0)
    ok &= check("durata impusă (30 s) respectată", abs(g4["cuts"][-1]["start"] + g4["cuts"][-1]["length"] - 30.0) < 1e-6)

    print("\nfără beat clar")
    pad = np.zeros(22050 * 40, np.float32)
    for f in (220, 277, 330):
        pad += 0.2 * np.sin(2 * np.pi * f * np.arange(len(pad)) / 22050).astype(np.float32)
    ap = mb.analyze_audio(pad + 0.01 * np.random.RandomState(3).randn(len(pad)).astype(np.float32))
    gp = mt.build_cut_grid(ap, avail)
    ok &= check(f"mod „seconds”, planuri pe cadre, ajunge la capăt ({len(gp['cuts'])} planuri)", gp["mode"] == "seconds" and gp["reached_end"]
                and all(on_frame(c["start"]) and on_frame(c["length"]) for c in gp["cuts"]))

    print("\nSpeech-uri")
    spans = [S(10.0, 13.0, "Te iubesc și promit că voi fi lângă tine."), S(13.3, 17.0, "În fiecare zi, la bine și la greu."),
             S(40.0, 41.0, "Bun."), S(60.0, 66.0, "Mulțumesc tuturor că sunteți aici, dragi prieteni și familie."),
             S(100.0, 125.0, "o frază prea lungă " * 10)]
    cand = mt.speech_candidates(spans)
    ok &= check(f"fraze întregi 3–15 s ({len(cand)}): cele scurte / prea lungi lipsesc", len(cand) == 2 and all(3 <= p.length <= 15 for p in cand))
    ok &= check("segmentele apropiate se lipesc într-o frază (10.0–17.0)", any(abs(p.start - 10.0) < 1e-6 and abs(p.end - 17.0) < 1e-6 for p in cand))
    ok &= check("cuvintele-cheie ridică scorul", cand[0].score > 0 and "iubesc" in cand[0].text.lower() + cand[1].text.lower())
    lengths = [p.length for p in cand] + [8.0, 8.0]
    pl = mt.place_speeches(lengths, a)
    print("  plasate:", [(i, round(s, 2)) for i, s in pl])
    downs = np.array(a["downbeats"])
    ok &= check("toate la început de măsură (downbeat) și pe cadre", all(float(np.min(np.abs(downs - s))) <= 1.0 / 25 + 1e-6 and on_frame(s) for _, s in pl))
    ok &= check("fără suprapuneri, cu pauză ≥ 6 s", all(pl[k + 1][1] >= pl[k][1] + lengths[pl[k][0]] + 6.0 - 1e-6 for k in range(len(pl) - 1)))
    quiet = [mt.section_at(a["sections"], s)["label"] for _, s in pl]
    ok &= check(f"pe părți liniștite, nu peste refren: {quiet}", all(q != "drop" for q in quiet))
    ok &= check("nimic în primele 8 s și nimic după sfârșitul melodiei", all(s >= 8.0 and s + lengths[i] <= a["duration"] for i, s in pl))

    print("\nducking")
    env = mt.duck_envelope([(20.0, 8.0), (28.8, 6.0)], duck_db=-12.0, attack=0.3, release=0.8, total=60.0)
    ok &= check("sub Speech: −12 dB; departe: 0 dB", abs(mt.gain_at(env, 24.0) + 12) < 1e-6 and mt.gain_at(env, 5.0) == 0.0 and mt.gain_at(env, 55.0) == 0.0)
    ok &= check("coboară ÎNAINTE de Speech (atac 0,3 s) și revine după (0,8 s)", mt.gain_at(env, 19.7) == 0.0 and mt.gain_at(env, 19.85) < -3 and mt.gain_at(env, 35.2) < -3 and abs(mt.gain_at(env, 36.0)) < 1e-6)
    ok &= check("pauza dintre Speech-uri (0,8 s) e mai scurtă decât atac + revenire → muzica rămâne jos", mt.gain_at(env, 28.5) < -11)
    ok &= check("duck 0 dB = fără plic (poți dezactiva)", mt.duck_envelope([(20.0, 8.0)], duck_db=0.0) == [])
    sig = np.ones(60 * 1000, np.float32)
    out = mt.apply_duck(sig, 1000, env)
    ok &= check("semnalul: −12 dB sub Speech (×0,251), neschimbat în rest", abs(out[24000] - 10 ** (-12 / 20)) < 1e-3 and abs(out[5000] - 1.0) < 1e-6)
    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
