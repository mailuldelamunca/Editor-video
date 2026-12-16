"""
Test v8.2.0 (în lucru) — regia vizuală pe o scenă: corecturile omului peste AI, ordinea grupurilor (locație → machiaj și
coafură → detalii → îmbrăcat → look), cel mult 4 cadre pe obiect, larg → detaliu, tăietura pe mișcare, capetele cu camera
oprită tăiate, cel mult 6 s pe cadru, Slow-Mo doar pe emoție (25p / 50p = 50%), alternativele pe V2 / V3 dezactivate.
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
    ok &= check(f"rochia: cel mult 4 cadre ({len(dress)}), de la larg la detaliu",
                len(dress) <= 4 and [rv.SHOT_ORDER[s.visual.shot] for s in dress] ==
                sorted(rv.SHOT_ORDER[s.visual.shot] for s in dress))
    ok &= check("calitate 2/10: lăsat deoparte", any(c.media.filename.startswith("V_blur") for c, _w in plan.dropped))
    ok &= check("cel mult 6 s pe cadru", max(sh.tl_len for sh in plan.shots) <= 6.0 + 1e-6)
    slow = [sh for sh in plan.shots if sh.speed != 1.0]
    ok &= check("Slow-Mo doar pe emoție, 50% la 50p", [s.clip.media.filename[:-4] for s in slow] == ["V_cry"]
                and abs(slow[0].speed - 0.5) < 1e-9)
    ok &= check("alternativele = restul clipurilor bune", len(plan.alternatives) + len(plan.shots) + len(plan.dropped)
                == len(clips))

    print("4. timeline-ul scenei")
    tl = rv.scene_timeline(plan, base)
    v1 = sorted((it for it in tl.items if it.kind == "video" and it.track_index == 1), key=lambda i: i.record_sec)
    ok &= check("V1 fără goluri", all(abs(a.record_sec + a.length_sec - b.record_sec) < 1e-6 for a, b in zip(v1, v1[1:])))
    alts = [it for it in tl.items if it.kind == "video" and it.track_index >= 2]
    ok &= check("alternativele dezactivate, pe V2+, în zona scenei",
                alts and all(not a.enabled for a in alts) and all(a.record_sec + a.length_sec <= tl.total_seconds + 0.01
                                                                  for a in alts))
    ok &= check("sunetul Slow-Mo pe pista lui, dezactivat", any(it.kind == "audio" and not it.enabled and
                                                               it.track_key == rv.SCENE_SLOW for it in tl.items))
    ok &= check("fără sunet extern: crossfade-uri pe sunetul camerei",
                any(it.xfade_frames == 8 and it.track_key == rv.SCENE_CAMERA for it in tl.items))
    ok &= check("fără piste de sunet goale", all(any(it.kind == "audio" and it.track_index == i + 1 for it in tl.items)
                                                 for i in range(len(tl.audio_tracks))))
    print("\nREZULTAT:", "TOATE TESTELE AU TRECUT" if ok else "AU FOST ERORI")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
