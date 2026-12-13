"""
Test offline pentru Varianta 05: folderul „Drona” (scanare, grupare, organizare, sfârșitul timeline-ului principal)
și durata totală pentru Highlight-uri / Best Moment. Resolve e simulat.
Rulare:  python test_drona_durata.py
"""
import os, random, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from media_organizer import (MediaScanner, ClusteringEngine, EventSlot, MomentCluster, drone_subdir_for, media_tags)
from resolve_timeline import (TimelineOptions, build_plan, append_drone, cap_timeline_segments, build_highlight_plan,
                              build_best_moment_plan, build_in_resolve, SYNC_METADATA)
from test_timeline_plan import mk
import test_resolve_cancel as fake

T0 = datetime(2026, 5, 1, 11, 0, 0)


def check(name, cond):
    print(f"  {'OK   ' if cond else 'ESUAT'} {name}")
    return bool(cond)


def touch(d, rel, data=b"x"):
    p = os.path.join(d, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as fh:
        fh.write(data)
    return p


def test_organize():
    print("Folderul Drona: recunoaștere, grupare, organizare")
    root = Path("X:/src")
    ok = check("recunoaște numele, nu prefixul DJI", drone_subdir_for(root / "DRONA/DJI_1.MP4", root) == ""
               and drone_subdir_for(root / "Dronă/100MEDIA/a.mp4", root) == "100MEDIA"
               and drone_subdir_for(root / "DJI_1.MP4", root) is None
               and drone_subdir_for(root / "Drona vecinului/a.mp4", root) is None)
    d = tempfile.mkdtemp()
    src, dst = os.path.join(d, "src"), os.path.join(d, "dst")
    touch(src, "C0001.mp4"); touch(src, "Drona/DJI_0010.MP4", b"a"); touch(src, "Drona/DJI_0009.MP4", b"b")
    touch(src, "Drona/extra/DJI_0009.MP4", b"altceva")
    files = MediaScanner(ffprobe_path="inexistent").scan_directory(src)
    slots = [EventSlot("01_A", "00:00:00"), EventSlot("02_B", "12:00:00")]
    for label, cls in (("program", ClusteringEngine.cluster_by_schedule(files, slots)),
                       ("goluri de timp", ClusteringEngine.cluster_by_time_gap(files))):
        ok &= check(f"un singur grup Drona, ultimul ({label})", [c.is_drone for c in cls] == [False, True] and cls[-1].name == "Drona"
                    and [f.filename for f in cls[-1].files] == ["DJI_0009.MP4", "DJI_0010.MP4", "DJI_0009.MP4"]
                    and len(cls[0].files) == 1)
    only = ClusteringEngine.cluster_by_schedule([f for f in files if f.is_drone], slots)
    ok &= check("doar dronă: un singur grup", len(only) == 1 and only[0].is_drone)
    tags = media_tags(cls)
    drone_tags = {os.path.relpath(p, os.path.join(src, "Drona")): v for p, v in tags.items() if p.startswith(os.path.join(src, "Drona"))}
    ok &= check("v7: clipurile de dronă au Keyword-ul „Drona” (Smart Bin), toate trei", sorted(drone_tags) ==
                sorted(["DJI_0009.MP4", "DJI_0010.MP4", os.path.join("extra", "DJI_0009.MP4")])
                and all(v[0] == ["Drona"] for v in drone_tags.values()))
    ok &= check("v7: nimic nu se scrie pe disc (fără folder destinație)", not os.path.exists(dst))
    return ok


def wedding(seed=5, counts=(40, 120, 6, 90, 1, 200, 63), durations=(0.6, 1.2, 2.0, 3.0, 5.0, 8.0, 12.0, 40.0)):
    d, rr, cls = tempfile.mkdtemp(), random.Random(seed), []
    for z, n in enumerate(counts):
        files, cur = [], 0.0
        for k in range(n):
            dur = rr.choice(durations) if n > 1 else 6.0
            files.append(mk(touch(d, f"V{z}_{k}.mp4"), "Video", dur, T0 + timedelta(hours=z, seconds=cur), dev="Sony", role="Cam_A"))
            cur += dur + rr.choice([0.0, 3.0])
        cls.append(MomentCluster(z + 1, f"{z + 1:02d}_M", files[0].start_time, files[-1].end_time, "Blue", files))
    drone = []
    for k, dur in enumerate((17.751, 18.2516, 4.004)):
        f = mk(touch(d, f"Drona/DJI_{k}.MP4"), "Video", dur, T0 + timedelta(hours=2), dev="Camera_Video", fps=29.97)
        f.is_drone, f.channels = True, None
        drone.append(f)
    return cls, MomentCluster(len(cls) + 1, "Drona", None, None, "Olive", drone, is_drone=True)


def test_morning():
    print("Dimineața evenimentului și noaptea de după")
    def v(name, when, dev="Sony"):
        return mk(name, "Video", 10, datetime.fromisoformat(when), dev=dev)
    files = [v("dimineata.mp4", "2026-10-24T11:30:35"), v("zori.mp4", "2026-10-24T06:10:00"), v("pranz.mp4", "2026-10-24T12:00:48"),
             v("seara.mp4", "2026-10-24T21:00:00"), v("noapte.mp4", "2026-10-25T01:00:00"),
             v("recorder_noapte.mp4", "2026-10-25T02:00:00", dev="Zoom")]       # pornit abia după miezul nopții
    slots = [EventSlot("01_Pregatiri", "11:00:00"), EventSlot("02_Biserica", "14:00:00"), EventSlot("03_Petrecere", "20:00:00")]
    got = {c.name: {f.filename for f in c.files} for c in ClusteringEngine.cluster_by_schedule(files, slots)}
    ok = check("program: dimineața în primul moment, noaptea în ultimul", got == {
        "01_Pregatiri": {"dimineata.mp4", "zori.mp4", "pranz.mp4"},
        "03_Petrecere": {"seara.mp4", "noapte.mp4", "recorder_noapte.mp4"}})
    order = [f.filename for c in ClusteringEngine.cluster_by_time_gap(files) for f in c.files]
    return ok & check("goluri de timp: ordinea reală", order == ["zori.mp4", "dimineata.mp4", "pranz.mp4", "seara.mp4", "noapte.mp4",
                                                                "recorder_noapte.mp4"])


def test_clock():
    print("Axa timeline-ului: TC Rec Run, peste 12 ore, camera înaintea recorderului")
    d = tempfile.mkdtemp()
    tc = lambda s: f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d}:00"
    starts = [0, 600, 3600, 20000, 36000]                         # secunde după 11:30
    def wed(rec_run):
        day, run, vids = datetime(2026, 10, 24, 11, 30), 5000, []
        for k, s in enumerate(starts):
            f = mk(touch(d, f"C{k}.mp4"), "Video", 20, day + timedelta(seconds=s), dev="Sony", fps=25.0)
            f.timecode = tc(run if rec_run else (11.5 * 3600 + s + 90) % 86400)       # TC real: 90 s față de ceasul camerei
            run += 20 + 45 * (k == 1)                          # după C1 lipsește un clip de 45 s
            vids.append(f)
        aud = []
        for n, s in (("a", 7200), ("b", 13.5 * 3600), ("c", 14.5 * 3600)):              # ultimele două după miezul nopții
            f = mk(touch(d, f"{n}.wav"), "Audio", 600, day + timedelta(seconds=s), "Recorder_Ambiental", "Zoom")
            f.sample_rate, f.time_reference = 48000, int(((11.5 * 3600 + s) % 86400) * 48000)
            aud.append(f)
        return [MomentCluster(1, "01", vids[0].start_time, None, "Blue", vids[:3] + aud[:1]),
                MomentCluster(2, "02", vids[3].start_time, None, "Pink", vids[3:] + aud[1:])]
    from resolve_timeline import SYNC_TIMECODE
    ok = True
    for rec_run, shift in ((True, 0), (False, 90)):
        p = build_plan(wed(rec_run), TimelineOptions(sync_mode=SYNC_TIMECODE, skip_ltc_channel=False))
        pos = {i.media.filename: i.record_sec for i in p.items}
        v0 = pos["C0.mp4"]
        good = abs(v0) < 0.1 and all(abs(pos[f"C{k}.mp4"] - s) < 0.1 for k, s in enumerate(starts)) and len(p.video_tracks) == 1
        good &= all(abs(pos[n] - (s - shift)) < 0.1 for n, s in (("a.wav", 7200), ("b.wav", 48600), ("c.wav", 52200)))
        good &= any("Rec Run" in w for w in p.warnings) == rec_run and abs(p.moments[0].record_sec) < 0.1
        ok &= check("TC Rec Run: se folosește ora filmării" if rec_run else "TC real: se păstrează TC-ul", good)
    return ok


def test_drone_timeline():
    print("Drona în timeline-ul principal")
    cls, dr = wedding(counts=(5, 4))
    o = TimelineOptions(sync_mode=SYNC_METADATA, gap_seconds=2.0)
    base = build_plan(cls + [dr], o)
    ok = check("planul de bază nu conține dronă", not any(it.media.is_drone for it in base.items) and len(base.moments) == 2)
    n_before = len(base.items)
    plan = append_drone(base, cls + [dr], o)
    d = [it for it in plan.items if it.media.is_drone]
    end = max(it.record_sec + it.length_sec for it in base.items)
    ok &= check("pauză de 2 s, apoi lipite, la sfârșit", len(d) == 3 and abs(d[0].record_sec - end - 2) < 1e-6
                and all(abs(a.record_sec + a.length_sec - b.record_sec) < 1e-6 for a, b in zip(d, d[1:]))
                and plan.moments[-1].name == "Drona" and plan.total_seconds > end)
    ok &= check("planul de bază rămâne neschimbat", len(base.items) == n_before and "Drona" not in base.video_tracks)
    ok &= check("bifa oprită: fără dronă", append_drone(base, cls + [dr], TimelineOptions(include_drone=False)) is base)
    capped = append_drone(cap_timeline_segments(base, 3.0), cls + [dr], TimelineOptions(timeline_clip_max_seconds=3.0))
    ok &= check("plafonul de segment se aplică și dronei", all(it.length_sec <= 3 for it in capped.items))
    h = build_highlight_plan(base, TimelineOptions(highlight_total_seconds=150))
    b = build_best_moment_plan(base, TimelineOptions(best_total_seconds=150))
    ok &= check("fără dronă în Highlight-uri și Best Moment", not any(it.media.is_drone for it in h.items + b.items))

    # Resolve simulat: clipul de dronă iese cu lungime neașteptată (alt fps); tot nu rămâne gol între clipuri
    class Item(fake.FakeTimelineItem):
        def GetDuration(self):
            n = super().GetDuration()
            return n if not self.info["mediaPoolItem"].path.upper().endswith(".MP4") or "DJI" not in self.info["mediaPoolItem"].path \
                else int((n - 1) * 25 / 29.97) - 7
    orig, fake.FakeTimelineItem = fake.FakeTimelineItem, Item
    orig_fps = fake.FakeClip.GetClipProperty
    fake.FakeClip.GetClipProperty = lambda s, k: "29.97" if k == "FPS" and "DJI" in s.path else orig_fps(s, k)
    try:
        r = fake.FakeResolve()
        rep = build_in_resolve(plan, TimelineOptions(name="T"), resolve=r)
    finally:
        fake.FakeTimelineItem, fake.FakeClip.GetClipProperty = orig, orig_fps
    tl = r.project.timelines[0]
    placed = [i for i in tl.items if "DJI" in i.info["mediaPoolItem"].path]
    others = [i for i in tl.items if i not in placed]
    ok &= check("în Resolve: fără gol și fără suprapunere între clipurile de dronă", len(placed) == 3 and
                all(a.GetStart() + a.GetDuration() == b.GetStart() for a, b in zip(placed, placed[1:])))
    gap = placed[0].GetStart() - max(i.GetStart() + i.GetDuration() for i in others)
    ok &= check(f"în Resolve: pauza e de 2 s ({gap} cadre la 25 fps)", abs(gap - 50) <= 1)
    ok &= check("toate clipurile plasate", rep["clips_placed"] == len(plan.items))
    root = r.project.pool.root
    ok &= check("v7: clipurile în rădăcina Media Pool, un singur folder „Timelines”",
                len([c for c in root.clips if "DJI" in c.path]) == 3 and [f.name for f in root.subs] == ["Timelines"])
    return ok


def test_durations():
    print("Durata întregului timeline")
    ok = True
    cls, dr = wedding()
    base = build_plan(cls + [dr], TimelineOptions(sync_mode=SYNC_METADATA))
    zones = [c.name for c in cls]
    cases = [("Highlight-uri", build_highlight_plan, m, 3.0) for m in (2.5, 3, 5, 10)] + \
            [("Best Moment", build_best_moment_plan, m, 4.0) for m in (2.5, 8, 15)]
    ranges = {"02_M": (2.0, 2.5)}
    for label, fn, minutes, cap in cases:
        good, n_used = True, []
        for seed in range(10):
            o = TimelineOptions(highlight_total_seconds=minutes * 60, best_total_seconds=minutes * 60, highlight_seed=seed,
                                highlight_short_seconds=1.5, highlight_long_seconds=3.0, best_zone_ranges=ranges)
            p = fn(base, o)
            v = sorted((i for i in p.items if i.kind == "video"), key=lambda i: i.record_sec)
            n_used.append(len(v))
            good &= abs(p.total_seconds - minutes * 60) < 0.5 and abs(v[0].record_sec) < 1e-9
            good &= all(abs(a.record_sec + a.length_sec - b.record_sec) < 1e-6 for a, b in zip(v, v[1:]))
            good &= all(1.5 - 1e-6 <= i.length_sec <= cap + 1e-6 for i in v)
            good &= all(i.src_in_sec >= -1e-9 and i.src_in_sec + i.length_sec <= i.media.duration + 1e-6 for i in v)
            good &= len({i.media.path for i in v}) == len(v) and {i.moment for i in v} == set(zones)
            per = {z: sum(i.moment == z for i in v) for z in zones}
            good &= per["06_M"] > per["04_M"] > per["01_M"] > per["05_M"]       # mai mult material = mai multe clipuri
            if fn is build_best_moment_plan:
                blk = next(m for m in p.moments if m.name == "02_M")
                good &= all(i.length_sec <= 2.5 + 1e-6 for i in v if blk.record_sec - 1e-6 <= i.record_sec < blk.record_sec + blk.length_sec - 1e-6)
        ok &= check(f"{label} {minutes:g} min: durată exactă, 1,5 s–{cap:g} s, din fiecare moment ({min(n_used)}–{max(n_used)} clipuri)", good)
    small, _ = wedding(counts=(10, 8))
    p = build_highlight_plan(build_plan(small, TimelineOptions(sync_mode=SYNC_METADATA)),
                             TimelineOptions(highlight_total_seconds=600, highlight_short_seconds=1.5, highlight_long_seconds=3.0))
    ok &= check("material puțin: iese mai scurt și se spune", 0 < p.total_seconds < 60 and any("nu ajunge" in n for n in p.notes))
    empty = build_highlight_plan(build_plan([dr], TimelineOptions()), TimelineOptions(highlight_total_seconds=180))
    ok &= check("doar dronă: highlight-uri goale, fără eroare", not empty.items)
    return ok


def test_gui():
    print("Fereastra (doar cu PyQt6)")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        import app_gui
    except ImportError:
        print("  sarit (PyQt6 nu e instalat in acest Python)")
        return True
    app = app_gui.QApplication.instance() or app_gui.QApplication([])
    w = app_gui.MainWindow()
    ok = check("Durată: 3 min și 15 min, între 2,5 și 30", (w.hl_total_spin.value(), w.bm_total_spin.value()) == (3.0, 15.0)
               and all((s.minimum(), s.maximum()) == (2.5, 30.0) for s in (w.hl_total_spin, w.bm_total_spin)))
    cls, dr = wedding(counts=(3, 2))
    w.clusters = cls + [dr]
    w.populate_moments_table()
    ok &= check("tabel Momente: Drona fără limite Best Moment", "Drona" not in w.best_moment_ranges() and len(w.best_moment_ranges()) == 2)
    seen = {}
    w._confirm = lambda title, text, yes="": seen.setdefault("text", text) is None
    w.start_timeline_build()
    ok &= check("confirmarea spune duratele și drona", all(s in seen["text"] for s in ("3 min", "15 min", "Drona: 3 clipuri")))
    calls = {}
    def fake_build(p, o, **k):
        calls[o.name] = p
        return {"timeline": o.name}
    app_gui.build_in_resolve = fake_build
    app_gui.tag_in_resolve = lambda *a, **k: {"pool_items": None, "resolve": None, "warnings": []}   # fără Resolve real
    o = TimelineOptions(name="P", sync_mode=SYNC_METADATA, make_best_moment=True, highlight_total_seconds=180, best_total_seconds=900)
    app_gui.TimelineThread(w.clusters, o).run()
    ok &= check("3 timeline-uri; drona doar în primul", {n: any(i.media.is_drone for i in p.items) for n, p in calls.items()} ==
                {"P": True, "Timeline_Highlights": False, "Best_Moment": False})
    if os.environ.get("SCREENSHOT"):
        app_gui.apply_light_theme(app); w.show(); app.processEvents(); w.grab().save(os.environ["SCREENSHOT"])
    return ok


if __name__ == "__main__":
    results = [test_organize(), test_morning(), test_clock(), test_drone_timeline(), test_durations(), test_gui()]
    print("TEST DRONA + DURATA:", "OK" if all(results) else "ESUAT")
    raise SystemExit(0 if all(results) else 1)
