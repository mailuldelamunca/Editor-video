"""
Test offline pentru Varianta 07: Keywords și culori pe momente (Smart Bins), import fără copiere/mutare, folderul „Timelines”,
și timeline-ul separat pe moment („Sincronizat” / „Lipite”). Resolve e simulat.   Rulare:  python test_momente_v7.py
"""
import os, tempfile
from datetime import timedelta
from media_organizer import (MomentCluster, media_tags, WOW_KEYWORD, TIMELINE_SYNC, TIMELINE_PACKED, TIMELINE_NONE)
import resolve_timeline as rt
from resolve_timeline import (TimelineOptions, build_plan, build_in_resolve, moment_plan, tag_in_resolve, moment_timeline_name,
                              TIMELINES_BIN, SYNC_METADATA, _frame_at)
from test_drona_durata import check, touch
from test_sunet import wedding
from test_timeline_plan import mk
import test_resolve_cancel as fake

FPS = 25.0


def find(plan, name, kind="audio"):
    return sorted((it for it in plan.items if it.media.filename == name and it.kind == kind), key=lambda it: it.record_sec)


def test_tags():
    print("Keywords și culori (Smart Bins)")
    cls = wedding()
    a = cls[0]
    c1 = next(f for f in a.files if f.filename == "C1.mp4")
    c1.is_wow_moment = True
    for f in [f for c in cls for f in c.files]:
        f.end_time = f.start_time + timedelta(seconds=f.duration)
    tags = {os.path.basename(p): v for p, v in media_tags(cls).items()}
    ok = check("fiecare clip și sunet are numele momentului", tags["C0.mp4"] == (["01_A"], "Blue") and tags["AMB1_LR.wav"][0] == ["02_B"]
               and tags["LAV_singur.wav"] == (["02_B"], "Pink"))
    ok &= check("clipul WOW: verde, în moment și în „00 MOMENTE WOW”", tags["C1.mp4"] == (["01_A", WOW_KEYWORD], "Green"))
    ok &= check("sunetul de sub clipul WOW e și în WOW, cu culoarea momentului", tags["LAV.wav"] == (["01_A", WOW_KEYWORD], "Blue"))
    ok &= check("sunetul înregistrat în altă parte nu e în WOW", WOW_KEYWORD not in tags["DJ.wav"][0] and WOW_KEYWORD not in tags["AMB0_LR.wav"][0])
    ok &= check("drona are momentul ei", tags["D0.mp4"] == (["Drona"], "Olive"))
    ok &= check("fără fotografii", all(not n.lower().endswith((".jpg", ".arw")) for n in tags))
    return ok


def test_moment_plans():
    print("Timeline separat pe moment")
    cls = wedding()
    o = TimelineOptions(sync_mode=SYNC_METADATA)
    base = build_plan(cls, o)
    a = cls[0]

    s = moment_plan(base, a, TIMELINE_SYNC, o, fps=FPS)
    vids = {it.media.filename: it.record_sec for it in s.items if it.kind == "video"}
    bv = {it.media.filename: it.record_sec for it in base.items if it.kind == "video" and it.moment == "01_A"}
    ok = check("Sincronizat: toate clipurile momentului, nimic din alt moment", set(vids) == set(bv))
    ok &= check("Sincronizat: distanțele reale dintre clipuri, golurile păstrate",
                all(abs((vids[n] - vids["C0.mp4"]) - (bv[n] - bv["C0.mp4"])) < 1e-9 for n in vids))
    ok &= check("Sincronizat: sunetele ÎNTREGI", [(i.src_in_sec, i.length_sec) for i in find(s, "LAV.wav")] == [(0.0, 300)]
                and [i.length_sec for i in find(s, "DJ.wav")] == [12])
    ok &= check("Sincronizat: sunetul stă față de clipuri ca în timeline-ul mare",
                abs((find(s, "LAV.wav")[0].record_sec - vids["C0.mp4"]) - (find(base, "LAV.wav")[0].record_sec - bv["C0.mp4"])) < 1e-9)
    ok &= check("Sincronizat: fiecare sursă pe pista ei", len({i.track_key for i in s.items if i.kind == "audio" and i.media.file_type == "Audio"})
                == len({i.track_key for i in base.items if i.kind == "audio" and i.media.file_type == "Audio" and i.moment == "01_A"}))
    ok &= check("Sincronizat: începe la 0, pe cadru întreg", min(i.record_sec for i in s.items) == 0.0
                and all(abs(i.record_sec * FPS - round(i.record_sec * FPS)) < 1e-6 or i.kind == "video" for i in s.items))

    p = moment_plan(base, a, TIMELINE_PACKED, o, fps=FPS)
    v = [i for i in p.items if i.kind == "video"]
    ok &= check("Lipite: clipurile unul după altul, fără gap, pe o pistă", [i.media.filename for i in v] == ["C0.mp4", "MUT0.mp4", "C1.mp4", "C2.mp4"]
                and v[0].record_sec == 0 and all(abs(x.record_sec + x.length_sec - y.record_sec) < 1e-9 for x, y in zip(v, v[1:]))
                and {i.track_index for i in v} == {1} and p.video_tracks == ["Video"])
    ok &= check("Lipite: lungimile pe cadre întregi", all(abs(i.length_sec * FPS - round(i.length_sec * FPS)) < 1e-6 for i in v))
    lav = find(p, "LAV.wav")
    ok &= check("Lipite: lavaliera tăiată exact cât fiecare clip, sincronă",
                [(round(i.record_sec, 6), round(i.length_sec, 6)) for i in lav] == [(round(x.record_sec, 6), round(x.length_sec, 6)) for x in v]
                and [round(i.src_in_sec, 6) for i in lav] == [50.0, 70.0, 80.0, 150.0])
    dj = find(p, "DJ.wav")
    ok &= check("Lipite: DJ mai scurt, doar cât s-a înregistrat sub primul clip",
                [(i.record_sec, round(i.length_sec, 6), round(i.src_in_sec, 6)) for i in dj] == [(0.0, 7.0, 5.0)])
    ok &= check("Lipite: un sunet fără clip deasupra nu intră", not find(p, "AMB0_LR.wav"))
    ok &= check("Lipite: fiecare sursă pe pista ei, după sunetul camerei",
                p.audio_tracks[0] == "Camera · Video" and len({i.track_key for i in lav}) == 1 and lav[0].track_key != dj[0].track_key
                and lav[0].track_key in p.audio_tracks and dj[0].track_key in p.audio_tracks)
    cam = [i for i in p.items if i.kind == "audio" and i.media.file_type == "Video"]
    ok &= check("Lipite: sunetul camerei cât imaginea", sorted((i.record_sec, i.length_sec) for i in cam)
                == sorted((i.record_sec, i.length_sec) for i in v if i.media.channels))

    b = cls[1]
    pb = moment_plan(base, b, TIMELINE_PACKED, o, fps=FPS)
    ok &= check("Lipite: momentul fără sunet sub clip are doar clipul", [i.media.filename for i in pb.items] == ["MUT1.mp4"])
    dr = moment_plan(base, cls[2], TIMELINE_SYNC, o, fps=FPS)
    ok &= check("Drona: clipurile ei lipite, în ordinea fișierelor", [i.media.filename for i in dr.items] == ["D0.mp4", "D1.mp4"]
                and dr.items[1].record_sec == dr.items[0].length_sec)
    empty = moment_plan(base, MomentCluster(9, "gol", None, None, "Blue", []), TIMELINE_SYNC, o)
    ok &= check("moment fără nimic: plan gol, cu avertisment", not empty.items and empty.warnings)
    ok &= check("numele timeline-ului", moment_timeline_name(MomentCluster(1, "01_A", None, None, timeline_mode=TIMELINE_PACKED)) == "01_A - Lipite")
    return ok, base, cls


def test_resolve(base, cls):
    print("În Resolve (simulat)")
    r = fake.FakeResolve()
    pool = r.project.pool
    old_bin = pool.AddSubFolder(pool.root, "vechi")                     # un fișier importat înainte, într-un bin al utilizatorului
    pre = fake.FakeClip(next(f.path for f in cls[0].files if f.filename == "C2.mp4"), 25.0)
    old_bin.clips.append(pre)
    tags = tag_in_resolve(cls, resolve=r)
    root = pool.root
    ok = check("import direct în rădăcină, fără binuri pe momente", sorted(f.name for f in root.subs) == ["Timelines", "vechi"]
               and len(root.clips) == tags["files"] - 1 and tags["already"] == 1)
    ok &= check("ce era deja importat nu se mută și nu se dublează", old_bin.clips == [pre] and not any(c.path == pre.path for c in root.clips))
    ok &= check("Keywords și Clip Color pe toate", all(c.GetMetadata("Keywords") and c.color for c in root.clips + [pre])
                and pre.GetMetadata("Keywords") == "01_A" and pre.color == "Blue")
    ok &= check("Keywords: un Smart Bin pe moment", tags["keywords"] == ["01_A", "02_B", "Drona"])

    a = cls[0]
    p = moment_plan(base, a, TIMELINE_PACKED, TimelineOptions(sync_mode=SYNC_METADATA), fps=FPS)
    rep = build_in_resolve(p, TimelineOptions(name=moment_timeline_name(MomentCluster(1, "01_A", None, None, timeline_mode=TIMELINE_PACKED))),
                           resolve=r, pool_items=tags["pool_items"])
    tl = r.project.timelines[-1]
    ok &= check("timeline-ul e în folderul Timelines", tl.folder.name == TIMELINES_BIN and tl.name == "01_A - Lipite" and rep["fps"] == 25.0)
    ok &= check("nimic nou importat, tot în rădăcină", len(root.clips) == tags["files"] - 1)
    vid = sorted((i for i in tl.items if i.info["mediaType"] == 1), key=lambda i: i.GetStart())
    ok &= check("Resolve: clipurile lipite cadru la cadru", all(x.GetStart() + x.GetDuration() == y.GetStart() for x, y in zip(vid, vid[1:]))
                and vid[0].GetStart() == 0)
    lav = sorted((i for i in tl.items if i.info["mediaPoolItem"].path.endswith("LAV.wav")), key=lambda i: i.GetStart())
    ok &= check("Resolve: lavaliera pe aceleași cadre ca imaginea",
                [(i.GetStart(), i.GetDuration()) for i in lav] == [(i.GetStart(), i.GetDuration()) for i in vid])
    ok &= check("Resolve: lavaliera din locul sincron al înregistrării (cadru sursă)",
                [i.info["startFrame"] for i in lav] == [_frame_at(t, FPS) for t in (50, 70, 80, 150)])
    dj = [i for i in tl.items if i.info["mediaPoolItem"].path.endswith("DJ.wav")]
    ok &= check("Resolve: DJ 7 s din secunda 5", [(i.GetStart(), i.GetDuration(), i.info["startFrame"]) for i in dj] == [(0, 175, 125)])
    # Link: la „Lipite” fiecare clip video e legat de sunetul camerei și de toate bucățile de sunet de sub el
    groups = [g for g, on in tl.links if on]
    ok &= check("Lipite: fiecare clip video legat (Link) de sunetele de sub el", len(groups) == len(vid)
                and all(sum(1 for i in g if i.info["mediaType"] == 1) == 1 for g in groups)
                and all(all(i.GetStart() >= g[0].GetStart() and i.GetStart() + i.GetDuration() <= g[0].GetStart() + g[0].GetDuration()
                            for i in g) for g in groups)
                and sorted(len(g) for g in groups) == sorted(1 + sum(1 for i in tl.items if i.info["mediaType"] == 2
                                                                       and v.GetStart() <= i.GetStart() < v.GetStart() + v.GetDuration())
                                                            for v in vid))
    ok &= check("fără markere pe timeline", tl.markers == 0)

    # Sincronizat: doar imaginea cu sunetul camerei ei (sunetele externe întregi rămân libere)
    p2 = moment_plan(base, a, TIMELINE_SYNC, TimelineOptions(sync_mode=SYNC_METADATA), fps=FPS)
    build_in_resolve(p2, TimelineOptions(name="01_A - Sincronizat"), resolve=r, pool_items=tags["pool_items"])
    tl2 = r.project.timelines[-1]
    g2 = [g for g, on in tl2.links if on]
    ok &= check("Sincronizat: video legat doar de sunetul camerei lui",
                g2 and all(len(g) == 2 and g[0].info["mediaPoolItem"] is g[1].info["mediaPoolItem"] for g in g2)
                and tl2.markers == 0)

    # Highlights: fiecare bucată de sunet extern care stă sub un singur clip se leagă de el
    import resolve_timeline as rt
    hp = rt.build_highlight_plan(base, TimelineOptions(sync_mode=SYNC_METADATA, name="HL"))
    build_in_resolve(hp, TimelineOptions(name="HL_V7"), resolve=r, pool_items=tags["pool_items"])
    tl3 = r.project.timelines[-1]
    in3 = [i for g, on in tl3.links if on for i in g]
    vids3 = [i for i in tl3.items if i.info["mediaType"] == 1]
    ext3 = [i for i in tl3.items if i.info["mediaType"] == 2 and i.info["mediaPoolItem"].path.endswith(".wav")]
    under = [i for i in ext3 if any(v.GetStart() <= i.GetStart() and i.GetStart() + i.GetDuration() <= v.GetStart() + v.GetDuration()
                                    for v in vids3)]
    ok &= check("Highlights: sunetele externe tăiate cât clipul sunt legate de clip", under and all(i in in3 for i in under)
                and len(in3) == len(set(map(id, in3))) and tl3.markers == 0)
    return ok


def test_window(base, cls):
    print("Fereastra (doar cu PyQt6)")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        import app_gui
    except ImportError:
        print("  sarit: PyQt6 nu e instalat in acest Python")
        return True
    app = app_gui.QApplication.instance() or app_gui.QApplication([])
    w = app_gui.MainWindow()
    ok = check("fără folder destinație și fără metodă de scriere", not hasattr(w, "dst_edit") and not hasattr(w, "mode_combo")
               and not hasattr(w, "wow_check") and "Importă" in w.execute_btn.text())
    w.clusters = cls
    w.populate_moments_table()
    rows = [w.moments_table.cellWidget(r, 8) for r in range(len(cls))]
    ok &= check("pe fiecare rând: Sincronizat și Lipite, nimic bifat implicit",
                all(set(b.timeline_buttons) == {TIMELINE_SYNC, TIMELINE_PACKED} for b in rows)
                and not any(rb.isChecked() for b in rows for rb in b.timeline_buttons.values())
                and all(c.timeline_mode == TIMELINE_NONE for c in cls))
    sync, packed = rows[0].timeline_buttons[TIMELINE_SYNC], rows[0].timeline_buttons[TIMELINE_PACKED]
    sync.click()
    ok &= check("click pe Sincronizat", sync.isChecked() and cls[0].timeline_mode == TIMELINE_SYNC)
    packed.click()
    ok &= check("click pe Lipite scoate Sincronizat", packed.isChecked() and not sync.isChecked() and cls[0].timeline_mode == TIMELINE_PACKED)
    packed.click()
    ok &= check("click din nou pe Lipite: nimic bifat = fără timeline", not packed.isChecked() and not sync.isChecked()
                and cls[0].timeline_mode == TIMELINE_NONE)
    ok &= check("alegerea unui rând nu atinge alt rând", cls[1].timeline_mode == TIMELINE_NONE)

    # TimelineThread cap-coadă, cu Resolve simulat: doar momentele bifate primesc timeline
    packed.click()
    rows[1].timeline_buttons[TIMELINE_SYNC].click()
    r = fake.FakeResolve()
    orig = rt.connect_resolve
    rt.connect_resolve = lambda: r
    try:
        th = app_gui.TimelineThread(cls, TimelineOptions(name="Sincron_V7", sync_mode=SYNC_METADATA, make_highlights=False,
                                                         make_best_moment=False))
        got = {}
        th.finished.connect(lambda rep: got.__setitem__("rep", rep))
        th.error.connect(lambda e: got.__setitem__("err", e))
        th.run()
    finally:
        rt.connect_resolve = orig
    rep = got.get("rep") or {}
    names = [t.name for t in r.project.timelines]
    ok &= check("timeline-uri: principalul + cele 2 momente bifate, toate în Timelines",
                names == ["Sincron_V7", "01_A - Lipite", "02_B - Sincronizat"] and all(t.folder.name == TIMELINES_BIN for t in r.project.timelines)
                and len(rep.get("moment_timelines", [])) == 2)
    if got.get("err"):
        print("  eroare:", got["err"])
    ok &= check("singurul folder din Media Pool: Timelines", [f.name for f in r.project.pool.root.subs] == [TIMELINES_BIN])
    return ok


def main():
    ok = test_tags()
    ok2, base, cls = test_moment_plans()
    ok &= ok2
    ok &= test_resolve(base, cls)
    ok &= test_window(base, wedding())
    print("TEST MOMENTE V7:", "OK" if ok else "ESUAT")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
