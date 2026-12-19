"""
Test v8.2.0 — regia vizuală pe o scenă: corecturile omului peste AI, ordinea grupurilor (locație → machiaj și
coafură → detalii → îmbrăcat → look), fără jump cut-uri (același subiect + aceeași mărime la rând), cel mult 4 detalii
statice pe moment, larg → detaliu, tăietura pe mișcare, racordul pe acțiune, capetele cu camera oprită tăiate, cel mult
6 s pe cadru, Slow-Mo pe tot filmul (max 15, doar First Look / ședință / dans, nu la rând, nu la început; 25p / 50p = 50%),
alternativele pe V2 / V3 dezactivate.
Fără Ollama și fără Resolve (descrierile AI sunt date de test).
Rulare:  python test_v82_regie_vizuala.py
"""
import os, tempfile
from datetime import datetime, timedelta
from media_organizer import MomentCluster, stars_of
from resolve_timeline import TimelineOptions, build_plan, SYNC_METADATA
import film_principal as film
import regie_vizuala as rv
from test_timeline_plan import mk
from test_drona_durata import check, touch

T0 = datetime(2026, 6, 25, 9, 0, 0)
FPS = 5


def curve(dur, move=None, act=None):
    """Mișcare simulată: cameră care se mișcă uniform spre dreapta în intervalul `move`, acțiune în `act`."""
    n = int(dur * FPS) + 1
    cdx, subj = [0.0] * n, [0.05] * n
    if move:
        for k in range(int(move[0] * FPS), min(n, int(move[1] * FPS))):
            cdx[k] = -0.6
    if act:
        for k in range(int(act[0] * FPS), min(n, int(act[1] * FPS))):
            subj[k] = 0.6
    th = [((i * 37) % 255) for i in range(144)]
    return {"sample_fps": FPS, "duration": dur, "motion": [0.01] * n, "dx": [0.0] * n, "dy": [0.0] * n,
            "thumbs": [th] * 3, "cam_dx": cdx, "cam_dy": [0.0] * n, "cam_zoom": [0.0] * n, "subj": subj}


def run():
    ok = True
    print("1. tăietura pe mișcare")
    c = rv.Curve.from_motion(curve(10, move=(3, 9)))
    w = rv.action_window(c, 10, 4.0)
    ok &= check(f"bucata cade în mișcarea camerei ({w.start:.1f}–{w.end:.1f})", w.start >= 3 and w.end <= 9.01
                and w.kind == "mișcare de cameră")
    ok &= check("direcția camerei: spre dreapta", w.direction == "dreapta")
    c2 = rv.Curve.from_motion(curve(5, move=(0, 4.2)))
    w2 = rv.Window(0.5, 4.9, 1.0, "camera pornește / se oprește", None, None)
    t, why = rv.trim_stops(c2, w2)
    ok &= check(f"capătul cu camera oprită tăiat ({why})", t.end < 4.9 and t.end - t.start >= 3.5 - 1e-6)
    c3 = rv.Curve.from_motion(curve(10, act=(2, 8)))
    w3 = rv.action_window(c3, 10, 4.0)
    ok &= check("camera stă: bucata cade în acțiunea din cadru", w3.kind == "acțiune în cadru" and w3.start >= 1.9)

    print("2. AI-ul citit corect")
    v = rv.Visual.from_dict({"subject": "bride", "shot": "close", "note": "Close-up of 'BRIDE' letters on wall."})
    ok &= check("literele „BRIDE” fără oameni nu sunt mireasa", v.subject == "accessories")
    v = rv.Visual.from_dict({"subject": "bride", "shot": "medium", "note": "Bride in robe smiling",
                             "bride_in_dress": False})
    ok &= check("mireasa în halat = pregătiri (machiaj)", v.subject == "makeup")
    v = rv.Visual.from_dict({"subject": "makeup", "shot": "medium", "note": "Bride ready", "bride_in_dress": True})
    ok &= check("mireasa în rochie = look-ul final", v.subject == "bride")

    print("3. scena")
    d = tempfile.mkdtemp()
    specs = [("V_room", "room", "wide", 7), ("V_dress1", "dress", "wide", 8), ("V_dress2", "dress", "close", 7),
             ("V_dress3", "dress", "close", 6), ("V_dress4", "dress", "medium", 6), ("V_dress5", "dress", "close", 9),
             ("V_dress6", "dress", "close", 5), ("V_shoes", "shoes", "close", 8), ("V_make1", "makeup", "close", 8),
             ("V_make2", "makeup", "medium", 7), ("V_cry", "makeup", "medium", 7), ("V_dressing", "dressing", "medium", 8),
             ("V_look", "bride", "wide", 8), ("V_blur", "shoes", "close", 2), ("V_letters", "accessories", "close", 7)]
    files = [mk(touch(d, f"{n}.mp4"), "Video", 10.0, T0 + timedelta(seconds=20 * k), dev="CamA", fps=50.0)
             for k, (n, *_r) in enumerate(specs)]
    for f in files:
        f.channels = 2
    cl = [MomentCluster(1, "01_Pregatiri_Mireasa", files[0].start_time, files[-1].start_time, "Orange", files)]
    base = build_plan(cl, TimelineOptions(sync_mode=SYNC_METADATA))
    clips = sorted((it for it in base.items if it.kind == "video"), key=lambda c: c.record_sec)
    vis = {}
    for f, (n, subj, shot, q) in zip(files, specs):
        vis[f.path] = rv.Visual(subject=subj, shot=shot, quality=q, note=n, emotional=(n == "V_cry"), people=True)
    md = {f.path: curve(10, move=(1, 9)) for f in files}
    for k, f in enumerate(files):                    # miniaturi diferite: fiecare clip alt unghi
        for t in md[f.path]["thumbs"]:
            t[:] = [((i * (41 + 13 * k)) % 255) for i in range(144)]
    curves = {p: rv.Curve.from_motion(x) for p, x in md.items()}
    motion = film.Motion(md)
    corr = {os.path.normcase(files[-1].path): {"subject": "room"}}     # omul: literele = atmosfera
    plan = rv.scene_plan("01_Pregatiri_Mireasa", clips, vis, curves, 200.0, motion.thumbs, film._corr, stars_of,
                         corrections=corr)
    names = [sh.clip.media.filename[:-4] for sh in plan.shots]
    groups = [sh.group for sh in plan.shots]
    order = [g for g, _l, _s in rv.PREP_GROUPS]
    ok &= check(f"grupurile în ordinea cerută ({' → '.join(dict.fromkeys(groups))})",
                [order.index(g) for g in groups] == sorted(order.index(g) for g in groups))
    ok &= check("corectura omului: literele la locație, după cadrul larg", names[:2] == ["V_room", "V_letters"])
    dress = [sh for sh in plan.shots if sh.visual.subject == "dress"]
    ok &= check(f"rochia: un cadru pe mărime ({len(dress)}), de la larg la detaliu",
                len(dress) <= 3 and len({s.visual.shot for s in dress}) == len(dress)
                and [rv.SHOT_ORDER[s.visual.shot] for s in dress] == sorted(rv.SHOT_ORDER[s.visual.shot] for s in dress))
    props = [sh for sh in plan.shots if sh.visual.subject in rv.PROP_SUBJECTS]
    ok &= check(f"detaliile statice: cel mult 4 pe moment ({len(props)})", 0 < len(props) <= 4)
    ok &= check("niciun jump cut (același subiect și aceeași mărime la rând)",
                not any(a.visual.subject == b.visual.subject and a.visual.shot == b.visual.shot
                        for a, b in zip(plan.shots, plan.shots[1:])))
    mk_ = [sh.clip.media.filename[:-4] for sh in plan.shots if sh.visual.subject == "makeup"]
    ok &= check(f"machiajul: ambele cadre medii pe V1, dar nu lipite ({', '.join(mk_)})",
                {"V_make2", "V_cry"} <= set(mk_))
    ok &= check("calitate 2/10: lăsat deoparte", any(c.media.filename.startswith("V_blur") for c, _w in plan.dropped))
    ok &= check("cel mult 6 s pe cadru", max(sh.tl_len for sh in plan.shots) <= 6.0 + 1e-6)
    ok &= check("Pregătirile: fără Slow-Mo (nu la începutul filmului)",
                rv.apply_slowmo([plan], curves, stars_of) == 0 and all(sh.speed == 1.0 for sh in plan.shots))
    ok &= check("alternativele = restul clipurilor bune", len(plan.alternatives) + len(plan.shots) + len(plan.dropped)
                == len(clips))

    print("4. povestea (First Look): ordinea filmării, racordul pe acțiune, Slow-Mo")
    fl = [("F_venue", "venue", "wide", False, None), ("F_groom1", "groom", "wide", False, (5.0, 5.6)),
          ("F_groom2", "groom", "close", False, (1.4, 2.0)), ("F_bride", "bride", "wide", True, None),
          ("F_couple1", "couple", "medium", True, None), ("F_couple2", "couple", "close", True, None),
          ("F_hug", "people", "medium", True, None)]
    T1 = T0 + timedelta(hours=3)
    f2 = [mk(touch(d, f"{n}.mp4"), "Video", 10.0, T1 + timedelta(seconds=15 * k), dev="CamA", fps=50.0)
          for k, (n, *_r) in enumerate(fl)]
    for f in f2:
        f.channels = 2
    cl2 = [MomentCluster(1, "04_First_Look", f2[0].start_time, f2[-1].start_time, "Orange", f2)]
    base2 = build_plan(cl2, TimelineOptions(sync_mode=SYNC_METADATA))
    clips2 = sorted((it for it in base2.items if it.kind == "video"), key=lambda c: c.record_sec)
    vis2, md2 = {}, {}
    for k, (f, (n, subj, shot, emo, act)) in enumerate(zip(f2, fl)):
        vis2[f.path] = rv.Visual(subject=subj, shot=shot, quality=8, note=n, emotional=emo, people=True,
                                 subject_moves=act is not None)
        md2[f.path] = curve(10, act=act or (2, 8))
        for t in md2[f.path]["thumbs"]:
            t[:] = [((i * (43 + 17 * k)) % 255) for i in range(144)]
    curves2 = {p: rv.Curve.from_motion(x) for p, x in md2.items()}
    plan2 = rv.scene_plan("04_First_Look", clips2, vis2, curves2, 60.0, film.Motion(md2).thumbs, film._corr, stars_of)
    n2 = [sh.clip.media.filename[:-4] for sh in plan2.shots]
    ok &= check(f"povestea în ordinea filmării ({' → '.join(n2)})", n2 == sorted(n2, key=lambda x: [r[0] for r in fl].index(x)))
    g1 = next(sh for sh in plan2.shots if sh.clip.media.filename.startswith("F_groom1"))
    g2 = next(sh for sh in plan2.shots if sh.clip.media.filename.startswith("F_groom2"))
    ok &= check(f"racord pe acțiune: mirele larg iese pe gest ({g1.window.end:.1f} s), detaliul intră pe același gest "
                f"({g2.window.start:.1f} s)", "racord pe acțiune" in g2.why and 4.9 <= g1.window.end <= 5.7
                and 1.0 <= g2.window.start <= 1.9)
    n_slow = rv.apply_slowmo([plan2], curves2, stars_of, max_total=15)
    slow = [k for k, sh in enumerate(plan2.shots) if sh.speed != 1.0]
    ok &= check(f"Slow-Mo: {n_slow} cadre, niciunul în primele 2, niciodată două la rând, 50% la 50p",
                n_slow >= 1 and min(slow) >= 2 and all(b - a > 1 for a, b in zip(slow, slow[1:]))
                and all(abs(plan2.shots[k].speed - 0.5) < 1e-9 for k in slow))
    p3 = rv.scene_plan("04_First_Look", clips2, vis2, curves2, 60.0, film.Motion(md2).thumbs, film._corr, stars_of)
    ok &= check("Slow-Mo: plafonul pe tot filmul", rv.apply_slowmo([p3], curves2, stars_of, max_total=1) == 1)

    print("5. timeline-ul scenei")
    tl = rv.scene_timeline(plan, base)
    v1 = sorted((it for it in tl.items if it.kind == "video" and it.track_index == 1), key=lambda i: i.record_sec)
    ok &= check("V1 fără goluri", all(abs(a.record_sec + a.length_sec - b.record_sec) < 1e-6 for a, b in zip(v1, v1[1:])))
    alts = [it for it in tl.items if it.kind == "video" and it.track_index >= 2]
    ok &= check("alternativele dezactivate, pe V2+, în zona scenei",
                alts and all(not a.enabled for a in alts) and all(a.record_sec + a.length_sec <= tl.total_seconds + 0.01
                                                                  for a in alts))
    tl2 = rv.scene_timeline(plan2, base2)
    ok &= check("sunetul Slow-Mo pe pista lui, dezactivat", any(it.kind == "audio" and not it.enabled and
                                                               it.track_key == rv.SCENE_SLOW for it in tl2.items))
    ok &= check("fără sunet extern: crossfade-uri pe sunetul camerei",
                any(it.xfade_frames == 8 and it.track_key == rv.SCENE_CAMERA for it in tl.items))
    ok &= check("fără piste de sunet goale", all(any(it.kind == "audio" and it.track_index == i + 1 for it in tl.items)
                                                 for i in range(len(tl.audio_tracks))))

    print("6. în Film Principal: scena vizuală, fără Cross Dissolve, alternativele pe V2+")
    fo = film.FilmOptions(target_seconds=60.0, min_seconds=10.0, visuals=vis2)
    fp = film.build_film_plan(base2, cl2, {}, fo, motion=film.Motion(md2))
    v1f = [it for it in fp.items if it.kind == "video" and it.track_index == 1]
    ok &= check(f"V1 = cadrele scenei ({len(v1f)})", 4 <= len(v1f) <= len(fl))
    ok &= check("fără Cross Dissolve", not any(it.transition_frames for it in fp.items))
    ok &= check("alternativele dezactivate pe V2+", all(not it.enabled for it in fp.items
                                                       if it.kind == "video" and it.track_index >= 2))
    ok &= check("Slow-Mo cel mult 15, sunetul lui dezactivat",
                sum(1 for it in v1f if it.speed != 1.0) <= 15 and all(
                    not it.enabled for it in fp.items if it.kind == "audio" and it.speed != 1.0))
    ok &= check("raportul spune regia vizuală", any("analiza vizuală" in n for n in fp.notes))

    print("7. Întâmpinarea și Restaurantul (regie vizuală doar fără vorbire)")
    ok &= check("Restaurantul: grupurile locul → detaliile → oamenii", rv.groups_for("07_Restaurant") is rv.RESTAURANT_GROUPS)
    ok &= check("Întâmpinarea: povestea în ordinea filmării", rv.groups_for("03_Întâmpinare_Oaspeți") is rv.STORY_GROUPS)
    ok &= check("Întâmpinarea / Restaurantul primesc analiza vizuală, dansul nu",
                film.visual_candidate("03_Întâmpinare_Oaspeți") and film.visual_candidate("07_Restaurant")
                and not film.visual_candidate("08_Dansul_Miresei"))
    rs = [("R_people", "people", "wide"), ("R_venue", "venue", "wide"), ("R_couple", "couple", "medium"),
          ("R_table", "accessories", "close"), ("R_room", "room", "medium")]
    T2 = T0 + timedelta(hours=8)
    f3 = [mk(touch(d, f"{n}.mp4"), "Video", 10.0, T2 + timedelta(seconds=15 * k), dev="CamA", fps=25.0)
          for k, (n, *_r) in enumerate(rs)]
    for f in f3:
        f.channels = 2
    cl3 = [MomentCluster(1, "07_Restaurant", f3[0].start_time, f3[-1].start_time, "Orange", f3)]
    base3 = build_plan(cl3, TimelineOptions(sync_mode=SYNC_METADATA))
    vis3, md3 = {}, {}
    for k, (f, (n, subj, shot)) in enumerate(zip(f3, rs)):
        vis3[f.path] = rv.Visual(subject=subj, shot=shot, quality=8, note=n, people=subj in ("couple", "people"))
        md3[f.path] = curve(10, move=(1, 9))
        for t in md3[f.path]["thumbs"]:
            t[:] = [((i * (47 + 19 * k)) % 255) for i in range(144)]
    fo3 = film.FilmOptions(target_seconds=60.0, min_seconds=10.0, visuals=vis3)
    quiet = film.choose(base3, cl3, [], fo3, motion=film.Motion(md3))
    sc3 = [sc for _x, sc in quiet["scenes"]]
    # v8.8.0: la Restaurant / Petrecere ordinea filmării e strictă (cauză → efect), nu ordinea pe grupuri
    t3 = [sh.clip.record_sec + sh.window.start - sh.clip.src_in_sec for sc in sc3 for sh in sc.shots]
    ok &= check(f"Restaurantul fără vorbire: regie vizuală, în ordinea filmării ({len(t3)} cadre)",
                len(sc3) == 1 and t3 and t3 == sorted(t3))
    v3 = sorted((it for it in base3.items if it.kind == "video"), key=lambda c: c.record_sec)
    talk = [film.Span(v3[1].record_sec + 0.5, v3[1].record_sec + 9.5, "vă mulțumim tuturor că sunteți aici", f3[1].path),
            film.Span(v3[2].record_sec + 0.5, v3[2].record_sec + 6.0, "să ne trăiască mirii", f3[2].path)]
    talky = film.choose(base3, cl3, talk, fo3, motion=film.Motion(md3))
    ok &= check("Restaurantul cu discursuri: vorbirea întâi, fără regie vizuală",
                not talky["scenes"] and any("are vorbire" in n for n in talky["notes"]))
    print("\nREZULTAT:","TOATE TESTELE AU TRECUT" if ok else "AU FOST ERORI")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
