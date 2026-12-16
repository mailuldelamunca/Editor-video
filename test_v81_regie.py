"""
Test v8.1.0 — regia Filmului Principal: dublele de la Pregătiri, Slow-Mo (50p / 100p → 25p) cu sunetul dezactivat pe pista
lui, minimul de 3,5 s în momentele calme, tăietura pe mișcare, legarea mișcărilor de cameră (tranziție), crossfade-urile
pe ambient și aplicarea lor în Resolve (simulat). Analiza reală cu OpenCV rulează doar dacă Python 3.13 o are, pe un
video generat de ffmpeg (o panoramare cunoscută).
Rulare:  python test_v81_regie.py
"""
import json, os, subprocess, tempfile
from datetime import datetime, timedelta
from media_organizer import MomentCluster, set_wow_stars
from resolve_timeline import TimelineOptions, build_plan, SYNC_METADATA, FFMPEG_BIN, apply_item_effects
import film_principal as film
from test_timeline_plan import mk
from test_drona_durata import check, touch

# comportamentul v8.1.0 (din v8.2.0 implicitele sunt altele: fără duble scoase, fără Cross Dissolve, Slow-Mo doar
# în First Look / ședință / dans, max 15)
V81 = dict(dedupe=True, transition_frames=5, slow_moments=".", slowmo_max=999)

T0 = datetime(2026, 6, 25, 11, 0, 0)
FPS = 5


def series(dur, peaks=(), pan=None, thumb=None):
    """Date de mișcare simulate: mișcare mică, vârfuri la secundele din `peaks`, panoramare (dx pe sample) într-un
    interval, miniaturi date."""
    n = int(dur * FPS) + 1
    motion = [0.01] * n
    for p in peaks:
        for k in range(max(0, int(p * FPS) - 2), min(n, int(p * FPS) + 3)):
            motion[k] = 0.06
    dx = [0.0] * n
    if pan:
        a, b, v = pan
        for k in range(int(a * FPS), min(n, int(b * FPS) + 1)):
            dx[k] = v
    thumb = thumb or [((i * 37) % 255) for i in range(144)]
    return {"v": 1, "sample_fps": FPS, "duration": dur, "motion": motion, "dx": dx, "dy": [0.0] * n,
            "thumbs": [thumb, thumb, thumb]}


def day(d):
    """Pregătiri (50p, cu 3 duble la rând + 4 clipuri diferite), Restaurant (2 camere, 25p, vorbire), ambiental."""
    t = lambda s: T0 + timedelta(seconds=s)
    prep = []
    for k in range(3):                                         # dublele: aceeași compoziție, la 20 s una de alta
        prep.append(mk(touch(d, f"P_dubla{k}.mp4"), "Video", 12.0, t(20 * k), dev="CamA", fps=50.0))
    for k in range(4):
        prep.append(mk(touch(d, f"P_alt{k}.mp4"), "Video", 12.0, t(200 + 60 * k), dev="CamA", fps=50.0))
    slow100 = mk(touch(d, "P_100p.mp4"), "Video", 12.0, t(500), dev="CamA", fps=100.0)
    talk = mk(touch(d, "P_vorbeste.mp4"), "Video", 12.0, t(560), dev="CamA", fps=50.0)
    prep += [slow100, talk]
    rest = [mk(touch(d, f"R_A{k}.mp4"), "Video", 60.0, t(3600 + 60 * k), dev="CamA") for k in range(5)] + \
           [mk(touch(d, f"R_B{k}.mp4"), "Video", 60.0, t(3602 + 60 * k), dev="CamB") for k in range(5)]
    amb = mk(touch(d, "AMB.wav"), "Audio", 4000.0, t(0), cat="Recorder_Ambiental", dev="H6")
    lav = mk(touch(d, "LAV.wav"), "Audio", 4000.0, t(0), cat="Lavaliere", dev="Deity")
    for f in rest:
        f.channels = None
    for f in prep:                                             # clipurile de la Pregătiri au sunetul camerei
        f.channels = 2
    clusters = [MomentCluster(1, "01_Pregatiri_Mireasa", prep[0].start_time, prep[-1].start_time, "Orange",
                              prep + [amb, lav]),
                MomentCluster(2, "07_Restaurant", rest[0].start_time, rest[-1].start_time, "Navy", rest)]
    return clusters, prep, rest, slow100, talk, amb, lav


class FakeItem:
    def __init__(self, ok_align=("center",)):
        self.calls, self.ok_align = [], ok_align

    def SetSpeed(self, opt):
        self.calls.append(("speed", opt))
        return True

    def SetClipEnabled(self, on):
        self.calls.append(("enabled", on))
        return True

    def AddTransition(self, opt):
        self.calls.append(("transition", opt))
        return object() if opt.get("alignment") in self.ok_align else None


def run():
    ok = True
    print("1. mișcarea, direcția, asemănarea")
    m = film.Motion({"x.mp4": series(10, peaks=[3], pan=(8, 10, -6))})
    v = type("V", (), {})()
    clip = film.PlacedClip(media=type("M", (), {"path": "x.mp4", "filename": "x.mp4"})(), kind="video", track_key="A",
                           record_sec=100.0, src_in_sec=0.0, length_sec=10.0, moment="m", color="Orange")
    ok &= check("vârful de mișcare se vede (×6 față de obișnuit)", (m.level(clip, 102.8, 103.2) or 0) > 4)
    ok &= check("panoramarea: camera spre dreapta", film.pan_direction(*m.pan(clip, 108.4, 110)) == "dreapta")
    ok &= check("fără panoramare: nicio direcție", film.pan_direction(*m.pan(clip, 100, 102)) is None)
    ok &= check("tăietura se mută pe vârful de mișcare",
                abs(film.action_cut(104.0, 101, 107, lambda t: m.level(clip, t - .2, t + .2)) - 103.0) < 0.45)
    flat = film.Motion({"x.mp4": series(10)})
    ok &= check("nemișcat: tăietura rămâne", film.action_cut(104.0, 101, 107,
                                                             lambda t: flat.level(clip, t - .2, t + .2)) == 104.0)

    d = tempfile.mkdtemp()
    clusters, prep, rest, slow100, talk, amb, lav = day(d)
    base = build_plan(clusters, TimelineOptions(sync_mode=SYNC_METADATA))
    other = [((i * 91 + 17) % 255) for i in range(144)]
    mdata = {}
    for k, f in enumerate(prep):
        same = f.filename.startswith("P_dubla")
        th = None if same else [((i * (53 + 7 * k)) % 255) for i in range(144)]
        mdata[f.path] = series(12, peaks=[1.0, 10.5], pan=(10.5, 12, -9) if f.filename == "P_alt0.mp4" else
                               (0, 1.0, -9) if f.filename == "P_alt1.mp4" else None, thumb=th)
    for f in rest:
        mdata[f.path] = series(60, peaks=[p for p in range(5, 60, 7)])
    motion = film.Motion(mdata)
    seg = lambda t0, t1, text: [t0, t1, text]
    off = (talk.start_time - T0).total_seconds()
    tr = {lav.path: {"duration": 4000, "segments": [seg(off + 2, off + 8, "uite ce frumos e aici")] +
                     [seg(3600 + 5 * k, 3604 + 5 * k, "mulțumim tuturor că ați venit") for k in range(50)]}}
    scores = {os.path.normcase(prep[1].path): 9, os.path.normcase(prep[0].path): 4}
    opts = film.FilmOptions(**V81, target_seconds=8 * 60.0, min_seconds=2 * 60.0, ai_scores=scores,
                            ai_categories={os.path.normcase(slow100.path): "details"},   # întâi la Slow-Mo
                            rituals_path=os.path.join(d, "r.json"))

    print("2. dublele de la Pregătiri")
    vids = [it for it in base.items if it.kind == "video" and it.moment == "01_Pregatiri_Mireasa"]
    keep, notes = film.drop_duplicates(vids, motion, opts)
    names = {v.media.filename for v in keep}
    ok &= check("din 3 duble rămâne una: cea cu scorul AI cel mai bun", "P_dubla1.mp4" in names
                and not {"P_dubla0.mp4", "P_dubla2.mp4"} & names)
    ok &= check("clipurile diferite rămân toate", all(f"P_alt{k}.mp4" in names for k in range(4)))
    set_wow_stars(prep[2], 2)
    keep2, _n = film.drop_duplicates(vids, motion, opts)
    ok &= check("dubla cu stele câștigă", "P_dubla2.mp4" in {v.media.filename for v in keep2})
    prep[2].wow_stars = 0
    keep3, _n = film.drop_duplicates(vids, motion, film.FilmOptions(**V81))
    ok &= check("fără scoruri: rămâne ultima dublă", "P_dubla2.mp4" in {v.media.filename for v in keep3})

    print("3. Slow-Mo")
    cover = film.union([(s[0], s[1]) for s in tr[lav.path]["segments"]])
    bv = {it.media.filename: it for it in base.items if it.kind == "video"}
    cover = [(a + (bv["P_vorbeste.mp4"].record_sec - off), b + (bv["P_vorbeste.mp4"].record_sec - off))
             for a, b in cover[:1]]
    ok &= check("50p fără vorbire, la Pregătiri → 50%", film.slow_speed(bv["P_alt0.mp4"], "01_Pregatiri_Mireasa",
                                                                        cover, opts) == 0.5)
    ok &= check("100p → 25%", film.slow_speed(bv["P_100p.mp4"], "01_Pregatiri_Mireasa", cover, opts) == 0.25)
    ok &= check("cu vorbire → viteză normală", film.slow_speed(bv["P_vorbeste.mp4"], "01_Pregatiri_Mireasa",
                                                              cover, opts) == 1.0)
    ok &= check("25p → viteză normală", film.slow_speed(bv["R_A0.mp4"], "01_Pregatiri_Mireasa", [], opts) == 1.0)
    ok &= check("50p în alt moment, fără categorie AI → normal",
                film.slow_speed(bv["P_alt0.mp4"], "07_Restaurant", [], opts) == 1.0)
    cat = film.FilmOptions(**V81, ai_categories={os.path.normcase(prep[3].path): "details"})
    ok &= check("categoria AI „details” → Slow-Mo și în alt moment",
                film.slow_speed(bv["P_alt0.mp4"], "07_Restaurant", [], cat) == 0.5)

    print("4. planul filmului cu regia")
    log = []
    plan = film.build_film_plan(base, clusters, tr, opts, log=log.append, motion=motion)
    text = "\n".join(log)
    pv = [it for it in plan.items if it.kind == "video"]
    slow = [it for it in pv if it.speed != 1.0]
    ok &= check(f"bucăți Slow-Mo pe V1 ({len(slow)})", slow and all(it.track_index == 1 for it in slow))
    ok &= check("100p la 25%", any(it.media is slow100 and abs(it.speed - 0.25) < 1e-9 for it in slow))
    ok &= check("clipul cu vorbire NU e încetinit", not any(it.media is talk and it.speed != 1.0 for it in pv))
    sa = [it for it in plan.items if it.kind == "audio" and it.track_key == film.SLOW_TRACK]
    ok &= check("sunetul Slow-Mo pe pista lui, dezactivat, încetinit la fel",
                sa and all((not it.enabled) and it.speed in (0.5, 0.25) for it in sa)
                and film.SLOW_TRACK in plan.audio_tracks)
    ok &= check("sub Slow-Mo nu merge sunet extern", not any(
        it.kind == "audio" and it.media in (amb, lav) and any(s.record_sec <= it.record_sec < s.record_sec + s.length_sec
                                                               for s in slow) for it in plan.items))
    prep_pv = [it for it in pv if it.moment == "01_Pregatiri_Mireasa" and it.sync_info != "🟡 Cuprins, întreg"]
    n_slow_prep = sum(1 for it in prep_pv if it.speed != 1.0)
    ok &= check(f"Slow-Mo cu măsură: {n_slow_prep} din {len(prep_pv)} planuri (cel mult ~30% + 1)",
                n_slow_prep <= max(1, round(0.3 * len(prep_pv))) + 1)
    calm = [it for it in pv if it.moment == "01_Pregatiri_Mireasa"]
    ok &= check(f"momentul calm: niciun cadru sub 3,5 s (min {min(it.length_sec for it in calm):.2f})",
                min(it.length_sec for it in calm) >= 3.5 - 1e-6)
    ok &= check("dublele scoase din film", not any(it.media.filename in ("P_dubla0.mp4", "P_dubla2.mp4") for it in pv)
                and "Duble scoase" in text)
    ok &= check("legătura de direcție: tranziție la clipul următor",
                any(it.media.filename == "P_alt1.mp4" and it.transition_frames == 5 for it in pv))
    amb_items = [it for it in plan.items if it.kind == "audio" and it.media is amb]
    ok &= check("crossfade-uri pe ambient", any(it.xfade_frames == 8 for it in amb_items))
    ok &= check("fără crossfade pe lavalieră", not any(it.xfade_frames for it in plan.items
                                                        if it.kind == "audio" and it.media is lav))
    ok &= check("tăieturi mutate pe mișcare la 2 camere", "mutate pe mișcare" in text)
    ok &= check("raportul spune regia", "Slow-Mo" in text and "crossfade" in text)
    ok &= check("nicio gaură pe V1", abs(sum(it.length_sec for it in pv) - plan.total_seconds) < 0.5)
    plain = film.build_film_plan(base, clusters, tr, opts)
    ok &= check("fără analiza de mișcare: filmul se face oricum", plain.total_seconds > 60
                and "fără analiza de mișcare" in "\n".join(plain.notes))

    print("5. Resolve simulat: viteza, dezactivarea, tranzițiile")
    items = [(FakeItem(), slow[0]), (FakeItem(), sa[0]),
             (FakeItem(ok_align=("right",)), next(it for it in pv if it.transition_frames)),
             (FakeItem(), next(it for it in amb_items if it.xfade_frames))]
    res = apply_item_effects(None, items)
    sp = [c for c in items[0][0].calls if c[0] == "speed"]
    ok &= check("SetSpeed cu procentul, fără ripple", sp and sp[0][1]["Percentage"] in (50.0, 25.0)
                and sp[0][1]["RippleTimeline"] is False)
    ok &= check("sunetul: SetSpeed + SetClipEnabled(False)",
                ("enabled", False) in items[1][0].calls and any(c[0] == "speed" for c in items[1][0].calls))
    tv = [c[1] for c in items[2][0].calls if c[0] == "transition"]
    ok &= check("tranziția video: Cross Dissolve 5 cadre, încearcă și alte alinieri",
                tv[0]["type"] == "Cross Dissolve" and tv[0]["duration"] == 5 and len(tv) == 2 and res["transitions"] == 1)
    ta = [c[1] for c in items[3][0].calls if c[0] == "transition"]
    ok &= check("crossfade audio: Cross Fade +3 dB 8 cadre", ta[0]["category"] == "audio" and ta[0]["duration"] == 8)

    print("6. analiza reală (OpenCV în Python 3.13), pe un video generat cu o panoramare spre dreapta")
    py = film.find_python()
    cv = film.check_motion(py) if py else None
    if not cv:
        print("  sarit (Python 3.13 nu are OpenCV)")
    else:
        vid = os.path.join(d, "pan.mp4")
        subprocess.run([FFMPEG_BIN, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x360:rate=25:d=4",
                        "-vf", "crop=480:270:x='t*150':y=40", "-c:v", "libx264", "-pix_fmt", "yuv420p", vid], check=True)
        data = film.run_motion([vid], opts, work_dir=os.path.join(d, "cache"))
        info = data["files"].get(vid)
        ok &= check(f"analiza a rulat (OpenCV {cv})", bool(info) and not data["errors"])
        if info:
            fake = film.PlacedClip(media=type("M", (), {"path": vid, "filename": "pan.mp4"})(), kind="video",
                                   track_key="A", record_sec=0.0, src_in_sec=0.0, length_sec=4.0, moment="m",
                                   color="Orange")
            mm = film.Motion(data["files"])
            ok &= check(f"panoramarea spre dreapta recunoscută ({mm.pan(fake, 0.5, 3.5)[0]:.0f} px)",
                        film.pan_direction(*mm.pan(fake, 0.5, 3.5)) == "dreapta")
            again = film.run_motion([vid], opts, work_dir=os.path.join(d, "cache"), log=lambda m: None)
            ok &= check("a doua oară vine din cache", again["files"].get(vid) == info)
    print("\nREZULTAT:", "TOATE TESTELE AU TRECUT" if ok else "AU FOST ERORI")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
