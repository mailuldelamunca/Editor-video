"""
Test offline pentru Varianta 06: sunet întreg / cât clipul pe fiecare sursă, și fișierele fără pereche puse compact înaintea
dronei. Resolve e simulat.   Rulare:  python test_sunet.py
"""
import copy, os, random, tempfile
from datetime import datetime, timedelta
from media_organizer import MomentCluster
from resolve_timeline import (TimelineOptions, append_drone, arrange_main, audio_sources, build_best_moment_plan,
                              build_highlight_plan, build_in_resolve, build_plan, _frame_at, SYNC_COMBINED, SYNC_METADATA)
from test_timeline_plan import mk
from test_drona_durata import check, touch
import test_resolve_cancel as fake

T0 = datetime(2026, 5, 1, 11, 0, 0)


def wedding():
    """3 clipuri; lavaliera acoperă tot; DJ doar primul clip; un recorder cu două piste simultane și fișiere singure; 2 clipuri mute; 2 de dronă."""
    d = tempfile.mkdtemp()
    at = lambda s: T0 + timedelta(seconds=s)
    def f(name, kind, start, dur, **kw):
        return mk(touch(d, name, name.encode()), kind, dur, at(start), **kw)
    vids = [f(f"C{k}.mp4", "Video", s, n, dev="Sony") for k, (s, n) in enumerate(((100, 10.48), (130, 20.0), (200, 5.2)))]
    mute = [f(f"MUT{k}.mp4", "Video", s, 4.0, dev="Sony") for k, s in enumerate((120, 400))]
    for m in mute:
        m.channels = None
    lav = [f("LAV.wav", "Audio", 50, 300, cat="Lavaliere", dev="Deity"), f("LAV_singur.wav", "Audio", 900, 7.3, cat="Lavaliere", dev="Deity")]
    dj = [f("DJ.wav", "Audio", 95, 12, cat="Recorder_DJ", dev="DJ")]
    amb = [f(f"AMB{k}_{t}.wav", "Audio", s, 11.01, cat="Recorder_Ambiental", dev="H6") for k, s in enumerate((10, 600)) for t in ("LR", "Mic")]
    for m in lav + dj + amb:
        m.channels = 2
    a = MomentCluster(1, "01_A", vids[0].start_time, vids[-1].end_time, "Blue", vids + mute[:1] + lav[:1] + dj + amb[:2])
    b = MomentCluster(2, "02_B", mute[1].start_time, lav[1].end_time, "Pink", mute[1:] + amb[2:] + lav[1:])
    drone = [f(f"Drona/D{k}.mp4", "Video", 0, 6.0, dev="DJI") for k in range(2)]
    for m in drone:
        m.is_drone, m.channels = True, None
    return [a, b, MomentCluster(3, "Drona", None, None, "Olive", drone, is_drone=True)]


def whole(plan, name):
    return [it for it in plan.items if it.media.filename == name and it.kind == "audio"]


def test_plan():
    print("Planul timeline-ului mare")
    cls = wedding()
    o = TimelineOptions(sync_mode=SYNC_METADATA)
    base = build_plan(cls, o)
    before = copy.deepcopy(base.to_dict())
    keys = audio_sources(cls)
    ok = check("o căsuță pe aparat, nu pe pistă", len(keys) == 3 and any("H6" in k for k in keys))
    p = arrange_main(base, o)
    ok &= check("întreg: o singură bucată, de la cap la coadă", [(i.src_in_sec, i.length_sec) for i in whole(p, "LAV.wav")] == [(0.0, 300)])
    cut = arrange_main(base, TimelineOptions(sync_mode=SYNC_METADATA, cut_audio_sources=tuple(k for k in keys if "Deity" in k)))
    vids = sorted((i.record_sec, i.length_sec) for i in cut.items if i.kind == "video" and not i.tail)
    got = sorted((i.record_sec, i.length_sec) for i in whole(cut, "LAV.wav"))
    ok &= check("cât clipul: exact marginile clipurilor", len(got) == 3 and all(abs(a - b) < 1e-6 for x, y in zip(vids, got) for a, b in zip(x, y)))
    lead = whole(cut, "LAV.wav")[0].whole_start
    ok &= check("bucățile rămân sincronizate", all(abs(i.record_sec - i.src_in_sec - lead) < 1e-6 for i in whole(cut, "LAV.wav")))
    ok &= check("celelalte surse rămân întregi", [i.length_sec for i in whole(cut, "DJ.wav")] == [12])
    for label, q in (("întreg", p), ("cât clipul", cut)):
        want = {f.path for c in cls if not c.is_drone for f in c.files}
        ok &= check(f"{label}: nu lipsește niciun fișier", {i.media.path for i in q.items} == want)
        tail = [i for i in q.items if i.tail]
        ok &= check(f"{label}: grupurile fără pereche sunt cele bune", {i.media.filename for i in tail} ==
                    {"LAV_singur.wav", "AMB0_LR.wav", "AMB0_Mic.wav", "AMB1_LR.wav", "AMB1_Mic.wav", "MUT0.mp4", "MUT1.mp4"}
                    and all(i.src_in_sec == 0 and i.length_sec == i.media.duration for i in tail))
        ok &= check(f"{label}: momentul rămas gol nu mai are marker", [m.name.split(" · ")[0] for m in q.moments] ==
                    ["01_A", "FĂRĂ VIDEO", "FĂRĂ VIDEO", "FĂRĂ SUNET"])
        ok &= check(f"{label}: nimic suprapus pe aceeași pistă", not any(
            x is not y and (x.kind, x.track_index) == (y.kind, y.track_index) and x.record_sec < y.record_sec + y.length_sec - 1e-6
            and y.record_sec < x.record_sec + x.length_sec - 1e-6 for x in q.items for y in q.items))
    capped = arrange_main(base, TimelineOptions(sync_mode=SYNC_METADATA, timeline_clip_max_seconds=3.0))
    ok &= check("durata maximă scurtează doar clipurile", max(i.length_sec for i in capped.items if i.kind == "video") == 3.0
                and whole(capped, "LAV.wav")[0].length_sec == 300)
    cls[0].files[3].timecode = "11:02:00:00"          # clip mut, dar cu timecode: rămâne la locul lui (doar în modurile cu TC)
    tc = arrange_main(base, TimelineOptions(sync_mode=SYNC_COMBINED))
    ok &= check("clip mut cu timecode: rămâne la locul lui", [i.media.filename for i in tc.items if i.tail and i.kind == "video"] == ["MUT1.mp4"])
    cls[0].files[3].timecode = None
    ok &= check("planul de bază rămâne neschimbat", base.to_dict() == before)
    return ok


def test_random():
    print("Potrivire la întâmplare: 200 de aranjări, două camere")
    rnd, ok = random.Random(3), True
    for _ in range(200):
        d = "X:/"
        vids = [mk(f"{d}{c}{k}.mp4", "Video", rnd.uniform(0.5, 40), T0 + timedelta(seconds=60 * k + rnd.uniform(0, 19)), dev=c)
                for c in ("A", "B") for k in range(6)]
        from resolve_timeline import PlacedClip, TimelinePlan
        sec = lambda f: (f.start_time - T0).total_seconds()
        rec = mk(d + "r.wav", "Audio", rnd.uniform(5, 500), T0 + timedelta(seconds=rnd.uniform(0, 300)), cat="Lavaliere")
        items = [PlacedClip(f, "video", f.device_name, sec(f), 0.0, f.duration, "M", "Blue", track_index=1 + (f.device_name == "B")) for f in vids]
        items.append(PlacedClip(rec, "audio", "L", sec(rec), 0.0, rec.duration, "M", "Blue", track_index=1))
        base = TimelinePlan(items=items, video_tracks=["A", "B"], audio_tracks=["L"])
        o = TimelineOptions(sync_mode=SYNC_METADATA)
        from resolve_timeline import _audio_label
        o.cut_audio_sources = (_audio_label(rec),)
        p = arrange_main(base, o)
        sh = min(i.record_sec for i in base.items) - 0
        parts = sorted((i for i in p.items if i.kind == "audio"), key=lambda i: i.record_sec)
        if parts[0].tail:
            continue
        v = [i for i in p.items if i.kind == "video"]
        ok &= all(a.record_sec + a.length_sec <= b.record_sec + 1e-6 for a, b in zip(parts, parts[1:]))
        start = parts[0].whole_start
        for _k in range(200):                             # un punct e sub un clip și în înregistrare <=> are sunet
            t = rnd.uniform(0, 400)
            near = any(abs(t - e) < 0.11 for i in v + parts for e in (i.record_sec, i.record_sec + i.length_sec)) or \
                min(abs(t - start), abs(t - start - rec.duration)) < 0.11
            inside = lambda xs: any(i.record_sec <= t < i.record_sec + i.length_sec for i in xs)
            if not near:
                ok &= inside(parts) == (inside(v) and start <= t < start + rec.duration)
    return check("sunetul există exact unde e și clip, și înregistrare", ok)


class Clip(fake.FakeClip):
    def GetClipProperty(self, key):                       # fișierul are un sfert de secundă mai puțin decât spun metadatele
        n = {"AMB0_LR.wav": 275, "AMB0_Mic.wav": 275, "LAV_singur.wav": 180}.get(os.path.basename(self.path), 100000)
        return str(n) if key == "Frames" else super().GetClipProperty(key)


def test_resolve():
    print("Construirea în Resolve (simulat)")
    cls = wedding()
    ok = True
    old, fake.FakeClip = fake.FakeClip, Clip
    try:
        for cut in ((), tuple(audio_sources(cls))):
            o = TimelineOptions(name="P", sync_mode=SYNC_METADATA, cut_audio_sources=cut)
            plan = append_drone(arrange_main(build_plan(cls, o), o), cls, o)
            r = fake.FakeResolve()
            marks = []
            fake.FakeTimeline.AddMarker = lambda self, *a: marks.append(a) or True
            ok &= check(f"{'cât clipul' if cut else 'întreg'}: v7 implicit fără markere pe timeline", not plan.markers)
            plan.markers = True          # markerele (opționale) se verifică în continuare
            rep = build_in_resolve(plan, o, resolve=r)
            its = r.project.timelines[0].items
            pos = {}
            for i in its:
                pos.setdefault(os.path.basename(i.info["mediaPoolItem"].path), []).append((i.GetStart(), i.GetStart() + i.GetDuration(), i.info))
            label = "cât clipul" if cut else "întreg"
            ok &= check(f"{label}: toate plasate", rep["clips_placed"] == rep["clips_planned"] and not rep["warnings"])
            one = lambda n: pos[n][0][:2]
            main_end = max(e for n, v in pos.items() for s, e, _ in v if n in {"C0.mp4", "C1.mp4", "C2.mp4", "LAV.wav", "DJ.wav"})
            order = ["LAV_singur.wav", "AMB0_LR.wav", "AMB1_LR.wav", "MUT0.mp4", "MUT1.mp4", "D0.mp4", "D1.mp4"]
            gaps = [one(order[0])[0] - main_end] + [one(b)[0] - one(a)[1] for a, b in zip(order, order[1:])]
            ok &= check(f"{label}: lipite în grup, 2 s între grupuri, Drona ultima", gaps == [50, 0, 0, 50, 0, 50, 0])
            ok &= check(f"{label}: pistele simultane rămân una sub alta", one("AMB0_LR.wav") == one("AMB0_Mic.wav") and
                        pos["AMB0_LR.wav"][0][2]["trackIndex"] != pos["AMB0_Mic.wav"][0][2]["trackIndex"])
            tail_marks = [m for m in marks if m[2].startswith("FĂRĂ")]
            ok &= check(f"{label}: markerele acoperă exact grupurile", [(m[0], m[0] + m[4]) for m in tail_marks] ==
                        [one("LAV_singur.wav"), (one("AMB0_LR.wav")[0], one("AMB1_LR.wav")[1]), (one("MUT0.mp4")[0], one("MUT1.mp4")[1])])
            if cut:
                base_f = _frame_at(next(i.whole_start for i in plan.items if i.media.filename == "LAV.wav"), 25.0)
                vid = sorted(v[0][:2] for n, v in pos.items() if n.startswith("C"))
                ok &= check("tăieturile cad pe aceleași cadre ca video", sorted(x[:2] for x in pos["LAV.wav"]) == vid)
                ok &= check("același cadru din sunet ca la varianta întreagă", all(x[0] - base_f == x[2]["startFrame"] for x in pos["LAV.wav"]))
    finally:
        fake.FakeClip = old
    return ok


def test_gui():
    print("Fereastra (doar cu PyQt6)")
    try:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        import app_gui
        from PyQt6.QtWidgets import QApplication
    except ImportError:
        print("  sarit: PyQt6 nu e instalat in acest Python")
        return True
    app = QApplication.instance() or QApplication([])
    w = app_gui.MainWindow()
    w.clusters = wedding()
    w.show_moments()
    ok = check("câte o căsuță bifată pe sursă", len(w.sound_checks) == 3 and all(b.isChecked() for b in w.sound_checks.values()))
    key = next(k for k in w.sound_checks if "Deity" in k)
    w.sound_checks[key].setChecked(False)
    w.show_moments()
    ok &= check("alegerea se păstrează la altă scanare", not w.sound_checks[key].isChecked() and sum(b.isChecked() for b in w.sound_checks.values()) == 2)
    seen, calls = {}, {}
    w._confirm = lambda title, text, yes="": seen.setdefault("text", text) is None
    w.start_timeline_build()
    ok &= check("confirmarea spune ce s-a ales", "2 surse întregi, 1 tăiate" in seen["text"])
    if os.environ.get("SCREENSHOT"):
        app_gui.apply_light_theme(app); w.resize(1500, 1000); w.show(); app.processEvents(); w.grab().save(os.environ["SCREENSHOT"])
    w.sound_none_btn.click()
    ok &= check("„Toate cât clipul”", not any(b.isChecked() for b in w.sound_checks.values()))
    w.sound_all_btn.click()
    ok &= check("„Toate întregi”", all(b.isChecked() for b in w.sound_checks.values()))

    app_gui.build_in_resolve = lambda p, o, **k: calls.setdefault(o.name, p) and {"timeline": o.name}
    app_gui.tag_in_resolve = lambda *a, **k: {"pool_items": None, "resolve": None, "warnings": []}   # fără Resolve real
    o = TimelineOptions(name="P", sync_mode=SYNC_METADATA, make_best_moment=True, cut_audio_sources=tuple(w.sound_checks), highlight_seed=7)
    app_gui.TimelineThread(w.clusters, o).run()
    base = build_plan(w.clusters, o)
    ok &= check("Highlights și Best Moment: exact ca înainte", calls["Timeline_Highlights"].to_dict() == build_highlight_plan(base, o).to_dict()
                and calls["Best_Moment"].to_dict() == build_best_moment_plan(base, o).to_dict())
    ok &= check("timeline-ul mare: sunet tăiat, grupuri, Drona", sum(i.media.filename == "LAV.wav" for i in calls["P"].items) == 3
                and any(i.tail for i in calls["P"].items) and calls["P"].moments[-1].name == "Drona")
    return ok


if __name__ == "__main__":
    results = [test_plan(), test_random(), test_resolve(), test_gui()]
    print("TEST SUNET:", "OK" if all(results) else "ESUAT")
    raise SystemExit(0 if all(results) else 1)
