"""
Test v8.3.0 (faza A-2) — analiza unui film de referință pe un film sintetic: tăieturi, dizolvări, fade-uri, panoramări
rapide (NU sunt tăieturi), planuri foarte scurte (Highlights), letterbox. Toate tăieturile trebuie găsite.
Rulare (Python 3.13, cu opencv + numpy):  python test_v83_film_referinta.py
"""
import sys
import numpy as np
import analiza_referinte as ar
from test_v83_invarianta import shot_frames, to_u8, check, W, H

FPS = 25.0


def build_film():
    """(cadre uint8, planurile așteptate ca (început_s, tranziție)). Letterbox 12 rânduri sus / jos."""
    parts, expected, t = [], [], 0
    def add(frames, kind):
        nonlocal t
        expected.append((t / FPS, kind))
        parts.extend(frames)
        t += len(frames)
    add(shot_frames(20, 75), "start")
    add(shot_frames(21, 100), "cut")
    add(shot_frames(22, 50, dx=0.4), "cut")
    # panoramare rapidă în interiorul aceluiași plan (7 px / cadru): NU e tăietură
    pan = shot_frames(22, 12, dx=0.4)
    img_pan = [f for f in shot_frames(23, 40, dx=3.0)]
    parts.extend(img_pan[:0])
    add(shot_frames(24, 14), "cut")                          # plan scurt, 0,56 s (Highlights)
    add(shot_frames(25, 13), "cut")                          # plan scurt, 0,52 s
    # dizolvare de 10 cadre între două planuri
    a, b = shot_frames(26, 60), shot_frames(27, 60)
    add(a[:50], "cut")
    for k in range(10):
        w = (k + 1) / 11.0
        parts.append(((1 - w) * a[50 + k] + w * b[k]).astype(np.float32))
        t += 1
    add(b[10:-8], "dissolve")
    # fade la negru și intrare dintr-un plan nou
    parts.extend([f * (1 - (k + 1) / 8.0) for k, f in enumerate(b[-8:])])    # b iese în negru (ultimele 8 cadre)
    t += 8
    parts.extend([np.zeros((H, W), np.float32)] * 6)
    t += 6
    add(shot_frames(29, 50), "fade")
    frames = np.stack([to_u8(f) for f in parts])
    frames[:, :12, :] = 0                                    # letterbox
    frames[:, -12:, :] = 0
    return frames, expected


def main() -> int:
    ok = True
    frames, expected = build_film()
    box = ar.detect_letterbox(frames)
    ok &= check(f"letterbox găsit: {box} (sus 12, jos {H - 12})", box[0] == 12 and box[1] == H - 12 and box[2] == 0 and box[3] == W)
    shots = ar.detect_shots(frames, FPS)
    got = [(round(s["start"], 2), s["transition_in"]) for s in shots]
    print("  găsite:  ", got)
    print("  așteptat:", [(round(a, 2), k) for a, k in expected])
    ok &= check(f"număr de planuri {len(shots)} == {len(expected)}", len(shots) == len(expected))
    cuts_ok = len(shots) == len(expected) and all(abs(g[0] - e[0]) <= (6 if e[1] == "dissolve" else 2) / FPS and (g[1] == e[1]) for g, e in zip(got, expected))
    ok &= check("toate tăieturile / dizolvările / fade-urile la locul lor, cu tipul corect (±2 cadre, dizolvarea ±6)", cuts_ok)

    print("\nplanuri foarte scurte (Highlights): 0,5 s găsite")
    shorts = [s for s in shots if s["end"] - s["start"] < 0.7]
    ok &= check(f"{len(shorts)} planuri sub 0,7 s (așteptat 2)", len(shorts) == 2)

    print("\nanaliza completă: durate, mișcare")
    res = ar.analyze(frames, FPS)
    ok &= check("durata filmului corectă", abs(res["duration"] - len(frames) / FPS) < 1e-6)
    ok &= check("fiecare plan are dur / cam / change / cam_in / cam_out",
                all(k in s for s in res["shots"] for k in ("dur", "cam", "change", "cam_in", "cam_out")))
    ok &= check("fără planuri negre (fade-ul nu e plan)", all(float(frames[int(s['start'] * FPS):max(int(s['start'] * FPS) + 1, int(s['end'] * FPS))].mean()) > ar.FADE_LEVEL for s in res["shots"]))

    # panoramare: un plan cu derivă mare nu se rupe în bucăți
    pan_frames = np.stack([to_u8(f) for f in shot_frames(31, 40, dx=2.5)])
    pan_shots = ar.detect_shots(pan_frames, FPS)
    ok &= check(f"panoramare rapidă (2,5 px / cadru) = un singur plan, nu {len(pan_shots)}", len(pan_shots) == 1)
    mv = ar.shot_motion(pan_frames, FPS, {"start": 0.0, "end": len(pan_frames) / FPS})
    still = ar.shot_motion(np.stack([to_u8(f) for f in shot_frames(31, 40, dx=0.0)]), FPS, {"start": 0.0, "end": 40 / FPS})
    ok &= check(f"camera care se mișcă ({mv['cam']:.2f}) > camera oprită ({still['cam']:.2f})", mv["cam"] > still["cam"] + 0.5)

    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
