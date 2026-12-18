"""
Test v8.4.1 — Highlights pe muzică, pentru toată ziua (montaj_zi): cote pe momente chiar dacă toate sunt „TOT”, limită de
detalii statice, Speech în momentul lui cu J-cut / sincron la cadru / L-cut, fără goluri și fără depășirea surselor.
Rulare:  python test_v84_zi.py
"""
import montaj_zi
import resolve_timeline as rt
from media_organizer import MediaFile
from regie_vizuala import Visual
from test_drona_durata import check


def mf(path, ftype, dur):
    return MediaFile(path=path, filename=path, file_type=ftype, audio_category="", device_category="", device_name="",
                     role_label="", duration=dur, start_time=None, end_time=None, timecode=None, time_reference=None,
                     sample_rate=None, bit_depth=None, channels=2, resolution=None, fps=None, davinci_color="Blue")


def world():
    base = rt.TimelinePlan(markers=False)
    visuals, t = {}, 0.0
    for name, n in (("01_Pregatiri", 80), ("02_Intampinare", 7), ("03_Biserica", 120), ("04_Restaurant", 22)):
        first = t
        for k in range(n):
            m = mf(f"{name}_{k}.mp4", "Video", 8.0)
            for kind in ("video", "audio"):
                base.items.append(rt.PlacedClip(media=m, kind=kind, track_key="Camera · A" if kind == "audio" else "A",
                                                record_sec=t, src_in_sec=0.0, length_sec=8.0, moment=name, color="Green"))
            if name == "01_Pregatiri":
                visuals[m.path] = Visual(subject="rings" if k % 2 else "bride", shot="close", camera="static",
                                         subject_moves=False, emotional=False, bride_in_dress=False, people=not k % 2, quality=7)
            t += 9.0
        base.moments.append(rt.MomentSpan(name, first, t - first, "Green"))
    church = next(i for i in base.items if i.media.path == "03_Biserica_40.mp4" and i.kind == "video")
    lav = mf("lav.wav", "Audio", 600.0)
    base.items.append(rt.PlacedClip(media=lav, kind="audio", track_key="Lavaliere · 1", record_sec=church.record_sec - 100.0,
                                    src_in_sec=0.0, length_sec=600.0, moment="03_Biserica", color="Green"))
    return base, visuals, church, lav


def analysis(duration=180.0, bpm=120.0):
    beats = [k * 60.0 / bpm for k in range(int(duration * bpm / 60.0))]
    return {"duration": duration, "bpm": bpm, "confidence": 0.9, "beats": beats, "downbeats": beats[::4],
            "sections": [{"start": 0.0, "end": duration, "label": "build"}]}


def main() -> int:
    base, visuals, church, lav = world()
    speech = {"media": lav, "start": 101.0, "length": 6.0, "show": True}       # în clipul de biserică nr. 40
    o = rt.TimelineOptions(highlight_music=("m.wav",), whole_moments=tuple(m.name for m in base.moments), highlight_seed=3)
    p = montaj_zi.build_day_highlight(base, o, analysis(), visuals, [speech], music="m.wav")
    v = sorted((i for i in p.items if i.kind == "video"), key=lambda i: i.record_sec)
    by = {}
    for i in v:
        by[i.moment] = by.get(i.moment, 0) + 1
    ok = check(f"toate momentele apar, deși toate sunt TOT ({by})", len(by) == 4)
    ok &= check("momentul mare nu le înghite pe celelalte", max(by.values()) < 0.6 * len(v))
    ok &= check("în ordinea zilei", [i.moment for i in v] == sorted(i.moment for i in v))
    gaps = [b.record_sec - a.record_sec - a.length_sec for a, b in zip(v, v[1:])]
    ok &= check(f"fără goluri / suprapuneri ({max(map(abs, gaps)):.3f} s)", max(map(abs, gaps)) < 1e-3)
    ok &= check("acoperă toată melodia", abs(v[-1].record_sec + v[-1].length_sec - 180.0) < 0.05 and v[0].record_sec < 1e-6)
    ok &= check("nicio sursă depășită", all(-1e-6 <= i.src_in_sec and i.src_in_sec + i.length_sec <= i.media.duration + 1e-3 for i in v))
    ok &= check("niciun clip de două ori", len(v) == len({i.media.path for i in v}))
    props = sum(1 for i in v if i.media.path in visuals and visuals[i.media.path].subject == "rings")
    ok &= check(f"cel mult 3 detalii statice pe moment ({props})", props <= 3)
    voice = [i for i in p.items if i.track_key == "Vorbe"]
    ok &= check("Speech-ul e pus o dată", len(voice) == 1 and abs(voice[0].src_in_sec - 101.0) < 1e-6)
    a, b = voice[0].record_sec, voice[0].record_sec + voice[0].length_sec
    over = [i for i in v if i.record_sec < b - 1e-6 and i.record_sec + i.length_sec > a + 1e-6]
    ok &= check("sub Speech sunt doar cadre din momentul lui", {i.moment for i in over} == {"03_Biserica"})
    sync = [i for i in over if i.sync_info == "sincron"]
    pos = montaj_zi.lav_position(base, "lav.wav", 101.0)
    drift = [church.record_sec + s.src_in_sec - (pos + s.record_sec - a) for s in sync]
    ok &= check(f"cadrul sincron e al camerei care filma, exact ({drift})", len(sync) == 1 and sync[0].media is church.media and abs(drift[0]) < 1e-6)
    lead = sync[0].record_sec - a if sync else 0.0
    ok &= check(f"J-cut: vocea începe cu {lead:.2f} s înaintea imaginii", 1.0 <= lead <= 2.6 and over[0].sync_info.startswith("reacție"))
    cam = [i for i in p.items if i.track_key.startswith("Camera · ")]
    ok &= check("sunetul camerelor rămâne dezactivat", cam and all(not i.enabled for i in cam))
    ok &= check("muzica are segment coborât", any(i.track_key == "Muzica" and i.gain_db == -24.0 for i in p.items))
    # moment doar cu decoruri (bomboane): cel mult 3, fără repetări, secundele trec la celelalte; clipurile lungi dau bucăți
    for name, path_n, dur, people in (("05_Sala", 16, 8.0, False), ("06_Dans", 3, 80.0, True)):
        t = max(i.record_sec + i.length_sec for i in base.items if i.media is not lav) + 1.0
        for k in range(path_n):
            m = mf(f"{name}_{k}.mp4", "Video", dur)
            base.items.append(rt.PlacedClip(media=m, kind="video", track_key="A", record_sec=t + k * (dur + 1.0), src_in_sec=0.0,
                                            length_sec=dur, moment=name, color="Green"))
            visuals[m.path] = Visual(subject="other", shot="close", camera="static", subject_moves=False, emotional=False,
                                     bride_in_dress=False, people=people, quality=7)
        base.moments.append(rt.MomentSpan(name, t, path_n * (dur + 1.0), "Green"))
    o3 = rt.TimelineOptions(highlight_music=("m.wav",), highlight_seed=3)
    for limit, want in ((True, 3), (False, None)):
        o3.highlight_limit_details = limit
        p3 = montaj_zi.build_day_highlight(base, o3, analysis(), visuals, [speech], music="m.wav", log=lambda m: None)
        v3 = sorted((i for i in p3.items if i.kind == "video"), key=lambda i: i.record_sec)
        sala = sum(1 for i in v3 if i.moment == "05_Sala")
        dans = sum(1 for i in v3 if i.moment == "06_Dans")
        g3 = max(abs(b.record_sec - a.record_sec - a.length_sec) for a, b in zip(v3, v3[1:]))
        ok &= check(f"limită {limit}: {sala} decoruri, {dans} planuri de dans din 3 clipuri, gol max {g3:.3f} s",
                    (sala == 3 if limit else sala > 3) and dans > 3 and g3 < 1e-3)
        spans = sorted((i.media.path, i.src_in_sec, i.src_in_sec + i.length_sec) for i in v3)
        ok &= check("bucățile aceluiași clip nu se suprapun", all(a[0] != b[0] or a[2] <= b[1] + 1e-6 for a, b in zip(spans, spans[1:])))

    quiet = dict(speech, show=False)
    p2 = montaj_zi.build_day_highlight(base, o, analysis(), visuals, [quiet], music="m.wav")
    ok &= check("bifa debifată: vorbele fără cadru sincron", not any(i.sync_info == "sincron" for i in p2.items)
                and any(i.track_key == "Vorbe" for i in p2.items))
    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
