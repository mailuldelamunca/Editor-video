"""
Test v8.3.0 (faza B-1) — profilul de stil Film Principal: din planuri simulate → parametri; limite, minim de exemple,
reimport, „fără profil = ca acum”, nu suprascrie ce a scris omul de mână. Fără OpenCV, fără Resolve.
Rulare:  python test_v83_profil_film.py
"""
import os, tempfile
from dataclasses import fields
import film_principal as film
import antrenare_stil as st
from test_drona_durata import check


def fake_film(durs, trans="cut", cam_out=0.0):
    shots, t = [], 0.0
    for i, d in enumerate(durs):
        shots.append({"start": t, "end": t + d, "dur": d, "transition_in": "start" if i == 0 else trans,
                      "cam": 1.0, "change": 0.05, "cam_in": cam_out, "cam_out": cam_out})
        t += d
    return {"shots": shots}


def main() -> int:
    ok = True
    durs = [2.0, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0, 8.0] * 6               # 60 de planuri
    f1 = fake_film(durs)
    prof = st.build_profile({"a": f1}, "film_principal")
    p = prof["params"]
    print("  ", p)
    ok &= check("profil calculat din 60 de planuri", prof is not None and prof["stats"]["shots"] == 60)
    ok &= check("fiecare parametru în limite", all(st.LIMITS[k][0] <= v <= st.LIMITS[k][1] for k, v in p.items() if k in st.LIMITS))
    ok &= check("ordinea: shortest ≤ calm_min ≤ shot_min ≤ scene_max ≤ shot_max",
                p["shot_shortest"] <= p["calm_min_shot"] <= p["shot_min"] <= p["scene_max_shot"] <= p["shot_max"])
    ok &= check("niciun plan sub 1,5 s (shot_shortest ≥ 1,5)", p["shot_shortest"] >= 1.5)
    ok &= check("doar tăieturi → transition_frames 0", p["transition_frames"] == 0)
    ok &= check("film cu dizolvări → transition_frames 8",
                st.build_profile({"a": fake_film(durs, "dissolve")}, "film_principal")["params"]["transition_frames"] == 8)

    ok &= check("prea puține planuri (10) → fără profil", st.build_profile({"a": fake_film(durs[:10])}, "film_principal") is None)
    ok &= check("raport pentru lipsa profilului spune de ce", "Prea puține" in st.report(None))
    ok &= check("raport conține parametrii și nota despre dublă", "shot_min" in st.report(prof) and "dublă" in st.report(prof))

    print("\naplicare")
    base = film.FilmOptions()
    ok &= check("fără profil = exact ca acum", st.apply_profile(base, None) == base and base.style_profile is None)
    new = st.apply_profile(base, prof)
    ok &= check("parametrii învățați intră în FilmOptions", new.shot_max == p["shot_max"] and new.piece_seconds == p["piece_seconds"])
    ok &= check("profilul e păstrat în opțiuni", new.style_profile is prof)
    hand = film.FilmOptions(shot_max=12.0)
    mine = st.apply_profile(hand, prof)
    ok &= check("nu suprascrie ce a scris omul de mână (shot_max 12 rămâne)", mine.shot_max == 12.0 and mine.shot_min == p["shot_min"])
    others = [f.name for f in fields(base) if f.name not in set(p) | {"style_profile"}]
    ok &= check("restul opțiunilor neatinse", all(getattr(new, n) == getattr(base, n) for n in others))

    print("\nHighlights")
    hp = st.build_profile({"h": fake_film([0.8, 1.2, 1.5, 2.0, 2.5, 3.0] * 8)}, "highlights")
    ok &= check(f"Highlights: ritm în secunde {hp['params']}", 0.5 <= hp["params"]["short_seconds"] <= hp["params"]["long_seconds"] <= 8)

    print("\npăstrare + reimport")
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "x", "profil_stil.json")
        store = st.load_store(path)
        ok &= check("magazin gol la început", store["films"] == {} and store["profiles"] == {})
        st.add_film(store, "nunta1", "film_principal", f1)
        st.add_film(store, "high1", "highlights", fake_film([1.0, 1.5, 2.0] * 15))
        prof1 = st.learn(store, "film_principal")
        st.save_store(store, path)
        again = st.load_store(path)
        ok &= check("salvat și citit la loc", again["profiles"]["film_principal"]["params"] == prof1["params"] and not os.path.exists(path + ".tmp"))
        ok &= check("profilurile sunt separate pe tip", "highlights" not in again["profiles"])
        st.add_film(again, "nunta1", "film_principal", fake_film([2.0] * 40))        # același id → înlocuit
        ok &= check("film reimportat îl înlocuiește (1 film, nu 2)", len(again["films"]) == 2 and again["films"]["nunta1"]["analysis"]["shots"][0]["dur"] == 2.0)
        st.remove_film(again, "nunta1")
        ok &= check("după scoatere nu mai există profil", st.learn(again, "film_principal") is None and "film_principal" not in again["profiles"])
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{stricat")
        ok &= check("fișier stricat → magazin gol, fără excepție", st.load_store(path)["films"] == {})

    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
