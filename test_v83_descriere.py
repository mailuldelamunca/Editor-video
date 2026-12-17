"""
Test v8.3.0 (faza A-3) — descrierea planurilor cu AI local (simulat), cache, momente netezite cu ordinea zilei,
corecturi, tabelul de verificare, raportul HTML. Fără Ollama, fără Resolve; ffmpeg real pe un film sintetic.
Rulare (Python 3.13):  python test_v83_descriere.py
"""
import os, tempfile, json
import numpy as np, cv2
import referinte_descriere as rd
import analiza_referinte as ar
import antrenare_stil as st
from test_drona_durata import check
from test_v83_film_referinta import build_film


def main() -> int:
    ok = True
    with tempfile.TemporaryDirectory() as d:
        mp4 = os.path.join(d, "film.mp4")
        film, _ = build_film()
        vw = cv2.VideoWriter(mp4, cv2.VideoWriter_fourcc(*"mp4v"), 25, (160, 90), False)
        for f in film:
            vw.write(f)
        vw.release()
        analysis = ar.analyze(film, 25.0)
        n = len(analysis["shots"])
        calls = []
        seq = ["getting_ready_bride", "getting_ready_bride", "venue_details", "ceremony", "ceremony", "ceremony",
               "getting_ready_bride", "dancing"]                       # un „getting_ready” rătăcit în ceremonie

        def chat(model, system, user, images=(), schema=None):
            calls.append((system, list(images), schema))
            k = len(calls) - 1
            return {"subject": "bride", "shot": "medium", "camera": "static", "subject_moves": False, "emotional": False,
                    "bride_in_dress": True, "people": True, "quality": 9, "note": "mireasa",
                    "moment": seq[k % len(seq)], "slow_motion_look": False, "text_overlay": False}

        out = os.path.join(d, "desc")
        desc = rd.describe_shots(mp4, analysis, "ffmpeg", "m", chat=chat, cache_dir=out, frames_out=os.path.join(d, "cadre"))
        ok &= check(f"{n} planuri descrise cu un singur apel pe plan", len(desc) == n and len(calls) == n)
        ok &= check("instrucțiunea cere ignorarea gradării / balansului / expunerii",
                    "IGNORE color, grading, white balance, exposure" in calls[0][0] and "quality to 5" in calls[0][0])
        ok &= check("schema are moment / slow_motion_look / text_overlay", {"moment", "slow_motion_look", "text_overlay"} <= set(calls[0][2]["properties"]))
        ok &= check("cadre trimise: JPG existent (1-2 pe plan, bandă neagră tăiată)", all(os.path.exists(p) and 1 <= len(c[1]) <= 2 for c in calls for p in c[1]))
        before = len(calls)
        rd.describe_shots(mp4, analysis, "ffmpeg", "m", chat=chat, cache_dir=out, frames_out=os.path.join(d, "cadre"))
        ok &= check("a doua oară totul vine din cache (0 apeluri noi)", len(calls) == before)
        cancel_calls = []
        rd.describe_shots(mp4, analysis, "ffmpeg", "alt-model", chat=lambda *a, **k: cancel_calls.append(1) or chat(*a, **k),
                          cache_dir=out, cancelled=lambda: len(cancel_calls) >= 2, frames_out=os.path.join(d, "cadre"))
        ok &= check("Anulează oprește și păstrează ce s-a făcut (alt model = alt cache)", len(cancel_calls) == 2)

        print("\nmomente")
        sm = rd.smooth_moments(["getting_ready_bride", "venue_details", "ceremony", "ceremony", "getting_ready_bride", "ceremony", "dancing"])
        ok &= check(f"un moment rătăcit înapoi în ordinea zilei e netezit: {sm}", sm[4] == "ceremony" and sm[0] == "getting_ready_bride" and sm[-1] == "dancing")
        ok &= check("„oriunde” (locație) ia rangul din jur", sm[1] in ("getting_ready_bride", "ceremony"))
        ok &= check("mirele rămâne mire în pregătiri", rd.smooth_moments(["getting_ready_groom", "getting_ready_groom"]) == ["getting_ready_groom"] * 2)

        rows = rd.build_table(analysis, desc, "film_principal")
        rows_h = rd.build_table(analysis, desc, "highlights")
        ok &= check("Highlights NU se netezește (momentele ghicite rămân)", [r["moment"] for r in rows_h] == [r["moment_guess"] for r in rows_h])
        ok &= check("tabelul are un rând pe plan, cu subiect / mărime / moment", len(rows) == n and all(r["subject"] and r["moment"] for r in rows))
        ok &= check("planurile nedescrise se văd (verified False)", not rd.verified(rd.build_table(analysis, {}, "film_principal")) and rd.verified(rows))

        print("\ncorecturi + raport")
        os.environ["APPDATA"] = d
        s0 = rows[0]["start"]
        rd.save_correction("film1", s0, subject="venue", moment="ceremony")
        corr = rd.load_corrections("film1")
        rows2 = rd.build_table(analysis, desc, "film_principal", corr)
        ok &= check("corectura omului bate AI-ul și se ține minte", rows2[0]["subject"] == "venue" and rows2[0]["moment"] == "ceremony" and rows2[0]["corrected"])
        rep = rd.html_report("Test", mp4, analysis, rows2, os.path.join(d, "r", "t.html"))
        txt = open(rep, encoding="utf-8").read()
        ok &= check("raport HTML cu miniaturi, local", txt.count("<tr>") == n + 1 and "file:///" in txt)

        print("\nde la tabel la profil")
        ana2 = rd.apply_table(analysis, rows2)
        ok &= check("planurile verificate primesc moment / subiect", all("moment" in s for s in ana2["shots"]) and ana2["verified"])
        many = {"shots": [{"dur": 3.0 + (i % 5), "transition_in": "cut", "cam_in": 0, "cam_out": 0,
                           "moment": ["ceremony", "getting_ready_bride", "portraits", "reception"][i % 4]} for i in range(80)]}
        prof = st.build_profile({"a": many}, "film_principal")
        ok &= check("profilul ține partea fiecărui moment și church_seconds din ea", prof["moments"]["ceremony"]["share"] > 0 and 180 <= prof["params"]["church_seconds"] <= 720)
        ok &= check("raportul spune părțile momentelor", "Momente (partea din film)" in st.report(prof))
    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
