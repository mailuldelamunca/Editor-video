"""
Test v8.4.0 — analiza melodiei (CPU, numpy): tempo, beat-uri, început de măsură, energie, secțiuni, pe semnale sintetice
cu tempo cunoscut (și cu o schimbare de tempo); cache. Fără ffmpeg, fără Resolve.
Rulare:  python test_v84_muzica.py
"""
import os, tempfile, time
import numpy as np
import muzica_beats as mb
from test_drona_durata import check

SR = mb.SR


def hit(y, t, kind, amp):
    i = int(t * SR)
    n = {"kick": int(0.12 * SR), "snare": int(0.10 * SR), "hat": int(0.03 * SR)}[kind]
    if i + n >= len(y):
        return
    k = np.arange(n) / SR
    rng = np.random.RandomState(int(t * 1000) % 1000)
    if kind == "kick":
        sig = np.sin(2 * np.pi * (140 * np.exp(-k * 30) + 45) * k) * np.exp(-k * 28)
    elif kind == "snare":
        sig = (rng.randn(n) * 0.6 + np.sin(2 * np.pi * 190 * k)) * np.exp(-k * 30)
    else:
        sig = rng.randn(n) * np.exp(-k * 120) * 0.5
    y[i:i + n] += amp * sig.astype(np.float32)


def song(bpm_a, bar_plan, bpm_b=None, switch_bar=None):
    """bar_plan = lista nivelurilor pe măsuri: 0 liniștit, 1 build, 2 puternic. Kick pe timpii 1 și 3 (mai tare pe 1)."""
    beats_t, t, bar_starts = [], 0.0, []
    for b, level in enumerate(bar_plan):
        bpm = bpm_b if (bpm_b and switch_bar is not None and b >= switch_bar) else bpm_a
        spb = 60.0 / bpm
        bar_starts.append(t)
        for k in range(4):
            beats_t.append((t + k * spb, k, level))
        t += 4 * spb
    y = np.zeros(int((t + 1.0) * SR), np.float32)
    for tt, k, level in beats_t:
        amp = {0: 0.15, 1: 0.45, 2: 0.9}[level]
        if k in (0, 2) and level >= 1 or (k == 0 and level == 0):
            hit(y, tt, "kick", amp * (1.0 if k == 0 else 0.7))
        if k in (1, 3) and level == 2:
            hit(y, tt, "snare", amp * 0.6)
        hit(y, tt + 0.5 * 60.0 / (bpm_a), "hat", amp * 0.3)
        hit(y, tt, "hat", amp * 0.2)
    return y, [b[0] for b in beats_t], bar_starts, t


def main() -> int:
    ok = True
    plan = [0] * 8 + [1] * 4 + [2] * 8 + [0] * 6 + [2] * 8 + [0] * 4
    y, beats_true, bars_true, total = song(124, plan)
    t0 = time.time()
    a = mb.analyze_audio(y)
    print(f"  analiză {total:.0f} s de muzică în {time.time() - t0:.1f} s; bpm {a['bpm']}, încredere {a['confidence']}, "
          f"{len(a['beats'])} beat-uri, {len(a['downbeats'])} măsuri")
    ok &= check(f"tempo {a['bpm']} ≈ 124 (±1,5)", abs(a["bpm"] - 124) <= 1.5)
    bt = np.array(a["beats"])
    err = [float(np.min(np.abs(bt - t))) for t in beats_true[8:-8]]
    ok &= check(f"≥ 90% din beat-urile reale găsite la ±35 ms (acum {np.mean(np.array(err) <= 0.035) * 100:.0f}%)", np.mean(np.array(err) <= 0.035) >= 0.9)
    dt = np.array(a["downbeats"])
    derr = [float(np.min(np.abs(dt - t))) for t in bars_true[2:-2]]
    ok &= check(f"începuturile de măsură găsite (≥ 85% la ±35 ms: {np.mean(np.array(derr) <= 0.035) * 100:.0f}%)", np.mean(np.array(derr) <= 0.035) >= 0.85)
    ok &= check("încredere mare pe o melodie cu beat clar", a["confidence"] >= 0.5 and mb.beat_confident(a))
    labs = [s["label"] for s in a["sections"]]
    print("  secțiuni:", [(s["label"], round(s["start"]), round(s["end"])) for s in a["sections"]])
    ok &= check("prima secțiune = intro, ultima = outro", labs[0] == "intro" and labs[-1] == "outro")
    ok &= check("cel puțin 2 refrene (drop) găsite", labs.count("drop") >= 2)
    first_drop = next(s for s in a["sections"] if s["label"] == "drop")
    real_drop = bars_true[12]
    ok &= check(f"primul refren începe aproape de cel real ({first_drop['start']:.1f} vs {real_drop:.1f} s, ±4 s)", abs(first_drop["start"] - real_drop) <= 4.0)
    ok &= check("secțiunile acoperă tot filmul, fără goluri", abs(a["sections"][0]["start"]) < 1e-6 and abs(a["sections"][-1]["end"] - a["duration"]) < 0.01
                and all(abs(x["end"] - z["start"]) < 1e-6 for x, z in zip(a["sections"], a["sections"][1:])))
    en = a["energy"]["values"]
    hop = a["energy"]["hop"]
    ok &= check("energia: refrenul mai puternic decât intro", np.mean(en[int(first_drop['start'] / hop):int(first_drop['end'] / hop)]) > np.mean(en[:int(first_drop['start'] / hop / 2)]) + 0.2)

    print("\nschimbare de tempo (100 → 124 BPM la jumătate)")
    y2, beats2, _, total2 = song(100, [2] * 20, bpm_b=124, switch_bar=10)
    a2 = mb.analyze_audio(y2)
    bt2 = np.array(a2["beats"])
    err2 = [float(np.min(np.abs(bt2 - t))) for t in beats2[4:-4]]
    ok &= check(f"beat-urile urmăresc ambele tempouri (≥ 85% la ±40 ms: {np.mean(np.array(err2) <= 0.04) * 100:.0f}%)", np.mean(np.array(err2) <= 0.04) >= 0.85)

    print("\nmelodie fără beat clar")
    rng = np.random.RandomState(3)
    pad = np.zeros(SR * 40, np.float32)
    for f in (220, 277, 330):
        pad += 0.2 * np.sin(2 * np.pi * f * np.arange(len(pad)) / SR).astype(np.float32)
    a3 = mb.analyze_audio(pad + 0.01 * rng.randn(len(pad)).astype(np.float32))
    ok &= check(f"pad lent fără percuție → încredere mică ({a3['confidence']}), montajul trece pe energie / fraze", not mb.beat_confident(a3))

    print("\ncache")
    with tempfile.TemporaryDirectory() as d:
        import wave
        p = os.path.join(d, "m.wav")
        with wave.open(p, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(y[: SR * 30], -1, 1) * 32000).astype("<i2").tobytes())
        t0 = time.time(); r1 = mb.analyze(p, cache=os.path.join(d, "c")); t1 = time.time() - t0
        t0 = time.time(); r2 = mb.analyze(p, cache=os.path.join(d, "c")); t2 = time.time() - t0
        ok &= check(f"prima analiză prin ffmpeg ({t1:.1f} s), a doua din cache ({t2:.2f} s), același rezultat", r1 == r2 and t2 < t1)
    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
