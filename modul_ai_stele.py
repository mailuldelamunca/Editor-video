"""Varianta 08 · „AI regizor”: stele recomandate de un model de imagine LOCAL (Ollama) și profilul de gusturi.

Totul rulează pe PC-ul utilizatorului: cadrele merg doar la Ollama (http://localhost:11434), nimic nu pleacă pe internet
și nu se plătește nimic. Modulul nu depinde de PyQt (se poate testa fără fereastră și fără Ollama pornit).

1. `recommend_stars` — pentru fiecare clip video scanat scoate 1-3 cadre (cache-ul de cadre al lui 08, comun cu
   „Propune momente”), le arată modelului și primește: categoria, stelele propuse, cel mai bun cadru, un scor și motivul.
      ⭐⭐  = început (cadre spectaculoase de introducere: dronă, locație, detalii de la pregătiri)
      ⭐⭐⭐ = final (artificii, dans, sărut, petrecere)
      ⭐   = WOW (emoție reală: lacrimi, zâmbete, verighete)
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
DEFAULT_MODEL = "qwen3-vl:4b-instruct"      # rapid (implicit)
ALT_MODEL = "qwen2.5vl:7b"                  # mai lent, înțelege mai fin regulile din profil
MODEL_CHOICES = [DEFAULT_MODEL, ALT_MODEL]
OLLAMA_URL = "http://localhost:11434"
DEFAULT_MIN_SCORE = 6                       # sub acest scor (0-10) propunerea rămâne fără stele
REQUEST_TIMEOUT = 240                       # secunde pe clip (prima cerere încarcă modelul în placa video)
MAX_FAILS_IN_A_ROW = 5                      # după atâtea erori la rând analiza se oprește (Ollama căzut etc.)
FRAME_WIDTH = 480
EXAMPLES_KEPT = 15                          # câte exemple de cadre păstrate / respinse rămân în profil

STAR_LABEL = {0: "fără", 1: "⭐ WOW", 2: "⭐⭐ Început", 3: "⭐⭐⭐ Final"}

# categoria → (eticheta în română, stelele obișnuite)
CATEGORIES: Dict[str, Tuple[str, int]] = {
    "drona": ("cadru aerian / dronă", 2),
    "locatie": ("locație, peisaj, clădire", 2),
    "detalii": ("detalii de la pregătiri (rochie, pantofi, inele, buchet, parfum)", 2),
    "pregatiri": ("pregătiri (machiaj, îmbrăcat)", 0),
    "verighete": ("verighete, schimbul inelelor", 1),
    "emotie": ("emoție reală, lacrimi", 1),
    "zambete": ("zâmbete, râsete", 1),
    "ceremonie": ("ceremonie, cununie", 0),
    "portret": ("portret al mirilor", 0),
    "sarut": ("sărut", 3),
    "dans": ("dans (primul dans, ringul)", 3),
    "petrecere": ("petrecere, invitați care dansează", 3),
    "artificii": ("artificii, scântei, lumini", 3),
    "tort": ("tort", 0),
    "invitati": ("invitați, discuții", 0),
    "altele": ("altceva / cadru obișnuit", 0),
}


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
                url: str = OLLAMA_URL, timeout: float = REQUEST_TIMEOUT) -> dict:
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
    reply = _http(url, "/api/chat", payload, timeout=timeout)
    return _parse_json_reply((reply.get("message") or {}).get("content", ""))


# ---------------------------------------------------------------- recomandările
STAR_SCHEMA = {
    "type": "object",
    "properties": {
        "categorie": {"type": "string", "enum": list(CATEGORIES)},
        "stele": {"type": "integer", "minimum": 0, "maximum": 3},
        "cadru": {"type": "integer", "minimum": 1},
        "scor": {"type": "integer", "minimum": 0, "maximum": 10},
        "motiv": {"type": "string"},
    },
    "required": ["categorie", "stele", "cadru", "scor", "motiv"],
}


def system_prompt(profile: Optional[dict] = None) -> str:
    cats = "\n".join(f"- {k}: {label}" for k, (label, _s) in CATEGORIES.items())
    text = (
        "Ești asistentul unui videograf de nunți și botezuri. Primești câteva cadre din ACELAȘI clip video și decizi "
        "dacă merită o stea pentru filmul scurt (Highlights / Best Moment).\n"
        "Stele:\n"
        "- 2 = ⭐⭐ ÎNCEPUT: cadre spectaculoase de introducere (dronă / cadru aerian, locația, detalii de la pregătiri).\n"
        "- 3 = ⭐⭐⭐ FINAL: cadre de final (artificii, dans, sărut, petrecere).\n"
        "- 1 = ⭐ WOW: un moment cu emoție reală (lacrimi, zâmbete sincere, verighete).\n"
        "- 0 = cadru obișnuit, neclar, mișcat, întunecat, fără subiect sau repetitiv.\n"
        "Fii selectiv: majoritatea clipurilor primesc 0. Nu ghici: judecă doar ce se vede.\n"
        f"Categorii (alege una):\n{cats}\n"
        "Răspunde DOAR cu JSON: categorie, stele (0-3), cadru (numărul celui mai bun cadru, de la 1), "
        "scor (0-10, cât de bun e cel mai bun cadru) și motiv (cel mult 15 cuvinte, în română, ce se vede)."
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
    when = f.start_time.strftime("%H:%M") if getattr(f, "start_time", None) else "necunoscută"
    lines = [f"Clip: {f.filename}", f"Momentul din program: {moment or 'necunoscut'}", f"Ora filmării: {when}",
             f"Durata: {float(f.duration or 0):.0f} s",
             "Cadrele, în ordine: " + ", ".join(f"{i + 1} = secunda {s:.0f}" for i, s in enumerate(secs))]
    return "\n".join(lines)


def candidate_clips(files, only_unstarred: bool = True):
    """Clipurile de analizat și câte sunt sărite: video, nu din Drona (Drona nu intră în Highlights / Best Moment),
    și — dacă se cere — doar cele fără stele puse deja."""
    out, skipped_drone, skipped_starred = [], 0, 0
    for f in files:
        if getattr(f, "file_type", "") != "Video":
            continue
        if getattr(f, "is_drone", False):
            skipped_drone += 1
            continue
        if only_unstarred and int(getattr(f, "wow_stars", 0) or 0) > 0:
            skipped_starred += 1
            continue
        out.append(f)
    return out, skipped_drone, skipped_starred


def _clean_answer(ans: dict, n_frames: int) -> dict:
    cat = ans.get("categorie") if ans.get("categorie") in CATEGORIES else "altele"
    try:
        stars = max(0, min(3, int(ans.get("stele", 0))))
    except (TypeError, ValueError):
        stars = 0
    try:
        frame = max(1, min(n_frames, int(ans.get("cadru", 1))))
    except (TypeError, ValueError):
        frame = 1
    try:
        score = max(0, min(10, int(ans.get("scor", 0))))
    except (TypeError, ValueError):
        score = 0
    reason = re.sub(r"\s+", " ", str(ans.get("motiv", ""))).strip()[:160]
    return {"categorie": cat, "stele_model": stars, "cadru": frame, "scor": score, "motiv": reason}


def recommend_stars(files, ffmpeg: str, moment_of: Optional[Dict[str, str]] = None, model: str = DEFAULT_MODEL,
                    url: str = OLLAMA_URL, min_score: int = DEFAULT_MIN_SCORE, only_unstarred: bool = True,
                    profile: Optional[dict] = None, source: str = "",
                    progress: Callable[[int, int, str], None] = lambda i, n, t: None,
                    cancelled: Callable[[], bool] = lambda: False,
                    ask: Optional[Callable[[str, str, List[str]], dict]] = None,
                    frame_maker: Optional[Callable[[str, float], Optional[str]]] = None) -> dict:
    """Analizează clipurile video și întoarce recomandările (nu schimbă nimic pe clipuri).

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

    clips, skipped_drone, skipped_starred = candidate_clips(files, only_unstarred)
    system = system_prompt(profile)
    result = {"versiune": 1, "model": model, "creat": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
              "folder": source, "scor_minim": int(min_score), "profil_folosit": bool(profile_prompt(profile)),
              "sarite_drona": skipped_drone, "sarite_cu_stele": skipped_starred,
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
        stars = ans["stele_model"] if ans["scor"] >= min_score else 0
        sec, frame_path = frames[ans["cadru"] - 1]
        result["clipuri"][f.path] = {
            "fisier": f.filename, "moment": moment_of.get(f.path, ""),
            "ora": f.start_time.strftime("%Y-%m-%d %H:%M:%S") if getattr(f, "start_time", None) else "",
            "stele": stars, "secunda": sec, "cadru_fisier": frame_path, **ans}
        result["analizate"] += 1
    progress(len(clips), len(clips), "gata")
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
    """Raportul ușor de citit (se scrie și în raport_stele.txt)."""
    clips = result.get("clipuri") or {}
    starred = [c for c in clips.values() if c.get("stele")]
    lines = [f"Recomandări de stele (AI local · {result.get('model', '?')}) — {len(starred)} propuse din "
             f"{result.get('analizate', 0)} clipuri analizate",
             f"Făcut la: {result.get('creat', '?')}",
             f"Folder sursă: {result.get('folder', '') or '-'}",
             f"Scor minim pentru o stea: {result.get('scor_minim', DEFAULT_MIN_SCORE)} din 10"
             + (" · cu profilul tău de gusturi" if result.get("profil_folosit") else " · fără profil de gusturi (încă)"),
             "Totul a rulat pe PC-ul tău (Ollama); nicio imagine nu a plecat pe internet."]
    if result.get("sarite_drona"):
        lines.append(f"Clipuri din folderul Drona sărite: {result['sarite_drona']} (Drona nu intră în Highlights / Best Moment).")
    if result.get("sarite_cu_stele"):
        lines.append(f"Clipuri sărite pentru că au deja stele puse de tine: {result['sarite_cu_stele']}.")
    if result.get("anulat"):
        lines.append("⛔ Analiza a fost anulată: raportul are doar clipurile analizate până atunci.")
    if result.get("oprit"):
        lines.append("⚠ " + result["oprit"])
    for level, title in ((2, "⭐⭐ ÎNCEPUT (introducere)"), (3, "⭐⭐⭐ FINAL"), (1, "⭐ WOW (emoție)")):
        group = sorted((c for c in starred if c["stele"] == level), key=lambda c: c.get("ora", ""))
        lines += ["", f"{title}: {len(group)}"]
        for c in group:
            lines.append(f"  {c.get('ora', '')[11:16] or '--:--'}  {c['fisier']}  ·  {c.get('moment') or '-'}  ·  "
                         f"cadrul de la {c.get('secunda', 0):.0f} s  ·  scor {c['scor']}  ·  {c['motiv']}")
    weak = [c for c in clips.values() if not c.get("stele") and c.get("stele_model")]
    if weak:
        lines += ["", f"Propuneri cu scor sub minim (rămân fără stele): {len(weak)}"]
        for c in sorted(weak, key=lambda c: -c["scor"])[:15]:
            lines.append(f"  {c['fisier']}  ·  {STAR_LABEL[c['stele_model']]}  ·  scor {c['scor']}  ·  {c['motiv']}")
    cats = Counter(c["categorie"] for c in clips.values())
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
    for path, c in (rec.get("clipuri") or {}).items():
        ai = int(c.get("stele") or 0)
        user = int((final_wow.get(path) or [0])[0] or 0)
        st = cats.setdefault(c.get("categorie", "altele"), {"analizate": 0, "propuse": 0, "pastrate": 0, "respinse": 0,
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
        example = {"categorie": c.get("categorie", "altele"), "motiv": c.get("motiv", ""), "stele": user or ai}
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
            a = agg.setdefault(cat, {"analizate": 0, "propuse": 0, "pastrate": 0, "respinse": 0, "adaugate": 0, "nivel": {}})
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
