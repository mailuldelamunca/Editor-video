# -*- coding: utf-8 -*-
"""v8.7.0: Long Form Film — limite noi, max 3 detalii, J/L-Cut și reacții, egalizare, muzică, învățare din montaj."""
import os, sys
from types import SimpleNamespace as NS

import antrenare_stil as st
import film_longform as lf
import montaj_meu as mm
import resolve_timeline as rt

OK = True


def check(name, cond):
    global OK
    OK &= bool(cond)
    print(("  OK  " if cond else "  FAIL ") + name)


# profil: planurile de ~1 s nu mai sunt ridicate la 2,5 s
films = {"a": {"shots": [{"dur": d, "transition_in": "cut"} for d in [0.6, 1.0, 1.2, 2.0, 3.0] * 20]}}
p = st.build_profile(films, "film_principal")["params"]
check("profil din planuri scurte: limitele noi", p["shot_min"] == 2.0 and p["piece_seconds"] == 2.0 and p["shot_shortest"] == 1.0
      and p["calm_min_shot"] == 1.5 and p["shot_max"] == 5.0)
store = {"films": {}, "profiles": {"film_principal": {"params": {"shot_min": 2.0}}}}
check("„Învață” fără tabele verificate păstrează profilul Film Principal",
      st.learn(store, "film_principal", require_verified=True) is store["profiles"]["film_principal"])


def media(name, cat="", ftype="Video"):
    return NS(path=os.path.join("X:\\nunta", name), filename=name, audio_category=cat, file_type=ftype, duration=600.0,
              stars=0)


def clip(m, rec, src, length, moment="05_Biserica", kind="video", track="Cam", **kw):
    return rt.PlacedClip(media=m, kind=kind, track_key=track, record_sec=rec, src_in_sec=src, length_sec=length,
                         moment=moment, color="Blue", track_index=1, **kw)


def vis(subject="guests", people=True, emotional=False):
    return NS(subject=subject, people=people, emotional=emotional)


# cel mult 3 detalii
clips = [clip(media(f"d{i}.mp4"), i, 0, 1) for i in range(6)] + [clip(media("om.mp4"), 9, 0, 1)]
v = {c.media.path: vis(people=False) for c in clips[:6]}
v[clips[6].media.path] = vis()
kept, n = lf.limit_props(clips, v, 3, lambda m: m.stars)
check("6 decoruri + 1 om → 3 decoruri + omul", len(kept) == 4 and n == 3 and clips[6] in kept)

# reacții: un plan de 30 s al preotului cu vorbire 0–30 s
main, lav = media("preot.mp4"), media("lav.wav", "Lavaliere", "Audio")
react = [media(f"r{i}.mp4") for i in range(8)]
base = rt.TimelinePlan(items=[clip(main, 100, 0, 30), clip(lav, 100, 0, 30, kind="audio", track="Lav")]
                       + [clip(m, 200 + 10 * i, 0, 8) for i, m in enumerate(react)])
plan = rt.TimelinePlan(items=[clip(main, 0, 0, 30), clip(lav, 0, 0, 30, kind="audio", track="Lav")],
                       audio_tracks=["Lav"], total_seconds=30.0)
spans = [NS(start=100.0, end=130.0, source=lav.path)]
speech = lf.film_speech(plan, base, spans)
check("vorbirea pe axa filmului", speech == [(0.0, 30.0)])
got = lf.add_reactions(plan, base, speech, [(100.0, 130.0)], {m.path: vis() for m in react})
vids = [i for i in plan.items if i.kind == "video"]
check("J-Cut la început, L-Cut la sfârșit, reacții în interior", got["J-Cut"] == 1 and got["L-Cut"] == 1 and got["reacție"] >= 2)
check("imaginea rămâne continuă, fără goluri", abs(vids[0].record_sec) < 1e-6 and all(
    abs(a.record_sec + a.length_sec - b.record_sec) < 1e-6 for a, b in zip(vids, vids[1:]))
      and abs(vids[-1].record_sec + vids[-1].length_sec - 30) < 1e-6)
check("vorbitorul rămâne sincron (sursa = poziția)", all(abs(i.src_in_sec - i.record_sec) < 1e-6
                                                         for i in vids if i.media is main))
check("sunetul neatins", [(i.record_sec, i.length_sec) for i in plan.items if i.kind == "audio"] == [(0, 30)])
used = [(i.media.path, i.src_in_sec) for i in vids if i.media is not main]
check("nicio reacție repetată", len(used) == len(set(used)))

# egalizare și muzică
speaking = set()
lf.film_speech(plan, base, spans, speaking)
done, missing, capped = lf.equalize_speech(plan, speaking, "ffmpeg", measure=lambda *a: (-32.0, -15.0))
check("lavaliera cu vorbire primește +12 dB", done == 1 and [i.gain_db for i in plan.items if i.media is lav] == [12.0])
plan.total_seconds = 100.0
segs = lf.music_segments([(10, 15), (17, 22)], [(60, 80)], 100.0, -24.0)
check("muzica: jos continuu peste pauza de 2 s", [g for _a, _b, g in segs] == [0.0, -24.0, 0.0, 0.0])
check("muzica oprită în dans", all(b <= 60 + 1e-6 or a >= 80 - 1e-6 for a, b, _g in segs))
n = lf.add_music(plan, [("m1.mp3", 45.0)], segs)
mus = [i for i in plan.items if i.track_key == "Muzica"]
check("melodia se reia și acoperă filmul", n == len(mus) and abs(mus[-1].record_sec + mus[-1].length_sec - 100) < 1e-6
      and all(0 <= i.src_in_sec and i.src_in_sec + i.length_sec <= 45 + 1e-6 for i in mus)
      and plan.audio_tracks == ["Lav", "Muzica"])

# învățare din montaj
pl = {"items": [{"kind": "video", "track": 1, "file": f"X:\\c{i}.mp4", "src_in_sec": 0, "length_sec": 4} for i in range(40)]
      + [{"kind": "video", "track": 2, "file": "X:\\rez.mp4", "src_in_sec": 0, "length_sec": 4, "enabled": False}]}
ed = [{"file": f"X:\\c{i}.mp4", "track": 1, "src_in_sec": 0, "length_sec": 2.5, "enabled": True} for i in range(5, 40)]
ed.append({"file": "X:\\rez.mp4", "track": 1, "src_in_sec": 0, "length_sec": 2.5, "enabled": True})
d = mm.compare(pl, ed)
check("scoase / urcate / scurtate", len(d["removed"]) == 5 and d["promoted"] == ["X:\\rez.mp4"] and d["trimmed"] == 36
      and mm.changed(d))
slow = {"items": [{"kind": "video", "track": 1, "file": "X:\\s.mp4", "src_in_sec": 1.2, "length_sec": 3.4, "speed": 0.5}]}
same = mm.compare(slow, [{"file": "X:\\s.mp4", "track": 1, "src_in_sec": 0.4, "length_sec": 3.44, "enabled": True}])
check("Slow-Mo neatins nu e socotit modificat", same["trimmed"] == 0 and not mm.changed(same))
store = {"films": {}, "profiles": {}}
mm.learn(store, d, "02_Film_Principal_30min")
q = store["profiles"]["film_principal"]["params"]
check("durata din montajul meu intră în profil", q["shot_min"] == 2.5 and q["piece_seconds"] == 2.5)
check("raportul profilului merge", "02" not in st.report(store["profiles"]["film_principal"]))
# dans scurt
import film_principal as film
mot = NS(has=lambda c: False, level=lambda *a: None)
dclips = [clip(media(f"dans{i}.mp4"), 1000 + 140 * i, 0, 137, moment="08_Dansul_Miresei") for i in range(6)]
shots = lf.dance_shots(dclips, 210.0, mot, lambda m: m.stars)
check("dans: 210 s, planuri de ~5 s din clipuri diferite", abs(sum(s[2] for s in shots) - 210) < 1e-6
      and max(s[2] for s in shots) <= 7 and len(shots) >= 40 and len({s[0].media.path for s in shots}) >= 4)
check("dans: fiecare plan în clipul lui, fără suprapuneri", all(c.record_sec <= x and x + n <= c.record_sec + 137 + 1e-6
      for c, x, n in shots) and all(a[1] + a[2] <= b[1] + 1e-6 for a, b in zip(shots, shots[1:])))
amb = clip(media("sala.wav", "Ambiental", "Audio"), 990, 0, 900, kind="audio", track="Amb")
check("dans: sunetul din sală de la primul clip", lf.dance_window([(1000, 1137)], [amb], 210) == (1000, True))
base = rt.TimelinePlan(items=dclips + [amb], audio_tracks=["Amb"])
clusters = [NS(name="08_Dansul_Miresei", is_drone=False)]
p = film._build_film_plan(base, clusters, {}, film.FilmOptions(equalize=False, music=()))
v = [i for i in p.items if i.kind == "video"]
a = [i for i in p.items if i.kind == "audio"]
check("plan: dansul are 3,5 min, imagine continuă", abs(p.total_seconds - 210) < 0.5 and len(v) >= 40
      and all(abs(x.record_sec + x.length_sec - y.record_sec) < 1e-6 for x, y in zip(v, v[1:])))
check("plan: un singur sunet continuu din sală, cu fade-out", len(a) == 1 and abs(a[0].length_sec - p.total_seconds) < 0.1
      and a[0].fade_out_frames == 50)
q = film._build_film_plan(base, clusters, {}, film.FilmOptions(equalize=False, short_dances=False))
check("fără bifă: dansul intră întreg", abs(q.total_seconds - 6 * 137) < 1)

# petrecerea adăugată mai târziu primește partea ei
def day(n_party):
    items = []
    for name, t0, n in (("01_Pregatiri_Mireasa", 0, 60), ("07_Restaurant", 2000, n_party), ("09_Sedinta_Foto", 9000, 60)):
        items += [clip(media(f"{name}_{i}.mp4"), t0 + 30 * i, 0, 25, moment=name) for i in range(n)]
    return rt.TimelinePlan(items=items)


def party_minutes(n_party):
    got = film.choose(day(n_party), [], [], film.FilmOptions())
    return sum(b - a for a, b in got["kept"] if 2000 <= a < 9000) / 60


check("Restaurant cu 20 min filmate: ~7 min în film", 6.0 <= party_minutes(48) <= 8.0)
import regie_vizuala as rv
d = day(20)
for it in d.items:
    if it.moment == "07_Restaurant":
        it.length_sec = 60.0
    it.record_sec = it.record_sec if it.moment != "07_Restaurant" else 2000 + 70 * int(it.media.filename.split("_")[-1][:-4])
got = film.choose(d, [], [], film.FilmOptions(visuals={i.media.path: rv.Visual(subject="guests", people=True) for i in d.items}, piece_seconds=2.0))
check("Restaurant cu analiză vizuală: tot ~7 min", 6.0 <= sum(b - a for a, b in got["kept"] if 2000 <= a < 9000) / 60 <= 8.0)
d = day(20)
for k, it in enumerate(i for i in d.items if i.moment == "07_Restaurant"):
    it.moment, it.record_sec, it.length_sec = "09_Petrecere", 2000 + 70 * k, 60.0
got = film.choose(d, [], [], film.FilmOptions(piece_seconds=2.0))
spans_p = [(a, b) for a, b in got["kept"] if 2000 <= a < 9000]
check("Petrecere (fără regie vizuală): ~7 min din planuri scurte", 6.0 <= sum(b - a for a, b in spans_p) / 60 <= 8.0
      and max(b - a for a, b in spans_p) <= 12)
check("Restaurant cu 2 clipuri: doar cât s-a filmat", party_minutes(2) <= 0.7)

# clipuri fără XML
from datetime import datetime, timedelta
from media_organizer import inherit_camera


def vid(name, utc, xml=True, cam="Sony_ILME-FX3A", folder="X:\\nunta"):
    t = datetime.fromisoformat(utc)
    return NS(path=os.path.join(folder, name), filename=name, file_type="Video", duration=10.0, utc_time=t,
              device_name=cam if xml else "Camera_Video", sidecars=["x.xml"] if xml else [],
              start_time=t + timedelta(hours=3) if xml else t, end_time=None, camera_inherited=False)


a, b = vid("C1072.MP4", "2026-10-24T18:29:00"), vid("C1075.MP4", "2026-10-24T19:38:00", xml=False)
other = vid("C1076.MP4", "2026-10-24T19:40:00", xml=False, folder="X:\\alt")
check("fără XML: camera și fusul orar de la vecin", inherit_camera([a, b, other]) == 1 and b.device_name == a.device_name
      and b.start_time == datetime(2026, 10, 24, 22, 38) and b.camera_inherited and other.device_name == "Camera_Video")
two = [vid("C0001.MP4", "2026-10-24T10:00:00"), vid("C0002.MP4", "2026-10-24T10:05:00", cam="Sony_ILME-FX6"),
       vid("C0003.MP4", "2026-10-24T10:10:00", xml=False)]
check("două camere în aceeași serie: nu ghicește", inherit_camera(two) == 0)

print("\nTOTUL OK" if OK else "\nEȘEC")
sys.exit(0 if OK else 1)
