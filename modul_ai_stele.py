"""Varianta 08 · „AI regizor”: stele recomandate de un model de imagine LOCAL (Ollama) și profilul de gusturi.

Totul rulează pe PC-ul utilizatorului: cadrele merg doar la Ollama (http://localhost:11434), nimic nu pleacă pe internet
și nu se plătește nimic. Modulul nu depinde de PyQt (se poate testa fără fereastră și fără Ollama pornit).

1. `recommend_stars` — pentru fiecare clip video scanat scoate 1-3 cadre (cache-ul de cadre al lui 08, comun cu
   „Propune momente”), le arată modelului și primește: categoria, stelele propuse, cel mai bun cadru, un scor și motivul.
      ⭐⭐  = început (cadre spectaculoase de introducere: dronă, locație, detalii de la pregătiri)
      ⭐⭐⭐ = final (artificii, dans, sărut, petrecere)
      ⭐   = WOW (emoție reală: lacrimi, zâmbete, verighete)
   Modelul primește instrucțiunile și etichetele în ENGLEZĂ (le înțelege mai bine); raportul le arată în română.
   Stelele finale NU sunt cele ale modelului: `select_stars` le alege după 5 reguli fixe (limita pe nuntă și pe moment,
   un singur clip dintr-un grup repetat, fără cadre neclare, ⭐⭐ / ⭐⭐⭐ doar din categoriile și momentele potrivite).
   Rezultatul: `recomandari_stele.json` (pe folder sursă) + `raport_stele.txt` (ușor de citit).
2. `learn_from_corrections` — după ce utilizatorul a pus propunerile în tabel și le-a corectat în tab-ul 03, compară
   ce a propus AI-ul cu stelele salvate de el și scrie regulile lui de stil în `profil_gusturi.json`. Profilul intră
   automat în instrucțiunile modelului la următoarele nunți (`profile_prompt`). Modelul NU se antrenează: primește
   regulile ca text.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from app_paths import roaming_dir

# ---------------------------------------------------------------- setări
DEFAULT_MODEL = "qwen2.5vl:7b"              # implicit (alegerea utilizatorului după proba reală: mai selectiv)
ALT_MODEL = "qwen3-vl:4b-instruct"          # mai generos cu stelele
MODEL_CHOICES = [DEFAULT_MODEL, ALT_MODEL]
OLLAMA_URL = "http://localhost:11434"
DEFAULT_MIN_SCORE = 6                       # sub acest scor (0-10) propunerea rămâne fără stele
REQUEST_TIMEOUT = 240                       # secunde pe clip (prima cerere încarcă modelul în placa video)
MAX_FAILS_IN_A_ROW = 5                      # după atâtea erori la rând analiza se oprește (Ollama căzut etc.)
FRAME_WIDTH = 480
EXAMPLES_KEPT = 15                          # câte exemple de cadre păstrate / respinse rămân în profil

STAR_LABEL = {0: "fără", 1: "⭐ WOW", 2: "⭐⭐ Început", 3: "⭐⭐⭐ Final"}

# categoria (eticheta în engleză, pentru model) → (eticheta în română, pentru raport; stelele obișnuite)
CATEGORIES: Dict[str, Tuple[str, int]] = {
    "drone": ("cadru aerian / dronă", 2),
    "venue": ("locație, peisaj, clădire", 2),
    "details": ("detalii de la pregătiri (rochie, pantofi, inele, buchet, parfum)", 2),
    "getting_ready": ("pregătiri (machiaj, îmbrăcat)", 0),
    "rings": ("verighete, schimbul inelelor", 1),
    "emotion": ("emoție reală, lacrimi", 1),
    "smiles": ("zâmbete, râsete", 1),
    "ceremony": ("ceremonie, cununie", 0),
    "portrait": ("portret al mirilor", 0),
    "kiss": ("sărut", 3),
    "dance": ("dans (dansul mirilor, ringul)", 3),
    "party": ("petrecere, invitați care dansează", 3),
    "fireworks": ("artificii, scântei, lumini", 3),
    "cake": ("tort", 0),
    "guests": ("invitați, discuții", 0),
    "other": ("altceva / cadru obișnuit", 0),
}
# etichetele în română din analizele făcute înainte de v8.0.0 (proba reală din 2026-12-15) → cele noi
OLD_CATEGORIES = {"drona": "drone", "locatie": "venue", "detalii": "details", "pregatiri": "getting_ready",
                  "verighete": "rings", "emotie": "emotion", "zambete": "smiles", "ceremonie": "ceremony",
                  "portret": "portrait", "sarut": "kiss", "dans": "dance", "petrecere": "party", "artificii": "fireworks",
                  "tort": "cake", "invitati": "guests", "altele": "other"}


def norm_category(cat) -> str:
    cat = str(cat or "").strip().lower()
    cat = OLD_CATEGORIES.get(cat, cat)
    return cat if cat in CATEGORIES else "other"


def category_ro(cat) -> str:
    return CATEGORIES[norm_category(cat)][0]


# ---------------------------------------------------------------- cele 5 reguli de alegere (select_stars)
SELECTION = {
    "total_max": 60,          # 1. cel mult 50-60 de clipuri cu stele pe toată nunta ...
    "per_moment_max": 8,      #    ... și cel mult 8 pe moment
    "group_seconds": 90,      # 2. același subiect filmat în 90 s = un grup; doar cel mai bun clip din grup primește stea
    "blur_penalty": 3,        # 3. „neclar / blur / mișcat” în motiv: scorul scade cu 3 și clipul nu primește stele
    "intro_max": 6,           # 4. ⭐⭐ cel mult 6, doar detalii / locație / dronă din momentele de început
    "final_max": 6,           #    ⭐⭐⭐ cel mult 6, doar artificii / dans / petrecere / sărut din a doua parte a zilei
    "min_score": DEFAULT_MIN_SCORE,
}
BLUR_WORDS = ("neclar", "blur", "mișcat", "mişcat", "miscat", "out of focus", "unfocused", "shaky", "motion blur")
INTRO_CATS = {"details", "venue", "drone"}
FINAL_CATS = {"fireworks", "dance", "party", "kiss"}
WOW_CATS = {"emotion", "smiles", "rings"}
NO_STAR_CATS = {"other", "guests"}
INTRO_MOMENT_RE = re.compile(r"preg[aă]t|dron|loca[tț]|venue|getting", re.I)

class OllamaError(Exception):
    """Ollama nu răspunde, modelul lipsește sau răspunsul nu se poate citi. Mesajul e pentru utilizator."""


class ReplyFormatError(OllamaError):
    """Modelul a răspuns, dar nu în JSON-ul cerut (se mai încearcă o dată)."""


# ---------------------------------------------------------------- fișierele (toate în %APPDATA%\OrganizareMedia\Varianta08)
def recommendations_path() -> str:
    return roaming_dir("recomandari_stele.json")


def report_path() -> str:
    return roaming_dir("raport_stele.txt")


def profile_path() -> str:
    return roaming_dir("profil_gusturi.json")


def settings_path() -> str:
    return roaming_dir("setari_ai_stele.json")


def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path: str, data: dict) -> bool:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)                  # scriere atomică
        return True
    except OSError:
        return False


def load_settings() -> dict:
    s = {"model": DEFAULT_MODEL, "url": OLLAMA_URL, "min_scor": DEFAULT_MIN_SCORE, "doar_fara_stele": True}
    s.update({k: v for k, v in _read_json(settings_path()).items() if k in s})
    return s


def save_settings(settings: dict) -> bool:
    return _write_json(settings_path(), settings)


def load_recommendations(key: str) -> dict:
    """Recomandările salvate pentru un folder sursă (cheia = `folder_key` din app_gui). {} dacă nu există."""
    entry = _read_json(recommendations_path()).get("folders", {}).get(key)
    return entry if isinstance(entry, dict) else {}


def save_recommendations(key: str, result: dict) -> bool:
    data = _read_json(recommendations_path())
    data["versiune"] = 1
    data.setdefault("folders", {})[key] = result
    return _write_json(recommendations_path(), data)


def load_profile() -> dict:
    return _read_json(profile_path())


def save_profile(profile: dict) -> bool:
    return _write_json(profile_path(), profile)


# ---------------------------------------------------------------- Ollama (doar urllib, fără proxy: totul e local)
def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http(url: str, path: str, payload: Optional[dict] = None, timeout: float = 10.0) -> dict:
    full = url.rstrip("/") + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(full, data=data, headers={"Content-Type": "application/json"},
                                 method="POST" if data is not None else "GET")
    try:
        with _opener().open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode("utf-8")).get("error", "")
        except Exception:
            detail = ""
        if e.code == 404 and payload and "model" in payload:
            raise OllamaError(f"Modelul „{payload['model']}” nu e descărcat în Ollama. "
                              f"Îl descarci cu comanda:  ollama pull {payload['model']}") from e
        raise OllamaError(f"Ollama a răspuns cu eroarea {e.code}. {detail}".strip()) from e
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", e)
        if isinstance(reason, (TimeoutError,)) or "timed out" in str(reason).lower():
            raise OllamaError("Ollama nu a răspuns la timp (modelul poate fi prea mare pentru memoria plăcii video "
                              "sau PC-ul e ocupat).") from e
        raise OllamaError(f"Ollama nu răspunde la {url}. Pornește aplicația Ollama (iconița din bara de jos) "
                          "și încearcă din nou.") from e
    except ValueError as e:
        raise OllamaError("Răspunsul lui Ollama nu se poate citi.") from e


def list_models(url: str = OLLAMA_URL, timeout: float = 5.0) -> List[str]:
    return [m.get("name", "") for m in _http(url, "/api/tags", timeout=timeout).get("models", [])]


def check_ollama(model: str, url: str = OLLAMA_URL) -> List[str]:
    """Verifică repede că Ollama merge și că modelul e descărcat. Întoarce modelele găsite; altfel OllamaError."""
    models = list_models(url)
    wanted = model if ":" in model else model + ":latest"
    if model not in models and wanted not in models:
        raise OllamaError(f"Modelul „{model}” nu e descărcat în Ollama (am găsit: {', '.join(models) or 'niciunul'}). "
                          f"Îl descarci cu comanda:  ollama pull {model}")
    return models


def _parse_json_reply(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except ValueError:
                pass
    raise ReplyFormatError("Modelul nu a răspuns în formatul cerut (JSON): " + repr(text[:80]))


def ollama_chat(model: str, system: str, user: str, images: Iterable[str] = (), schema: Optional[dict] = None,
                url: str = OLLAMA_URL, timeout: float = REQUEST_TIMEOUT, think: Optional[bool] = None) -> dict:
    """Un mesaj (cu imagini opționale) către Ollama; răspunsul e JSON-ul cerut prin `schema`."""
    msg = {"role": "user", "content": user}
    imgs = []
    for p in images:
        with open(p, "rb") as fh:
            imgs.append(base64.b64encode(fh.read()).decode("ascii"))
    if imgs:
        msg["images"] = imgs
    payload = {"model": model, "stream": False, "keep_alive": "10m",
               "messages": [{"role": "system", "content": system}, msg],
               "options": {"temperature": 0.2, "num_predict": 400}}   # un răspuns scurt; oprește un răspuns fără sfârșit
    if schema:
        payload["format"] = schema
    if think is not None:
        payload["think"] = think                      # modelele „thinking” (gemma4, qwen3-vl) altfel consumă răspunsul gândind
    reply = _http(url, "/api/chat", payload, timeout=timeout)
    return _parse_json_reply((reply.get("message") or {}).get("content", ""))


# ---------------------------------------------------------------- recomandările
STAR_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": list(CATEGORIES)},
        "stars": {"type": "integer", "minimum": 0, "maximum": 3},
        "frame": {"type": "integer", "minimum": 1},
        "score": {"type": "integer", "minimum": 0, "maximum": 10},
        "reason": {"type": "string"},
    },
    "required": ["category", "stars", "frame", "score", "reason"],
}


def system_prompt(profile: Optional[dict] = None) -> str:
    cats = ", ".join(CATEGORIES)
    text = (
        "You assist a wedding and christening videographer. You get a few frames from ONE video clip and decide "
        "whether it deserves a star for the short film (Highlights / Best Moment).\n"
        "Stars:\n"
        "- 2 = OPENING: spectacular intro shots (drone / aerial view, the venue, details from the preparations: "
        "dress, shoes, rings, bouquet, perfume).\n"
        "- 3 = ENDING: closing shots (fireworks, the couple's dance, party, kiss).\n"
        "- 1 = WOW: a moment of real emotion (tears, genuine smiles, wedding rings).\n"
        "- 0 = ordinary, blurry, shaky, dark, empty or repetitive shot.\n"
        "Be very selective: most clips get 0. Do not guess: judge only what you see.\n"
        f"Category (pick exactly one): {cats}.\n"
        "Answer ONLY with JSON: category, stars (0-3), frame (number of the best frame, from 1), "
        "score (0-10, how good the best frame is; use the whole range, 8+ only for truly beautiful shots) and "
        "reason (at most 15 English words describing what is visible; say 'blurry' or 'shaky' if it is)."
    )
    extra = profile_prompt(profile) if profile else ""
    return text + ("\n\n" + extra if extra else "")


def frame_seconds(duration: float) -> List[float]:
    """Secundele din clip la care se iau cadrele: 1 la clipurile scurte, 3 (15% · 50% · 85%) la celelalte."""
    d = float(duration or 0)
    if d <= 0:
        return [0.0]
    if d < 8:
        return [round(d / 2, 2)]
    return [round(min(max(d * p, 0.5), d - 0.5), 2) for p in (0.15, 0.5, 0.85)]


def _clip_text(f, moment: str, secs: List[float]) -> str:
    when = f.start_time.strftime("%H:%M") if getattr(f, "start_time", None) else "unknown"
    lines = [f"Clip: {f.filename}", f"Moment in the day's schedule: {moment or 'unknown'}", f"Recorded at: {when}",
             f"Length: {float(f.duration or 0):.0f} s"]
    if getattr(f, "is_drone", False):
        lines.append("This clip was filmed with a drone.")
    lines.append("Frames, in order: " + ", ".join(f"{i + 1} = second {s:.0f}" for i, s in enumerate(secs)))
    return "\n".join(lines)


def candidate_clips(files, only_unstarred: bool = True):
    """Clipurile video de analizat (inclusiv cele din Drona) și câte sunt sărite: dacă se cere, cele cu stele puse
    deja de om. Al doilea număr (Drona sărită) a rămas 0, pentru compatibilitate."""
    out, skipped_starred = [], 0
    for f in files:
        if getattr(f, "file_type", "") != "Video":
            continue
        if only_unstarred and int(getattr(f, "wow_stars", 0) or 0) > 0:
            skipped_starred += 1
            continue
        out.append(f)
    return out, 0, skipped_starred


def _int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def _clean_answer(ans: dict, n_frames: int) -> dict:
    """Răspunsul modelului (chei în engleză; acceptă și cheile vechi în română) → câmpurile salvate."""
    g = lambda en, ro, d=None: ans.get(en, ans.get(ro, d))
    return {"categorie": norm_category(g("category", "categorie")),
            "stele_model": _int(g("stars", "stele", 0), 0, 3, 0),
            "cadru": _int(g("frame", "cadru", 1), 1, n_frames, 1),
            "scor": _int(g("score", "scor", 0), 0, 10, 0),
            "motiv": re.sub(r"\s+", " ", str(g("reason", "motiv", ""))).strip()[:160]}


def recommend_stars(files, ffmpeg: str, moment_of: Optional[Dict[str, str]] = None, model: str = DEFAULT_MODEL,
                    url: str = OLLAMA_URL, min_score: int = DEFAULT_MIN_SCORE, only_unstarred: bool = True,
                    profile: Optional[dict] = None, source: str = "",
                    progress: Callable[[int, int, str], None] = lambda i, n, t: None,
                    cancelled: Callable[[], bool] = lambda: False,
                    ask: Optional[Callable[[str, str, List[str]], dict]] = None,
                    frame_maker: Optional[Callable[[str, float], Optional[str]]] = None) -> dict:
    """Analizează clipurile video și întoarce recomandările (nu schimbă nimic pe clipuri). Stelele finale le alege
    `select_stars` (cele 5 reguli), din răspunsurile modelului.

    `ask(system, user, imagini)` și `frame_maker(cale, secunda)` se pot înlocui în teste; implicit = Ollama și ffmpeg.
    Dacă se anulează, întoarce ce s-a analizat până atunci (`anulat` = True)."""
    moment_of = moment_of or {}
    if frame_maker is None:
        from moment_detect import cached_frame

        def frame_maker(path, sec):
            return cached_frame(path, sec, ffmpeg, width=FRAME_WIDTH)
    if ask is None:
        def ask(system, user, images):
            return ollama_chat(model, system, user, images, STAR_SCHEMA, url=url)

    clips, _skipped_drone, skipped_starred = candidate_clips(files, only_unstarred)
    system = system_prompt(profile)
    result = {"versiune": 2, "model": model, "creat": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
              "folder": source, "scor_minim": int(min_score), "profil_folosit": bool(profile_prompt(profile)),
              "sarite_drona": 0, "sarite_cu_stele": skipped_starred,
              "analizate": 0, "anulat": False, "oprit": "", "erori": [], "clipuri": {}}
    fails, t0 = 0, time.monotonic()
    for i, f in enumerate(clips):
        if cancelled():
            result["anulat"] = True
            break
        left = ""
        if i:
            per = (time.monotonic() - t0) / i
            left = f" · mai durează ~{max(1, round(per * (len(clips) - i) / 60))} min"
        progress(i, len(clips), f"{f.filename}{left}")
        secs = frame_seconds(f.duration)
        frames = [(s, fr) for s in secs for fr in [frame_maker(f.path, s)] if fr]
        if not frames:
            result["erori"].append(f"{f.filename}: nu am putut scoate niciun cadru.")
            continue
        try:
            text = _clip_text(f, moment_of.get(f.path, ""), [s for s, _ in frames])
            try:
                reply = ask(system, text, [fr for _, fr in frames])
            except ReplyFormatError:                 # se întâmplă rar; a doua încercare de obicei merge
                reply = ask(system, text, [fr for _, fr in frames])
            ans = _clean_answer(reply, len(frames))
            fails = 0
        except OllamaError as e:
            fails += 1
            result["erori"].append(f"{f.filename}: {e}")
            if fails >= MAX_FAILS_IN_A_ROW:
                result["oprit"] = f"Oprit după {fails} erori la rând. Ultima: {e}"
                break
            continue
        except Exception as e:                       # un clip ciudat nu oprește toată analiza
            result["erori"].append(f"{f.filename}: {type(e).__name__}: {e}")
            continue
        sec, frame_path = frames[ans["cadru"] - 1]
        result["clipuri"][f.path] = {
            "fisier": f.filename, "moment": moment_of.get(f.path, "") or ("Drona" if f.is_drone else ""),
            "ora": f.start_time.strftime("%Y-%m-%d %H:%M:%S") if getattr(f, "start_time", None) else "",
            "drona": bool(getattr(f, "is_drone", False)), "model": model,
            "stele": 0, "secunda": sec, "cadru_fisier": frame_path, **ans}
        result["analizate"] += 1
    progress(len(clips), len(clips), "gata")
    select_stars(result, min_score=int(min_score))
    return result


def _when(c) -> Optional[datetime]:
    try:
        return datetime.strptime(c.get("ora") or "", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def select_stars(result: dict, **override) -> dict:
    """Alege stelele finale din răspunsurile modelului, după cele 5 reguli (SELECTION). Se poate rula oricând din nou
    pe o analiză salvată (fără model). Scrie în fiecare clip `stele`, `scor_ajustat` și `de_ce` (de ce nu are stele)."""
    cfg = {**SELECTION, **override}
    clips = result.get("clipuri") or {}
    eligible = []
    for c in clips.values():
        c["categorie"] = norm_category(c.get("categorie"))
        score = int(c.get("scor") or 0)
        text = (c.get("motiv") or "").lower()
        blurry = any(w in text for w in BLUR_WORDS)                                  # regula 3
        c["scor_ajustat"] = max(0, score - cfg["blur_penalty"]) if blurry else score
        c["stele"] = 0
        c["de_ce"] = ("neclar / mișcat" if blurry else
                      "categorie fără stele" if c["categorie"] in NO_STAR_CATS else
                      "scor mic" if c["scor_ajustat"] < cfg["min_score"] else "")
        if not c["de_ce"]:
            eligible.append(c)

    # regula 2: același subiect (categorie) în cel mult `group_seconds` de la primul clip al grupului = un grup
    leaders, groups = [], {}
    for c in sorted(eligible, key=lambda c: (c["categorie"], _when(c) or datetime.max)):
        t = _when(c)
        g = groups.get(c["categorie"])
        if g and t and g["start"] and (t - g["start"]).total_seconds() <= cfg["group_seconds"]:
            g["members"].append(c)
        else:
            g = groups[c["categorie"]] = {"start": t, "members": [c]}
            leaders.append(g)
    best = []
    for g in leaders:
        ranked = sorted(g["members"], key=lambda c: (-c["scor_ajustat"], -int(c.get("stele_model") or 0),
                                                     c.get("ora", "")))
        best.append(ranked[0])
        for c in ranked[1:]:
            c["de_ce"] = f"repetat (același subiect în {cfg['group_seconds']} s, a rămas {ranked[0]['fisier']})"

    times = [t for c in clips.values() if not c.get("drona") for t in [_when(c)] if t]
    middle = min(times) + (max(times) - min(times)) / 2 if times else None
    per_moment: Counter = Counter()
    chosen = {1: 0, 2: 0, 3: 0}

    def moment(c):
        return c.get("moment") or ("Drona" if c.get("drona") else "-")

    def take(c, stars) -> bool:
        if sum(chosen.values()) >= cfg["total_max"]:
            c["de_ce"] = c["de_ce"] or "peste limita pe nuntă"
            return False
        if per_moment[moment(c)] >= cfg["per_moment_max"]:
            c["de_ce"] = c["de_ce"] or "peste limita pe moment"
            return False
        c["stele"], c["de_ce"] = stars, ""
        per_moment[moment(c)] += 1
        chosen[stars] += 1
        return True

    def ranked(cands):
        """Cel mai bun scor întâi; la scor egal, momentele pe rând (nu doar primul moment al zilei)."""
        order = sorted(cands, key=lambda c: (-c["scor_ajustat"], -int(c.get("stele_model") or 0), c.get("ora", "")))
        rank_in_moment: Counter = Counter()
        keyed = []
        for c in order:
            keyed.append(((-c["scor_ajustat"], rank_in_moment[moment(c)], c.get("ora", "")), c))
            rank_in_moment[moment(c)] += 1
        return [c for _k, c in sorted(keyed, key=lambda kc: kc[0])]

    # regula 4: ⭐⭐ și ⭐⭐⭐ deterministe
    intro = [c for c in best if c["categorie"] in INTRO_CATS
             and (c.get("drona") or INTRO_MOMENT_RE.search(c.get("moment") or ""))]
    for c in ranked(intro):
        if chosen[2] >= cfg["intro_max"]:
            c["de_ce"] = c["de_ce"] or "peste limita ⭐⭐"
            continue
        take(c, 2)
    final = [c for c in best if c["categorie"] in FINAL_CATS and not c.get("drona")
             and middle is not None and (_when(c) or middle) >= middle]
    for c in ranked(final):
        if chosen[3] >= cfg["final_max"]:
            c["de_ce"] = c["de_ce"] or "peste limita ⭐⭐⭐"
            continue
        take(c, 3)
    # ⭐ WOW: restul, până la limită — întâi emoție / zâmbete / verighete, apoi celelalte (regula 1)
    rest = [c for c in best if not c["stele"]]
    for tier in (WOW_CATS, None):
        for c in ranked([c for c in rest if (c["categorie"] in WOW_CATS) == (tier is not None) and not c["stele"]]):
            c["de_ce"] = ""
            take(c, 1)
    result["selectie"] = {**cfg, "ales": {str(k): v for k, v in chosen.items()}, "pe_moment": dict(per_moment),
                          "jumatatea_zilei": middle.strftime("%H:%M") if middle else ""}
    return result


def proposals(result: dict, files, overwrite: bool = False) -> Dict[str, Tuple[int, float]]:
    """{cale: (stele, secunda)} de pus în tabel: doar clipurile cu stele propuse și (implicit) fără stele puse de om."""
    by_path = {f.path: f for f in files}
    out = {}
    for path, c in (result.get("clipuri") or {}).items():
        f = by_path.get(path)
        if f is None or not c.get("stele"):
            continue
        if not overwrite and int(getattr(f, "wow_stars", 0) or 0) > 0:
            continue
        out[path] = (int(c["stele"]), float(c.get("secunda") or 0.0))
    return out


def report_text(result: dict) -> str:
    """Raportul ușor de citit (se scrie și în raport_stele.txt). Categoriile apar în română."""
    clips = result.get("clipuri") or {}
    starred = [c for c in clips.values() if c.get("stele")]
    sel = result.get("selectie") or {}
    models = Counter(c.get("model") or result.get("model", "?") for c in clips.values())
    lines = [f"Recomandări de stele (AI local · {', '.join(models) or result.get('model', '?')}) — {len(starred)} alese din "
             f"{result.get('analizate', len(clips))} clipuri analizate",
             f"Făcut la: {result.get('creat', '?')}",
             f"Folder sursă: {result.get('folder', '') or '-'}",
             ("Cu profilul tău de gusturi." if result.get("profil_folosit") else "Fără profil de gusturi (încă)."),
             "Totul a rulat pe PC-ul tău (Ollama); nicio imagine nu a plecat pe internet."]
    if sel:
        lines += ["", "Regulile de alegere:",
                  f"  1. cel mult {sel['total_max']} clipuri cu stele pe nuntă și {sel['per_moment_max']} pe moment, "
                  f"cele cu scorul cel mai mare (scor minim {sel['min_score']} din 10);",
                  f"  2. același subiect filmat în {sel['group_seconds']} s = un singur clip cu stea (cel mai bun);",
                  f"  3. „neclar / blur / mișcat” în descriere: scor −{sel['blur_penalty']} și fără stele;",
                  f"  4. ⭐⭐ cel mult {sel['intro_max']} (detalii, locație, dronă, din pregătiri / dronă), ⭐⭐⭐ cel mult "
                  f"{sel['final_max']} (artificii, dans, petrecere, sărut, după {sel.get('jumatatea_zilei') or '?'}), "
                  "⭐ restul (întâi emoție, zâmbete, verighete);",
                  "  5. clipurile din Drona sunt analizate și ele."]
    if result.get("sarite_cu_stele"):
        lines.append(f"Clipuri sărite pentru că au deja stele puse de tine: {result['sarite_cu_stele']}.")
    if result.get("anulat"):
        lines.append("⛔ Analiza a fost anulată: raportul are doar clipurile analizate până atunci.")
    if result.get("oprit"):
        lines.append("⚠ " + result["oprit"])
    for level, title in ((2, "⭐⭐ ÎNCEPUT (introducere)"), (3, "⭐⭐⭐ FINAL"), (1, "⭐ WOW")):
        group = sorted((c for c in starred if c["stele"] == level), key=lambda c: c.get("ora", ""))
        lines += ["", f"{title}: {len(group)}"]
        for c in group:
            lines.append(f"  {c.get('ora', '')[11:16] or '--:--'}  {c['fisier']}  ·  {c.get('moment') or '-'}  ·  "
                         f"{category_ro(c['categorie'])}  ·  cadrul de la {c.get('secunda', 0):.0f} s  ·  "
                         f"scor {c.get('scor_ajustat', c.get('scor', 0))}  ·  {c['motiv']}")
    per_moment = Counter(c.get("moment") or "-" for c in starred)
    if per_moment:
        lines += ["", "Stele pe moment:"] + [f"  {m}: {n}" for m, n in sorted(per_moment.items())]
    why = Counter(re.sub(r" \(.*", "", c.get("de_ce") or "") for c in clips.values() if not c.get("stele"))
    if why:
        lines += ["", "De ce celelalte clipuri n-au stele:"] + [f"  {k or '-'}: {n}" for k, n in why.most_common()]
    cats = Counter(norm_category(c.get("categorie")) for c in clips.values())
    if cats:
        lines += ["", "Ce a văzut modelul (toate clipurile analizate):"]
        lines += [f"  {CATEGORIES[k][0]}: {n}" for k, n in cats.most_common()]
    if result.get("erori"):
        lines += ["", f"Erori: {len(result['erori'])}"] + [f"  {e}" for e in result["erori"][:30]]
    return "\n".join(lines)


def write_report(result: dict) -> str:
    """Scrie raport_stele.txt (CRLF, pentru Notepad) și întoarce textul."""
    text = report_text(result)
    try:
        os.makedirs(os.path.dirname(report_path()), exist_ok=True)
        with open(report_path(), "w", encoding="utf-8-sig", newline="\r\n") as fh:
            fh.write(text + "\n")
    except OSError:
        pass
    return text


# ---------------------------------------------------------------- învățarea din corecturi (profil_gusturi.json)
def event_id(key: str) -> str:
    """Un cod scurt pe folder sursă (o nuntă învățată de două ori se înlocuiește, nu se adună de două ori)."""
    return hashlib.sha1((key or "").encode("utf-8")).hexdigest()[:12]


def compare_event(rec: dict, final_wow: Dict[str, list]) -> dict:
    """Compară propunerile AI (clipurile analizate) cu stelele finale ale utilizatorului."""
    cats: Dict[str, dict] = {}
    kept, rejected, added = [], [], []
    visible = set(rec["in_tabel"]) if rec.get("in_tabel") else None   # doar clipurile care erau în tabel când s-au pus
    for path, c in (rec.get("clipuri") or {}).items():
        if visible is not None and path not in visible:
            continue
        ai = int(c.get("stele") or 0)
        user = int((final_wow.get(path) or [0])[0] or 0)
        st = cats.setdefault(norm_category(c.get("categorie")), {"analizate": 0, "propuse": 0, "pastrate": 0, "respinse": 0,
                                                            "adaugate": 0, "nivel": {}})
        st["analizate"] += 1
        if ai:
            st["propuse"] += 1
        if ai and user:
            st["pastrate"] += 1
        elif ai and not user:
            st["respinse"] += 1
        elif user and not ai:
            st["adaugate"] += 1
        if user:
            st["nivel"][str(user)] = st["nivel"].get(str(user), 0) + 1
        example = {"categorie": norm_category(c.get("categorie")), "motiv": c.get("motiv", ""), "stele": user or ai}
        if user and c.get("motiv"):
            (kept if ai else added).append(example)
        elif ai and c.get("motiv"):
            rejected.append(example)
    return {"categorii": cats, "pastrate": kept + added, "respinse": rejected,
            "totaluri": {k: sum(s[k] for s in cats.values()) for k in ("analizate", "propuse", "pastrate", "respinse",
                                                                     "adaugate")}}


def _aggregate(profile: dict) -> Dict[str, dict]:
    agg: Dict[str, dict] = {}
    for ev in (profile.get("evenimente") or {}).values():
        for cat, st in (ev.get("categorii") or {}).items():
            a = agg.setdefault(norm_category(cat), {"analizate": 0, "propuse": 0, "pastrate": 0, "respinse": 0, "adaugate": 0, "nivel": {}})
            for k in ("analizate", "propuse", "pastrate", "respinse", "adaugate"):
                a[k] += int(st.get(k, 0))
            for lvl, n in (st.get("nivel") or {}).items():
                a["nivel"][lvl] = a["nivel"].get(lvl, 0) + int(n)
    return agg


def compute_rules(profile: dict) -> List[str]:
    """Regulile de stil, din toate nunțile învățate (doar unde sunt măcar 2 exemple)."""
    rules = []
    for cat, a in sorted(_aggregate(profile).items()):
        label, default = CATEGORIES.get(cat, (cat, 0))
        if a["propuse"] >= 2:
            rate = a["pastrate"] / a["propuse"]
            if rate <= 0.3:
                rules.append(f"Respinge de obicei cadrele cu {label} (a păstrat {a['pastrate']} din {a['propuse']} "
                             "propuse): dă-le stele doar dacă sunt excepționale.")
            elif rate >= 0.7:
                rules.append(f"Păstrează cadrele cu {label} ({a['pastrate']} din {a['propuse']} propuse).")
        if a["adaugate"] >= 2:
            rules.append(f"Îi plac cadrele cu {label} pe care nu le-ai propus (a adăugat singur {a['adaugate']}): "
                         "propune-le mai des.")
        if sum(a["nivel"].values()) >= 2:
            lvl, n = max(a["nivel"].items(), key=lambda kv: (kv[1], kv[0]))
            if int(lvl) != default:
                rules.append(f"Pentru {label} folosește de obicei {STAR_LABEL[int(lvl)]} ({n} din {sum(a['nivel'].values())}).")
    return rules


def _merge_examples(new: List[dict], old: List[dict]) -> List[dict]:
    out, seen = [], set()
    for e in new + old:
        k = (e.get("categorie"), e.get("motiv"))
        if e.get("motiv") and k not in seen:
            seen.add(k)
            out.append(e)
    return out[:EXAMPLES_KEPT]


RULES_SCHEMA = {"type": "object", "properties": {"reguli": {"type": "array", "items": {"type": "string"}}},
                "required": ["reguli"]}


def summarize_rules_with_model(profile: dict, model: str = DEFAULT_MODEL, url: str = OLLAMA_URL,
                               ask: Optional[Callable[[str, str], dict]] = None) -> List[str]:
    """Modelul (doar text, local) scrie 3-6 reguli scurte din exemplele păstrate / respinse. Poate ridica OllamaError."""
    kept = "\n".join(f"- [{e['categorie']}] {e['motiv']} ({STAR_LABEL.get(e.get('stele', 0), '')})"
                     for e in profile.get("exemple_pastrate", []))
    rejected = "\n".join(f"- [{e['categorie']}] {e['motiv']}" for e in profile.get("exemple_respinse", []))
    if not kept and not rejected:
        return []
    system = ("Ești asistentul unui videograf. Din exemplele de mai jos (descrieri de cadre pe care el le-a PĂSTRAT "
              "cu stele și pe care le-a RESPINS) scrie între 3 și 6 reguli scurte de stil, în română, la imperativ, "
              "despre ce fel de cadre să primească stele și ce fel nu. Răspunde doar cu JSON: {\"reguli\": [...]}.")
    user = f"PĂSTRATE:\n{kept or '-'}\n\nRESPINSE:\n{rejected or '-'}"
    if ask is None:
        def ask(s, u):
            return ollama_chat(model, s, u, (), RULES_SCHEMA, url=url, timeout=REQUEST_TIMEOUT)
    rules = ask(system, user).get("reguli", [])
    return [re.sub(r"\s+", " ", str(r)).strip()[:200] for r in rules if str(r).strip()][:6]


def learn_from_corrections(key: str, rec: dict, final_wow: Dict[str, list], profile: Optional[dict] = None,
                           summarize: Optional[Callable[[dict], List[str]]] = None) -> Tuple[dict, dict]:
    """Adaugă (sau înlocuiește) în profil nunța din `key`; recalculează regulile. Întoarce (profil, comparația).

    `summarize(profil)` (opțional) = regulile scrise de model; dacă eșuează, rămân regulile calculate."""
    profile = dict(profile or {})
    cmp = compare_event(rec, final_wow)
    events = dict(profile.get("evenimente") or {})
    events[event_id(key)] = {"data": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "model": rec.get("model", ""),
                             "categorii": cmp["categorii"], "totaluri": cmp["totaluri"]}
    profile.update({"versiune": 1, "actualizat": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "evenimente": events,
                    "exemple_pastrate": _merge_examples(cmp["pastrate"], profile.get("exemple_pastrate", [])),
                    "exemple_respinse": _merge_examples(cmp["respinse"], profile.get("exemple_respinse", []))})
    profile["reguli"] = compute_rules(profile)
    cmp["reguli_ai_eroare"] = ""
    if summarize is not None:
        try:
            profile["reguli_ai"] = summarize(profile)
        except Exception as e:                   # Ollama oprit: regulile calculate rămân, cele vechi ale modelului la fel
            cmp["reguli_ai_eroare"] = str(e)
    return profile, cmp


def profile_prompt(profile: Optional[dict], max_chars: int = 2500) -> str:
    """Profilul de gusturi, ca text pentru instrucțiunile modelului. "" dacă nu s-a învățat încă nimic."""
    if not profile:
        return ""
    rules = list(profile.get("reguli_ai") or []) + list(profile.get("reguli") or [])
    kept = profile.get("exemple_pastrate") or []
    rejected = profile.get("exemple_respinse") or []
    if not (rules or kept or rejected):
        return ""
    parts = ["GUSTURILE VIDEOGRAFULUI (învățate din corecturile lui la nunțile anterioare; au prioritate):"]
    parts += [f"- {r}" for r in rules]
    if kept:
        parts.append("Exemple de cadre pe care le-a PĂSTRAT cu stele: " + "; ".join(
            f"{e['motiv']} ({STAR_LABEL.get(e.get('stele', 0), '')})" for e in kept[:8]))
    if rejected:
        parts.append("Exemple de cadre pe care le-a RESPINS: " + "; ".join(e["motiv"] for e in rejected[:8]))
    text = "\n".join(parts)
    return text[:max_chars]


def learn_summary_text(profile: dict, cmp: dict) -> str:
    t = cmp["totaluri"]
    lines = [f"Am învățat din corecturile tale: {t['pastrate']} propuneri păstrate, {t['respinse']} respinse, "
             f"{t['adaugate']} stele adăugate de tine (din {t['analizate']} clipuri analizate).",
             f"Nunți învățate până acum: {len(profile.get('evenimente') or {})}.",
             f"Profilul de gusturi: {profile_path()}"]
    if profile.get("reguli"):
        lines += ["", "Reguli calculate din alegerile tale:"] + [f"  • {r}" for r in profile["reguli"]]
    else:
        lines += ["", "Încă nu sunt destule exemple pentru reguli calculate (e nevoie de măcar 2 pe categorie)."]
    if profile.get("reguli_ai"):
        lines += ["", "Reguli scrise de model din exemplele tale:"] + [f"  • {r}" for r in profile["reguli_ai"]]
    if cmp.get("reguli_ai_eroare"):
        lines += ["", f"(Modelul nu a putut scrie reguli acum: {cmp['reguli_ai_eroare']} Regulile calculate rămân.)"]
    lines += ["", "La următoarea „Recomandă stele”, modelul primește automat aceste reguli."]
    return "\n".join(lines)
