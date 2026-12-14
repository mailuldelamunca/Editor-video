"""
Test offline pentru Varianta 07.6: stelele pe clipuri în Highlights și Best Moment.
  ⭐   = WOW + prioritate (intră primele când durata totală e limitată)
  ⭐⭐  = WOW + la începutul timeline-ului, ⭐⭐⭐ = WOW + la sfârșitul lui (o singură dată, în ordinea filmării)
  bucata se ia în jurul cadrului marcat (wow_at)
Rulare:  python test_v76.py
"""
import sys, tempfile
from datetime import datetime, timedelta
from media_organizer import MomentCluster, set_wow_stars, stars_of, media_tags, WOW_KEYWORD
from resolve_timeline import (TimelineOptions, build_plan, build_highlight_plan, build_best_moment_plan, SYNC_METADATA,
                              STAR_OPEN_ZONE, STAR_CLOSE_ZONE)
from test_timeline_plan import mk
from test_drona_durata import check, touch

T0 = datetime(2026, 6, 25, 12, 0, 0)


def day(d):
    """3 momente × 8 clipuri video de 20 s, la 60 s unul de altul."""
    clusters, allc = [], []
    for m, (name, color) in enumerate([("01_A", "Blue"), ("02_B", "Orange"), ("03_C", "Purple")]):
        clips = []
        for k in range(8):
            t = T0 + timedelta(hours=m, seconds=60 * k)
            clips.append(mk(touch(d, f"{name}_{k}.mp4"), "Video", 20.0, t, dev="Cam"))
        clusters.append(MomentCluster(m + 1, name, clips[0].start_time, clips[-1].start_time, color, clips))
        allc += clips
    return clusters, allc


def vids(plan):
    return sorted((it for it in plan.items if it.kind == "video"), key=lambda it: it.record_sec)


def run():
    ok = True
    d = tempfile.mkdtemp()
    clusters, c = day(d)
    two = [c[5], c[12]]          # ⭐⭐ (din momentele A și B)
    three = [c[3], c[20]]        # ⭐⭐⭐
    one = c[17]                  # ⭐ (moment C)
    set_wow_stars(one, 1, at=15.0)
    for f in two:
        set_wow_stars(f, 2, at=4.0)
    for f in three:
        set_wow_stars(f, 3, at=10.0)

    print("1. stelele = WOW, ca Shot Mark-ul FX6")
    ok &= check("orice stea face clipul WOW și verde", all(f.is_wow_moment and f.davinci_color == "Green" for f in two + three + [one]))
    tags = media_tags(clusters)
    ok &= check("clipurile cu stele sunt în „00 MOMENTE WOW”", all(WOW_KEYWORD in tags[f.path][0] for f in two + three + [one]))
    set_wow_stars(c[0], 1); set_wow_stars(c[0], 0)
    ok &= check("☆ (0) scoate WOW-ul", not c[0].is_wow_moment and stars_of(c[0]) == 0 and c[0].davinci_color != "Green")

    base = build_plan(clusters, TimelineOptions(sync_mode=SYNC_METADATA))
    for label, builder in (("Highlights", build_highlight_plan), ("Best Moment", build_best_moment_plan)):
        print(f"2. {label} fără durată totală")
        plan = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=7))
        v = vids(plan)
        names = [it.media.filename for it in v]
        ok &= check(f"{label}: ⭐⭐ la început, în ordinea filmării", names[:2] == [f.filename for f in two])
        ok &= check(f"{label}: ⭐⭐⭐ la sfârșit, în ordinea filmării", names[-2:] == [f.filename for f in three])
        ok &= check(f"{label}: fiecare clip o singură dată", len(names) == len(set(names)) == 24)
        ok &= check(f"{label}: zonele „Început” și „Final” în plan",
                    plan.moments[0].name == STAR_OPEN_ZONE and plan.moments[-1].name == STAR_CLOSE_ZONE)
        first = v[0]
        ok &= check(f"{label}: bucata ⭐⭐ în jurul cadrului marcat (secunda 4)",
                    first.src_in_sec <= 4.0 + 0.01 and first.src_in_sec + first.length_sec >= 4.0 - 0.01)
        mid = next(it for it in v if it.media is one)
        ok &= check(f"{label}: bucata ⭐ în jurul cadrului marcat (secunda 15)",
                    mid.src_in_sec <= 15.01 and mid.src_in_sec + mid.length_sec >= 14.99)
        ok &= check(f"{label}: clipurile păstrează culoarea WOW", first.color == "Green")

        print(f"3. {label} cu durată totală scurtă")
        key = "highlight_total_seconds" if label == "Highlights" else "best_total_seconds"
        short = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=3, **{key: 20.0}))
        sv = [it.media.filename for it in vids(short)]
        ok &= check(f"{label}: ⭐⭐ și ⭐⭐⭐ intră sigur", sv[:2] == [f.filename for f in two] and sv[-2:] == [f.filename for f in three])
        hits = []
        for seed in range(10):
            pl = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=seed, **{key: 20.0}))
            hits.append(one.filename in [it.media.filename for it in vids(pl)])
        ok &= check(f"{label}: ⭐ intră cu prioritate (10 alegeri aleatorii diferite)", all(hits))
        ok &= check(f"{label}: nu intră toate clipurile (durata e scurtă)", len(sv) < 24)

    print("4. fără stele: Highlights ca înainte (fără zone noi)")
    d2 = tempfile.mkdtemp()
    cl2, _ = day(d2)
    p2 = build_highlight_plan(build_plan(cl2, TimelineOptions(sync_mode=SYNC_METADATA)),
                              TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=7))
    ok &= check("fără stele: doar momentele", [m.name for m in p2.moments] == ["01_A", "02_B", "03_C"])
    return ok


if __name__ == "__main__":
    good = run()
    print("\nTOTUL OK" if good else "\nEȘUAT")
    sys.exit(0 if good else 1)
