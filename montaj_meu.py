# -*- coding: utf-8 -*-
"""v8.7.0 — „🧠 Învață din montajul meu”: citește timeline-ul Film Principal după ce l-ai editat în Resolve,
îl compară cu planul generat și actualizează profilul de stil. Nu schimbă nimic în Resolve."""
import json
import os
from datetime import datetime
from typing import Dict, List, Optional

import antrenare_stil as st

PREFIX = "02_Film_Principal"
MIN_SHOTS = 30
TOL = 0.12          # secunde: diferențe mai mici nu sunt o tăiere a ta


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def find_timeline(project, prefix: str = PREFIX):
    """Timeline-ul curent dacă e un Film Principal, altfel ultimul al cărui nume începe cu `prefix`."""
    current = project.GetCurrentTimeline()
    if current is not None and current.GetName().startswith(prefix):
        return current
    found = None
    for i in range(1, int(project.GetTimelineCount()) + 1):
        t = project.GetTimelineByIndex(i)
        if t is not None and t.GetName().startswith(prefix):
            found = t
    return found


def read_timeline(timeline) -> List[dict]:
    """Clipurile video: fișier, pistă, poziție, sursă și lungime (secunde), activ."""
    fps = float(timeline.GetSetting("timelineFrameRate") or 25.0)
    start = int(timeline.GetStartFrame() or 0)
    out = []
    for track in range(1, int(timeline.GetTrackCount("video")) + 1):
        on = bool(timeline.GetIsTrackEnabled("video", track))
        for item in timeline.GetItemListInTrack("video", track) or []:
            media = item.GetMediaPoolItem()
            path = media.GetClipProperty("File Path") if media else ""
            if not path:
                continue
            clip_fps = float(media.GetClipProperty("FPS") or fps)
            out.append({"file": path, "track": track, "record_sec": (item.GetStart() - start) / fps,
                        "src_in_sec": (item.GetSourceStartFrame() or 0) / clip_fps,
                        "length_sec": item.GetDuration() / fps,
                        "enabled": on and bool(item.GetClipEnabled())})
    return out


def compare(plan: dict, edited: List[dict]) -> dict:
    """Ce ai schimbat: clipuri scoase, rezerve urcate de pe V2+ pe V1, clipuri adăugate, durate."""
    video = [i for i in plan.get("items", []) if i.get("kind") == "video"]
    main = {_norm(i["file"]): i["file"] for i in video if i.get("track", 1) == 1 and i.get("enabled", True)}
    spare = {_norm(i["file"]): i["file"] for i in video if i.get("track", 1) > 1}
    final = [i for i in edited if i["enabled"]]
    final_v1 = {_norm(i["file"]): i["file"] for i in final if i["track"] == 1}
    seen = {_norm(i["file"]) for i in final}
    planned = {}
    for i in video:
        # la Slow-Mo, Resolve dă alt punct de intrare decât planul (pe clipul neatins): se compară doar lungimea
        src = None if i.get("speed", 1.0) != 1.0 else i["src_in_sec"]
        planned.setdefault(_norm(i["file"]), []).append((src, i["length_sec"]))
    trimmed = sum(1 for i in final if i["track"] == 1 and _norm(i["file"]) in planned
                  and not any(abs(i["length_sec"] - ln) <= TOL and (src is None or abs(i["src_in_sec"] - src) <= TOL)
                              for src, ln in planned[_norm(i["file"])]))
    known = sum(1 for k in main if k in seen)
    return {
        "match": known / len(main) if main else 0.0,
        "removed": sorted(p for k, p in main.items() if k not in seen),
        "promoted": sorted(p for k, p in spare.items() if k in final_v1 and k not in main),
        "added": sorted(p for k, p in final_v1.items() if k not in main and k not in spare),
        "trimmed": trimmed,
        "plan_shots": sum(1 for i in video if i.get("track", 1) == 1),
        "shots": [round(i["length_sec"], 2) for i in final if i["track"] == 1],
    }


def changed(diff: dict) -> bool:
    return bool(diff["removed"] or diff["promoted"] or diff["added"] or diff["trimmed"]
                or len(diff["shots"]) != diff["plan_shots"])


def learn(store: dict, diff: dict, name: str) -> dict:
    """Păstrează în `profil_stil.json` ce ai schimbat și reface parametrii de durată ai Filmului Principal."""
    old = store.get("my_edit") or {}
    removed = (set(old.get("removed", [])) | set(diff["removed"])) - set(diff["promoted"]) - set(diff["added"])
    promoted = (set(old.get("promoted", [])) | set(diff["promoted"]) | set(diff["added"])) - set(diff["removed"])
    store["my_edit"] = {"timeline": name, "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "removed": sorted(removed), "promoted": sorted(promoted), "shots": diff["shots"]}
    prof = store.setdefault("profiles", {}).get("film_principal")
    if prof is None:
        prof = {"kind": "film_principal", "films": [], "params": {},
                "stats": {"shots": 0, "seconds": 0.0, "dur_median": 0.0, "dur_p10": 0.0, "dur_p90": 0.0,
                          "cut_share": 1.0, "dissolve_share": 0.0, "fade_share": 0.0}}
    store["profiles"]["film_principal"] = st.apply_my_edit(prof, store["my_edit"])
    return store


def load_plan(plans_dir: str, timeline_name: str) -> Optional[dict]:
    for name in (f"Film_{timeline_name}.json", "Timeline_Plan_FilmPrincipal.json"):
        try:
            with open(os.path.join(plans_dir, name), encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            continue
    return None


def run(resolve, plans_dir: str, store_path: Optional[str] = None) -> str:
    """Tot fluxul; întoarce raportul pentru fereastră. Ridică ValueError cu un mesaj clar."""
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise ValueError("Nu e deschis niciun proiect în DaVinci Resolve.")
    timeline = find_timeline(project)
    if timeline is None:
        raise ValueError(f"Nu găsesc un timeline care începe cu „{PREFIX}” în proiectul „{project.GetName()}”.")
    name = timeline.GetName()
    plan = load_plan(plans_dir, name)
    if plan is None:
        raise ValueError("Nu am planul generat al filmului. Generează întâi Filmul Principal.")
    diff = compare(plan, read_timeline(timeline))
    if diff["match"] < 0.3:
        raise ValueError(f"„{name}” nu pare făcut din ultimul plan generat (doar {diff['match']:.0%} din clipuri se "
                         "regăsesc). Nu am schimbat profilul.")
    if len(diff["shots"]) < MIN_SHOTS:
        raise ValueError(f"„{name}” are doar {len(diff['shots'])} planuri pe V1 (minim {MIN_SHOTS}).")
    if not changed(diff):
        return f"„{name}” e identic cu planul generat: nu am ce învăța, profilul rămâne cum era."
    store = st.load_store(store_path)
    learn(store, diff, name)
    st.save_store(store, store_path)
    params = store["profiles"]["film_principal"]["params"]
    return "\n".join([
        f"Am învățat din „{name}”:",
        f"• {len(diff['removed'])} clipuri scoase (nu le mai aleg)",
        f"• {len(diff['promoted'])} rezerve urcate pe V1 și {len(diff['added'])} clipuri adăugate (au prioritate)",
        f"• {diff['trimmed']} planuri cu altă lungime sau alt punct de intrare",
        f"• {len(diff['shots'])} planuri pe V1 (planul avea {diff['plan_shots']})",
        "Parametri noi: " + ", ".join(f"{k}={v}" for k, v in params.items()),
        "Se aplică la următoarea generare cu „Profil de stil: Film Principal (învățat)”."])
