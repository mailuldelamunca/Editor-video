"""
Varianta 08 (v8.3.0) — faza A-3: ce e în fiecare plan al unui film de referință (AI-ul vizual LOCAL, Ollama), momentele
filmului și corecturile omului. Fără PyQt, fără OpenCV (intră în EXE). Nimic nu pleacă de pe PC.

- cadrele planului (2: la 1/3 și 2/3) se scot cu ffmpeg, cu banda neagră tăiată și cu „neutralizare de afișare”
  (auto-levels + gray-world), iar modelul primește fraza „ignoră gradarea, balansul de alb, expunerea”;
  scorul `quality` nu intră niciodată în învățare;
- descrierile stau în cache pe disc (un fișier JSON pe film și model, scris des, deci Anulează păstrează ce s-a făcut);
- momentul fiecărui plan e ghicit de model; la Film Principal se netezește cu ordinea zilei (Viterbi), la Highlights NU
  (Highlights nu e cronologic);
- corecturile omului (subiect / mărime / moment / Slow-Mo) se țin minte pe film și plan, în `referinte_corectii.json`.
"""
import hashlib
import html
import json
import os
import subprocess
from typing import Callable, Dict, List, Optional

import regie_vizuala as rv
from app_paths import local_dir, roaming_dir

VERSION = 1
CORRECTIONS_FILE = "referinte_corectii.json"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# momentele zilei, în ordinea zilei (rang): [(cheie model, nume în program, rang)]; rang None = oriunde (decor / detalii)
MOMENTS = [
    ("getting_ready_bride", "Pregătirile miresei", 0), ("getting_ready_groom", "Pregătirile mirelui", 0),
    ("first_look", "First Look", 1), ("ceremony", "Ceremonia", 2), ("portraits", "Ședința foto", 3),
    ("reception", "Restaurantul", 4), ("dancing", "Dansul", 5),
    ("venue_details", "Locația și detaliile", None), ("other", "Altele", None),
]
MOMENT_KEYS = [m[0] for m in MOMENTS]
MOMENT_NAME = {k: n for k, n, _ in MOMENTS}
MOMENT_RANK = {k: r for k, _, r in MOMENTS}
RANK_NAMES = {0: "Pregătiri", 1: "First Look", 2: "Ceremonia", 3: "Ședința foto", 4: "Restaurantul", 5: "Dansul"}
NAME_TO_KEY = {n: k for k, n, _ in MOMENTS}

REF_SCHEMA = dict(rv.VISION_SCHEMA)
REF_SCHEMA["properties"] = dict(rv.VISION_SCHEMA["properties"], **{
    "moment": {"type": "string", "enum": MOMENT_KEYS},
    "slow_motion_look": {"type": "boolean"},
    "text_overlay": {"type": "boolean"},
})
REF_SCHEMA["required"] = list(rv.VISION_SCHEMA["required"]) + ["moment", "slow_motion_look", "text_overlay"]

REF_SYSTEM = (
    rv.VISION_SYSTEM.replace("You get 2 frames (at 1/3 and 2/3) from ONE video clip filmed during the wedding day.",
                             "You get 2 frames (at 1/3 and 2/3) from ONE shot of a FINISHED wedding film.")
    + "\nThis is a finished, color-graded film: IGNORE color, grading, white balance, exposure, contrast and any LUT; "
      "never let them change your answer. Set quality to 5 (it is not used).\n"
      "- moment: which part of the wedding day this shot belongs to: getting_ready_bride, getting_ready_groom, "
      "first_look (the couple's private first meeting), ceremony (church / civil / outdoor ceremony, vows, rings), "
      "portraits (couple or group photo session), reception (dinner, speeches, toasts, tables), dancing (dance floor, "
      "first dance, party), venue_details (place, decor, details with no clear moment), other.\n"
      "- slow_motion_look: true only if the motion looks clearly slowed down (smooth, floating).\n"
      "- text_overlay: true if a title or text is drawn over the picture.")


def _plain(text: str) -> str:
    return rv._plain(text)


def film_id(path: str) -> str:
    """Un id stabil pe film (nume + mărime): reimportul aceluiași film îl înlocuiește."""
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.basename(path))}|{st.st_size}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def descriptions_dir() -> str:
    return local_dir("referinte", "descrieri")


def frames_dir() -> str:
    return local_dir("referinte", "cadre")


def _desc_path(path: str, model: str, cache_dir: Optional[str] = None) -> str:
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}|{model}|r{VERSION}"
    return os.path.join(cache_dir or descriptions_dir(), hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20] + ".json")


def extract_frame(path: str, at: float, ffmpeg: str, box=None, out_dir: Optional[str] = None, width: int = 480) -> Optional[str]:
    """Un cadru (JPG) la secunda `at`: banda neagră tăiată (`box` = (y0, y1, x0, x1) pe 160×90) + auto-levels + gray-world."""
    out_dir = out_dir or frames_dir()
    os.makedirs(out_dir, exist_ok=True)
    key = hashlib.sha1(f"{os.path.normcase(path)}|{os.path.getsize(path)}|{at:.2f}|{box}|n{VERSION}".encode()).hexdigest()[:16]
    dst = os.path.join(out_dir, key + ".jpg")
    if os.path.exists(dst):
        return dst
    vf = []
    if box:
        y0, y1, x0, x1 = box
        vf.append(f"crop=iw*{x1 - x0}/160:ih*{y1 - y0}/90:iw*{x0}/160:ih*{y0}/90")
    vf += [f"scale={width}:-2", "normalize=smoothing=0", "grayworld"]
    try:
        subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-ss", f"{at:.2f}", "-i", path, "-frames:v", "1",
                        "-vf", ",".join(vf), "-q:v", "4", "-y", dst], timeout=90, capture_output=True,
                       creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    return dst if os.path.exists(dst) else None


def shot_frame_times(shot: dict) -> List[float]:
    a, d = float(shot["start"]), float(shot["dur"])
    if d < 0.6:
        return [a + d / 2]
    return [a + d / 3, a + 2 * d / 3]


def describe_shots(path: str, analysis: dict, ffmpeg: str, model: Optional[str] = None,
                   log: Callable[[str], None] = lambda m: None, cancelled: Callable[[], bool] = lambda: False,
                   chat=None, cache_dir: Optional[str] = None, frames_out: Optional[str] = None) -> Dict[str, dict]:
    """{început_plan (text, 3 zecimale): răspunsul modelului}. Ce e în cache nu se mai trimite la model."""
    import modul_ai_stele as ai
    model = model or ai.DEFAULT_MODEL
    if chat is None:
        def chat(model, system, user, images=(), schema=None):
            try:
                return ai.ollama_chat(model, system, user, images=images, schema=schema, think=False)
            except ai.OllamaError:                   # modele fără „thinking”: fără parametrul
                return ai.ollama_chat(model, system, user, images=images, schema=schema)
    os.makedirs(cache_dir or descriptions_dir(), exist_ok=True)
    cp = _desc_path(path, model, cache_dir)
    done: Dict[str, dict] = {}
    if os.path.exists(cp):
        try:
            with open(cp, encoding="utf-8") as fh:
                done = json.load(fh)
        except (OSError, ValueError):
            done = {}
    box = analysis.get("letterbox")
    todo = [s for s in analysis.get("shots", []) if f"{s['start']:.3f}" not in done]
    if todo:
        log(f"Descriere AI ({model}) pentru {os.path.basename(path)}: {len(todo)} planuri noi, {len(done)} din cache ...")

    def save():
        tmp = cp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(done, fh, ensure_ascii=False)
        os.replace(tmp, cp)

    fails = 0
    for k, s in enumerate(todo, 1):
        if cancelled():
            break
        imgs = [p for p in (extract_frame(path, t, ffmpeg, box, frames_out) for t in shot_frame_times(s)) if p]
        if not imgs:
            continue
        try:
            ans = chat(model, REF_SYSTEM, f"Shot of {s['dur']:.1f} s. Frames at 1/3 and 2/3 of the shot.",
                       images=imgs, schema=REF_SCHEMA)
            fails = 0
        except Exception as e:                        # Ollama căzut / model lipsă
            fails += 1
            log(f"  ⚠ plan la {s['start']:.1f} s: {e}")
            if fails >= 5:
                log("Descrierea oprită: 5 erori la rând.")
                break
            continue
        done[f"{s['start']:.3f}"] = ans
        if k % 10 == 0:
            save()
            log(f"  descris: {k}/{len(todo)} planuri")
    save()
    return done


# ---------------------------------------------------------------------------
# momentele: ghicite pe plan, netezite cu ordinea zilei (doar Film Principal)
# ---------------------------------------------------------------------------

def smooth_moments(guesses: List[str], back_cost: float = 3.0, forward_cost: float = 0.3) -> List[str]:
    """Viterbi pe rangurile zilei (0 Pregătiri … 5 Dansul): ordinea nu se întoarce ușor înapoi. Ghicirile „oriunde”
    (locație / altele) nu contează la alegerea rangului: primesc rangul din jur. Pregătirile păstrează mireasa / mirele."""
    ranks = sorted(RANK_NAMES)
    n = len(guesses)
    if n == 0:
        return []
    obs = [MOMENT_RANK.get(g) for g in guesses]
    INF = float("inf")
    cost = [[INF] * len(ranks) for _ in range(n)]
    back = [[0] * len(ranks) for _ in range(n)]
    for j in ranks:
        cost[0][j] = 0.0 if obs[0] in (None, j) else 1.0
    for i in range(1, n):
        for j in ranks:
            emit = 0.0 if obs[i] in (None, j) else 1.0
            best, arg = INF, 0
            for p in ranks:
                c = cost[i - 1][p] + (0.0 if p == j else forward_cost * (j - p) if j > p else back_cost)
                if c < best:
                    best, arg = c, p
            cost[i][j], back[i][j] = best + emit, arg
    j = min(ranks, key=lambda r: cost[-1][r])
    path = [0] * n
    for i in range(n - 1, -1, -1):
        path[i] = j
        j = back[i][j]
    out = []
    for i, r in enumerate(path):
        if r == 0:
            out.append("getting_ready_groom" if guesses[i] == "getting_ready_groom" else "getting_ready_bride")
        else:
            out.append({1: "first_look", 2: "ceremony", 3: "portraits", 4: "reception", 5: "dancing"}[r])
    return out


def build_table(analysis: dict, descriptions: Dict[str, dict], kind: str,
                corrections: Optional[Dict[str, dict]] = None) -> List[dict]:
    """Tabelul de verificare: un rând pe plan (cu descrierea AI, momentul ghicit / netezit și corecturile omului)."""
    shots = analysis.get("shots", [])
    guesses = []
    for s in shots:
        d = descriptions.get(f"{s['start']:.3f}") or {}
        g = d.get("moment")
        guesses.append(g if g in MOMENT_KEYS else "other")
    moments = smooth_moments(guesses) if kind == "film_principal" else guesses
    rows = []
    for s, g, m in zip(shots, guesses, moments):
        d = descriptions.get(f"{s['start']:.3f}")
        vis = rv.Visual.from_dict(d) if d else None
        row = {"start": s["start"], "end": s["end"], "dur": s["dur"], "transition": s.get("transition_in", "cut"),
               "cam": s.get("cam", 0.0), "described": bool(d),
               "subject": vis.subject if vis else "", "shot": vis.shot if vis else "", "camera": vis.camera if vis else "",
               "people": vis.people if vis else False, "emotional": vis.emotional if vis else False,
               "note": vis.note if vis else "", "moment_guess": g, "moment": m,
               "slow_motion": bool(d and d.get("slow_motion_look")), "text_overlay": bool(d and d.get("text_overlay")),
               "corrected": False}
        c = (corrections or {}).get(f"{s['start']:.3f}")
        if c:
            for k in ("subject", "shot", "moment", "slow_motion"):
                if k in c:
                    row[k] = c[k]
            row["corrected"] = True
        rows.append(row)
    return rows


def verified(rows: List[dict]) -> bool:
    """„🎓 Învață” cere ca tabelul să fi fost descris cap-coadă (planurile fără descriere nu pot fi verificate)."""
    return bool(rows) and all(r["described"] for r in rows)


def apply_table(analysis: dict, rows: List[dict]) -> dict:
    """Analiza + descrierile / momentele verificate → ce intră în profil (planurile primesc `moment`, `subject`, `shot`)."""
    out = dict(analysis)
    shots = []
    for s, r in zip(analysis.get("shots", []), rows):
        s2 = dict(s)
        s2.update({"moment": r["moment"], "subject": r["subject"], "shot_size": r["shot"], "slow_motion": r["slow_motion"],
                   "text_overlay": r["text_overlay"]})
        shots.append(s2)
    out["shots"] = shots
    out["verified"] = True
    return out


# ---------------------------------------------------------------------------
# corecturile omului
# ---------------------------------------------------------------------------

def load_corrections(fid: str) -> Dict[str, dict]:
    try:
        with open(roaming_dir(CORRECTIONS_FILE), encoding="utf-8") as fh:
            return (json.load(fh).get("films") or {}).get(fid, {})
    except (OSError, ValueError):
        return {}


def save_correction(fid: str, start: float, **fields) -> None:
    path = roaming_dir(CORRECTIONS_FILE)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    data.setdefault("films", {}).setdefault(fid, {}).setdefault(f"{start:.3f}", {}).update(fields)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# raport HTML (pentru a vedea tabelul fără aplicație); rămâne local
# ---------------------------------------------------------------------------

def _t(sec: float) -> str:
    return f"{int(sec // 60)}:{sec % 60:04.1f}"


def html_report(title: str, path: str, analysis: dict, rows: List[dict], out_path: str, ffmpeg: str = "ffmpeg") -> str:
    """Tabel de verificare cu miniaturi (cadrul din mijlocul planului). Fișierul rămâne pe PC."""
    box = analysis.get("letterbox")
    cells = []
    for r in rows:
        mid = r["start"] + r["dur"] / 2
        img = extract_frame(path, mid, ffmpeg, box, width=240)
        src = ("file:///" + img.replace("\\", "/")) if img else ""
        mo = MOMENT_NAME.get(r["moment"], r["moment"])
        warn = " ✎" if r["corrected"] else ""
        cells.append(
            f"<tr><td><img src='{html.escape(src)}' width=160></td><td>{_t(r['start'])}</td><td>{r['dur']:.1f}s</td>"
            f"<td>{r['transition']}</td><td>{html.escape(rv.SUBJECTS.get(r['subject'], r['subject']))}</td>"
            f"<td>{html.escape(rv.SHOTS.get(r['shot'], r['shot']))}</td><td>{r['camera']}</td>"
            f"<td>{'da' if r['cam'] > 0.8 else ''}</td><td>{html.escape(mo)}{warn}</td>"
            f"<td>{'Slow-Mo' if r['slow_motion'] else ''}{' · text' if r['text_overlay'] else ''}</td>"
            f"<td>{html.escape(r['note'])}</td></tr>")
    doc = ("<!doctype html><meta charset=utf-8><title>%s</title><style>body{font:13px Segoe UI,sans-serif;margin:16px}"
           "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:3px 6px;vertical-align:middle}"
           "th{background:#eee;position:sticky;top:0}</style><h2>%s</h2><p>%d planuri · %d descrise · momentele sunt "
           "ghicite de AI local, netezite cu ordinea zilei (Film Principal). Verifică și corectează în aplicație "
           "(Panoul 05).</p><table><tr><th>Cadru</th><th>Început</th><th>Durată</th><th>Intrare</th><th>Subiect</th>"
           "<th>Mărime</th><th>Cameră</th><th>Cameră în mișcare</th><th>Moment</th><th>Altele</th><th>Ce se vede</th></tr>%s</table>"
           % (html.escape(title), html.escape(title), len(rows), sum(1 for r in rows if r["described"]), "".join(cells)))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    return out_path
