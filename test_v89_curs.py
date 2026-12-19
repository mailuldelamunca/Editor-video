# -*- coding: utf-8 -*-
"""v8.9.0 — Regie Curs: regulile din curs, pe date sintetice; fără bifă nu se apelează nimic."""
import sys
from datetime import datetime

import film_longform as lf
import film_principal as film
import muzica_beats as beats
import regie_curs as rc
import regie_vizuala as rv
import resolve_timeline as rt
from media_organizer import MediaFile, stars_of

ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("  OK  " if cond else "  FAIL ") + name)


def media(name, kind="Video", category="", dur=600.0):
    return MediaFile(path=rf"X:\{name}", filename=name, file_type=kind, audio_category=category, device_category="",
                     device_name="", role_label="", duration=dur, start_time=datetime(2026, 7, 19), end_time=None,
                     timecode=None, time_reference=None, sample_rate=None, bit_depth=None, channels=2, resolution=None,
                     fps=25.0, davinci_color="Blue")


def clip(m, rec, src, length, moment, kind="video", track="Cam", **kw):
    return rt.PlacedClip(media=m, kind=kind, track_key=track, record_sec=rec, src_in_sec=src, length_sec=length,
                         moment=moment, color="Blue", track_index=1, **kw)


def vis(shot="medium", note="", emotional=False, quality=7):
    return rv.Visual(subject="couple", shot=shot, quality=quality, emotional=emotional, people=True, note=note)


# material: pregătiri (0), ședința (1000), biserica (2000), dans (3000), petrecere (4000)
moments = {"01_Pregatiri": 0, "06_Sedinta_Foto": 1000, "05_Biserica": 2000, "08_Dansul_Miresei": 3000,
           "09_Petrecere": 4000}
base = rt.TimelinePlan()
visuals = {}
for name, t in moments.items():
    for k in range(20):
        m = media(f"{name}_{k}.mp4")
        base.items.append(clip(m, t + k * 12, 0, 10, name))
        base.items.append(clip(m, t + k * 12, 0, 10, name, "audio", "Camera · Cam"))
        visuals[m.path] = vis("wide" if k % 5 == 0 else "close", "they laugh and hug" if k % 2 else "standing",
                              k % 3 == 0)
hora = media("09_Petrecere_hora.mp4")
base.items.append(clip(hora, 4500, 0, 60, "09_Petrecere"))
visuals[hora.path] = vis(note="guests in a circle dance")
lav = media("lav.wav", "Audio", "Lavaliera", 6000.0)
base.items.append(clip(lav, 0, 0, 6000, "", "audio", "Lavaliera"))
spans = [film.Span(2005, 2009, "Te iubesc si promit sa fiu alaturi de tine"), film.Span(2030, 2040, "de buna voie"),
         film.Span(2120, 2124, "schimbati verighetele")]

found = rc.hora_clips(base, spans, visuals)
check("anti-horă: după descrierea AI", found == {rc._norm(hora.path)})
heard = rc.hora_clips(base, [film.Span(4100, 4103, "hai la horă toată lumea")], {})
check("anti-horă: după cuvintele auzite, doar la petrecere", len(heard) >= 3 and all("petrecere" in h.lower() for h in heard))

res = rc.Reservoir(base, visuals, stars_of, found)
picks = res.take(2.5, 8)
check("rezervor: cele mai bune cadre, fără hore și fără repetări", len(picks) == 8 and all(p.score >= picks[-1].score for p in picks)
      and len({(p.clip.media.path, p.at) for p in picks}) == 8 and all(p.clip.media.path != hora.path for p in picks))

# plan: film simplu cu discurs lung la petrecere (200 s), jurăminte la biserică, dans
def film_plan():
    p = rt.TimelinePlan(video_tracks=["Video"], audio_tracks=["Camera · Video", "Lavaliera"])
    t = 0
    for name, n, src in (("09_Petrecere", 40, 4000), ("05_Biserica", 30, 2000), ("08_Dansul_Miresei", 12, 3000)):
        start = t
        for k in range(n):
            c = next(i for i in base.items if i.kind == "video" and i.moment == name and i.record_sec == src + (k % 20) * 12)
            p.items.append(clip(c.media, t, 0, 5, name))
            t += 5
        if name != "08_Dansul_Miresei":
            for k in range(int((t - start) // 10)):              # sunet tăiat la 10 s, cu salt în sursă
                p.items.append(clip(lav, start + k * 10, src + k * 12, 10, name, "audio", "Lavaliera"))
        p.moments.append(rt.MomentSpan(name, start, t - start, "Blue"))
    p.total_seconds = t
    return p


def v1(p):
    return sorted((i for i in p.items if i.kind == "video" and i.track_index == 1), key=lambda i: i.record_sec)


def gapless(p):
    seq = v1(p)
    return abs(seq[0].record_sec) < 0.01 and all(abs(a.record_sec + a.length_sec - b.record_sec) < 0.02
                                                 for a, b in zip(seq, seq[1:])) and \
        abs(seq[-1].record_sec + seq[-1].length_sec - p.total_seconds) < 0.02


p = film_plan()
before = p.total_seconds
notes = []
speech = [(0.0, 200.0), (200.0, 350.0)]
rc.apply_film(p, base, spans, speech, visuals, stars_of, film._near_rule({}), notes)
names = [m.name for m in p.moments]
hook = next(m for m in p.moments if m.name == rc.HOOK_MOMENT)
final = next(m for m in p.moments if m.name == rc.FINAL_MOMENT)
check("hook 15-30 s la început", hook.record_sec == 0 and 15 <= hook.length_sec <= 30)
check("final în crescendo 45-90 s la sfârșit", 45 <= final.length_sec <= 90 and
      abs(final.record_sec + final.length_sec - p.total_seconds) < 0.02 and names[-1] == rc.FINAL_MOMENT)
check("V1 rămâne fără goluri și suprapuneri", gapless(p))
check("valuri: bloc vizual în vorbirea lungă de la petrecere, nu în biserică", any("Valuri" in n for n in notes)
      and p.total_seconds > before + hook.length_sec + final.length_sec)
extra = [i for i in p.items if i.kind == "video" and i.track_key == rc.BROLL_TRACK]
check("B-roll pe pistă separată, doar imagine", extra and all(i.track_index > 1 for i in extra)
      and not [i for i in p.items if i.kind == "audio" and i.sync_info.startswith(("B-roll", "spirală"))])
church = next(m for m in p.moments if m.name == "05_Biserica")
memories = sorted(i.record_sec for i in extra if i.sync_info == "spirală: amintire")
gaps = [b - a for a, b in zip(memories, memories[1:])]
check("spirală: amintiri peste jurăminte, tot mai rare", len(memories) >= 2 and all(y > x for x, y in zip(gaps, gaps[1:]))
      and all(church.record_sec <= t < church.record_sec + church.length_sec for t in memories))
check("primul dans: cadre din pregătiri la început", sum(i.sync_info.startswith("spirală: dimineața") for i in extra) >= 3)
check("hora nu intră în hook / final / valuri", all(i.media.path != hora.path for i in p.items if i.sync_info == "regie curs"))

# muzica
song = {"duration": 200.0, "beats": [k * 0.5 for k in range(400)], "downbeats": [k * 2.0 for k in range(100)],
        "sections": [{"start": 0, "end": 20, "label": "intro"}, {"start": 20, "end": 50, "label": "drop"},
                     {"start": 50, "end": 130, "label": "breakdown"}, {"start": 130, "end": 170, "label": "drop"},
                     {"start": 170, "end": 200, "label": "outro"}]}
cut = beats.surgery(song, 130.0)
check("chirurgie: intro + refren 1 → ultimul refren + final", cut == [(0.0, 50.0), (130.0, 70.0)])
check("chirurgie: fără loc → tăierea obișnuită pe măsură", beats.surgery(song, 60.0) == beats._trim(song, 60.0))
a, b = media("a.mp3", "Audio", "Muzica", 200.0), media("b.mp3", "Audio", "Muzica", 200.0)
m = rt.TimelinePlan(items=[clip(media("x.mp4"), 0, 0, 60, ""), clip(media("y.mp4"), 60, 0, 60, ""),
                           clip(a, 0, 0, 60, "Muzica", "audio", "Muzica"), clip(b, 60, 10, 60, "Muzica", "audio", "Muzica")])
moved = rc.offset_music_cuts(m, "Muzica")
mus = sorted((i for i in m.items if i.track_key == "Muzica"), key=lambda i: i.record_sec)
check("lipitura muzicii la 16 cadre după tăietura video, muzica rămâne în timp", moved == 1
      and abs(mus[1].record_sec - 60.64) < 1e-6 and abs(mus[1].src_in_sec - 10.64) < 1e-6
      and abs(mus[0].length_sec - 60.64) < 1e-6)
amb = media("amb.wav", "Audio", "Sunet Ambiental")
m.items.append(clip(amb, 10, 0, 20, "", "audio", "Recorder_Ambiental"))
rc.duck_ambient(m, "Muzica")
check("ambianța sub muzică la −17 dB", next(i for i in m.items if i.media is amb).gain_db == -17.0)
pl = rt.TimelinePlan(items=[clip(media("x.mp4"), 0, 0, 400, "")], audio_tracks=[])
pl.moments = [rt.MomentSpan("x", 0, 180, "Blue")]
pl.total_seconds = 180.0
lf.add_music(pl, [("a.mp3", 100.0), ("b.mp3", 100.0)], [(0.0, 180.0, 0.0)], impacts=[92.0])
second = sorted((i for i in pl.items if i.kind == "audio"), key=lambda i: i.record_sec)[1]
check("melodia următoare intră pe momentul de impact", second.record_sec == 92.0 and second.src_in_sec == 0.0)

check("implicit debifat", film.FilmOptions().course is False and rt.TimelineOptions().highlight_course is False)

print("\nTOTUL OK" if ok else "\nAU FOST ERORI")
sys.exit(0 if ok else 1)
