"""
Test offline pentru Varianta 07.7:
  - momentele „TOT”: intră întregi (clipuri netăiate, cu sunetul camerei și sunetele externe de sub ele) în Highlights
    și Best Moment, la locul lor în ordinea zilei; camerele care filmează deodată rămân una sub alta; nu dau și nu
    primesc clipuri; la durata totală se socotesc câte 10 s;
  - avertismentul când durata cerută e sub dublul sumei momentelor TOT;
  - „Un singur track video”: toate bucățile pe prima pistă video (momentele TOT își păstrează camerele una sub alta);
  - stelele ⭐⭐ / ⭐⭐⭐ dintr-un moment TOT respectă regula lor (merg la început / sfârșit).
Rulare:  python test_v77.py
"""
import sys, tempfile
from datetime import datetime, timedelta
from media_organizer import MomentCluster, set_wow_stars
from resolve_timeline import (TimelineOptions, build_plan, build_highlight_plan, build_best_moment_plan, SYNC_METADATA,
                              STAR_OPEN_ZONE, whole_moment_warning, link_groups)
from test_timeline_plan import mk
from test_drona_durata import check, touch

T0 = datetime(2026, 6, 25, 12, 0, 0)


def day(d):
    """01_A și 03_C: câte 8 clipuri de 20 s. 02_B (TOT): 4 clipuri cam A + 4 cam B (pornite cu 5 s mai târziu, deci
    filmează deodată cu A), plus o lavalieră care acoperă tot momentul."""
    clusters = []
    for m, (name, color) in enumerate([("01_A", "Blue"), ("02_B", "Orange"), ("03_C", "Purple")]):
        files = []
        base_t = T0 + timedelta(hours=m)
        if name == "02_B":
            for k in range(4):
                files.append(mk(touch(d, f"B_A{k}.mp4"), "Video", 20.0, base_t + timedelta(seconds=40 * k), dev="CamA"))
                files.append(mk(touch(d, f"B_B{k}.mp4"), "Video", 20.0, base_t + timedelta(seconds=40 * k + 5), dev="CamB"))
            files.append(mk(touch(d, "B_LAV.wav"), "Audio", 200.0, base_t - timedelta(seconds=10), cat="Lavaliere", dev="Deity"))
        else:
            for k in range(8):
                files.append(mk(touch(d, f"{name}_{k}.mp4"), "Video", 20.0, base_t + timedelta(seconds=60 * k), dev="CamA"))
        files.sort(key=lambda f: f.start_time)
        clusters.append(MomentCluster(m + 1, name, files[0].start_time, files[-1].start_time, color, files))
    return clusters


def vids(plan):
    return sorted((it for it in plan.items if it.kind == "video"), key=lambda it: (it.record_sec, it.track_index))


def run():
    ok = True
    d = tempfile.mkdtemp()
    clusters = day(d)
    b_videos = [f for f in clusters[1].files if f.file_type == "Video"]
    base = build_plan(clusters, TimelineOptions(sync_mode=SYNC_METADATA))

    for label, builder, key, single_key in (("Highlights", build_highlight_plan, "highlight_total_seconds", "highlight_single_track"),
                                            ("Best Moment", build_best_moment_plan, "best_total_seconds", "best_single_track")):
        print(f"1. {label}: momentul 02_B pus TOT, durată cerută 60 s")
        opt = TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=5, whole_moments=("02_B",), highlight_long_seconds=4.0, **{key: 60.0})
        plan = builder(base, opt)
        v = vids(plan)
        names = [m.name for m in plan.moments]
        ok &= check(f"{label}: momentele în ordinea zilei (01_A, 02_B, 03_C)", names == ["01_A", "02_B", "03_C"])
        span = next(m for m in plan.moments if m.name == "02_B")
        inside = [it for it in v if span.record_sec - 1e-6 <= it.record_sec < span.record_sec + span.length_sec - 1e-6]
        ok &= check(f"{label}: în 02_B stau doar clipurile lui (nu primește nimic)",
                    {it.media.path for it in inside} == {f.path for f in b_videos})
        ok &= check(f"{label}: toate cele 8 clipuri ale lui 02_B, întregi (20 s, de la început)",
                    len(inside) == 8 and all(abs(it.length_sec - 20.0) < 1e-6 and abs(it.src_in_sec) < 1e-6 for it in inside))
        ok &= check(f"{label}: 02_B nu dă clipuri altor momente",
                    not any(it.media.path in {f.path for f in b_videos} for it in v if it not in inside))
        a_tracks = {it.track_index for it in inside if it.media.device_name == "CamA"}
        b_tracks = {it.track_index for it in inside if it.media.device_name == "CamB"}
        ok &= check(f"{label}: camerele care filmează deodată stau una sub alta (pe piste diferite)",
                    len(a_tracks) == 1 and len(b_tracks) == 1 and a_tracks != b_tracks)
        first_a = next(it for it in inside if it.media.filename == "B_A0.mp4")
        first_b = next(it for it in inside if it.media.filename == "B_B0.mp4")
        ok &= check(f"{label}: sincronizate (camera B la +5 s față de A)", abs(first_b.record_sec - first_a.record_sec - 5.0) < 1e-6)
        ok &= check(f"{label}: golurile dintre filmări scoase (02_B = 4 × 25 s)", abs(span.length_sec - 100.0) < 1e-6)
        cam_audio = [it for it in plan.items if it.kind == "audio" and it.media.file_type == "Video"
                     and it.media.path in {f.path for f in b_videos}]
        ok &= check(f"{label}: fiecare clip TOT are sunetul camerei lui, întreg",
                    len(cam_audio) == 8 and all(abs(a.length_sec - 20.0) < 1e-6 for a in cam_audio))
        lav = [it for it in plan.items if it.kind == "audio" and it.media.filename == "B_LAV.wav"
               and span.record_sec - 1e-6 <= it.record_sec < span.record_sec + span.length_sec]
        ok &= check(f"{label}: lavaliera acoperă tot momentul TOT (100 s, fără dubluri)",
                    abs(sum(a.length_sec for a in lav) - 100.0) < 0.05)
        groups = link_groups(plan.items, 25.0)
        linked = {id(a) for g in groups for a in g[1:]}
        ok &= check(f"{label}: sunetele momentului TOT sunt legate (Link) de clipuri", all(id(a) in linked for a in lav + cam_audio))
        rest = plan.total_seconds - span.length_sec
        ok &= check(f"{label}: celelalte momente primesc 60 - 10 = 50 s (obținut {rest:.1f} s)", abs(rest - 50.0) < 1.0)
        ok &= check(f"{label}: fără avertisment (60 s ≥ 2 × 10 s)", not plan.warnings)

        print(f"2. {label}: avertismentul când durata e sub dublul momentelor TOT")
        low = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=5, whole_moments=("02_B",), **{key: 15.0}))
        ok &= check(f"{label}: 15 s < 20 s → avertisment în plan și în raport",
                    low.warnings and any("TOT" in n for n in low.notes if n.startswith("⚠")))
        ok &= check(f"{label}: momentul TOT intră oricum întreg", any(m.name == "02_B" and abs(m.length_sec - 100.0) < 1e-6 for m in low.moments))

        print(f"3. {label}: „Un singur track video”")
        one = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=5, whole_moments=("02_B",),
                                            **{key: 60.0, single_key: True}))
        sp = next(m for m in one.moments if m.name == "02_B")
        outside = [it for it in vids(one) if not (sp.record_sec - 1e-6 <= it.record_sec < sp.record_sec + sp.length_sec - 1e-6)]
        ok &= check(f"{label}: toate bucățile pe V1", outside and all(it.track_index == 1 for it in outside))
        ok &= check(f"{label}: doar camerele momentului TOT ocupă V2", len(one.video_tracks) == 2)
        cams = [it for it in one.items if it.kind == "audio" and it.media.file_type == "Video" and it not in []]
        ok &= check(f"{label}: sunetul camerei pe A1 pentru bucăți",
                    all(a.track_index == 1 for a in cams if a.media.path in {it.media.path for it in outside}))
        plain = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=5, **{key: 60.0, single_key: True}))
        ok &= check(f"{label}: fără TOT, o singură pistă video", len(plain.video_tracks) == 1 and all(it.track_index == 1 for it in vids(plain)))

        print(f"4. {label}: fără TOT și fără un singur track = ca în 7.6")
        a = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=9, **{key: 60.0}))
        ok &= check(f"{label}: 3 piste video ca înainte", a.video_tracks[:3] == ["Propriu", "Vecin apropiat", "Vecin îndepărtat"])

    print("5. stelele dintr-un moment TOT")
    set_wow_stars(b_videos[2], 2, at=3.0)
    set_wow_stars(b_videos[3], 1, at=6.0)
    plan = build_highlight_plan(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=5, whole_moments=("02_B",),
                                                      highlight_total_seconds=60.0))
    v = vids(plan)
    ok &= check("⭐⭐ din momentul TOT merge la începutul timeline-ului", plan.moments[0].name == STAR_OPEN_ZONE
                and v[0].media is b_videos[2])
    ok &= check("⭐⭐ nu se mai repetă în momentul TOT", sum(1 for it in v if it.media is b_videos[2]) == 1)
    ok &= check("⭐ rămâne întreg în momentul TOT", any(it.media is b_videos[3] and abs(it.length_sec - 20.0) < 1e-6 for it in v))
    set_wow_stars(b_videos[2], 0)
    set_wow_stars(b_videos[3], 0)

    print("6. regula avertismentului")
    ok &= check("8 momente TOT, 159 s → avertisment", whole_moment_warning(159.0, 8, "Highlights") is not None)
    ok &= check("8 momente TOT, 160 s → fără avertisment", whole_moment_warning(160.0, 8, "Highlights") is None)
    ok &= check("fără momente TOT → fără avertisment", whole_moment_warning(5.0, 0, "Highlights") is None)

    print("\nTOTUL OK" if ok else "\nAU FOST ERORI")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
