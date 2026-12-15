"""
Test offline pentru Varianta 08 (v8.0.0): Drona cu stele în Highlights / Best Moment și scenariul impus de om
(🔵 Început / 🟡 Cuprins / 🔴 Final) peste stelele AI, plus citirea culorilor din Resolve (Resolve simulat).
Rulare:  python test_v80_scenariu.py
"""
import sys, tempfile
from datetime import datetime, timedelta
from media_organizer import (MomentCluster, set_wow_stars, set_scene_role, media_tags, ROLE_COLORS,
                             role_from_resolve_color, DEFAULT_COLOR_SEQUENCE)
from resolve_timeline import (TimelineOptions, build_plan, build_highlight_plan, build_best_moment_plan, SYNC_METADATA,
                              drone_star_items, append_drone, read_roles_from_resolve, role_color_warnings,
                              STAR_OPEN_ZONE)
import resolve_timeline as rt
from test_timeline_plan import mk
from test_drona_durata import check, touch

T0 = datetime(2026, 6, 25, 12, 0, 0)


def day(d):
    """3 momente × 8 clipuri de 20 s (la 60 s unul de altul) + Drona cu 4 clipuri de 30 s."""
    clusters, allc = [], []
    for m, (name, color) in enumerate([("01_A", "Orange"), ("02_B", "Navy"), ("03_C", "Purple")]):
        clips = [mk(touch(d, f"{name}_{k}.mp4"), "Video", 20.0, T0 + timedelta(hours=m, seconds=60 * k), dev="Cam")
                 for k in range(8)]
        clusters.append(MomentCluster(m + 1, name, clips[0].start_time, clips[-1].start_time, color, clips))
        allc += clips
    drone = []
    for k in range(4):
        f = mk(touch(d, f"Drona/DJI_{k}.mp4"), "Video", 30.0, T0 + timedelta(minutes=30 + k), dev="Drona")
        f.is_drone = True
        drone.append(f)
    dc = MomentCluster(99, "Drona", drone[0].start_time, drone[-1].start_time, "Olive", drone)
    dc.is_drone = True
    clusters.append(dc)
    return clusters, allc, drone


def names(plan):
    return [it.media.filename for it in sorted((it for it in plan.items if it.kind == "video"), key=lambda it: it.record_sec)]


class FakeItem:
    def __init__(self, path, color):
        self.path, self.color = path, color

    def GetClipProperty(self, k):
        return self.path if k == "File Path" else ""

    def GetClipColor(self):
        return self.color


class FakeFolder:
    def __init__(self, items):
        self.items = items

    def GetClipList(self):
        return self.items

    def GetSubFolderList(self):
        return []

    def GetName(self):
        return "Master"


class FakeResolve:
    def __init__(self, items):
        pool = type("P", (), {"GetRootFolder": lambda s: FakeFolder(items)})()
        project = type("Pr", (), {"GetMediaPool": lambda s: pool, "GetName": lambda s: "Test"})()
        pm = type("PM", (), {"GetCurrentProject": lambda s: project})()
        self.GetProjectManager = lambda: pm


def run():
    ok = True
    d = tempfile.mkdtemp()

    print("0. culorile")
    ok &= check("Blue / Yellow / Pink nu mai sunt în culorile automate ale momentelor",
                not set(ROLE_COLORS.values()) & set(DEFAULT_COLOR_SEQUENCE))

    print("1. Drona cu stele în Highlights / Best Moment")
    clusters, c, drone = day(d)
    set_wow_stars(drone[1], 2, at=10.0)
    set_wow_stars(drone[3], 3, at=5.0)
    set_wow_stars(c[5], 2, at=4.0)
    base = build_plan(clusters, TimelineOptions(sync_mode=SYNC_METADATA))
    ok &= check("planul de bază rămâne fără dronă", not any(it.media.is_drone for it in base.items))
    extra = drone_star_items(base, clusters)
    ok &= check("doar clipurile din Drona cu stele", [it.media.filename for it in extra] == ["DJI_1.mp4", "DJI_3.mp4"])
    for label, builder, key in (("Highlights", build_highlight_plan, "highlight_total_seconds"),
                                ("Best Moment", build_best_moment_plan, "best_total_seconds")):
        p = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=7), extra=extra)
        n = names(p)
        ok &= check(f"{label}: ⭐⭐ din Drona deschide filmul, în ordinea zilei", n[:2] == ["01_A_5.mp4", "DJI_1.mp4"])
        ok &= check(f"{label}: ⭐⭐⭐ din Drona e la final", n[-1] == "DJI_3.mp4")
        ok &= check(f"{label}: fiecare clip o singură dată", len(n) == len(set(n)) == 26)
        dr = [it for it in p.items if it.media.is_drone]
        ok &= check(f"{label}: dronei nu i se pune sunetul altora", all(it.kind == "video" for it in dr))
        short = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=3, **{key: 20.0}), extra=extra)
        sn = names(short)
        ok &= check(f"{label} 20 s: Drona ⭐⭐ / ⭐⭐⭐ intră sigur", "DJI_1.mp4" in sn[:2] and sn[-1] == "DJI_3.mp4")
        old = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=7))
        ok &= check(f"{label}: fără `extra` = ca în 7.7 (fără dronă)", not any("DJI" in x for x in names(old)))
    full = append_drone(base, clusters, TimelineOptions(sync_mode=SYNC_METADATA))
    ok &= check("timeline-ul mare are tot toate cele 4 clipuri de dronă",
                sum(1 for it in full.items if it.kind == "video" and it.media.is_drone) == 4)

    print("2. scenariul tău are prioritate peste stelele AI")
    clusters, c, drone = day(tempfile.mkdtemp())
    set_wow_stars(c[5], 2, at=4.0)            # AI: ⭐⭐ (început)
    set_wow_stars(c[20], 3, at=4.0)           # AI: ⭐⭐⭐ (final)
    set_scene_role(c[10], "inceput")
    set_scene_role(c[2], "inceput")
    set_scene_role(c[14], "cuprins")
    set_scene_role(c[19], "cuprins")
    set_scene_role(c[1], "final")
    set_scene_role(drone[2], "inceput")
    tags = media_tags(clusters)
    ok &= check("Clip Color = culoarea rolului", tags[c[10].path][1] == "Blue" and tags[c[14].path][1] == "Yellow"
                and tags[c[1].path][1] == "Pink")
    base = build_plan(clusters, TimelineOptions(sync_mode=SYNC_METADATA))
    extra = drone_star_items(base, clusters)
    for label, builder, key in (("Highlights", build_highlight_plan, "highlight_total_seconds"),
                                ("Best Moment", build_best_moment_plan, "best_total_seconds")):
        log = []
        p = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=5), log=log.append, extra=extra)
        n = names(p)
        ok &= check(f"{label}: 🔵 Început primele (în ordinea zilei), apoi ⭐⭐",
                    n[:4] == ["01_A_2.mp4", "DJI_2.mp4", "02_B_2.mp4", "01_A_5.mp4"])
        ok &= check(f"{label}: 🔴 Final ultimul, după ⭐⭐⭐", n[-2:] == ["03_C_4.mp4", "01_A_1.mp4"])
        ok &= check(f"{label}: raportul spune scenariul", any("scenariul tău" in x for x in log))
        for seed in (1, 2, 3, 4):
            sp = builder(base, TimelineOptions(sync_mode=SYNC_METADATA, highlight_seed=seed, **{key: 15.0}),
                         extra=extra)
            sn = names(sp)
            body_ok = "02_B_6.mp4" in sn and "03_C_3.mp4" in sn
            zone = {it.media.filename: m.name for it in sp.items if it.kind == "video" for m in sp.moments
                    if m.record_sec - 1e-6 <= it.record_sec < m.record_sec + m.length_sec - 1e-6}
            home = zone.get("02_B_6.mp4") == "02_B" and zone.get("03_C_3.mp4") == "03_C"
            ends = sn[:3] == ["01_A_2.mp4", "DJI_2.mp4", "02_B_2.mp4"] and sn[-1] == "01_A_1.mp4"
            ok &= check(f"{label} 15 s seed {seed}: 🟡 Cuprins intră sigur, în momentul lui; capetele rămân", body_ok and home and ends)
            ok &= check(f"{label} 15 s seed {seed}: ⭐⭐ / ⭐⭐⭐ AI nu mai sunt obligatorii (doar completează)",
                        len(sn) == len(set(sn)))
        ok &= check(f"{label}: zona de început în plan", p.moments[0].name == STAR_OPEN_ZONE)

    print("3. citirea culorilor din Resolve")
    ok &= check("Blue pus de om = Început", role_from_resolve_color("Blue", "Orange") == "inceput")
    ok &= check("Blue = culoarea momentului → nu e rol", role_from_resolve_color("Blue", "Blue") == "")
    ok &= check("Pink pe un clip deja Final rămâne Final", role_from_resolve_color("Pink", "Pink", "final") == "final")
    ok &= check("altă culoare = rolul scos", role_from_resolve_color("Orange", "Orange", "cuprins") == "")
    clusters, c, drone = day(tempfile.mkdtemp())
    set_scene_role(c[3], "final")
    items = [FakeItem(c[0].path, "Blue"), FakeItem(c[9].path, "Yellow"), FakeItem(c[3].path, "Purple"),
             FakeItem(c[17].path, "Purple"), FakeItem(drone[0].path, "Pink")]
    res = read_roles_from_resolve(clusters, resolve=FakeResolve(items))
    ok &= check("rolurile citite", c[0].scene_role == "inceput" and c[9].scene_role == "cuprins"
                and c[3].scene_role == "" and c[17].scene_role == "" and drone[0].scene_role == "final")
    ok &= check("schimbările raportate", set(res["roles"]) == {c[0].path, c[9].path, c[3].path, drone[0].path}
                and res["found"] == 5)
    clusters[1].color = "Yellow"
    ok &= check("avertisment pentru un moment colorat Yellow", len(role_color_warnings(clusters)) == 1)

    print("\nREZULTAT:", "TOATE TESTELE AU TRECUT" if ok else "AU FOST ERORI")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
