"""
Test pentru Varianta 08: „🎬 Generează Film Principal” (film_principal.py + transcriere_whisper.py).
Whisper e SIMULAT (nu se transcrie nimic real), cu o excepție: dacă Python 3.13 are faster-whisper, o probă scurtă
cu modelul `tiny` pe un ton generat de ffmpeg verifică drumul întreg (proces separat, DLL-urile CUDA).
Rulare:  python test_v80_film.py
"""
import json, os, subprocess, sys, tempfile, time
from datetime import datetime, timedelta
from media_organizer import MomentCluster, set_scene_role, set_wow_stars
from resolve_timeline import TimelineOptions, build_plan, SYNC_METADATA, TimelineCancelled, FFMPEG_BIN
import film_principal as film
import transcriere_whisper as tw
from test_timeline_plan import mk
from test_drona_durata import check, touch

T0 = datetime(2026, 6, 25, 14, 0, 0)


def day(d):
    """Ceremonie (2 camere, 10 min, vorbire), pauză fără vorbire, dansul mirilor (fără vorbire), plus lavalieră, DJ și
    ambiental care acoperă toată ziua."""
    t = lambda s: T0 + timedelta(seconds=s)
    cer = [mk(touch(d, f"A_cer{k}.mp4"), "Video", 120.0, t(120 * k), dev="CamA") for k in range(5)] + \
          [mk(touch(d, f"B_cer{k}.mp4"), "Video", 120.0, t(120 * k + 5), dev="CamB") for k in range(5)]
    pause = [mk(touch(d, f"A_pauza{k}.mp4"), "Video", 120.0, t(900 + 120 * k), dev="CamA") for k in range(3)]
    dance = [mk(touch(d, "A_dans.mp4"), "Video", 180.0, t(1500), dev="CamA"),
             mk(touch(d, "B_dans.mp4"), "Video", 180.0, t(1502), dev="CamB")]
    lav = mk(touch(d, "LAV1.wav"), "Audio", 1800.0, t(0), cat="Lavaliere", dev="Deity")
    dj = mk(touch(d, "DJ.wav"), "Audio", 1800.0, t(0), cat="Recorder_DJ", dev="DJ")
    amb = mk(touch(d, "AMB.wav"), "Audio", 1800.0, t(0), cat="Recorder_Ambiental", dev="H6")
    for f in cer + pause + dance:
        f.channels = None
    clusters = [MomentCluster(1, "05_Ceremonie", cer[0].start_time, cer[-1].start_time, "Orange", cer + [lav, dj, amb]),
                MomentCluster(2, "06_Pauza", pause[0].start_time, pause[-1].start_time, "Navy", pause),
                MomentCluster(3, "08_Dansul_Mirilor", dance[0].start_time, dance[-1].start_time, "Purple", dance)]
    return clusters, cer, pause, dance, lav, dj, amb


def fake_transcripts(lav, dj):
    """Vorbire la ceremonie: fraze de 4 s la fiecare 5 s, între 60 și 540 s (lavalieră); DJ: un toast scurt la 1000 s."""
    segs = [[60 + 5 * k, 64 + 5 * k, "promit să te iubesc " + "cuvânt " * 6] for k in range(96)]
    return {lav.path: {"duration": 1800, "segments": segs},
            dj.path: {"duration": 1800, "segments": [[1000, 1006, "sănătate mirilor, să trăiască"]]}}


def vids(plan):
    return [it for it in plan.items if it.kind == "video"]


def ritual_checks(d, base, clusters, lav, dj):
    """Slujba ortodoxă (cu greșeli de Whisper) și catolică pe lavalieră; listele din fișierul utilizatorului."""
    ok = True
    ok &= check("fără diacritice", film.norm_text("Se cunună robul lui Dumnezeu!") == "se cununa robul lui dumnezeu")
    hit = lambda text, ph: film._hit(film.norm_text(text).split(), ph)
    ok &= check("„se logodește robul” nu e încununarea", not hit("Se logodește robul lui Dumnezeu", "se cununa robul lui dumnezeu"))
    ok &= check("„vase de piatră” nu e „casă de piatră”", not hit("erau acolo șase vase din piatră", "casa de piatra"))
    ok &= check("greșeli mici de Whisper iertate", hit("se cunona robu lui Dumnezeu", "se cununa robul lui dumnezeu")
                and hit("din epistola către Feseni", "efeseni") and hit("Isaie dănțuiește", "isaia dantuieste"))
    fill = [[60 + 5 * k, 64 + 5 * k, "rugăciune lungă pentru miri " + "cuvânt " * 6] for k in range(96)]
    ortho = {100: "Binecuvântată este împărțăția Tatălui", 160: "Se logodește robul lui Dumnezeu Andrei",
             220: "ai gând bun și nesilit de nimeni", 300: "Se cunună roaba lui Dumnezeu", 330: "Se cunona robu lui Dumnezeu",
             420: "Isaia dănțuiește, Fecioara a avut în pântece", 425: "Isaia dănțuiește",
             480: "Mărit să fii mire ca Avraam", 520: "casă de piatră"}
    segs = [x for x in fill if not any(x[0] <= t < x[1] + 1 for t in ortho)] + [[t, t + 4, txt] for t, txt in ortho.items()]
    tr = {lav.path: {"duration": 1800, "segments": sorted(segs)}, dj.path: {"duration": 1800, "segments": []}}
    rpath = os.path.join(d, "ritualuri.json")
    log = []
    plan = film.build_film_plan(base, clusters, tr, film.FilmOptions(rituals_path=rpath), log=log.append)
    text = "\n".join(log)
    ok &= check("fișierul cu cuvintele slujbei se creează", os.path.exists(rpath))
    ok &= check("ortodoxă ghicită din transcriere", "ortodoxă / greco-catolică (ghicită" in text)
    for name in ("Punerea verighetelor", "Întrebarea de consimțământ", "Încununarea", "Dansul lui Isaia",
                 "Ridicarea cununiilor", "Începutul slujbei"):
        ok &= check(f"găsit: {name}", f"✔ {name}" in text)
    ok &= check("negăsit: Paharul comun (scris în raport)", "✘ Paharul comun" in text)
    lav_off = [it for it in base.items if it.media is lav][0]
    off = lav_off.record_sec - lav_off.src_in_sec
    cer = [(it.record_sec, it.length_sec) for it in vids(plan) if it.moment == "05_Ceremonie"]
    dur = sum(l for _r, l in cer)
    ok &= check(f"biserica are 7 min ({dur / 60:.1f})", 6.9 * 60 < dur < 7.1 * 60)
    kept, _y, _n = film.choose_intervals(base, clusters, film.spans_on_timeline(base, tr),
                                         film.FilmOptions(rituals_path=rpath))
    inside = lambda t: any(a <= t + off <= b for a, b in kept)
    ok &= check("încununarea, Isaia, verighetele și consimțământul sunt în film",
                all(inside(t + 2) for t in (160, 220, 300, 420)))
    # catolică, aleasă de mână, cu frazele adăugate de utilizator
    import json as _json
    data = _json.load(open(rpath, encoding="utf-8"))
    for st in data["catolica"]["pasi"]:
        if st["cheie"] == "juraminte":
            st["fraze"].append("ma leg in fata altarului")
    _json.dump(data, open(rpath, "w", encoding="utf-8"), ensure_ascii=False)
    cat = {120: "Ați venit aici fără nicio constrângere?", 200: "Eu mă leg în fața altarului",
           260: "Ce Dumnezeu a unit, omul să nu despartă", 300: "Primește acest inel", 500: "Mergeți în pace"}
    segs = [x for x in fill if not any(x[0] <= t < x[1] + 1 for t in cat)] + [[t, t + 4, txt] for t, txt in cat.items()]
    tr = {lav.path: {"duration": 1800, "segments": sorted(segs)}, dj.path: {"duration": 1800, "segments": []}}
    log = []
    film.choose_intervals(base, clusters, film.spans_on_timeline(base, tr),
                          film.FilmOptions(rituals_path=rpath, ceremony="catolica"), log=log.append)
    text = "\n".join(log)
    ok &= check("catolică aleasă de tine", "catolică (aleasă de tine)" in text)
    ok &= check("fraza adăugată de utilizator găsește jurămintele", "✔ Jurămintele" in text)
    ok &= check("intenția, „ce Dumnezeu a unit”, verighetele, finalul găsite",
                all(f"✔ {n}" in text for n in ("Întrebările de intenție", "„Ce Dumnezeu a unit…”",
                                                 "Binecuvântarea și punerea verighetelor", "Rugăciunea și binecuvântarea")))
    log = []
    film.choose_intervals(base, clusters, film.spans_on_timeline(base, tr), film.FilmOptions(rituals_path=rpath),
                          log=log.append)
    ok &= check("catolică ghicită din transcriere", "catolică (ghicită" in "\n".join(log))
    return ok


def run():
    ok = True
    os.environ["APPDATA"] = tempfile.mkdtemp()          # fișierul cu cuvintele slujbei nu atinge datele reale
    print("1. intervale")
    ok &= check("union", film.union([(0, 2), (1, 3), (5, 6)]) == [(0, 3), (5, 6)])
    ok &= check("subtract", film.subtract([(0, 10)], [(2, 3), (5, 7)]) == [(0, 2), (3, 5), (7, 10)])
    ok &= check("intersect", film.intersect([(0, 10)], [(2, 3), (8, 12)]) == [(2, 3), (8, 10)])

    d = tempfile.mkdtemp()
    clusters, cer, pause, dance, lav, dj, amb = day(d)
    base = build_plan(clusters, TimelineOptions(sync_mode=SYNC_METADATA))
    print("2. sursele de vorbire")
    src = film.speech_sources(base)
    ok &= check("lavaliera și DJ-ul se transcriu, ambientalul nu", set(src) == {lav.path, dj.path})

    print("3. planul filmului")
    tr = fake_transcripts(lav, dj)
    set_scene_role(pause[1], "cuprins")
    set_wow_stars(cer[3], 1)
    opts = film.FilmOptions(target_seconds=30 * 60.0, min_seconds=25 * 60.0)
    log = []
    plan = film.build_film_plan(base, clusters, tr, opts, log=log.append)
    v = vids(plan)
    names = [it.media.filename for it in v]
    dance_len = sum(it.length_sec for it in v if it.moment == "08_Dansul_Mirilor")
    ok &= check("dansul mirilor (fără vorbire) intră întreg, obligatoriu", abs(dance_len - 182.0) < 0.5)
    y = [it for it in v if it.media is pause[1]]
    ok &= check("🟡 Cuprins: clipul întreg, netăiat", len(y) == 1 and abs(y[0].length_sec - 120.0) < 1e-6
                and abs(y[0].src_in_sec) < 1e-6)
    p_len = sum(it.length_sec for it in v if it.moment == "06_Pauza" and it.media is not pause[1])
    ok &= check(f"momentul fără vorbire primește montaj, cel mult 50% ({p_len:.0f} s din 240)",
                60 <= p_len <= 120.5 and any(it.media is pause[2] for it in v))
    toast = [it for it in v if it.media is pause[0] and it.src_in_sec <= 100.5 and it.src_in_sec + it.length_sec >= 105.5]
    ok &= check("toastul DJ-ului intră (vorbirea momentului, întâi)", bool(toast))
    ok &= check("niciun moment nu dispare", {it.moment for it in v} == {"05_Ceremonie", "06_Pauza", "08_Dansul_Mirilor"})
    cams = [it.sync_info for it in sorted(v, key=lambda it: it.record_sec) if it.moment == "05_Ceremonie"]
    switches = sum(1 for a, b in zip(cams, cams[1:]) if a != b)
    ok &= check(f"camerele alternează la ceremonie ({switches} schimbări)", switches >= 20)
    shots = [it.length_sec for it in sorted(v, key=lambda it: it.record_sec) if it.moment == "05_Ceremonie"]
    ok &= check("planurile au cel mult 10 s (în afară de capete)", max(shots[1:-1]) <= 10.0 + 1e-6)
    ok &= check("toate pe V1", all(it.track_index == 1 for it in v))
    ok &= check(f"biserica (ceremonia): 7 min, nu 10 ({sum(shots) / 60:.1f})", 6.9 * 60 < sum(shots) < 7.1 * 60)
    lav_items = [it for it in plan.items if it.kind == "audio" and it.media is lav]
    ok &= check("sunetul lavalierei continuu sub ceremonie", any(it.length_sec > 350 for it in lav_items))
    ok &= check("ambientalul e pus pe pista lui (doar netranscris)", any(it.media is amb for it in plan.items))
    ok &= check("durata ≤ ținta", plan.total_seconds <= opts.target_seconds + 1)
    ok &= check("avertisment: sub 25 min", any("doar" in w for w in plan.warnings))
    ok &= check("nicio gaură: planurile video acoperă tot filmul",
                abs(sum(it.length_sec for it in v) - plan.total_seconds) < 1.0)

    print("4. durată mică: obligatoriile + cât mai încape")
    small = film.build_film_plan(base, clusters, tr, film.FilmOptions(target_seconds=6 * 60.0, min_seconds=5 * 60.0))
    sv = vids(small)
    ok &= check("obligatoriile rămân chiar peste țintă (dans + 🟡)",
                abs(sum(it.length_sec for it in sv if it.moment == "08_Dansul_Mirilor") - 182) < 0.5
                and any(it.media is pause[1] for it in sv))
    ok &= check(f"ținta mică: nu trece de 6 min ({small.total_seconds / 60:.1f})", small.total_seconds <= 6 * 60 + 2)
    tiny = film.build_film_plan(base, clusters, tr, film.FilmOptions(target_seconds=4 * 60.0, min_seconds=3 * 60.0))
    ok &= check("ținta depășită de obligatorii → doar ele", tiny.total_seconds < 320
                and not any(it.moment == "05_Ceremonie" for it in vids(tiny)))

    print("4b. biserica: momentele slujbei")
    ok &= ritual_checks(d, base, clusters, lav, dj)

    print("5. transcrierea (proces separat, Whisper simulat)")
    calls = []
    tw.load_model = lambda name, device: (object(), "simulat")
    tw.transcribe_file = lambda m, p, l, i, n, *a: calls.append(p) or {"duration": 3.0, "segments": [[0, 1, "da"]]}
    cache = tempfile.mkdtemp()
    job, res = os.path.join(cache, "job.json"), os.path.join(cache, "res.json")
    json.dump({"files": [lav.path, dj.path], "cache_dir": cache}, open(job, "w", encoding="utf-8"))
    tw.main(job, res)
    tw.main(job, res)
    out = json.load(open(res, encoding="utf-8"))
    ok &= check("al doilea rulaj vine din cache", len(calls) == 2 and len(out["files"]) == 2)

    fake = os.path.join(cache, "fake_worker.py")
    with open(fake, "w", encoding="utf-8") as fh:
        fh.write("import json, sys, time\n"
                 "job = json.load(open(sys.argv[1], encoding='utf-8'))\n"
                 "print(json.dumps({'event': 'start', 'files': len(job['files'])}), flush=True)\n"
                 "if job['model'] == 'lent':\n    time.sleep(60)\n"
                 "json.dump({'files': {p: {'duration': 1, 'segments': [[0, 1, 'mulțumim']]} for p in job['files']},"
                 " 'errors': {}}, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)\n"
                 "print(json.dumps({'event': 'done', 'files': 1, 'errors': 0}), flush=True)\n")
    lines = []
    data = film.run_whisper([lav.path], film.FilmOptions(), log=lines.append, python_cmd=[sys.executable], script=fake,
                            work_dir=cache)
    ok &= check("run_whisper: rezultatul și progresul", data["files"][lav.path]["segments"][0][2] == "mulțumim"
                and any("Transcriere gata" in x for x in lines))
    t0 = time.time()
    try:
        film.run_whisper([lav.path], film.FilmOptions(model="lent"), python_cmd=[sys.executable], script=fake,
                         work_dir=cache, cancelled=lambda: time.time() - t0 > 1.5)
        ok &= check("Anulează oprește transcrierea", False)
    except TimelineCancelled:
        ok &= check("Anulează oprește transcrierea", time.time() - t0 < 10)

    print("6. Whisper real (tiny), dacă Python 3.13 îl are")
    py = film.find_python()
    try:
        ver = film.check_whisper(py) if py else None
    except film.FilmError:
        ver = None
    if not ver:
        print("SKIP: Python 3.13 fără faster-whisper")
    else:
        wav = os.path.join(cache, "ton.wav")
        subprocess.run([FFMPEG_BIN, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=8", "-ar", "16000",
                        wav], check=True)
        lines = []
        data = film.run_whisper([wav], film.FilmOptions(model="tiny"), log=lines.append, python_cmd=py, work_dir=cache)
        dev = next((x for x in lines if "pornit pe" in x), "")
        ok &= check(f"Whisper real a rulat ({dev.strip()})", wav in data["files"] and not data["errors"])
        ok &= check("pe placa video (cuda/float16)", "cuda/float16" in dev)

    print("\nREZULTAT:", "TOATE TESTELE AU TRECUT" if ok else "AU FOST ERORI")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
