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

# v8.8.0: cronologie și reacții din vecinătate
def react_at(times, barriers, windows=(20.0, 60.0)):
    main = media("vorbitor.mp4")
    others = [media(f"inv{int(x)}.mp4") for x in times]
    b = rt.TimelinePlan(items=[clip(main, 1000, 0, 30)] + [clip(m, t, 0, 8) for m, t in zip(others, times)])
    p = rt.TimelinePlan(items=[clip(main, 0, 0, 30)])
    lf.add_reactions(p, b, [(0.0, 30.0)], [], {m.path: vis() for m in others}, rule=lambda m: (windows, barriers))
    at = {m.path: t for m, t in zip(others, times)}
    return sorted(at[i.media.path] for i in p.items if i.media is not main)


check("treapta 1: ia vecinul din ±20 s, nu pe cel de la 45 s", react_at([1040, 1075], [])[0] == 1040
      and 1075 not in react_at([1040, 1041, 1042, 1043, 1044, 1045, 1046, 1047, 1075], []))
check("treapta 2: până la ±60 s", set(react_at([1075], [])) == {1075})
check("treapta 3: nimic în fereastră → cadrul rămâne pe vorbitor", react_at([1200, 700], []) == [])
check("bariera de sub-moment: nu trece în etapa următoare", react_at([1042], [1035]) == [])
check("ancora audio: același lucru la petrecere", react_at([1040], [1032], (20.0,)) == [])
rule = film._near_rule({"church": [5], "party": [7]})
check("regula: biserică 20/60, petrecere 20, restul liber", rule("05_Biserica") == ((20.0, 60.0), [5])
      and rule("09_Petrecere") == ((20.0,), [7]) and rule("01_Pregatiri_Mireasa") is None)
check("ancore în transcriere", all(film.ANCHOR_RE.search(film._ascii(x)) for x in
      ["Invităm nașii pe ringul de dans", "urmează dansul miresei", "vine tortul", "aruncă buchetul", "Dansul nașilor"])
      and not film.ANCHOR_RE.search(film._ascii("la mulți ani tuturor")))

# v8.8.0: muzică pe momente
songs = [("a.mp3", 100.0), ("b.mp3", 300.0), ("c.mp3", 50.0), ("d.mp3", 60.0)]
dur = dict(songs)
picked, short = lf.pick_songs({"01_Pregatiri": "*", "04_First_Look": "a.mp3", "06_Sedinta": "*", "02_Mire": "*"},
                              {"01_Pregatiri": 200, "04_First_Look": 40, "06_Sedinta": 100, "02_Mire": 500}, songs, dur)
used = [p for v in picked.values() for p, _d in v]
check("automat: fără repetiții, melodia aleasă de mână păstrată", len(used) == len(set(used))
      and picked["04_First_Look"] == [("a.mp3", 100.0)] and picked["01_Pregatiri"] == [("b.mp3", 300.0)])
check("melodii înlănțuite, iar lipsa e anunțată", [p for p, _d in picked["06_Sedinta"]] == ["c.mp3", "d.mp3"]
      and short == ["02_Mire"])
p = rt.TimelinePlan(items=[clip(media("v.mp4"), 0, 0, 200)], audio_tracks=[])
n = lf.add_moment_music(p, [(10, 70, [("a.mp3", 100.0)]), (120, 180, [("c.mp3", 50.0), ("d.mp3", 60.0)])],
                        [(30, 40)], -24.0)
mu = sorted((i for i in p.items if i.track_key == lf.MUSIC_TRACK), key=lambda i: i.record_sec)
first = [i for i in mu if i.record_sec < 100]
check("fiecare moment: doar în intervalul lui, cu fade-in și fade-out", n == len(mu) and first[0].record_sec == 10
      and first[0].xfade_frames == lf.mb.FADE_OUT_FRAMES and first[-1].fade_out_frames == lf.mb.FADE_OUT_FRAMES
      and abs(first[-1].record_sec + first[-1].length_sec - 70) < 1e-6 and mu[-1].fade_out_frames > 0
      and not any(70 < i.record_sec < 120 for i in mu))
check("ducking -24 dB sub vorbe", min(i.gain_db for i in first) == -24.0 and max(i.gain_db for i in first) == 0.0)
check("momentele de atmosferă", all(film.ATMOSPHERE_RE.search(x) for x in
      ["01_Pregatiri_Mireasa", "02_Pregătiri_Mire", "04_First_Look", "06_Sedinta_Foto", "Ședință"])
      and not film.ATMOSPHERE_RE.search("05_Biserica"))

# v8.8.0: lista de melodii
import muzica_beats as beats


def song(dur, outro=None):
    bt = [k * 0.5 for k in range(int(dur * 2))]
    secs = [{"start": 0.0, "end": outro or dur, "label": "drop", "energy": 1.0}]
    if outro:
        secs.append({"start": outro, "end": dur, "label": "outro", "energy": 0.2})
    return {"duration": dur, "bpm": 120.0, "confidence": 0.9, "beats": bt, "downbeats": bt[::4], "sections": secs,
            "energy": {"hop": 0.5, "values": [1.0] * int(dur * 2)}}


mix = beats.combine([("a.mp3", song(200.0)), ("b.mp3", song(30.0)), ("c.mp3", song(180.0, outro=160.0))], 150.0)
parts = mix["parts"]
check("ordinea aleasă, durata cerută (cel mult o măsură mai puțin)", [p["path"] for p in parts][:2] == ["a.mp3", "b.mp3"]
      and 148.0 <= mix["duration"] <= 150.0)
check("melodia scurtă intră întreagă, restul primește partea ei", mix["song_seconds"][1] == 30.0)
check("tăieturile sunt pe început de măsură", all(p["src"] % 2.0 == 0 and (p["src"] + p["length"]) % 2.0 == 0
                                                  for p in parts))
check("melodia lungă păstrează outro-ul ei", parts[-1]["path"] == "c.mp3" and parts[-1]["src"] == 160.0
      and abs(parts[-1]["src"] + parts[-1]["length"] - 180.0) < 1e-6)
check("bucățile sunt lipite, fără goluri", all(abs(a["start"] + a["length"] - b["start"]) < 1e-6
                                               for a, b in zip(parts, parts[1:])))
import montaj_beat as mbeat
plan_m = rt.TimelinePlan(audio_tracks=[])
mbeat.finish_music(plan_m, [], [], mix["duration"], rt.TimelineOptions(), mix, "a.mp3")
mus = sorted(plan_m.items, key=lambda i: i.record_sec)
check("pista Muzica: fișierul și poziția din fiecare bucată", [i.media.filename for i in mus] ==
      [p["path"] for p in parts] and mus[-1].src_in_sec == 160.0 and all(i.xfade_frames for i in mus[1:]))

# v8.8.0: rețeta de secvențe
import reteta


def sh(start, dur, moment, size):
    return {"start": start, "dur": dur, "moment": moment, "shot_size": size}


ref = {"f1": [sh(0, 10, "getting_ready_bride", "wide"), sh(10, 10, "getting_ready_bride", "close"),
              sh(20, 10, "getting_ready_groom", "wide"), sh(30, 10, "getting_ready_bride", "medium"),
              sh(40, 60, "ceremony", "wide")]}
r = reteta.build(ref, "long", [0.5])
check("rețeta: ponderi, ordine, alternanță, mărimi", r["sections"]["ceremony"]["share"] == 0.6
      and list(r["sections"])[-1] == "ceremony" and r["alternation"]["switches"] == 2
      and r["shots"]["getting_ready_bride"]["next"]["wide"] == {"close": 1.0} and r["voice_share"] == 0.5)
check("ghidul lizibil", "Mireasă ↔ Mire" in reteta.guide(r) and "Ceremonia" in reteta.guide(r))
check("numele momentelor din program", [reteta.moment_key(n) for n in
      ["01_Pregatiri_Mireasa", "02_Pregatiri_Mire", "04_First_Look", "05_Biserica", "06_Sedinta_Foto",
       "09_Petrecere", "08_Dansul_Miresei", "03_Intampinare"]] == ["getting_ready_bride", "getting_ready_groom",
      "first_look", "ceremony", "portraits", "reception", "dancing", None])
w = reteta.weights(r, ["01_Pregatiri_Mireasa", "02_Pregatiri_Mire", "03_Intampinare"],
                   {"01_Pregatiri_Mireasa": 100.0, "02_Pregatiri_Mire": 100.0, "03_Intampinare": 100.0})
check("ponderi din rețetă, momentele necunoscute la aceeași scară", w["01_Pregatiri_Mireasa"] == 0.3
      and w["02_Pregatiri_Mire"] == 0.1 and abs(w["03_Intampinare"] - 0.2) < 1e-9)
flow = {"share": {}, "next": {"wide": {"close": 1.0}, "close": {"medium": 1.0}, "medium": {"wide": 1.0}}}
check("tiparul de cadre: larg → detaliu → mediu", reteta.follow_sizes(
      ["wide", "wide", "medium", "close"], lambda x: x, flow) == ["wide", "close", "medium", "wide"])
ma, mm = media("a.mp4"), media("m.mp4")
pl = rt.TimelinePlan(items=[clip(ma, k * 10, k * 10, 10) for k in range(4)] + [clip(mm, 40 + k * 10, k * 10, 10) for k in
                     range(4)] + [clip(media("amb.wav"), 0, 0, 80, kind="audio")],
                     moments=[rt.MomentSpan("01_Pregatiri_Mireasa", 0, 40, "Blue"),
                              rt.MomentSpan("02_Pregatiri_Mire", 40, 40, "Blue")])
n = reteta.alternate_prep(pl, 20.0)
vid = [i.media.filename for i in sorted(pl.items, key=lambda i: i.record_sec) if i.kind == "video"]
aud = [i for i in pl.items if i.kind == "audio"]
check("Mireasă ↔ Mire întrețesute, sunetul tăiat la hotare", n == 4
      and vid == ["a.mp4"] * 2 + ["m.mp4"] * 2 + ["a.mp4"] * 2 + ["m.mp4"] * 2
      and abs(sum(i.length_sec for i in aud) - 80) < 1e-6 and len(aud) == 4)
check("implicit debifat: fără rețetă în opțiuni", film.FilmOptions().recipe is None
      and rt.TimelineOptions().highlight_recipe is None)

mom = [rt.MomentSpan(n, a, 10, "Blue") for n, a in (("Mireasa", 0), ("Mire", 10), ("Mireasa", 20), ("Mire", 30),
                                                    ("First_Look", 40))]
spans, ch = film._music_spans(mom, {"Mireasa": "a.mp3", "Mire": "*", "First_Look": "*"})
check("muzică peste blocurile întrețesute: o singură întindere", spans == {"First_Look": (40, 50),
      "Mireasa + Mire": (0, 40)} and ch["Mireasa + Mire"] == "a.mp3")

print("\nTOTUL OK" if OK else "\nEȘEC")
sys.exit(0 if OK else 1)
