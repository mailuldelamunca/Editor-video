"""
Test v8.4.0 — stilul învățat în Highlights / Best Moment (lungimi, anti-rafală), protecția profilului Highlights
și scorul Speech-urilor (slujba jos, jurăminte / urări sus).  Rulare (Python 3.13):  python test_v84_stil.py
"""
import os, tempfile, wave
from dataclasses import dataclass
import numpy as np
import antrenare_stil as st
import montaj_beat as mt
import muzica_beats as mb
from film_principal import FilmOptions
from resolve_timeline import TimelineOptions, build_plan, build_highlight_plan, build_best_moment_plan, SYNC_METADATA
from test_drona_durata import check, wedding
from test_v84_muzica import song


@dataclass
class S:
    start: float
    end: float
    text: str
    source: str = "a"


def runs(lengths):
    best = cur = 0
    for x in lengths:
        cur = cur + 1 if x < mt.BURST_SHORT - 1e-6 else 0
        best = max(best, cur)
    return best


def vlen(p):
    seen = {}
    for i in p.items:
        if i.kind == "video":
            seen.setdefault(round(i.record_sec, 3), i.length_sec)
    return [seen[k] for k in sorted(seen)]


def main() -> int:
    ok = True
    style = (0.56, 1.72)
    print("protecția profilului Highlights")
    old = {"kind": "highlights", "params": {"short_seconds": 0.56, "long_seconds": 1.72}, "stats": {}, "films": ["x"]}
    store = {"films": {"h": {"kind": "highlights", "analysis": {"shots": [], "verified": False}}}, "profiles": {"highlights": old}}
    r = st.learn(store, "highlights", require_verified=True)
    ok &= check("„Învață” fără tabele verificate păstrează profilul neschimbat", r is old and store["profiles"]["highlights"] is old)
    st.learn(store, "highlights")
    ok &= check("nici cu prea puține date nu se șterge", store["profiles"]["highlights"] is old)
    ok &= check("stilul citit din profil: (0,56; 1,72)", st.highlight_style(store) == style and st.highlight_style({"profiles": {}}) is None)

    print("\nHighlights / Best Moment fără muzică")
    cls, dr = wedding(counts=(60, 120, 10, 90, 1, 200, 63))
    base = build_plan(cls + [dr], TimelineOptions(sync_mode=SYNC_METADATA))
    for name, build in (("Highlights", build_highlight_plan), ("Best Moment", build_best_moment_plan)):
        a = build(base, TimelineOptions(highlight_seed=3))
        b = build(base, TimelineOptions(highlight_seed=3, highlight_style=style))
        la, lb = vlen(a), vlen(b)
        print(f"  {name}: Standard {len(la)} planuri, medie {np.mean(la):.2f} s; profil {len(lb)} planuri, medie {np.mean(lb):.2f} s, rafală max {runs(lb)}")
        ok &= check(f"{name}: profilul dă planuri mai scurte", np.mean(lb) < np.mean(la))
        ok &= check(f"{name}: cel mult 3 planuri sub 0,8 s la rând", runs(lb) <= 3)
        v = sorted({round(i.record_sec, 4): i.length_sec for i in b.items if i.kind == "video"}.items())
        ok &= check(f"{name}: fără goluri / suprapuneri", all(abs(x[0] + x[1] - y[0]) < 1e-3 for x, y in zip(v, v[1:])))
        ok &= check(f"{name}: nimic peste sursă", all(i.src_in_sec + i.length_sec <= i.media.duration + 1e-3 for i in b.items if i.media.duration))
    t = build_highlight_plan(base, TimelineOptions(highlight_seed=3, highlight_total_seconds=120.0, highlight_style=style))
    ok &= check(f"cu durată cerută: tot fără rafale ({t.total_seconds:.0f} s)", runs(vlen(t)) <= 3 and t.total_seconds > 60)

    print("\npe muzică")
    d = tempfile.mkdtemp()
    os.environ["LOCALAPPDATA"] = d
    y = song(129, [0] * 4 + [2] * 16 + [0] * 4)[0]
    wav = os.path.join(d, "m.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(mb.SR)
        w.writeframes((np.clip(y, -1, 1) * 32000).astype("<i2").tobytes())
    a = mb.analyze(wav, cache=os.path.join(d, "c"))
    g0 = mt.build_cut_grid(a, [20.0] * 300)
    g1 = mt.build_cut_grid(a, [20.0] * 300, shot_range=style)
    l1 = [c["length"] for c in g1["cuts"]]
    print(f"  Standard: rafală max {runs([c['length'] for c in g0['cuts']])}; profil: {runs(l1)}, planuri {min(l1):.2f}–{max(l1):.2f} s")
    ok &= check("pe beat, cu profil: cel mult 3 planuri scurte la rând", runs(l1) <= 3)
    calm = [g1["cuts"][i] for i in range(3, len(l1)) if runs(l1[i - 3:i]) == 3]
    ends = [c["start"] + c["length"] for c in calm]
    downs = np.array(a["downbeats"])
    ok &= check(f"planul așezat de după rafală se termină la schimbarea de măsură ({len(calm)} cazuri)", calm and np.mean([np.min(np.abs(downs - e)) <= 0.04 for e in ends]) >= 0.9)
    ok &= check("lipite și până la capăt", g1["reached_end"] and all(abs(x["start"] + x["length"] - z["start"]) < 1e-6 for x, z in zip(g1["cuts"], g1["cuts"][1:])))
    ok &= check("Film Principal nu are câmpul de stil Highlights", not hasattr(FilmOptions(), "highlight_style"))

    print("\nscorul Speech-urilor")
    texts = ["Amin, binecuvântează pe robul lui Dumnezeu și pe mama sa și pe tatăl său.",
             "Aleluia, aleluia, cuvântul din Sfânta Evanghelie de la Ioan.",
             "Te iubesc și promit că voi fi mereu lângă tine.",
             "Dragii noștri, vă urăm casă de piatră și noroc în viață!",
             "Și atunci am mers cu mașina până acolo jos."]
    c = mt.speech_candidates([S(i * 30.0, i * 30.0 + 7.0, x) for i, x in enumerate(texts)])
    order = [p.text[:20] for p in c]
    print("  ", [(p.text[:18], p.score) for p in c])
    ok &= check("jurământul și urarea sunt primele", {order[0], order[1]} == {texts[2][:20], texts[3][:20]})
    ok &= check("frazele de slujbă sunt ultimele (și sub vorbirea obișnuită)", {order[-1], order[-2]} == {texts[0][:20], texts[1][:20]})
    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
