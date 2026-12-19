"""v8.8.0 — „rețeta de secvențe”: cum sunt construite filmele de referință (din descrierile AI deja din cache; nu
rulează Ollama) și cum se aplică, DOAR când utilizatorul bifează, peste Film Principal / Highlights.

O rețetă e un dicționar simplu (format deschis: o rețetă scrisă de mână, din text, poate folosi aceleași chei):
  {"version", "kind", "source", "films", "sections": {moment: {"share", "position", "films"}},
   "shots": {moment: {"share": {wide, medium, close}, "next": {mărime: {mărime: pondere}}}},
   "alternation": {"block_seconds", "switches", "bride_share"}, "voice_share"}
Momentele sunt cheile din referinte_descriere.MOMENTS. Fișierele stau doar pe PC (roaming), nu în program.
"""
import json
import math
import os
import re
import subprocess
import unicodedata
from dataclasses import replace
from typing import Callable, Dict, List, Optional

from app_paths import roaming_dir

VERSION = 1
FILES = {"long": "reteta_long_film.json", "highlights": "reteta_highlights.json"}
GUIDE = "Ghid_Filmare_Si_Regie_LongFilm.md"
STORE_KIND = {"long": "film_principal", "highlights": "highlights"}
SIZES = ("wide", "medium", "close")
SIZE_RO = {"wide": "larg", "medium": "mediu", "close": "detaliu / apropiat"}
PREP = ("getting_ready_bride", "getting_ready_groom")


def path(kind: str) -> str:
    return roaming_dir(FILES[kind])


def load(kind: str) -> Optional[dict]:
    try:
        with open(path(kind), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if data.get("sections") else None
    except (OSError, ValueError, AttributeError):
        return None


def moment_key(name: str) -> Optional[str]:
    """Numele momentului din program → cheia din filmele de referință."""
    t = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    for pattern, key in ((r"first.?look", "first_look"), (r"biseric|cununi|ceremon|slujb", "ceremony"),
                         (r"sedinta|foto|portret", "portraits"), (r"dans", "dancing"),
                         (r"restaurant|petrecere|recep|discurs|tort|toast", "reception")):
        if re.search(pattern, t):
            return key
    if re.search(r"pregatir", t):
        return "getting_ready_groom" if re.search(r"mire(?!as)", t) else "getting_ready_bride"
    return None


# ---------------------------------------------------------------------------
# extragerea
# ---------------------------------------------------------------------------

def build(films: Dict[str, List[dict]], kind: str, voice: Optional[List[float]] = None) -> dict:
    """`films` = {id: [planuri]}; un plan: {start, dur, moment, shot_size}."""
    shares: Dict[str, List[float]] = {}
    positions: Dict[str, List[float]] = {}
    sizes: Dict[str, Dict[str, float]] = {}
    nexts: Dict[str, Dict[str, Dict[str, float]]] = {}
    blocks, switches, bride = [], [], []
    films = {k: v for k, v in films.items() if v}
    for shots in films.values():
        total = sum(s["dur"] for s in shots) or 1.0
        end = max(s["start"] + s["dur"] for s in shots) or 1.0
        per: Dict[str, float] = {}
        for s in shots:
            per[s["moment"]] = per.get(s["moment"], 0.0) + s["dur"]
            positions.setdefault(s["moment"], []).append(s["start"] / end)
        for m, secs in per.items():
            shares.setdefault(m, []).append(secs / total)
        prev = None
        for s in shots:
            size, m = s.get("shot_size"), s["moment"]
            if size in SIZES:
                d = sizes.setdefault(m, {})
                d[size] = d.get(size, 0) + 1
                if prev and prev[0] == m:
                    row = nexts.setdefault(m, {}).setdefault(prev[1], {})
                    row[size] = row.get(size, 0) + 1
                prev = (m, size)
            else:
                prev = None
        prep = [s for s in shots if s["moment"] in PREP]
        if prep:
            runs: List[list] = []
            for s in prep:
                if runs and runs[-1][0] == s["moment"]:
                    runs[-1][1] += s["dur"]
                else:
                    runs.append([s["moment"], s["dur"]])
            total_prep = sum(r[1] for r in runs)
            bride.append(sum(r[1] for r in runs if r[0] == PREP[0]) / total_prep)
            switches.append(len(runs) - 1)
            if len(runs) > 1:
                blocks.append(total_prep / len(runs))

    def mean(values):
        return sum(values) / len(values) if values else 0.0

    def norm(d):
        t = sum(d.values()) or 1.0
        return {k: round(v / t, 3) for k, v in d.items()}

    n = len(films) or 1
    sections = {m: {"share": round(sum(v) / n, 4), "position": round(mean(positions[m]), 3), "films": len(v)}
                for m, v in shares.items()}
    return {"version": VERSION, "kind": kind, "source": "filme de referință", "films": len(films),
            "sections": dict(sorted(sections.items(), key=lambda kv: kv[1]["position"])),
            "shots": {m: {"share": norm(d), "next": {a: norm(b) for a, b in nexts.get(m, {}).items()}}
                      for m, d in sizes.items()},
            "alternation": {"block_seconds": round(mean(blocks), 1), "switches": round(mean(switches), 1),
                            "bride_share": round(mean(bride), 3)},
            "voice_share": round(mean(voice), 3) if voice else None}


def cached_films(kind: str) -> Dict[str, List[dict]]:
    """Planurile cu moment și mărime, din profil și din descrierile aflate deja pe disc."""
    import antrenare_stil as st
    import referinte_descriere as rd
    out = {}
    for fid, film in st.load_store().get("films", {}).items():
        if film.get("kind") != STORE_KIND[kind] or not film.get("analysis"):
            continue
        shots = film["analysis"].get("shots", [])
        if not all("moment" in s for s in shots):
            src = film.get("path") or ""
            desc = {}
            for model in ("gemma4:12b", "qwen2.5vl:7b"):
                if os.path.exists(src) and os.path.exists(rd._desc_path(src, model)):
                    with open(rd._desc_path(src, model), encoding="utf-8") as fh:
                        desc = json.load(fh)
                    break
            if not desc:
                continue
            table = rd.build_table(film["analysis"], desc, STORE_KIND[kind])
            shots = [{"start": r["start"], "dur": r["dur"], "moment": r["moment"], "shot_size": r["shot"]} for r in table]
        out[fid] = shots
    return out


VAD_SCRIPT = ("import sys,subprocess,numpy as np\n"
              "from faster_whisper.vad import get_speech_timestamps\n"
              "raw=subprocess.run([sys.argv[1],'-v','error','-nostdin','-i',sys.argv[2],'-vn','-ac','1','-ar','16000',"
              "'-f','s16le','-'],capture_output=True,check=True).stdout\n"
              "a=np.frombuffer(raw,np.int16).astype(np.float32)/32768\n"
              "print(sum(t['end']-t['start'] for t in get_speech_timestamps(a))/max(1,len(a)))\n")


def voice_share(media: str, python: str, ffmpeg: str) -> Optional[float]:
    """Cât din film are voce (detector de voce pe sunet; vocea cântată din melodii se numără și ea)."""
    try:
        r = subprocess.run([python, "-c", VAD_SCRIPT, ffmpeg, media], capture_output=True, text=True, timeout=900,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return float(r.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def extract(kind: str, voice: Optional[List[float]] = None, log: Callable[[str], None] = lambda m: None,
            films: Optional[Dict[str, List[dict]]] = None) -> Optional[dict]:
    films = cached_films(kind) if films is None else films
    if not films:
        log("Rețetă: nu am filme de referință descrise (tab-ul 05).")
        return None
    if voice is None:
        voice = [v for v in [(load(kind) or {}).get("voice_share")] if v is not None]   # măsurată mai demult
    data = build(films, kind, voice)
    with open(path(kind), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    if kind == "long":
        with open(roaming_dir(GUIDE), "w", encoding="utf-8") as fh:
            fh.write(guide(data))
    log(f"Rețetă {kind}: {data['films']} filme → {path(kind)}")
    return data


def guide(r: dict) -> str:
    import referinte_descriere as rd
    name = rd.MOMENT_NAME.get
    out = ["# Ghid de filmare și regie (stil Long Film)", "",
           f"Extras din {r['films']} filme de referință, din descrierile AI ale fiecărui plan. Sunt medii, nu reguli "
           "fixe; momentul fiecărui plan e ghicit de model și poate greși.", "",
           "## Ordinea momentelor și cât durează", "", "| Moment | Parte din film | În câte filme |", "|---|---|---|"]
    out += [f"| {name(m, m)} | {s['share']:.0%} | {s['films']} din {r['films']} |" for m, s in r["sections"].items()]
    a = r["alternation"]
    out += ["", "## Mireasă ↔ Mire", "",
            f"- Din pregătiri, mireasa are {a['bride_share']:.0%}, mirele {1 - a['bride_share']:.0%}.",
            f"- În medie {a['switches']:.0f} treceri de la unul la altul într-un film, în blocuri de ~{a['block_seconds']:.0f} s.",
            "", "## Tipuri de cadre", "", "| Moment | larg | mediu | detaliu / apropiat | după larg urmează mai des |",
            "|---|---|---|---|---|"]
    for m in r["sections"]:
        s = r["shots"].get(m)
        if not s:
            continue
        after = s["next"].get("wide") or {}
        out.append(f"| {name(m, m)} | " + " | ".join(f"{s['share'].get(k, 0):.0%}" for k in SIZES) +
                   f" | {SIZE_RO.get(max(after, key=after.get), '—') if after else '—'} |")
    out += ["", "## Vorbire și atmosferă", ""]
    if r.get("voice_share") is None:
        out.append("Nemăsurat.")
    else:
        out.append(f"Voce în ~{r['voice_share']:.0%} din film, restul atmosferă. Detectorul de voce numără și vocea "
                   "cântată din melodii, deci vorbirea propriu-zisă e mai puțină.")
    out += ["", "## La filmare", "",
            "- Pregătiri: filmează în paralel ce ține de mireasă și de mire, ca să se poată alterna.",
            "- La fiecare moment ia toate cele trei mărimi (larg, mediu, detaliu), nu doar una.", ""]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# aplicarea
# ---------------------------------------------------------------------------

def weights(recipe: dict, names: List[str], fallback: Dict[str, float]) -> Dict[str, float]:
    """Ponderile momentelor: partea din rețetă; momentele necunoscute primesc partea lor din `fallback`, la aceeași
    scară cu celelalte."""
    known = {}
    for n in names:
        key = moment_key(n)
        share = (recipe.get("sections", {}).get(key) or {}).get("share", 0.0) if key else 0.0
        if share > 0:
            known[n] = share
    if not known:
        return dict(fallback)
    total_fb = sum(fallback.get(n, 0.0) for n in known)
    scale = sum(known.values()) / total_fb if total_fb > 0 else 0.0
    return {n: known.get(n, fallback.get(n, 0.0) * scale) for n in names}


def follow_sizes(items: list, size_of: Callable, table: Optional[dict]) -> list:
    """Reordonează cadrele după tiparul de mărimi (după larg ce urmează de obicei etc.); între cele de aceeași mărime
    rămâne ordinea dată."""
    if not table or not table.get("next") or len(items) < 3:
        return list(items)
    left, out = list(items), []
    share = table.get("share", {})
    out.append(left.pop(min(range(len(left)), key=lambda i: (size_of(left[i]) != "wide", i))))
    used: Dict[str, Dict[str, int]] = {}
    while left:
        prev = size_of(out[-1])
        row = table["next"].get(prev) or share
        seen = used.setdefault(prev, {})
        # mărimea rămasă în urmă față de cât ar trebui să urmeze după cea de dinainte
        have = {size_of(x) for x in left}
        want = max(have, key=lambda s: row.get(s, 0.0) / (1 + seen.get(s, 0)))
        seen[want] = seen.get(want, 0) + 1
        out.append(left.pop(next(i for i, x in enumerate(left) if size_of(x) == want)))
    return out


def alternate_prep(plan, block_seconds: float) -> int:
    """Mireasă ↔ Mire: când cele două momente de pregătiri sunt lipite pe timeline, le întrețese în blocuri de
    ~`block_seconds` s, tăiate doar la schimbări de plan video. Întoarce numărul de blocuri (0 = nimic de făcut)."""
    spans = sorted(plan.moments, key=lambda m: m.record_sec)
    for a, b in zip(spans, spans[1:]):
        if {moment_key(a.name), moment_key(b.name)} == set(PREP) and \
                abs(a.record_sec + a.length_sec - b.record_sec) < 0.1:
            break
    else:
        return 0
    if block_seconds < 5:
        return 0
    cuts = sorted({round(i.record_sec, 4) for i in plan.items if i.kind == "video"})

    def blocks(m):
        lo, hi = m.record_sec, m.record_sec + m.length_sec
        n = max(1, int(round(m.length_sec / block_seconds)))
        marks = [lo]
        for k in range(1, n):
            want = lo + k * m.length_sec / n
            near = [c for c in cuts if marks[-1] + 2 < c < hi - 2]
            if near:
                c = min(near, key=lambda x: abs(x - want))
                if c > marks[-1]:
                    marks.append(c)
        marks.append(hi)
        return [(m, x, y) for x, y in zip(marks, marks[1:])]

    one, two = blocks(a), blocks(b)
    if len(one) < 2 and len(two) < 2:
        return 0
    order = []
    for k in range(max(len(one), len(two))):
        order += one[k:k + 1] + two[k:k + 1]
    moved, cursor, table = [], a.record_sec, []
    for m, x, y in order:
        table.append((x, y, cursor - x))
        moved.append(replace(m, record_sec=cursor, length_sec=y - x))
        cursor += y - x
    lo, hi = a.record_sec, b.record_sec + b.length_sec
    items = []
    for it in plan.items:
        start, end = it.record_sec, it.record_sec + it.length_sec
        if end <= lo + 1e-6 or start >= hi - 1e-6:
            items.append(it)
            continue
        for x, y, shift in table:                 # sunetul care trece peste un hotar se taie acolo
            s, e = max(start, x), min(end, y)
            if e - s > 0.04:
                items.append(replace(it, record_sec=s + shift, src_in_sec=it.src_in_sec + (s - start) * it.speed,
                                     length_sec=e - s))
    plan.items = sorted(items, key=lambda i: (i.record_sec, i.kind != "video"))
    plan.moments = sorted([m for m in plan.moments if m is not a and m is not b] + moved, key=lambda m: m.record_sec)
    return len(order)
