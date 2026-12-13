"""
Test offline pentru motorul de sincronizare (nu are nevoie de DaVinci Resolve).
Generează media sintetică cu ffmpeg: un recorder lavalieră lung + 2 camere cu ceasul decalat,
apoi verifică dacă planul corectează decalajele.
Rulare:  python test_timeline_plan.py
"""
import os, subprocess, tempfile, wave
from datetime import datetime
import numpy as np
from media_organizer import MediaFile, MomentCluster
from resolve_timeline import (TimelineOptions, build_plan, FFMPEG_BIN, SYNC_WAVEFORM, SYNC_METADATA)

SR = 16000
rng = np.random.default_rng(7)

def speechlike(seconds):
    n = int(seconds * SR)
    noise = rng.standard_normal(n)
    env = np.abs(np.convolve(rng.standard_normal(n), np.ones(1600) / 1600, mode="same"))
    env = env / env.max()
    return (noise * env).astype(np.float32)

def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32000).astype(np.int16).tobytes())

def mk(path, ftype, dur, start, cat="", dev="dev", role="", fps=25.0):
    mf = MediaFile(path=path, filename=os.path.basename(path), file_type=ftype, audio_category=cat,
        device_category="", device_name=dev, role_label=role, duration=dur, start_time=start,
        end_time=start, timecode=None, time_reference=None, sample_rate=None, bit_depth=None,
        channels=None, resolution=None, fps=fps if ftype == "Video" else None)
    mf.channels = 1
    return mf


def main():
    d = tempfile.mkdtemp()
    src = speechlike(600)
    lav_path = os.path.join(d, "LAV001.wav"); write_wav(lav_path, src)

    def cam(name, t_true, dur):
        seg = src[int(t_true * SR):int((t_true + dur) * SR)]
        seg = seg * 0.3 + 0.02 * rng.standard_normal(len(seg)).astype(np.float32)   # alt microfon, mai zgomotos
        wp = os.path.join(d, name + ".wav"); write_wav(wp, seg)
        mp = os.path.join(d, name + ".mp4")
        subprocess.run([FFMPEG_BIN, "-v", "quiet", "-y", "-f", "lavfi", "-i", f"color=c=black:s=64x64:d={dur}:r=25",
                        "-i", wp, "-shortest", "-c:v", "libx264", "-c:a", "aac", mp], check=True)
        return mp

    A = cam("C0001", 100, 30)   # adevăr: lav t=100s
    B = cam("C0002", 125, 30)   # adevăr: lav t=125s  -> diferență reală față de A = 25 s
    t0 = datetime(2026, 5, 1, 12, 0, 0)
    lav = mk(lav_path, "Audio", 600, t0, "Lavaliere", "Deity")
    va = mk(A, "Video", 30, datetime(2026, 5, 1, 12, 1, 47), dev="Sony_FX6", role="Cam_A")   # ceas +7 s
    vb = mk(B, "Video", 30, datetime(2026, 5, 1, 12, 2, 2), dev="Sony_FX3", role="Cam_B")    # ceas -3 s
    cluster = MomentCluster(index=1, name="01_Test", start_time=va.start_time, end_time=vb.end_time,
                            color="Blue", files=[va, vb, lav])

    ok = True
    for mode in (SYNC_WAVEFORM, SYNC_METADATA):
        plan = build_plan([cluster], TimelineOptions(sync_mode=mode), log=lambda m: None)
        by = {it.media.filename: it for it in plan.items}
        gap = by["C0002.mp4"].record_sec - by["C0001.mp4"].record_sec
        lav_it = by["LAV001.wav"]
        # v3.3+: lavaliera e întreagă (src_in 0); poziția camerei A față de începutul ei trebuie să fie 100 s
        a_vs_lav = by["C0001.mp4"].record_sec - lav_it.record_sec
        print(f"[{mode}] decalaj B-A = {gap:.2f}s (real 25.00) | A fata de lav = {a_vs_lav:.2f}s (real 100.00) "
              f"| lav src_in {lav_it.src_in_sec:.2f}s | durata moment {plan.moments[0].length_sec:.1f}s "
              f"| piste V={plan.video_tracks} A={plan.audio_tracks}")
        if mode == SYNC_WAVEFORM:
            ok &= abs(gap - 25.0) < 0.1 and abs(a_vs_lav - 100.0) < 0.1
            ok &= abs(lav_it.src_in_sec) < 1e-6 and abs(lav_it.length_sec - 600) < 1e-6
        else:
            ok &= abs(gap - 15.0) < 0.01   # metadatele greșite se văd 1:1
    plan = build_plan([cluster], TimelineOptions(sync_mode=SYNC_METADATA))
    ok &= len(plan.audio_tracks) == 3   # lav + câte o pistă pentru fiecare cameră
    print("piste audio:", plan.audio_tracks)
    print("TEST:", "OK" if ok else "EȘUAT")
    raise SystemExit(0 if ok else 1)

def test_segments():
    """Audio-ul extern se pune ÎNTREG la poziția ceasului său (v3.3+, ca în `Sincron Bun.xml`), nu se mai taie pe
    segmentele video; camerele stau la ceasul lor față de el și sunt pe primele piste audio."""
    d = tempfile.mkdtemp()
    def touch(n):
        p = os.path.join(d, n); open(p, "wb").write(b"x"); return p
    t = lambda h, m, s: datetime(2026, 5, 1, h, m, s)
    lav = mk(touch("LAV.wav"), "Audio", 175, t(12, 0, 0), "Lavaliere", "Deity")         # se termină la 12:02:55
    va = mk(touch("A.mp4"), "Video", 30, t(12, 1, 40), dev="Sony_FX6", role="Cam_A")     # lav t=100..130
    vb = mk(touch("B.mp4"), "Video", 30, t(12, 2, 40), dev="Sony_FX6", role="Cam_A")     # lav t=160..190 (audio doar până la 175)
    cl = MomentCluster(index=1, name="01_Gap", start_time=va.start_time, end_time=vb.end_time, color="Blue",
                       files=[va, vb, lav])
    plan = build_plan([cl], TimelineOptions(sync_mode=SYNC_METADATA))
    segs = sorted((it for it in plan.items if it.media.filename == "LAV.wav"), key=lambda i: i.record_sec)
    cams = sorted((it for it in plan.items if it.kind == "video"), key=lambda i: i.record_sec)
    print("segmente lav:", [(round(s.record_sec, 1), round(s.src_in_sec, 1), round(s.length_sec, 1)) for s in segs])
    ok = len(segs) == 1 and len(cams) == 2
    if not ok:
        print("TEST SEGMENTE: EȘUAT")
        return False
    lav_it = segs[0]
    # lavaliera e întreagă: de la începutul fișierului, pe toată durata lui
    ok &= abs(lav_it.src_in_sec) < 1e-6 and abs(lav_it.length_sec - 175) < 1e-6
    # camerele sunt la ceasul lor față de lavalieră: A la lav t=100, B la lav t=160
    ok &= abs(cams[0].record_sec - lav_it.record_sec - 100) < 1e-6
    ok &= abs(cams[1].record_sec - lav_it.record_sec - 160) < 1e-6
    ok &= plan.audio_tracks[0].startswith("Camera") and plan.audio_tracks[-1].startswith("Lavaliere")
    print("piste audio:", plan.audio_tracks)
    print("TEST SEGMENTE:", "OK" if ok else "EȘUAT")
    return ok


def test_track_alignment():
    """Video N are sunetul camerei pe Audio N; lavalierele vin după; fiecare cameră are canalul 1 stereo."""
    d = tempfile.mkdtemp()
    def touch(n):
        p = os.path.join(d, n); open(p, "wb").write(b"x"); return p
    t = lambda h, m, s: datetime(2026, 5, 1, h, m, s)
    lav1 = mk(touch("L1.wav"), "Audio", 300, t(12, 0, 0), "Lavaliere", "Deity", "Lav_1")
    lav2 = mk(touch("L2.wav"), "Audio", 300, t(12, 0, 0), "Lavaliere", "Rode", "Lav_2")
    va = mk(touch("A.mp4"), "Video", 30, t(12, 1, 0), dev="Sony_FX6", role="Cam_A")
    vb = mk(touch("B.mp4"), "Video", 30, t(12, 1, 5), dev="Sony_FX3", role="Cam_B")
    cl = MomentCluster(index=1, name="01_Align", start_time=va.start_time, end_time=vb.end_time, color="Blue",
                       files=[vb, va, lav1, lav2])
    plan = build_plan([cl], TimelineOptions(sync_mode=SYNC_METADATA))
    ok = plan.audio_tracks[:2] == [f"Camera · {k}" for k in plan.video_tracks]
    ok &= len(plan.audio_tracks) == 4 and all(k.startswith("Lavaliere") for k in plan.audio_tracks[2:])
    cams = [i for i in plan.items if i.kind == "audio" and i.track_key.startswith("Camera")]
    ok &= all(i.channel_map == (1, 1) for i in cams) and all(i.track_index == plan.video_tracks.index(i.track_key[9:]) + 1 for i in cams)
    # sunetul extern e întreg (v3.3+) și camerele stau la ceasul lor față de el (A la +60 s, B la +65 s)
    ext = [i for i in plan.items if i.kind == "audio" and i.media.file_type == "Audio"]
    ok &= len(ext) == 2 and all(abs(i.src_in_sec) < 1e-6 and abs(i.length_sec - i.media.duration) < 1e-6 for i in ext)
    vid = {i.media.filename: i for i in plan.items if i.kind == "video"}
    ok &= all(abs(vid["A.mp4"].record_sec - i.record_sec - 60) < 1e-6 for i in ext)
    ok &= all(abs(vid["B.mp4"].record_sec - i.record_sec - 65) < 1e-6 for i in ext)
    print("piste V:", plan.video_tracks, "| piste A:", plan.audio_tracks)
    print("TEST ALINIERE:", "OK" if ok else "EȘUAT")
    return ok


def test_highlights():
    """Timeline 2: toate clipurile o dată, secvențe 1-2,5 s, fără gap, 3+3 piste, zone cu vecini, sunet sincron."""
    import random as _r
    from resolve_timeline import (build_highlight_plan, highlight_donation_weights, highlight_clip_length,
                                  _split_counts, _marker_color, _MARKER_COLOR, HL_CAMERA_AUDIO_TRACKS)
    ok = True

    # ponderile de donare (exemplul din cerere, 5 zone)
    near = lambda a, b: abs(a - b) < 1e-9
    w = lambda z, n=5: highlight_donation_weights(z, n)
    ok &= all(near(w(0)[k], v) for k, v in {0: .55, 1: .30, 2: .15}.items()) and len(w(0)) == 3
    ok &= all(near(w(4)[k], v) for k, v in {4: .55, 3: .30, 2: .15}.items()) and len(w(4)) == 3
    ok &= all(near(w(2)[k], v) for k, v in {2: .55, 1: .15, 3: .15, 0: .075, 4: .075}.items()) and len(w(2)) == 5
    ok &= all(near(w(1)[k], v) for k, v in {1: .55, 0: .15, 2: .15, 3: .15}.items()) and len(w(1)) == 4
    ok &= all(near(w(3)[k], v) for k, v in {3: .55, 4: .15, 2: .15, 1: .15}.items()) and len(w(3)) == 4
    ok &= all(near(sum(highlight_donation_weights(z, n).values()), 1.0) for n in (1, 2, 3, 4, 5, 8) for z in range(n))
    ok &= highlight_donation_weights(0, 1) == {0: 1.0}
    ok &= all(sum(_split_counts(n, w(z)).values()) == n for n in (0, 1, 7, 22, 66) for z in range(5))

    # lungimea secvenței
    o = TimelineOptions()
    ok &= highlight_clip_length(0.5, o) is None and near(highlight_clip_length(2.0, o), 1.0)
    ok &= near(highlight_clip_length(3.0, o), 1.0) and near(highlight_clip_length(8.0, o), 2.5)
    ok &= near(highlight_clip_length(5.5, o), 1.75) and near(highlight_clip_length(40.0, o), 2.5)

    # culorile markerelor: Orange nu există la markere
    valid = {"Blue", "Cyan", "Green", "Yellow", "Red", "Pink", "Purple", "Fuchsia", "Rose", "Lavender", "Sky", "Mint",
             "Lemon", "Sand", "Cocoa", "Cream"}
    ok &= _marker_color("Orange") in valid and all(v in valid for v in _MARKER_COLOR.values()) and _marker_color("Pink") == "Pink"

    # plan complet pe date sintetice: 5 zone cu 40/28/12/18/10 clipuri, lungimi diverse (și sub 1 s)
    d = tempfile.mkdtemp()
    def touch(n):
        p = os.path.join(d, n); open(p, "wb").write(b"x"); return p
    t0 = lambda h, m, s: datetime(2026, 5, 1, h, m, s)
    rr = _r.Random(7)
    lav = mk(touch("L.wav"), "Audio", 20000, t0(10, 0, 0), "Lavaliere", "Deity", "Lav_1")
    cls, total_usable = [], 0
    for zi, (name, n_clips) in enumerate(zip(["01_A", "02_B", "03_C", "04_D", "05_E"], [40, 28, 12, 18, 10])):
        files, cur = [], 0.0
        for k in range(n_clips):
            dur = rr.choice([0.6, 2.0, 2.9, 3.0, 4.5, 6.0, 8.0, 12.0, 30.0]) 
            start = t0(11 + zi, 0, 0) + __import__("datetime").timedelta(seconds=cur)
            files.append(mk(touch(f"V{zi}_{k}.mp4"), "Video", dur, start, dev="Sony_FX6", role="Cam_A"))
            cur += dur + rr.choice([0.0, 3.0, 20.0])
            total_usable += dur >= 1.0
        cls.append(MomentCluster(index=zi + 1, name=name, start_time=files[0].start_time, end_time=files[-1].end_time,
                                 color=["Orange", "Yellow", "Green", "Purple", "Pink"][zi], files=files + [lav]))
    base = build_plan(cls, TimelineOptions(sync_mode=SYNC_METADATA))
    names = [m.name for m in base.moments]
    zone_of = {n: i for i, n in enumerate(names)}

    for seed in range(15):
        hp = build_highlight_plan(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=seed))
        vids = sorted((i for i in hp.items if i.kind == "video"), key=lambda i: i.record_sec)
        # fiecare clip utilizabil o singură dată
        ok &= len(vids) == total_usable and len({v.media.path for v in vids}) == total_usable
        # lungimi după regulă
        ok &= all(abs(v.length_sec - highlight_clip_length(v.media.duration, o)) < 1e-6 for v in vids)
        # fără gap, de la 0, durata totală = suma
        ok &= abs(vids[0].record_sec) < 1e-9
        ok &= all(abs((a.record_sec + a.length_sec) - b.record_sec) < 1e-6 for a, b in zip(vids, vids[1:]))
        ok &= abs(hp.total_seconds - sum(v.length_sec for v in vids)) < 1e-6
        # piste: 3 video + (3 camera, lavaliera) audio + Melodii + SFX
        ok &= hp.video_tracks == ["Propriu", "Vecin apropiat", "Vecin îndepărtat"]
        ok &= hp.audio_tracks[:3] == HL_CAMERA_AUDIO_TRACKS and hp.audio_tracks[-2:] == ["Melodii", "SFX"]
        ok &= hp.audio_tracks[3:-2] == [k for k in base.audio_tracks if not k.startswith("Camera · ")]
        ok &= not hp.markers
        # zone în ordine, blocuri continue
        ok &= [m.name for m in hp.moments] == names
        ok &= all(abs((a.record_sec + a.length_sec) - b.record_sec) < 1e-6 for a, b in zip(hp.moments, hp.moments[1:]))
        for v in vids:
            blk = next(m for m in hp.moments if m.record_sec - 1e-6 <= v.record_sec < m.record_sec + m.length_sec - 1e-6)
            dist = abs(zone_of[v.moment] - zone_of[blk.name])
            ok &= dist <= 2 and v.track_index == (1 if dist == 0 else 2 if dist == 1 else 3)
            ok &= v.color == base.moments[zone_of[v.moment]].color          # culoarea momentului de origine
            # sunetul camerei: aceeași pistă ca video-ul, aceeași poziție și lungime
            cam = [i for i in hp.items if i.kind == "audio" and i.media.path == v.media.path]
            ok &= len(cam) == 1 and cam[0].track_index == v.track_index and cam[0].track_key == f"Camera · {v.track_key}"
            ok &= abs(cam[0].record_sec - v.record_sec) < 1e-6 and abs(cam[0].length_sec - v.length_sec) < 1e-6
            # sunetul extern: în interiorul secvenței video, pe pista lui (după cele 3 de cameră)
            ext = [i for i in hp.items if i.kind == "audio" and i.media.file_type == "Audio"
                   and v.record_sec - 1e-6 <= i.record_sec < v.record_sec + v.length_sec - 1e-6]
            ok &= all(i.record_sec + i.length_sec <= v.record_sec + v.length_sec + 1e-6 and i.track_index > 3 for i in ext)
    # compoziția reală pe zone aproape de țintă (zona mare, A: ~55% proprii)
    hp = build_highlight_plan(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=1))
    print("\n".join(hp.notes))
    # același seed = același rezultat
    f = lambda p: [(i.media.filename, round(i.src_in_sec, 3), round(i.length_sec, 3), i.track_index) for i in p.items]
    ok &= f(build_highlight_plan(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=3))) == \
          f(build_highlight_plan(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=3)))
    print("TEST HIGHLIGHT:", "OK" if ok else "EȘUAT")
    return ok


def test_best_moment():
    """Best Moment: inserții doar din zonele următoare (max 7), A<-2 din E, E<-3 din A, durate pe zonă, fără gap."""
    import random as _r
    from resolve_timeline import (build_best_moment_plan, best_moment_assignments, scaled_clip_length,
                                  HL_CAMERA_AUDIO_TRACKS)
    ok = True

    # regula de donare pe cazuri mici și mari (obiecte oarecare ca „clipuri")
    o = TimelineOptions()
    for n in (1, 2, 3, 4, 5, 6):
        by = {z: [object() for _ in range(30)] for z in range(n)}
        own, rec = best_moment_assignments(by, n, _r.Random(n), o)
        allc = [id(x) for z in range(n) for x in own[z]] + [id(it) for z in range(n) for it, _ in rec[z]]
        ok &= len(allc) == len(set(allc)) == 30 * n                       # fiecare clip o singură dată, niciunul pierdut
        for z in range(n):
            fwd = [d for d in (z + 1, z + 2) if d < n]
            from_fwd = [d for _, d in rec[z] if d in fwd]
            ok &= len(from_fwd) == (min(7, 30 * len(fwd)) if fwd else 0)
            other = [d for _, d in rec[z] if d not in fwd]
            if z == 0 and n > 1 and (n - 1) not in fwd:
                ok &= other == [n - 1] * 2                                  # A primește 2 din ultima
            elif z == n - 1 and n > 1:
                ok &= other == [0] * 3                                      # ultima primește 3 din prima
            else:
                ok &= other == []
    # puține clipuri: nu se inventează, nu se pierd
    by = {0: [object()], 1: [], 2: [object() for _ in range(3)]}
    own, rec = best_moment_assignments(by, 3, _r.Random(1), o)
    ok &= sum(len(v) for v in own.values()) + sum(len(v) for v in rec.values()) == 4

    # plan complet pe date sintetice
    d = tempfile.mkdtemp()
    def touch(n):
        p = os.path.join(d, n); open(p, "wb").write(b"x"); return p
    t0 = lambda h, m, s: datetime(2026, 5, 1, h, m, s)
    rr = _r.Random(11)
    lav = mk(touch("L.wav"), "Audio", 20000, t0(10, 0, 0), "Lavaliere", "Deity", "Lav_1")
    cls, usable = [], 0
    import datetime as _dt
    for zi, (name, n_clips) in enumerate(zip(["01_A", "02_B", "03_C", "04_D", "05_E"], [40, 34, 30, 32, 36])):
        files, cur = [], 0.0
        for k in range(n_clips):
            dur = rr.choice([0.6, 2.0, 2.9, 3.0, 4.5, 6.0, 8.0, 12.0, 30.0])
            files.append(mk(touch(f"V{zi}_{k}.mp4"), "Video", dur, t0(11 + zi, 0, 0) + _dt.timedelta(seconds=cur),
                            dev="Sony_FX6", role="Cam_A"))
            cur += dur + rr.choice([0.0, 3.0, 20.0])
            usable += dur >= 1.0
        cls.append(MomentCluster(index=zi + 1, name=name, start_time=files[0].start_time, end_time=files[-1].end_time,
                                 color=["Orange", "Yellow", "Green", "Purple", "Pink"][zi], files=files + [lav]))
    base = build_plan(cls, TimelineOptions(sync_mode=SYNC_METADATA))
    names = [m.name for m in base.moments]
    zone_of = {n: i for i, n in enumerate(names)}
    ranges = {"01_A": (2.0, 5.0), "03_C": (1.0, 2.0)}                     # restul: valorile implicite 1,5 - 4
    for seed in range(15):
        opt = TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=seed, best_zone_ranges=ranges)
        hp = build_best_moment_plan(base, opt)
        vids = sorted((i for i in hp.items if i.kind == "video"), key=lambda i: i.record_sec)
        ok &= len(vids) == usable and len({v.media.path for v in vids}) == usable
        ok &= abs(vids[0].record_sec) < 1e-9 and all(abs((a.record_sec + a.length_sec) - b.record_sec) < 1e-6
                                                     for a, b in zip(vids, vids[1:]))
        ok &= hp.video_tracks == ["Propriu", "Vecin apropiat", "Vecin îndepărtat"] and hp.audio_tracks[:3] == HL_CAMERA_AUDIO_TRACKS
        ok &= hp.audio_tracks[-2:] == ["Melodii", "SFX"] and not hp.markers and [m.name for m in hp.moments] == names
        recv = {z: [] for z in range(5)}
        for v in vids:
            blk = next(m for m in hp.moments if m.record_sec - 1e-6 <= v.record_sec < m.record_sec + m.length_sec - 1e-6)
            bz, oz = zone_of[blk.name], zone_of[v.moment]
            if bz != oz:
                recv[bz].append(oz)
            dist = abs(bz - oz)
            ok &= v.track_index == (1 if dist == 0 else 2 if dist == 1 else 3)
            lo, hi = ranges.get(blk.name, (1.5, 4.0))
            hi = min(hi, opt.best_clip_max_seconds)   # plafonul global Best Moment (implicit 4 s, din Varianta 03)
            lo = min(lo, hi)
            ok &= abs(v.length_sec - scaled_clip_length(v.media.duration, lo, hi)) < 1e-6
            ok &= v.length_sec <= v.media.duration + 1e-9
            ok &= v.color == base.moments[oz].color
            cam = [i for i in hp.items if i.kind == "audio" and i.media.path == v.media.path]
            ok &= len(cam) == 1 and cam[0].track_index == v.track_index and abs(cam[0].length_sec - v.length_sec) < 1e-6
        # A: 7 din B/C + 2 din E; B: 7 din C/D; C: 7 din D/E; D: 7 din E; E: 3 din A
        ok &= sorted(recv[0]) == sorted([x for x in recv[0] if x in (1, 2)] + [4, 4]) and sum(x in (1, 2) for x in recv[0]) == 7
        ok &= len(recv[1]) == 7 and all(x in (2, 3) for x in recv[1])
        ok &= len(recv[2]) == 7 and all(x in (3, 4) for x in recv[2])
        ok &= len(recv[3]) == 7 and all(x == 4 for x in recv[3])
        ok &= recv[4] == [0, 0, 0]
    hp = build_best_moment_plan(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=1, best_zone_ranges=ranges))
    print("\n".join(hp.notes))
    f = lambda p: [(i.media.filename, round(i.src_in_sec, 3), round(i.length_sec, 3), i.track_index) for i in p.items]
    o3 = TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=3, best_zone_ranges=ranges)
    ok &= f(build_best_moment_plan(base, o3)) == f(build_best_moment_plan(base, o3))
    print("TEST BEST MOMENT:", "OK" if ok else "EȘUAT")
    return ok


def test_frame_rounding():
    """Segmentele lipite (cu lungimi de 1,5 s = 37,5 cadre etc.) trebuie să rămână contigue, cadru cu cadru, în Resolve."""
    import random as _r
    from resolve_timeline import _frame_at
    ok = True
    rr = _r.Random(3)
    for fps in (25.0, 24.0, 30.0, 50.0):
        for _ in range(200):
            cursor, prev_end = 0.0, 0
            for k in range(200):
                length = rr.choice([1.5, 2.5, 4.0, 1.0, 2.52, 3.1, rr.uniform(1.0, 4.0)])
                a = cursor
                # exact ca în plan: începutul = cursor, lungimea vine dintr-o diferență de float (eroare ~1e-13)
                x0 = rr.uniform(0, 500); x1 = x0 + length
                len_sec = (x1) - (x0)
                rec_f = _frame_at(a, fps)
                n = max(1, _frame_at(a + len_sec, fps) - rec_f)
                ok &= rec_f == prev_end
                prev_end = rec_f + n
                cursor += length
    print("TEST CADRE:", "OK" if ok else "EȘUAT")
    return ok


if __name__ == "__main__":
    ok2 = test_segments() and test_track_alignment() and test_highlights() and test_best_moment() and test_frame_rounding()
    main_ok = None
    try:
        main()
    except SystemExit as e:
        main_ok = (e.code == 0)
    raise SystemExit(0 if (ok2 and main_ok) else 1)
