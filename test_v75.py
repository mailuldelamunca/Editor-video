"""
Test offline pentru Varianta 07.5:
  1. TC care sare la câteva clipuri ale unei camere (Workshop0117–0124 pe FX6): clipurile ajung la ora filmării.
  2. Căsuța „Scoate golurile dintre filmări”: o cameră = clipuri lipite; două camere = blocuri sincronizate, lipite;
     sunetul extern tăiat cât clipurile și legat de ele; nebifată = ca înainte.
Rulare:  python test_v75.py
"""
import sys, tempfile
from datetime import datetime, timedelta
from media_organizer import MomentCluster
from resolve_timeline import (TimelineOptions, arrange_main, build_plan, link_groups, _tc_jumps, SYNC_TIMECODE,
                              SYNC_METADATA)
from test_timeline_plan import mk
from test_drona_durata import check, touch

T0 = datetime(2026, 6, 25, 12, 0, 0)


def tc(sec):
    sec %= 86400
    return f"{int(sec // 3600):02d}:{int(sec // 60 % 60):02d}:{int(sec % 60):02d}:00"


def camera(d, n_clips=12, jump=range(6, 9), jump_by=-6840.0, dev="FX6", prefix="W", start=0.0):
    """Clipuri de 10 s, la 60 s unul de altul; TC = ora + 8 h, iar clipurile din `jump` au TC-ul cu `jump_by` s decalat."""
    out = []
    for k in range(n_clips):
        t = T0 + timedelta(seconds=start + 60 * k)
        f = mk(touch(d, f"{prefix}{k:04d}.MXF"), "Video", 10.0, t, dev=dev, fps=50.0)
        sod = t.hour * 3600 + t.minute * 60 + t.second
        f.timecode = tc(sod + 8 * 3600 + (jump_by if k in jump else 0))
        out.append(f)
    return out


def videos(plan):
    return sorted((it for it in plan.items if it.kind == "video" and not it.tail), key=lambda it: it.record_sec)


def test_tc_jump():
    print("1. TC care sare la câteva clipuri")
    d = tempfile.mkdtemp()
    clips = camera(d)
    fixed, msgs = _tc_jumps(clips)
    ok = check("găsește exact cele 3 clipuri", sorted(fixed) == sorted(c.path for c in clips[6:9]))
    ok &= check("mesaj pentru utilizator", len(msgs) == 1 and "3 clipuri" in msgs[0] and "114 min" in msgs[0])
    cl = [MomentCluster(1, "01_A", clips[0].start_time, clips[-1].start_time, "Blue", clips)]
    plan = arrange_main(build_plan(cl, TimelineOptions(sync_mode=SYNC_TIMECODE)), TimelineOptions(sync_mode=SYNC_TIMECODE))
    v = videos(plan)
    ok &= check("ordinea pe timeline = ordinea filmării", [it.media.filename for it in v] == [c.filename for c in clips])
    ok &= check("o singură pistă video (nimic pe V2)", len(plan.video_tracks) == 1)
    ok &= check("distanțele reale păstrate (60 s)", all(abs(b.record_sec - a.record_sec - 60) < 1.0 for a, b in zip(v, v[1:])))
    ok &= check("avertisment în plan", any("timecode-ul" in w for w in plan.warnings))
    ok &= check("TC-ul fișierului original rămâne neatins", clips[6].timecode != fixed[clips[6].path])

    same = camera(d, jump=(), prefix="S")
    ok &= check("cameră fără salturi: nu schimbă nimic", _tc_jumps(same) == ({}, []))
    copied = camera(d, jump=(4,), prefix="X")
    for c in copied:
        c.start_time = T0                         # toate cu aceeași oră (ex. data copierii): nu am reper
    ok &= check("ore identice în fișiere: nu schimbă nimic", _tc_jumps(copied)[0] == {})
    return ok


def test_close_gaps():
    print("2. Scoate golurile dintre filmări")
    d = tempfile.mkdtemp()
    clips = camera(d, n_clips=5, jump=())
    cl = [MomentCluster(1, "01_A", clips[0].start_time, clips[-1].start_time, "Blue", clips)]
    o_off = TimelineOptions(sync_mode=SYNC_TIMECODE)
    o_on = TimelineOptions(sync_mode=SYNC_TIMECODE, close_gaps=True)
    ok = check("nebifată implicit", TimelineOptions().close_gaps is False)
    base = build_plan(cl, o_off)
    off = videos(arrange_main(base, o_off))
    ok &= check("nebifat: pauzele rămân", abs(off[1].record_sec - off[0].record_sec - 60) < 1e-6)
    on = arrange_main(base, o_on)
    v = videos(on)
    ok &= check("o cameră: clipurile lipite, fără goluri", all(abs(b.record_sec - a.record_sec - a.length_sec) < 1e-6
                                                         for a, b in zip(v, v[1:])))
    ok &= check("începe de la 0, durată = suma clipurilor", abs(v[0].record_sec) < 1e-6 and abs(on.total_seconds - 50) < 1e-6)
    cam = [it for it in on.items if it.kind == "audio"]
    ok &= check("sunetul camerei sub clipul lui", all(any(abs(a.record_sec - x.record_sec) < 1e-6 and a.media is x.media
                                                          for x in v) for a in cam) and len(cam) == 5)
    ok &= check("notă în raport", any("Golurile dintre filmări scoase" in n for n in on.sound_notes))

    # o cameră + lavalieră continuă: sunetul tăiat cât clipurile, sincron, legat
    lav = mk(touch(d, "LAV.wav"), "Audio", 400.0, T0 - timedelta(seconds=20), cat="Lavaliere", dev="Deity")
    lav.channels = 2
    cl2 = [MomentCluster(1, "01_A", clips[0].start_time, clips[-1].start_time, "Blue", clips + [lav])]
    o_meta = TimelineOptions(sync_mode=SYNC_METADATA, close_gaps=True)
    for c in clips:
        c.timecode = None
    p2 = arrange_main(build_plan(cl2, o_meta), o_meta)
    v2 = videos(p2)
    pieces = sorted((it for it in p2.items if it.media.filename == "LAV.wav"), key=lambda it: it.record_sec)
    ok &= check("lavaliera: câte o bucată sub fiecare clip", len(pieces) == 5 and
                all(abs(p.record_sec - x.record_sec) < 1e-6 and abs(p.length_sec - x.length_sec) < 1e-6 for p, x in zip(pieces, v2)))
    ok &= check("bucata e partea înregistrată odată cu clipul", all(abs(p.src_in_sec - (20 + 60 * k)) < 1e-6
                                                                  for k, p in enumerate(pieces)))
    groups = link_groups(p2.items, 25.0)
    ok &= check("fiecare clip legat de sunetul camerei și de bucata de lavalieră",
                len(groups) == 5 and all(sorted(it.media.filename for it in g)[0] == "LAV.wav" and len(g) == 3 for g in groups))

    # două camere care filmează deodată: rămân una sub alta; golurile dintre blocuri dispar
    a = camera(d, n_clips=3, jump=(), prefix="A", dev="CamA")
    b = camera(d, n_clips=3, jump=(), prefix="B", dev="CamB", start=3.0)     # pornește la 3 s după A, 10 s fiecare
    for c in a + b:
        c.timecode = None
    cl3 = [MomentCluster(1, "01_A", a[0].start_time, b[-1].start_time, "Blue", a + b)]
    o3 = TimelineOptions(sync_mode=SYNC_METADATA, close_gaps=True)
    p3 = arrange_main(build_plan(cl3, o3), o3)
    v3 = videos(p3)
    pair = {it.media.filename: it for it in v3}
    ok &= check("2 camere: două piste video", len(p3.video_tracks) == 2)
    ok &= check("2 camere: decalajul real dintre ele rămâne (3 s)",
                all(abs(pair[f"B{k:04d}.MXF"].record_sec - pair[f"A{k:04d}.MXF"].record_sec - 3.0) < 1e-6 for k in range(3)))
    ok &= check("2 camere: blocurile (13 s) lipite unul după altul",
                all(abs(pair[f"A{k + 1:04d}.MXF"].record_sec - pair[f"A{k:04d}.MXF"].record_sec - 13.0) < 1e-6 for k in range(2)))
    return ok


if __name__ == "__main__":
    results = [test_tc_jump(), test_close_gaps()]
    print("\nTOTUL OK" if all(results) else "\nUNELE TESTE AU EȘUAT")
    sys.exit(0 if all(results) else 1)
