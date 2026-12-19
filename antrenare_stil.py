"""
Varianta 08 (v8.3.0) — „🎓 Antrenare din filme de referință”: profilul de stil (fără PyQt, intră în EXE).

Din planurile găsite de `analiza_referinte.py` (durate, mișcare, tranziții) iese un profil de stil, unul pentru
Film Principal și unul pentru Highlights, păstrate separat în `profil_stil.json` (roaming_dir, în afara
`profil_gusturi.json` al stelelor). Programul învață DECIZII de montaj (ritmul, tăietura față de mișcare, tranziții),
nu aspectul imaginii: analiza e deja neutralizată (vezi analiza_referinte.py, A-1).

Siguranța (ca `compute_rules` din modul_ai_stele): minim de exemple, limite pentru fiecare parametru, un film
reimportat îl înlocuiește pe cel vechi (același `id`), nimic nu suprascrie ce ai scris de mână în fereastră.
"""
import json
import os
from dataclasses import fields, replace
from typing import Dict, List, Optional

KINDS = ("film_principal", "highlights")
MIN_SHOTS = 30                   # sub atâtea planuri în total, profilul nu se calculează
CALM_MOMENTS = ("getting_ready_bride", "getting_ready_groom", "first_look", "portraits")   # momentele calme (fără vorbire)
MIN_CALM = 15                    # sub atâtea planuri calme verificate, ritmul momentelor calme nu se învață
MIN_FILMS = {"film_principal": 1, "highlights": 1}

# limite (min, max) pentru fiecare parametru învățat din Film Principal: niciun plan sub 1,5 s etc.
LIMITS = {
    # v8.7.0 (stil „Long Form Film”): limite coborâte; filmele de referință au planuri de ~1 s, dar la 25–30 min
    # sub aceste valori nu ajunge materialul unei nunți
    "shot_shortest": (1.0, 3.0),
    "calm_min_shot": (1.5, 5.0),
    "shot_min": (2.0, 6.0),
    "shot_max": (5.0, 14.0),
    "scene_max_shot": (3.0, 9.0),
    "piece_seconds": (2.0, 8.0),
}


def profile_path() -> str:
    from app_paths import roaming_dir
    return roaming_dir("profil_stil.json")


def _pct(values: List[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return 0.0
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _clamp(name: str, v: float) -> float:
    lo, hi = LIMITS[name]
    return round(max(lo, min(hi, v)), 2)


def film_stats(film: dict) -> dict:
    """Statistici pe un film analizat ({"shots": [...]}): durate, tăieturi pe mișcare, tranziții."""
    shots = [s for s in film.get("shots", []) if s.get("dur", 0) > 0]
    durs = [float(s["dur"]) for s in shots]
    n = len(shots)
    trans = [s.get("transition_in") for s in shots[1:]]
    cuts = [s for s in shots[1:] if s.get("transition_in") == "cut"]
    return {
        "shots": n,
        "seconds": round(sum(durs), 1),
        "dur_p10": round(_pct(durs, 0.10), 2), "dur_p25": round(_pct(durs, 0.25), 2),
        "dur_median": round(_pct(durs, 0.50), 2), "dur_p75": round(_pct(durs, 0.75), 2),
        "dur_p90": round(_pct(durs, 0.90), 2),
        "cut_share": round(trans.count("cut") / len(trans), 3) if trans else 0.0,
        "dissolve_share": round(trans.count("dissolve") / len(trans), 3) if trans else 0.0,
        "fade_share": round(trans.count("fade") / len(trans), 3) if trans else 0.0,
        # tăietura față de mișcare: cât din ieșiri / intrări au camera în mișcare (peste pragul de „oprită”)
        "move_out_share": round(sum(1 for s in cuts if s.get("cam_out", 0) > 0.8) / len(cuts), 3) if cuts else 0.0,
        "move_in_share": round(sum(1 for s in cuts if s.get("cam_in", 0) > 0.8) / len(cuts), 3) if cuts else 0.0,
    }


def build_profile(films: Dict[str, dict], kind: str) -> Optional[dict]:
    """films = {id: rezultatul analizei}. Returnează profilul sau None dacă sunt prea puține exemple."""
    if kind not in KINDS:
        raise ValueError(f"tip necunoscut: {kind}")
    films = {k: v for k, v in films.items() if v and v.get("shots")}
    all_durs = [float(s["dur"]) for f in films.values() for s in f["shots"] if s.get("dur", 0) > 0]
    if len(films) < MIN_FILMS[kind] or len(all_durs) < MIN_SHOTS:
        return None
    total = {"shots": len(all_durs), "seconds": round(sum(all_durs), 1)}
    merged = {"shots": [s for f in films.values() for s in f["shots"]]}
    st = film_stats(merged)
    prof = {"kind": kind, "films": sorted(films), "stats": {**st, **total}, "params": {}}
    if kind == "film_principal":
        p = prof["params"]
        p["shot_shortest"] = _clamp("shot_shortest", st["dur_p10"])
        p["calm_min_shot"] = _clamp("calm_min_shot", st["dur_p25"])
        p["shot_min"] = _clamp("shot_min", st["dur_median"])
        p["shot_max"] = _clamp("shot_max", st["dur_p90"])
        p["scene_max_shot"] = _clamp("scene_max_shot", st["dur_p75"] + (st["dur_p90"] - st["dur_p75"]) * 0.5)
        p["piece_seconds"] = _clamp("piece_seconds", st["dur_median"])
        # nicio ordine imposibilă: shot_shortest ≤ calm_min_shot ≤ shot_min ≤ scene_max_shot ≤ shot_max
        p["shot_shortest"] = min(p["shot_shortest"], p["calm_min_shot"])
        p["calm_min_shot"] = min(p["calm_min_shot"], p["shot_min"])
        p["scene_max_shot"] = max(p["scene_max_shot"], p["shot_min"])
        p["shot_max"] = max(p["shot_max"], p["scene_max_shot"])
        # din momentele verificate în tabel (A-3): ritmul momentelor calme și partea Ceremoniei din film
        calm = [float(x["dur"]) for f in films.values() for x in f["shots"]
                if x.get("moment") in CALM_MOMENTS and x.get("dur", 0) > 0]
        if len(calm) >= MIN_CALM:
            p["calm_min_shot"] = _clamp("calm_min_shot", _pct(calm, 0.25))
            p["scene_max_shot"] = _clamp("scene_max_shot", _pct(calm, 0.90))
            p["calm_min_shot"] = min(p["calm_min_shot"], p["shot_min"])
            p["scene_max_shot"] = max(p["scene_max_shot"], p["calm_min_shot"], p["shot_min"])
            p["shot_max"] = max(p["shot_max"], p["scene_max_shot"])
        per_moment = {}
        for x in merged["shots"]:
            if x.get("moment"):
                per_moment.setdefault(x["moment"], []).append(float(x.get("dur", 0)))
        total_s = sum(sum(v) for v in per_moment.values())
        prof["moments"] = {m: {"shots": len(v), "share": round(sum(v) / total_s, 3), "median": round(_pct(v, 0.5), 2)}
                           for m, v in per_moment.items()} if total_s > 0 else {}
        cer = prof["moments"].get("ceremony")
        if cer and cer["shots"] >= MIN_CALM:
            p["church_seconds"] = round(max(180.0, min(720.0, cer["share"] * 30 * 60)), 0)
        # tranziții: dacă filmele tale au dizolvări, nu mai tăiem doar sec
        p["transition_frames"] = 8 if st["dissolve_share"] >= 0.30 else 0
        # tăietura pe mișcare: dacă mai mult de jumătate din tăieturi cad cu camera în mișcare, rămâne activă
        p["cut_on_action"] = bool(st["move_out_share"] + st["move_in_share"] >= 0.5 or st["cut_share"] > 0.5)
    else:                                         # Highlights: ritm (secunde) — arcul / beat-urile vin în v8.4.0
        prof["params"] = {"short_seconds": round(max(0.5, min(3.0, st["dur_p25"])), 2),
                          "long_seconds": round(max(1.0, min(8.0, st["dur_p75"])), 2)}
    return prof


def apply_my_edit(profile: dict, edit: dict) -> dict:
    """v8.7.0: duratele din montajul corectat de tine în Resolve au ultimul cuvânt asupra celor din referințe."""
    durs = [float(d) for d in edit.get("shots", []) if d > 0]
    if len(durs) < MIN_SHOTS:
        return profile
    p = dict(profile.get("params") or {})
    for name, q in (("shot_shortest", 0.10), ("calm_min_shot", 0.25), ("shot_min", 0.50), ("piece_seconds", 0.50),
                    ("scene_max_shot", 0.80), ("shot_max", 0.90)):
        p[name] = _clamp(name, _pct(durs, q))
    p["shot_shortest"] = min(p["shot_shortest"], p["calm_min_shot"])
    p["calm_min_shot"] = min(p["calm_min_shot"], p["shot_min"])
    p["scene_max_shot"] = max(p["scene_max_shot"], p["shot_min"])
    p["shot_max"] = max(p["shot_max"], p["scene_max_shot"])
    return {**profile, "params": p}


def highlight_style(store: Optional[dict] = None) -> Optional[tuple]:
    """(plan scurt, plan lung) în secunde din profilul Highlights învățat; None dacă nu există. Doar pentru Highlights /
    Best Moment — Film Principal nu îl folosește."""
    prof = (store if store is not None else load_store()).get("profiles", {}).get("highlights")
    p = (prof or {}).get("params") or {}
    lo, hi = p.get("short_seconds"), p.get("long_seconds")
    return (float(lo), float(hi)) if lo and hi else None


def apply_profile(opts, profile: Optional[dict]):
    """FilmOptions (sau TimelineOptions) cu parametrii învățați. `None` = exact ca acum. NU suprascrie ce a
    schimbat omul față de valorile implicite."""
    if not profile or not profile.get("params"):
        return opts
    defaults = type(opts)()
    names = {f.name for f in fields(opts)}
    changes = {}
    for k, v in profile["params"].items():
        if k in names and getattr(opts, k) == getattr(defaults, k):
            changes[k] = v
    if "style_profile" in names:
        changes["style_profile"] = profile
    return replace(opts, **changes)


def report(profile: Optional[dict]) -> str:
    if not profile:
        return f"Prea puține exemple (minim {MIN_SHOTS} planuri): profilul nu s-a calculat."
    st, p = profile["stats"], profile["params"]
    lines = [f"Profil „{profile['kind']}” din {len(profile['films'])} film(e), {st['shots']} planuri, {st['seconds'] / 60:.1f} min.",
             f"Durata planurilor: mediană {st['dur_median']} s (p10 {st['dur_p10']}, p90 {st['dur_p90']}).",
             f"Tranziții: {st['cut_share'] * 100:.0f}% tăieturi, {st['dissolve_share'] * 100:.0f}% dizolvări, {st['fade_share'] * 100:.0f}% fade.",
             "Parametri aplicați: " + ", ".join(f"{k}={v}" for k, v in p.items()),
             *([ "Momente (partea din film): " + ", ".join(f"{k} {v['share'] * 100:.0f}%" for k, v in profile["moments"].items())] if profile.get("moments") else []),
             "Notă: se învață „ce fel de montaj faci”, nu „care dublă ai ales” (brutul referințelor nu există)."]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# păstrarea pe disc
# ---------------------------------------------------------------------------

def load_store(path: Optional[str] = None) -> dict:
    path = path or profile_path()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {"films": {}, "profiles": {}}


def save_store(data: dict, path: Optional[str] = None) -> None:
    path = path or profile_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)                      # scris doar întreg


def add_film(store: dict, film_id: str, kind: str, analysis: dict) -> dict:
    """Un film reimportat (același id) îl înlocuiește pe cel vechi."""
    if kind not in KINDS:
        raise ValueError(f"tip necunoscut: {kind}")
    old = store.setdefault("films", {}).get(film_id) or {}
    store["films"][film_id] = {**{k: v for k, v in old.items() if k == "path"}, "kind": kind, "analysis": analysis}
    return store


def remove_film(store: dict, film_id: str) -> dict:
    store.get("films", {}).pop(film_id, None)
    return store


def learn(store: dict, kind: str, require_verified: bool = False) -> Optional[dict]:
    """Calculează și păstrează profilul `kind` din filmele de acest tip. Cu `require_verified` (cum face „🎓 Învață”) intră
    doar filmele al căror tabel a fost verificat de om."""
    films = {fid: f["analysis"] for fid, f in store.get("films", {}).items()
             if f.get("kind") == kind and f.get("analysis") and (f["analysis"].get("verified") or not require_verified)}
    prof = build_profile(films, kind)
    if kind == "film_principal":
        if prof and store.get("my_edit"):
            prof = apply_my_edit(prof, store["my_edit"])
        if not prof and require_verified:               # v8.7.0: fără tabele verificate, profilul existent rămâne
            return store.get("profiles", {}).get(kind)
    if kind == "highlights":
        # v8.4.0: profilul Highlights se înlocuiește doar cu unul calculat; fără tabele (verificate) rămâne cel existent
        if not prof:
            return store.get("profiles", {}).get(kind)
        store.setdefault("profiles", {})[kind] = prof
        return prof
    if prof:
        store.setdefault("profiles", {})[kind] = prof
    else:
        store.setdefault("profiles", {}).pop(kind, None)
    return prof
