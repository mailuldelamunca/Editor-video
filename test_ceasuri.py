"""
Test offline: ceasul fiecărui recorder se măsoară din sunet (recordere cu ceasuri diferite, unul greșit cu ore, un fișier cu
o abatere în plus, unul fără nimic în comun cu camera), la Waveform și la TC + Waveform.
Rulare:  python test_ceasuri.py
"""
import os, sys, tempfile, time
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
from media_organizer import MediaScanner, MomentCluster, source_unit_for, media_tags, WOW_KEYWORD
from resolve_timeline import TimelineOptions, build_plan, correct_moments, _agreed_offset, SYNC_WAVEFORM, SYNC_COMBINED
from test_timeline_plan import SR, mk, speechlike, write_wav

rng = np.random.default_rng(3)
OK = []


def check(name, good):
    print(("  ok    " if good else "  ESUAT ") + name); OK.append(good)


def main():
    votes = [("a", -11519.0, 20.0), ("b", -11518.4, 18.0), ("c", -11519.3, 17.0), ("d", -11518.8, 30.0), ("e", -24040.0, 90.0)]
    got = _agreed_offset(votes, 4)
    check("un vârf fals mai înalt nu bate acordul dintre clipuri", bool(got) and abs(got[0] + 11519) < 1 and got[1] == 4)
    check("un singur clip nu ajunge", _agreed_offset([("e", -24040.0, 90.0)], 3) is None)
    check("două clipuri slabe nu ajung", _agreed_offset([("a", 7.0, 12.0), ("b", 7.3, 13.0)], 3) is None)

    one, two = Path("Sunet/Lavaliere/01/x.wav"), Path("Sunet/Lavaliere/02/x.wav")
    check("Lavaliere\01 și \02 sunt aparate diferite", (source_unit_for(one), source_unit_for(two)) == ("01", "02"))
    check("Lavaliere\01 e recunoscut ca lavalieră", MediaScanner.detect_audio_category(None, one, "")[0] == "Lavaliere")
    check("un card video „01” nu devine aparat separat", source_unit_for(Path("Camera/01/C0001.MP4")) == "")

    d = tempfile.mkdtemp(); day = datetime(2026, 10, 24, 16, 0); total = 2600
    src = speechlike(total)
    hear = lambda a, b, gain: src[int(a * SR):int(b * SR)] * gain + 0.01 * rng.standard_normal(int(b * SR) - int(a * SR)).astype(np.float32)

    starts = [20.4, 150.7, 300.2, 455.9, 610.3, 760.6, 905.1, 1100.8, 1290.5, 1500.2, 1640.9, 1810.4, 1960.7, 2110.3, 2300.6, 2480.2]
    vids = []
    for k, s in enumerate(starts):
        p = os.path.join(d, f"C{k:04d}.wav"); write_wav(p, hear(s, s + 30, 0.4))
        vids.append(mk(p, "Video", 30, day + timedelta(seconds=int(s)), dev="Sony", fps=25.0))      # ora la secundă întreagă

    def rec(name, a, b, clock, dev, cat, unit="", bwf=True, data=None):
        """Fișier care a început de fapt la `a`, cu ceasul aparatului mutat cu `clock` secunde."""
        p = os.path.join(d, name); write_wav(p, hear(a, b, 0.7) if data is None else data)
        f = mk(p, "Audio", b - a, day + timedelta(seconds=a + clock), cat, dev); f.source_unit = unit
        if bwf:
            f.sample_rate = 48000
            f.time_reference = int(((f.start_time - datetime(2026, 10, 24)).total_seconds() % 86400) * 48000)
        return f
    true = {"M3a.wav": 0, "M3b.wav": 1480, "H6.wav": 280, "L1.wav": 880, "L2.wav": 890, "party.wav": 20000}
    m3a = rec("M3a.wav", 0, 1400, -7, "M3", "Recorder_Ambiental")
    m3b = rec("M3b.wav", 1480, 2590, -9, "M3", "Recorder_Ambiental")                                 # ceasul a sărit cu încă 2 s
    h6 = rec("H6.wav", 280, 2000, -614, "H6", "Recorder_Ambiental")
    party = rec("party.wav", 20000, 20060, -614, "H6", "Recorder_Ambiental", data=speechlike(60))    # fără nimic filmat: ceasul aparatului
    l1 = rec("L1.wav", 880, 2400, 11518, "Rec", "Lavaliere", "01", bwf=False)
    l2 = rec("L2.wav", 890, 2350, 11519, "Rec", "Lavaliere", "02", bwf=False)
    mute = rec("strain.wav", 100, 400, 0, "Altul", "Recorder_DJ", data=speechlike(300))
    cls = [MomentCluster(1, "01", vids[0].start_time, None, "Blue", vids[:6] + [m3a, h6, mute]),
           MomentCluster(2, "02", vids[6].start_time, None, "Pink", vids[6:] + [m3b]),
           MomentCluster(3, "03", l1.start_time, None, "Teal", [l1, l2]), MomentCluster(4, "04", party.start_time, None, "Lime", [party])]

    for mode in (SYNC_WAVEFORM, SYNC_COMBINED):
        t = time.time()
        p = build_plan(cls, TimelineOptions(sync_mode=mode, skip_ltc_channel=False), log=lambda m: None)
        pos = {i.media.filename: i.record_sec for i in p.items if i.kind == "audio" and i.media.file_type == "Audio"}
        vid = {i.media.filename: i.record_sec for i in p.items if i.kind == "video"}
        zero = float(np.median([vid[f"C{k:04d}.wav"] - s for k, s in enumerate(starts)]))
        err = {n: pos[n] - zero - s for n, s in true.items()}
        cerr = max(abs(vid[f"C{k:04d}.wav"] - zero - s) for k, s in enumerate(starts))
        print(f"[{mode}] {time.time() - t:.0f}s  abateri audio:", {n: round(e, 3) for n, e in err.items()}, f"| clipuri max {cerr:.3f}s")
        check("toate clipurile video la sub o zecime de cadru de sunet", cerr < 0.04)
        check("M3, H6 și lavalierele sunt sincron", all(abs(err[n]) < 0.04 for n in ("M3a.wav", "M3b.wav", "H6.wav", "L1.wav", "L2.wav")))
        check("fișierul nefilmat folosește ceasul corectat al aparatului lui", abs(err["party.wav"]) < 0.6)
        check("recorderul fără legătură e semnalat", any("Altul" in w and "ceasul" in w for w in p.warnings))
        check("lavalierele trec la momentul filmat, iar momentul gol dispare",
              {i.moment for i in p.items if i.media.filename in ("L1.wav", "L2.wav")} <= {"01", "02"} and all(m.name != "03" for m in p.moments))
        files = [i.media.path for i in p.items if i.kind == "audio" and i.media.file_type == "Audio"]
        check("fiecare înregistrare apare o singură dată, fără piste „#2”", len(files) == len(set(files)) == 7 and not any("#" in k for k in p.audio_tracks))
    organize(cls, vids, l1, l2, party, d)
    print("TEST:", "OK" if all(OK) else "EȘUAT")
    return 0 if all(OK) else 1


def organize(cls, vids, l1, l2, party, d):
    """Aceleași fișiere, la organizarea în foldere și în fereastră."""
    tail = mk(os.path.join(d, "coada.wav"), "Audio", 4, l1.start_time + timedelta(seconds=2300), "Lavaliere", "Rec")   # la 14 minute după ultimul clip
    write_wav(tail.path, np.zeros(4 * SR, np.float32)); tail.source_unit = "01"
    for f in [f for c in cls for f in c.files] + [tail]:
        f.end_time = f.start_time + timedelta(seconds=f.duration)
    l1.start_time -= timedelta(days=97); l1.end_time -= timedelta(days=97)                # data aparatului e și ea greșită
    cls = cls + [MomentCluster(5, "05", tail.start_time, None, "Navy", [tail])]
    vids[8].is_wow_moment = True                                                          # filmat la 1290 s, cu ambele lavaliere pornite
    log = []
    new, notes = correct_moments(cls, log=log.append)
    where = {f.filename: c.name for c in new for f in c.files}
    check("lavalierele sunt în momentul filmat; momentele goale au dispărut",
          {where["L1.wav"], where["L2.wav"]} <= {"01", "02"} and [c.name for c in new] == ["01", "02", "04"])
    check("bucata fără sunet comun merge la cel mai apropiat moment", where["coada.wav"] == "02")
    check("petrecerea rămâne în momentul ei", where["party.wav"] == "04")
    check("fișierele rămân aceleași obiecte, cu ora lor", any(f is l1 for c in new for f in c.files) and len(where) == sum(len(c.files) for c in cls))
    check("momentele inițiale nu sunt modificate", l1 in cls[2].files)
    check("lista spune ce ceasuri erau greșite", len(notes) == 3 and sum("3 h 1" in n for n in notes) == 2)

    tags = {os.path.basename(p): v for p, v in media_tags(new).items()}
    check("Keywords: lavaliera are momentul în care s-a înregistrat, o singură dată",
          tags["L1.wav"][0][0] == where["L1.wav"] and tags["L1.wav"][0].count(where["L1.wav"]) == 1)
    check("00 MOMENTE WOW primește lavalierele înregistrate atunci, dar nu petrecerea",
          all(WOW_KEYWORD in tags[n][0] for n in ("L1.wav", "L2.wav", "H6.wav", "M3a.wav"))
          and WOW_KEYWORD not in tags["party.wav"][0])
    t = time.time(); again, _ = correct_moments(new)
    check("a doua verificare e imediată și nu mai mută nimic", time.time() - t < 2 and [[f.path for f in c.files] for c in again] == [[f.path for f in c.files] for c in new])

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        import app_gui
    except ImportError:
        print("  sarit fereastra (PyQt6 nu e instalat in acest Python)")
        return
    app = app_gui.QApplication.instance() or app_gui.QApplication([])
    from media_organizer import ClusteringEngine
    original = ClusteringEngine.cluster_by_schedule
    for cancel in (False, True):
        w = app_gui.MainWindow()
        w.scanner_thread = None
        ClusteringEngine.cluster_by_schedule = staticmethod(lambda *a, **k: list(cls))
        if cancel:
            import resolve_timeline; resolve_timeline._CLOCK_CACHE.clear()
        w.on_scan_apply_finished([f for c in cls for f in c.files], [])
        check("cât verifică ceasurile, butoanele următoare sunt oprite", not w.execute_btn.isEnabled() and not w.timeline_btn.isEnabled() and w.cancel_btn.isEnabled())
        if cancel:
            w.request_cancel()
        end = time.time() + 120
        while not w.execute_btn.isEnabled() and time.time() < end:
            app.processEvents(); time.sleep(0.02)
        w.clock_thread.wait()
        names = [c.name for c in w.clusters]
        check("Anulează: momentele rămân cum erau, se poate continua" if cancel else "fereastra arată momentele corectate",
              names == (["01", "02", "03", "04", "05"] if cancel else ["01", "02", "04"]) and w.moments_table.rowCount() == len(names)
              and w.execute_btn.isEnabled() and w.timeline_btn.isEnabled() and not w.cancel_btn.isEnabled())
    ClusteringEngine.cluster_by_schedule = original


if __name__ == "__main__":
    sys.exit(main())
