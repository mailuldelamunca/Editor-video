"""
Test v8.4.1 — bifa „Creează și acest timeline” din panoul 02: debifată, firul de lucru sare peste timeline-ul mare și
construiește doar cele bifate; raportul final se afișează fără el. Resolve e simulat.
Rulare (Python 3.14, cu PyQt6):  python test_v84_panou02.py
"""
import os, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
_t = tempfile.mkdtemp()
os.environ["APPDATA"] = os.environ["LOCALAPPDATA"] = _t
from PyQt6.QtWidgets import QApplication, QMessageBox
import app_gui
from resolve_timeline import TimelineOptions, SYNC_METADATA
from test_drona_durata import check, wedding


def run(options, clusters):
    built, reports, errors = [], [], []

    def fake_build(plan, opts, **kw):
        built.append(opts.name)
        return {"timeline": opts.name, "video_clips": 1, "audio_clips": 1, "clips_placed": 2, "video_tracks": 3, "audio_tracks": 3, "moments": 2, "clips_planned": 2,
                "total_seconds": plan.total_seconds, "warnings": [], "notes": [], "fps": 25.0}
    app_gui.build_in_resolve = fake_build
    app_gui.tag_in_resolve = lambda c, **kw: {"pool_items": {}, "resolve": None, "warnings": []}
    th = app_gui.TimelineThread(clusters, options)
    th.finished.connect(reports.append)
    th.error.connect(errors.append)
    th.run()
    return built, reports, errors


def main() -> int:
    app = QApplication.instance() or QApplication([])
    ok = True
    cls, _ = wedding(counts=(8, 10))
    w = app_gui.MainWindow()
    ok &= check("bifa există în panoul 02, bifată implicit", w.tl_check.text() == w.hl_check.text() or w.tl_check.isChecked())
    ok &= check("implicit make_main = True", w._timeline_options().make_main)
    w.tl_check.setChecked(False)
    ok &= check("debifată: make_main = False", not w._timeline_options().make_main)

    o = TimelineOptions(sync_mode=SYNC_METADATA, make_main=False, make_highlights=True, make_best_moment=False)
    built, reports, errors = run(o, cls)
    ok &= check(f"debifat: se construiește doar Highlights ({built}; erori {errors})", built == ["Timeline_Highlights"] and not errors and len(reports) == 1)
    built2, _, _ = run(TimelineOptions(sync_mode=SYNC_METADATA, make_highlights=True), cls)
    ok &= check(f"bifat: timeline-ul mare + Highlights ({built2})", built2 == ["Timeline_Sincron", "Timeline_Highlights"])
    shown = []
    import montaj_zi
    asked = []
    montaj_zi.ensure_visuals = lambda files, *a, **k: asked.append(len(files)) or 2
    real_hl = app_gui.build_highlight_plan
    app_gui.build_highlight_plan = lambda base, opts, **kw: real_hl(base, TimelineOptions(sync_mode=SYNC_METADATA))
    _, r3, e3 = run(TimelineOptions(sync_mode=SYNC_METADATA, make_main=False, highlight_music=("m.wav",)), cls)
    app_gui.build_highlight_plan = real_hl
    ok &= check(f"pe muzică, cu limita: analiza rulează întâi și lipsurile apar ca avertisment ({asked}, {e3})",
                len(asked) == 1 and asked[0] > 0 and r3 and any("analiză vizuală" in w for w in r3[0]["warnings"]))
    ok &= check("bifa din panoul 03 există, bifată, și ducking implicit −16 dB",
                w._timeline_options().highlight_limit_details and w._timeline_options().highlight_duck_db == -16.0)
    app_gui.show_report = lambda parent, title, text: shown.append(text)     # fără fereastră modală
    try:
        w.on_timeline_finished(reports[0])
        log = "\n".join(str(x) for x in shown)
        ok &= check("raportul final se afișează fără timeline-ul mare (fără „None”)", "sărit" in log and "Timeline_Highlights" in log and "None" not in log)
    except Exception as e:
        ok &= check(f"raportul final fără timeline mare ({type(e).__name__}: {e})", False)
    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
