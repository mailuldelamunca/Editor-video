"""
Varianta 08 — „🎬 Generează Film Principal (30 min)”: timeline-ul `02_Film_Principal_30min` construit din vorbire.

1. Transcrierea (lavaliere + DJ; ambientalul nu) se face SEPARAT, prin Python 3.13 cu faster-whisper pe placa video
   (`transcriere_whisper.py`, proces copil; EXE-ul nu conține Whisper). Rezultatul stă în cache, doar local.
2. Fiecare frază primește ora ei pe axa timeline-ului mare (`build_plan`, sincronizarea existentă).
3. Se păstrează OBLIGATORIU momentele cheie (după nume: dans, tort, artificii…) și clipurile 🟡 Cuprins (ÎNTREGI).
   Biserica primește `church_seconds` (7 min) din momentele principale ale slujbei, găsite în transcriere după tipul
   cununiei (ortodoxă / greco-catolică sau catolică; listele în `ritualuri_cununie.json`, completabile). Restul duratei
   se împarte pe celelalte momente, după cât s-a filmat în ele: întâi vorbirea lor, apoi montaj din cadrele cu stele și
   din tot momentul (cel mult o treime; jumătate dacă altfel filmul iese sub 27 min). Niciun moment nu dispare.
4. Camerele alternează (Cam A / Cam B…) la capăt de frază, planuri de ~4–10 s; sunetul extern merge continuu dedesubt.
Fără PyQt și fără faster-whisper aici: modulul intră în EXE și doar pornește procesul de transcriere.
"""
import difflib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Optional, Tuple

from media_organizer import MomentCluster, stars_of, ROLE_BODY, FFPROBE_BIN
from resolve_timeline import TimelinePlan, PlacedClip, MomentSpan, TimelineError, TimelineCancelled, FFMPEG_BIN
from app_paths import local_dir, roaming_dir

SPEECH_CATEGORIES = ("Lavaliere", "Recorder_DJ")          # ambientalul nu se transcrie (cererea utilizatorului)
# momentele cheie fără vorbire, recunoscute după nume: intră obligatoriu, chiar dacă nimeni nu vorbește
KEY_MOMENT_RE = re.compile(r"dans|dance|vals|waltz|tort|cake|artific|firework|buchet|bouquet|jartier|garter", re.I)
# cuvinte care fac un bloc vorbit mai important (jurăminte, toasturi, mulțumiri)
KEYWORDS = ("da", "jur", "promit", "te iubesc", "vă iubim", "sănătate", "noroc", "mulțumim", "mulțumesc", "felicit",
            "casă de piatră", "să trăiască", "trăiască", "amin", "binecuvânt", "cununi", "inel", "verigh", "toast")
VIDEO_TRACK = "Video"
CAMERA_TRACK = f"Camera · {VIDEO_TRACK}"
MODELS = ("large-v3", "medium", "small")


class FilmError(TimelineError):
    pass


@dataclass
class FilmOptions:
    name: str = "02_Film_Principal_30min"
    target_seconds: float = 30 * 60.0     # cât să dureze filmul (cel mult)
    min_seconds: float = 25 * 60.0        # sub atât: avertisment (materialul vorbit nu ajunge)
    model: str = "large-v3"
    language: str = "ro"
    merge_gap: float = 1.5                # frazele cu pauză mai mică se lipesc în același bloc
    pad: float = 0.3                      # margine înainte și după fiecare bloc vorbit
    min_block: float = 1.0                # blocurile vorbite mai scurte se ignoră
    shot_min: float = 4.0                 # un plan de cameră: între 4 și 10 s, tăiat la capăt de frază
    shot_max: float = 10.0
    shot_shortest: float = 2.0            # nicio tăietură care lasă un plan mai scurt de 2 s
    church_seconds: float = 7 * 60.0      # biserica: atât, din momentele principale ale slujbei
    ceremony: str = "auto"                # "auto" / "ortodoxa" (și greco-catolică) / "catolica"
    rituals_path: Optional[str] = None    # None = ritualuri_cununie.json din %APPDATA%\...\Varianta08
    montage_share: float = 1 / 3          # din fiecare moment fără destulă vorbire: cel mult o treime din ce s-a filmat
    montage_share_max: float = 0.5        # ... sau jumătate, dacă altfel filmul iese sub `fill_seconds`
    fill_seconds: float = 27 * 60.0
    piece_seconds: float = 5.0            # o bucată de montaj


@dataclass
class Span:
    start: float
    end: float
    text: str = ""
    source: str = ""


# ---------------------------------------------------------------------------
# intervale
# ---------------------------------------------------------------------------

def union(spans: List[Tuple[float, float]], join: float = 0.0) -> List[Tuple[float, float]]:
    out: List[List[float]] = []
    for a, b in sorted((a, b) for a, b in spans if b > a):
        if out and a <= out[-1][1] + join:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def subtract(spans: List[Tuple[float, float]], cut: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    out = []
    for a, b in spans:
        pieces = [(a, b)]
        for c, d in cut:
            nxt = []
            for x, y in pieces:
                if d <= x or c >= y:
                    nxt.append((x, y))
                    continue
                if c > x:
                    nxt.append((x, c))
                if d < y:
                    nxt.append((d, y))
            pieces = nxt
        out += pieces
    return [(a, b) for a, b in out if b - a > 0.04]


def intersect(spans: List[Tuple[float, float]], cover: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    out = []
    for a, b in spans:
        for c, d in cover:
            x, y = max(a, c), min(b, d)
            if y - x > 0.04:
                out.append((x, y))
    return out


def total(spans: List[Tuple[float, float]]) -> float:
    return sum(b - a for a, b in spans)


# ---------------------------------------------------------------------------
# sursele de vorbire și transcrierea (proces separat, Python 3.13)
# ---------------------------------------------------------------------------

def speech_items(base: TimelinePlan) -> List[PlacedClip]:
    return [it for it in base.items if it.kind == "audio" and it.media.file_type == "Audio"
            and it.media.audio_category in SPEECH_CATEGORIES]


def speech_sources(base: TimelinePlan) -> List[str]:
    """Fișierele de transcris: lavalierele și DJ-ul care au ajuns pe timeline (ambientalul nu)."""
    seen, out = set(), []
    for it in speech_items(base):
        if it.media.path not in seen:
            seen.add(it.media.path)
            out.append(it.media.path)
    return out


def find_python() -> Optional[List[str]]:
    """Python 3.13 cu faster-whisper (nu cel din EXE). Întâi locurile obișnuite, apoi `py -3.13`."""
    env = os.environ.get("ORGANIZARE_MEDIA_PYTHON")
    candidates = [env] if env else []
    local = os.environ.get("LOCALAPPDATA", "")
    candidates += [os.path.join(local, "Programs", "Python", "Python313", "python.exe"),
                   r"C:\Program Files\Python313\python.exe"]
    for c in candidates:
        if c and os.path.isfile(c):
            return [c]
    py = shutil.which("py")
    return [py, "-3.13"] if py else None


def _child_env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("_PYI") and k not in ("PYTHONHOME", "PYTHONPATH", "_MEIPASS2", "TCL_LIBRARY", "TK_LIBRARY")}
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _no_window() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def check_whisper(python_cmd: List[str], timeout: float = 120.0) -> str:
    """Verifică repede că Python-ul ales are faster-whisper. Întoarce versiunea; altfel ridică FilmError cu ce lipsește."""
    code = "import faster_whisper, ctranslate2; print(faster_whisper.__version__, ctranslate2.get_cuda_device_count())"
    try:
        r = subprocess.run(python_cmd + ["-I", "-X", "utf8", "-c", code], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=_child_env(), creationflags=_no_window())
    except (OSError, subprocess.TimeoutExpired) as e:
        raise FilmError(f"Nu pot porni Python 3.13 ({' '.join(python_cmd)}): {e}")
    if r.returncode != 0:
        raise FilmError("Python 3.13 nu are faster-whisper. Instalează-l cu:\n"
                        f"  {' '.join(python_cmd)} -m pip install faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12\n\n"
                        + (r.stderr or r.stdout).strip()[-600:])
    return r.stdout.strip()


def worker_script() -> str:
    root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "transcriere_whisper.py")


def _event_text(ev: dict) -> Optional[str]:
    kind = ev.get("event")
    if kind == "start":
        return f"Transcriere: {ev.get('files')} fișiere noi (lavaliere / DJ) ..."
    if kind == "model":
        return f"Whisper pornit pe {ev.get('device')} în {ev.get('seconds')} s."
    if kind == "cached":
        return f"  {ev.get('name')}: transcris deja (din cache)."
    if kind == "file":
        return f"  [{ev.get('file')}/{ev.get('files')}] {ev.get('name')} ..."
    if kind == "progress":
        dur = ev.get("duration") or 0
        pct = 100.0 * (ev.get("sec") or 0) / dur if dur else 0
        return f"    {ev.get('name')}: {pct:.0f}% ({(ev.get('sec') or 0) / 60:.1f} din {dur / 60:.1f} min)"
    if kind in ("warning", "error"):
        return f"  ⚠ {ev.get('name', '')} {ev.get('text', '')}".rstrip()
    if kind == "done":
        return f"Transcriere gata: {ev.get('files')} fișiere" + (f", {ev.get('errors')} cu erori." if ev.get("errors") else ".")
    return None


def run_whisper(paths: List[str], options: FilmOptions, log: Callable[[str], None] = lambda m: None,
                cancelled: Callable[[], bool] = lambda: False, python_cmd: Optional[List[str]] = None,
                script: Optional[str] = None, work_dir: Optional[str] = None) -> dict:
    """Pornește transcrierea în Python 3.13 și așteaptă rezultatul. „Anulează” oprește procesul (ce s-a terminat
    rămâne în cache). Întoarce {"files": {cale: {"duration", "segments"}}, "errors": {...}, "device": ...}."""
    python_cmd = python_cmd or find_python()
    if not python_cmd:
        raise FilmError("Nu găsesc Python 3.13 (cu faster-whisper). Instalează Python 3.13 de pe python.org.")
    script = script or worker_script()
    if not os.path.isfile(script):
        raise FilmError(f"Lipsește scriptul de transcriere: {script}")
    work_dir = work_dir or local_dir("transcrieri")
    os.makedirs(work_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="job_", dir=work_dir)
    job, result, errlog = (os.path.join(tmp, n) for n in ("job.json", "rezultat.json", "erori.txt"))
    with open(job, "w", encoding="utf-8") as fh:
        json.dump({"files": paths, "model": options.model, "language": options.language,
                   "cache_dir": work_dir, "device": "cuda", "ffmpeg": FFMPEG_BIN, "ffprobe": FFPROBE_BIN},
                  fh, ensure_ascii=False)
    with open(errlog, "w", encoding="utf-8") as err:
        proc = subprocess.Popen(python_cmd + ["-I", "-X", "utf8", script, job, result], stdout=subprocess.PIPE,
                                stderr=err, text=True, encoding="utf-8", errors="replace", env=_child_env(),
                                creationflags=_no_window())
        lines: "queue.Queue[Optional[str]]" = queue.Queue()

        def reader():
            for line in proc.stdout:
                lines.put(line)
            lines.put(None)

        threading.Thread(target=reader, daemon=True).start()
        finished = False
        while not finished:
            if cancelled():
                proc.kill()
                proc.wait()
                raise TimelineCancelled("Anulat în timpul transcrierii (ce s-a terminat rămâne în cache).")
            try:
                line = lines.get(timeout=0.5)
            except queue.Empty:
                continue
            if line is None:
                finished = True
                continue
            try:
                text = _event_text(json.loads(line))
            except ValueError:
                text = line.rstrip()
            if text:
                log(text)
        code = proc.wait()
    if code != 0 or not os.path.exists(result):
        with open(errlog, encoding="utf-8", errors="replace") as fh:
            tail = fh.read()[-1500:]
        raise FilmError(f"Transcrierea a eșuat (cod {code}).\n{tail}")
    with open(result, encoding="utf-8") as fh:
        data = json.load(fh)
    shutil.rmtree(tmp, ignore_errors=True)
    return data


# ---------------------------------------------------------------------------
# planul filmului
# ---------------------------------------------------------------------------

def spans_on_timeline(base: TimelinePlan, transcripts: Dict[str, dict]) -> List[Span]:
    """Frazele din fiecare fișier mutate pe axa timeline-ului mare (după unde stă fișierul în `build_plan`)."""
    out = []
    for it in speech_items(base):
        data = transcripts.get(it.media.path) or {}
        offset = it.record_sec - it.src_in_sec
        lo, hi = it.src_in_sec, it.src_in_sec + it.length_sec
        for seg in data.get("segments", []):
            a, b = max(float(seg[0]), lo), min(float(seg[1]), hi)
            if b - a > 0.2:
                out.append(Span(a + offset, b + offset, str(seg[2]), it.media.path))
    return sorted(out, key=lambda s: s.start)


def speech_blocks(spans: List[Span], options: FilmOptions) -> List[Tuple[float, float, List[Span]]]:
    blocks: List[Tuple[float, float, List[Span]]] = []
    for s in spans:
        if blocks and s.start - blocks[-1][1] <= options.merge_gap:
            a, b, lst = blocks[-1]
            blocks[-1] = (a, max(b, s.end), lst + [s])
        else:
            blocks.append((s.start, s.end, [s]))
    return [(a - options.pad, b + options.pad, lst) for a, b, lst in blocks if b - a >= options.min_block]


def _score(a: float, b: float, texts: List[Span], videos: List[PlacedClip]) -> float:
    words = sum(len(s.text.split()) for s in texts if s.end > a and s.start < b)
    low = " ".join(s.text.lower() for s in texts if s.end > a and s.start < b)
    hits = sum(1 for k in KEYWORDS if re.search(r"\b" + re.escape(k), low))
    starred = any(stars_of(v.media) and v.record_sec < b and v.record_sec + v.length_sec > a for v in videos)
    return words / max(1.0, b - a) + 1.5 * hits + (3.0 if starred else 0.0) + min(2.0, (b - a) / 30.0)


# ---------------------------------------------------------------------------
# biserica: momentele slujbei (ortodoxă / greco-catolică sau catolică), căutate în transcriere
# ---------------------------------------------------------------------------

CHURCH_RE = re.compile(r"biseric|cununi|slujb|ceremon|church|religi", re.I)
NOT_CHURCH_RE = re.compile(r"civil|primari|starea", re.I)
CEREMONIES = (("auto", "Automat (după transcriere)"), ("ortodoxa", "Ortodoxă / Greco-Catolică"), ("catolica", "Catolică"))
RITUAL_FILE = "ritualuri_cununie.json"


def _step(key, name, seconds, required, phrases, final=False):
    d = {"cheie": key, "nume": name, "secunde": seconds, "obligatoriu": required, "fraze": phrases}
    if final:
        d["final"] = True
    return d


# Fiecare pas: cuvintele rostite atunci (fără diacritice; căutarea iartă greșelile mici ale lui Whisper), câte secunde
# intră în film în jurul lor și dacă e obligatoriu. Ordinea din listă = ordinea slujbei = prioritatea celor opționale.
DEFAULT_RITUALS = {
    "versiune": 1,
    "ortodoxa": {
        "nume": "Cununie religioasă ortodoxă / greco-catolică",
        "semne": ["isaia dantuieste", "se cununa robul", "se cununa roaba", "se logodeste robul",
                  "gand bun si nesilit", "marit sa fii mire"],
        "pasi": [
            _step("inceput", "Începutul slujbei", 20, False,
                  ["binecuvantata este imparatia", "binecuvantat este dumnezeul nostru"]),
            _step("verighete", "Punerea verighetelor (Logodna)", 45, True,
                  ["se logodeste robul lui dumnezeu", "se logodeste roaba lui dumnezeu", "se logodeste robul",
                   "se logodeste roaba"]),
            _step("schimbarea_verighetelor", "Schimbarea verighetelor de nași", 30, False,
                  ["schimbati verighetele", "schimba verighetele", "schimbati inelele"]),
            _step("consimtamant", "Întrebarea de consimțământ", 30, True,
                  ["gand bun si nesilit", "gand bun si nesilita", "nesilit de nimeni", "nesilita de nimeni"]),
            _step("incununare", "Încununarea", 60, True,
                  ["se cununa robul lui dumnezeu", "se cununa roaba lui dumnezeu", "se cununa robul", "se cununa roaba",
                   "cu marire si cu cinste incununeaza", "cu slava si cu cinste incununeaza"]),
            _step("apostol", "Apostolul (Efeseni)", 20, False,
                  ["efeseni", "iubiti pe femeile voastre", "barbatilor iubiti"]),
            _step("evanghelie", "Evanghelia (Nunta din Cana)", 20, False,
                  ["nunta in cana galileii", "cana galileii"]),
            _step("pahar", "Paharul comun", 30, False,
                  ["paharul mantuirii", "paharul mintuirii", "pahar al mantuirii", "pahar de obste", "paharul de obste",
                   "acest pahar"]),
            _step("isaia", "Dansul lui Isaia", 60, True,
                  ["isaia dantuieste", "isaie dantuieste", "sfintilor mucenici"]),
            _step("ridicare", "Ridicarea cununiilor", 30, False,
                  ["marit sa fii mire", "marita sa fii mireasa", "ca avraam"]),
            _step("casa_de_piatra", "Sărutul Evangheliei, „Casă de piatră”", 20, False,
                  ["casa de piatra", "sarutati sfanta evanghelie", "sarutati crucea"]),
            _step("iesire", "Ieșirea din biserică (ultimele cadre)", 30, True, [], final=True),
        ],
    },
    "catolica": {
        "nume": "Cununie religioasă catolică",
        "semne": ["te iau pe tine", "ce dumnezeu a unit", "primeste acest inel", "la bine si la rau",
                  "de bunavoie si nesiliti", "fara nicio constrangere"],
        "pasi": [
            _step("inceput", "Intrarea și salutul", 20, False,
                  ["in numele tatalui", "harul domnului nostru"]),
            _step("lecturi", "Lecturile", 20, False, ["cuvantul domnului", "citire din", "lectura din"]),
            _step("evanghelie", "Evanghelia", 20, False, ["din sfanta evanghelie", "evanghelia dupa"]),
            _step("intentie", "Întrebările de intenție", 30, True,
                  ["ati venit aici fara nicio constrangere", "fara nicio constrangere", "de bunavoie si nesiliti",
                   "de buna voie si nesiliti"]),
            _step("juraminte", "Jurămintele", 60, True,
                  ["te iau pe tine", "iti promit ca iti voi fi credincios", "iti promit ca iti voi fi credincioasa",
                   "la bine si la rau", "in sanatate si in boala"]),
            _step("confirmare", "„Ce Dumnezeu a unit…”", 20, True,
                  ["ce dumnezeu a unit", "ceea ce dumnezeu a unit", "omul sa nu desparta"]),
            _step("verighete", "Binecuvântarea și punerea verighetelor", 45, True,
                  ["binecuvanteaza doamne aceste inele", "primeste acest inel", "semn al iubirii si fidelitatii"]),
            _step("binecuvantare", "Binecuvântarea nupțială", 30, False,
                  ["binecuvantarea nuptiala", "binecuvanteaza pe acesti miri"]),
            _step("final", "Rugăciunea și binecuvântarea finală", 20, False, ["tatal nostru", "mergeti in pace"]),
            _step("iesire", "Ieșirea din biserică (ultimele cadre)", 30, True, [], final=True),
        ],
    },
}


def norm_text(text: str) -> str:
    """Litere mici, fără diacritice și fără semne: „Se cunună” → „se cununa”."""
    t = unicodedata.normalize("NFKD", (text or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _merge_rituals(user: dict) -> dict:
    """Fișierul utilizatorului peste cel implicit: pașii lui rămân, frazele noi din program se adaugă."""
    out = json.loads(json.dumps(DEFAULT_RITUALS))
    for kind, data in (user or {}).items():
        if not isinstance(data, dict) or kind not in out and "pasi" not in data:
            continue
        base = out.setdefault(kind, {"nume": kind, "semne": [], "pasi": []})
        base["nume"] = data.get("nume", base.get("nume", kind))
        base["semne"] = list(dict.fromkeys(list(data.get("semne", [])) + list(base.get("semne", []))))
        known = {s["cheie"]: s for s in base["pasi"]}
        steps = []
        for s in data.get("pasi", []):
            if not isinstance(s, dict) or not s.get("cheie"):
                continue
            d = known.pop(s["cheie"], {})
            merged = {**d, **s}
            merged["fraze"] = list(dict.fromkeys(list(s.get("fraze", [])) + list(d.get("fraze", []))))
            steps.append(merged)
        base["pasi"] = steps + list(known.values())
    return out


def load_rituals(path: Optional[str] = None, log: Callable[[str], None] = lambda m: None) -> dict:
    """`ritualuri_cununie.json` din folderul de date al Variantei 08 (se creează la prima folosire; îl poți completa)."""
    path = path or roaming_dir(RITUAL_FILE)
    if not os.path.exists(path):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(DEFAULT_RITUALS, fh, ensure_ascii=False, indent=1)
        except OSError:
            pass
        return json.loads(json.dumps(DEFAULT_RITUALS))
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return _merge_rituals(json.load(fh))
    except (OSError, ValueError) as e:
        log(f"⚠ {RITUAL_FILE} nu se poate citi ({e}); folosesc lista din program.")
        return json.loads(json.dumps(DEFAULT_RITUALS))


def _windows(spans: List[Span]) -> List[Tuple[float, List[str], int, float]]:
    """Fiecare frază lipită de următoarea (o formulă poate cădea între două fraze), ca liste de cuvinte normalizate:
    (ora frazei, cuvintele, câte cuvinte are fraza ei, ora frazei următoare)."""
    words = [norm_text(s.text).split() for s in spans]
    out = []
    for i, s in enumerate(spans):
        nxt = i + 1 < len(spans)
        out.append((s.start, words[i] + (words[i + 1] if nxt else []), len(words[i]),
                    spans[i + 1].start if nxt else s.start))
    return out


# cuvinte care apar peste tot în slujbă: nu deosebesc un moment de altul
COMMON_WORDS = {"dumnezeu", "dumnezeul", "robul", "roaba", "lui", "nostru", "domnului", "doamne", "este", "sfanta",
                "sfantul", "pe", "si", "sa", "cu", "in", "de", "al", "a", "ca", "se", "fii", "acest", "aceste"}


def _word_ok(a: str, b: str) -> bool:
    if a == b:
        return True
    return len(b) >= 4 and len(a) >= 3 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def _find(words: List[str], phrase: str) -> int:
    """Unde începe fraza în cuvinte (-1 = nicăieri). Cuvânt cu cuvânt: primul și cel mai lung (cel care deosebește
    momentele) trebuie să se potrivească; fiecare poate avea o greșeală mică de Whisper („cununa” / „cunona”), iar la
    frazele de 4+ cuvinte unul poate lipsi, fi greșit sau în plus („robul dumnezeu”, „robul lui dumnezeu”)."""
    p = norm_text(phrase).split()
    if not p:
        return -1
    allow = 1 if len(p) >= 4 else 0
    key = max(range(len(p)), key=lambda j: (p[j] not in COMMON_WORDS, len(p[j])))  # cel care deosebește („cununa”)

    def rest(k: int, j: int, miss: int) -> bool:
        if j == len(p):
            return True
        if k < len(words) and _word_ok(words[k], p[j]) and rest(k + 1, j + 1, miss):
            return True
        if miss >= allow or j == key:
            return False
        return (rest(k, j + 1, miss + 1)                                   # un cuvânt lipsă
                or (k < len(words) and rest(k + 1, j + 1, miss + 1))       # un cuvânt greșit
                or (k < len(words) and rest(k + 1, j, miss + 1)))          # un cuvânt în plus

    for i in range(len(words)):
        if _word_ok(words[i], p[0]) and rest(i + 1, 1, 0):
            return i
    return -1


def _hit(words: List[str], phrase: str) -> bool:
    return _find(words, phrase) >= 0


def find_ritual(spans: List[Span], steps: List[dict]) -> Dict[str, List[float]]:
    """Pentru fiecare pas al slujbei: orele (pe axa timeline-ului mare) la care s-a rostit una din frazele lui. Din toate
    potrivirile rămân cele care respectă ORDINEA slujbei (verighetele înaintea încununării, Apostolul înaintea
    Evangheliei…): o formulă citată mai târziu într-o rugăciune („Cana Galileii”) nu mută momentul."""
    wins = _windows(spans)
    cands: List[Tuple[float, int]] = []
    hits: Dict[int, List[float]] = {}
    for k, st in enumerate(steps):
        if st.get("final"):
            continue
        times = set()
        for t, w, n_own, t_next in wins:
            for ph in st.get("fraze", []):
                pos = _find(w, ph)
                if pos >= 0:
                    times.add(t if pos < n_own else t_next)
                    break
        if times:
            hits[k] = sorted(times)
            cands += [(t, k) for t in times]
    cands.sort()
    # cel mai bun lanț crescător în timp și în ordinea pașilor (obligatoriile cântăresc dublu; la egalitate, mai devreme)
    best: List[Tuple[float, int]] = []
    for j, (t, k) in enumerate(cands):
        w = 2.0 if steps[k].get("obligatoriu") else 1.0
        score, prev = w, -1
        for i in range(j):
            ti, ki = cands[i]
            if ki < k and ti < t and best[i][0] + w > score + 1e-9:
                score, prev = best[i][0] + w, i
        best.append((score - t * 1e-7, prev))
    found: Dict[str, List[float]] = {}
    if best:
        j = max(range(len(best)), key=lambda i: best[i][0])
        chain = []
        while j >= 0:
            chain.append(cands[j])
            j = best[j][1]
        chain.reverse()
        for idx, (t, k) in enumerate(chain):
            end = chain[idx + 1][0] if idx + 1 < len(chain) else float("inf")
            found[steps[k]["cheie"]] = [x for x in hits[k] if t <= x < end]
    return found


def guess_ceremony(spans: List[Span], rituals: dict) -> Tuple[str, bool]:
    """Ortodoxă sau catolică, după formulele rostite. Întoarce (tipul, ghicit sigur)."""
    wins = _windows(spans)
    score = {}
    for kind in ("ortodoxa", "catolica"):
        signs = rituals.get(kind, {}).get("semne", [])
        score[kind] = sum(1 for _t, w, _n, _tn in wins if any(_hit(w, s) for s in signs))
    if score["catolica"] > score["ortodoxa"]:
        return "catolica", True
    return "ortodoxa", score["ortodoxa"] > 0


def _clock(sec: float) -> str:
    h, rem = divmod(int(sec), 3600)
    return f"{h:02d}:{rem // 60:02d}:{rem % 60:02d}"


def church_intervals(spans: List[Span], cover: List[Tuple[float, float]], budget: float, ceremony: str,
                     rituals: dict, blocks: List[Tuple[float, float, List[Span]]], videos: List[PlacedClip]):
    """Cele `budget` secunde ale bisericii: întâi momentele obligatorii ale slujbei, apoi celelalte în ordine, apoi
    cele mai importante blocuri vorbite. Întoarce (intervale, notițe)."""
    lo, hi = cover[0][0], cover[-1][1]
    here = [s for s in spans if lo - 60 <= s.start <= hi + 60]
    guessed = ceremony not in ("ortodoxa", "catolica")
    if guessed:
        ceremony, sure = guess_ceremony(here, rituals)
    info = rituals.get(ceremony) or DEFAULT_RITUALS[ceremony]
    steps = info.get("pasi", [])
    found = find_ritual(here, steps)
    title = info.get("nume", ceremony)
    notes = [f"Biserica: {budget / 60:.1f} min, {title}"
             + ((" (ghicită din transcriere)" if sure else " (nu am putut-o ghici: aleg ortodoxa)") if guessed
                else " (aleasă de tine)") + "."]
    wins: List[Tuple[int, bool, Tuple[float, float]]] = []
    for order, st in enumerate(steps):
        secs = float(st.get("secunde", 30))
        if st.get("final"):
            w = (max(lo, hi - secs), hi)
            notes.append(f"   ✔ {st['nume']} — ultimele {secs:.0f} s filmate în biserică")
        elif st["cheie"] in found:
            times = found[st["cheie"]]
            t0 = times[0]
            last = max(t for t in times if t <= t0 + 1.5 * secs)
            w = (t0 - 0.25 * secs, max(t0 + 0.75 * secs, min(last + 5.0, t0 + 1.5 * secs)))
            notes.append(f"   ✔ {st['nume']} — găsit la [{_clock(t0)}] (ora din transcriere)")
        else:
            notes.append(f"   ✘ {st['nume']} — negăsit" + (" (îl poți pune de mână cu 🟡 Cuprins)"
                                                            if st.get("obligatoriu") else ""))
            continue
        w2 = intersect([w], cover)
        if w2:
            wins.append((order, bool(st.get("obligatoriu")), w2))
    if not found:
        notes.append("   Niciun moment al slujbei găsit în transcriere: iau ultimele cadre și cele mai importante "
                     "bucăți vorbite.")
    chosen: List[Tuple[float, float]] = []
    for must in (True, False):
        for _o, req, w in wins:
            if req != must:
                continue
            extra = total(union(chosen + w)) - total(union(chosen))
            room = budget - total(union(chosen))
            if req or extra <= room + 1e-6:
                chosen += w
            elif room >= 8.0:                               # bucata opțională scurtată cât mai e loc
                a, b = w[0]
                chosen.append((a, min(b, a + room)))
    if total(union(chosen)) > budget + 1:
        notes.append(f"   ⚠ Momentele obligatorii ale slujbei au {total(union(chosen)) / 60:.1f} min, peste "
                     f"{budget / 60:.1f} min: intră toate.")
    cands = []
    for a, b, texts in blocks:
        for x, y in subtract(intersect([(a, b)], cover), union(chosen)):
            if y - x >= 1.0:
                cands.append((_score(x, y, texts, videos), x, y))
    for _s, x, y in sorted(cands, key=lambda c: -c[0]):
        room = budget - total(union(chosen))
        if room < 3.0:
            break
        if y - x <= room + 1e-6:
            chosen.append((x, y))
        elif room >= 8.0:                                   # un bloc lung: doar începutul lui, cât mai e loc
            chosen.append((x, x + room))
    return union(chosen), notes


# ---------------------------------------------------------------------------
# ce intră în film: o parte pentru fiecare moment
# ---------------------------------------------------------------------------

def _water_fill(need: float, caps: Dict[str, float], weights: Dict[str, float]) -> Dict[str, float]:
    """Împarte `need` proporțional cu `weights`, fără să treacă de `caps`; ce nu încape merge la ceilalți."""
    out = {k: 0.0 for k in caps}
    left, active = need, {k for k in caps if caps[k] > 1e-6 and weights.get(k, 0) > 0}
    while left > 1e-3 and active:
        w = sum(weights[k] for k in active)
        give = {k: left * weights[k] / w for k in active}
        left = 0.0
        for k in list(active):
            room = caps[k] - out[k]
            if give[k] >= room:
                out[k] = caps[k]
                left += give[k] - room
                active.discard(k)
            else:
                out[k] += give[k]
    return out


def _montage(clips: List[PlacedClip], avail: List[Tuple[float, float]], need: float, piece: float):
    """Montajul unui moment fără destulă vorbire: bucăți de ~`piece` s, întâi din clipurile cu stele (în jurul cadrului
    marcat), apoi răspândite pe tot momentul, ca să se vadă toată povestea."""
    parts, taken = [], []
    for v in sorted(clips, key=lambda v: v.record_sec):
        p = subtract(intersect([(v.record_sec, v.record_sec + v.length_sec)], avail), union(taken))
        p = [x for x in p if x[1] - x[0] >= 1.0]
        if p:
            parts.append((v, p))
            taken += p
    if not parts or need < 1.0:
        return []
    lens = [total(p) for _v, p in parts]
    base = [min(L, piece) for L in lens]
    order = sorted(range(len(parts)), key=lambda i: -stars_of(parts[i][0].media))
    starred = [i for i in order if stars_of(parts[i][0].media)]
    rest = [i for i in range(len(parts)) if i not in starred]
    if sum(base) >= need:
        pick, got = [], 0.0
        for i in starred:
            if got >= need:
                break
            pick.append(i)
            got += base[i]
        k = 0
        while got < need and k < len(rest):
            k += 1
            sel = sorted({rest[round(j * (len(rest) - 1) / max(1, k - 1))] for j in range(k)}) if k > 1 else \
                [rest[len(rest) // 2]]
            got = sum(base[i] for i in pick) + sum(base[i] for i in sel)
        alloc = {i: base[i] for i in pick}
        if k:
            alloc.update({i: base[i] for i in sel})
        over = sum(alloc.values()) - need
        if over > 0 and alloc:                             # ultima bucată scurtată, dar nu sub 2 s
            last = max(alloc, key=lambda i: (i not in starred, alloc[i]))
            alloc[last] = max(2.0, alloc[last] - over)
    else:
        caps = {i: lens[i] for i in range(len(parts))}
        alloc = {i: base[i] for i in range(len(parts))}
        extra = _water_fill(need - sum(base), {i: lens[i] - base[i] for i in caps}, {i: lens[i] - base[i] for i in caps})
        for i, e in extra.items():
            alloc[i] += e
    out = []
    for i, length in alloc.items():
        v, p = parts[i]
        a, b = max(p, key=lambda x: x[1] - x[0])
        at = getattr(v.media, "wow_at", None)
        center = v.record_sec + (at - v.src_in_sec) if stars_of(v.media) and at is not None else (a + b) / 2
        length = min(length, b - a)
        x = min(max(a, center - length / 2), b - length)
        out.append((x, x + length))
    return out


def is_church(name: str) -> bool:
    return bool(CHURCH_RE.search(name or "")) and not NOT_CHURCH_RE.search(name or "")


def choose_intervals(base: TimelinePlan, clusters: List[MomentCluster], spans: List[Span], options: FilmOptions,
                     log: Callable[[str], None] = lambda m: None):
    """Ce intră în film, pe axa timeline-ului mare: obligatoriu dansul / tortul… și 🟡 Cuprins (întregi), biserica din
    momentele slujbei (`church_seconds`), iar restul duratei împărțit pe celelalte momente după cât s-a filmat în ele
    (vorbirea lor întâi, apoi montajul din cele mai bune cadre). Întoarce (intervale păstrate, clipurile 🟡, notițe)."""
    videos = [it for it in base.items if it.kind == "video"]
    key_names = [c.name for c in clusters if not c.is_drone and KEY_MOMENT_RE.search(c.name)]
    key_spans = union([(v.record_sec, v.record_sec + v.length_sec) for v in videos if v.moment in key_names])
    yellow = [v for v in videos if getattr(v.media, "scene_role", "") == ROLE_BODY]
    required = union(key_spans + [(v.record_sec, v.record_sec + v.length_sec) for v in yellow])
    blocks = speech_blocks(spans, options)

    order: List[str] = []
    by_moment: Dict[str, List[PlacedClip]] = {}
    for v in sorted(videos, key=lambda v: v.record_sec):
        if v.moment not in by_moment:
            order.append(v.moment)
        by_moment.setdefault(v.moment, []).append(v)
    cover = {m: union([(v.record_sec, v.record_sec + v.length_sec) for v in by_moment[m]]) for m in order}
    avail = {m: subtract(cover[m], required) for m in order}

    notes = [f"Vorbire transcrisă (lavaliere + DJ): {len(spans)} fraze în {len(blocks)} blocuri.",
             f"Obligatorii: {len(key_names)} momente cheie" + (f" ({', '.join(key_names)})" if key_names else "")
             + f", {len(yellow)} clipuri 🟡 Cuprins întregi — {total(required) / 60:.1f} min."]

    church = [m for m in order if is_church(m) and m not in key_names]
    church_kept: List[Tuple[float, float]] = []
    if church:
        c_cover = union([x for m in church for x in avail[m]])
        budget = min(options.church_seconds, total(c_cover), options.target_seconds - total(required))
        if budget < 10.0:
            notes.append("Biserica nu mai încape: părțile obligatorii umplu deja durata cerută.")
        else:
            rituals = load_rituals(options.rituals_path, log)
            church_kept, c_notes = church_intervals(spans, c_cover, budget, options.ceremony, rituals, blocks, videos)
            notes += c_notes
    else:
        notes.append("Nu am găsit momentul bisericii după nume (biserică / cununie / slujbă / ceremonie): "
                     "toate momentele se împart la fel.")

    others = [m for m in order if m not in church and m not in key_names and total(avail[m]) >= 1.0]
    left = options.target_seconds - total(union(required + church_kept))
    filmed = {m: total(avail[m]) for m in others}
    share = options.montage_share
    alloc = _water_fill(max(0.0, left), {m: share * filmed[m] for m in others}, filmed)
    projected = total(union(required + church_kept)) + sum(alloc.values())
    if projected < options.fill_seconds - 1 and options.montage_share_max > share:
        notes.append(f"Cu {share:.0%} din fiecare moment filmul ieșea {projected / 60:.1f} min (sub "
                     f"{options.fill_seconds / 60:g}): iau până la {options.montage_share_max:.0%} din cadrele bune.")
        share = options.montage_share_max
        alloc = _water_fill(max(0.0, left), {m: share * filmed[m] for m in others}, filmed)

    kept_other: List[Tuple[float, float]] = []
    lines = []
    for m in others:
        need = alloc.get(m, 0.0)
        if need < 1.0:
            continue
        mine = union(kept_other + church_kept + required)
        own = subtract(avail[m], mine)
        speech, used = [], 0.0
        cands = []
        for a, b, texts in blocks:
            for x, y in intersect([(a, b)], own):
                if y - x >= options.min_block:
                    cands.append((_score(x, y, texts, videos), x, y))
        for _s, x, y in sorted(cands, key=lambda c: -c[0]):
            room = 0.5 * need - used
            if room < 3.0:
                break
            y = min(y, x + room)
            speech.append((x, y))
            used += y - x
        pieces = _montage(by_moment[m], subtract(own, union(speech)), need - used, options.piece_seconds)
        got = union(speech + pieces)
        kept_other += got
        lines.append(f"   {m}: {total(got) / 60:.1f} min" + (f" (vorbire {used / 60:.1f} min)" if used >= 1 else "")
                     + f" din {filmed[m] / 60:.1f} min filmate")
    if lines:
        notes.append(f"Celelalte momente (cel mult {share:.0%} din fiecare, după cât s-a filmat; vorbirea întâi, "
                     "apoi montaj din cadrele cu stele și din tot momentul):")
        notes += lines
    if total(required) > options.target_seconds:
        notes.append(f"⚠ Doar părțile obligatorii au {total(required) / 60:.1f} min, peste durata cerută "
                     f"({options.target_seconds / 60:g} min); intră oricum toate.")
    kept = union(required + church_kept + kept_other)
    for n in notes:
        log(n)
    return kept, yellow, notes


def _cuts(a: float, b: float, ends: List[float], options: FilmOptions) -> List[Tuple[float, float]]:
    """Împarte [a, b] în planuri de shot_min–shot_max, tăiate la capăt de frază când se poate."""
    shots, t = [], a
    while b - t > 1e-6:
        if b - t <= options.shot_max or b - t < options.shot_min + options.shot_shortest:
            shots.append((t, b))
            break
        good = [e for e in ends if t + options.shot_min <= e <= t + options.shot_max and b - e >= options.shot_shortest]
        cut = good[-1] if good else t + options.shot_max
        if b - cut < options.shot_shortest:
            cut = b
        shots.append((t, cut))
        t = cut
    return shots


def build_film_plan(base: TimelinePlan, clusters: List[MomentCluster], transcripts: Dict[str, dict],
                    options: FilmOptions, log: Callable[[str], None] = lambda m: None) -> TimelinePlan:
    """Planul timeline-ului `02_Film_Principal_30min` (pe V1, camerele alternând; sunetul extern continuu)."""
    spans = spans_on_timeline(base, transcripts)
    kept, yellow, notes = choose_intervals(base, clusters, spans, options, log)
    videos = sorted((it for it in base.items if it.kind == "video"), key=lambda it: (it.record_sec, it.track_index))
    cams = {(it.media.path, it.track_key): it for it in base.items
            if it.kind == "audio" and it.media.file_type == "Video" and it.track_key.startswith("Camera · ")}
    externals = [it for it in base.items if it.kind == "audio" and it.media.file_type == "Audio"]
    ext_keys = [k for k in base.audio_tracks if not k.startswith("Camera · ")]
    ends = sorted(s.end + options.pad for s in spans)
    colors = {m.name: m.color for m in base.moments}

    plan = TimelinePlan(markers=False)
    plan.video_tracks = [VIDEO_TRACK]
    plan.audio_tracks = [CAMERA_TRACK] + ext_keys
    a_idx = {k: i + 1 for i, k in enumerate(plan.audio_tracks)}

    def cut(it: PlacedClip, x: float, y: float, rec: float) -> Optional[PlacedClip]:
        xs, xe = max(x, it.record_sec), min(y, it.record_sec + it.length_sec)
        if xe - xs < 0.04:
            return None
        return replace(it, record_sec=rec + (xs - x), src_in_sec=it.src_in_sec + (xs - it.record_sec), length_sec=xe - xs)

    def place_video(it: PlacedClip, x: float, y: float, rec: float, info: str) -> None:
        vc = cut(it, x, y, rec)
        if vc is None:
            return
        plan.items.append(replace(vc, track_key=VIDEO_TRACK, track_index=1, sync_info=info, link_key=""))
        cam = cams.get((it.media.path, f"Camera · {it.track_key}"))
        if cam is not None:
            ac = cut(cam, x, y, rec)
            if ac is not None:
                plan.items.append(replace(ac, track_key=CAMERA_TRACK, track_index=a_idx[CAMERA_TRACK], link_key=""))

    cursor, prev_cam, switches = 0.0, None, 0
    pieces: List[Tuple[str, float, float]] = []
    for a, b in kept:
        locked = sorted((v for v in yellow if v.record_sec < b - 0.04 and v.record_sec + v.length_sec > a + 0.04),
                        key=lambda v: v.record_sec)
        t = a
        while t < b - 0.04:
            lock = next((v for v in locked if v.record_sec <= t + 1e-6 < v.record_sec + v.length_sec), None)
            if lock is not None:                                  # 🟡 Cuprins: clipul întreg, fără alternanță
                y = min(b, lock.record_sec + lock.length_sec)
                place_video(lock, t, y, cursor + (t - a), "🟡 Cuprins, întreg")
                pieces.append((lock.moment, cursor + (t - a), y - t))
                prev_cam, t = lock.track_key, y
                continue
            nxt = min([v.record_sec for v in locked if v.record_sec > t] + [b])
            for x, y in _cuts(t, nxt, ends, options):
                c = x
                while c < y - 0.04:
                    here = [v for v in videos if v.record_sec <= c + 1e-6 and v.record_sec + v.length_sec > c + 0.04]
                    if not here:
                        later = [v.record_sec for v in videos if c < v.record_sec < y]
                        if not later:
                            break
                        c = min(later)
                        continue
                    here.sort(key=lambda v: (v.track_key == prev_cam, -stars_of(v.media),
                                             -(v.record_sec + v.length_sec)))
                    v = here[0]
                    end = min(y, v.record_sec + v.length_sec)
                    if prev_cam is not None and v.track_key != prev_cam:
                        switches += 1
                    place_video(v, c, end, cursor + (c - a), f"cameră {v.track_key}")
                    pieces.append((v.moment, cursor + (c - a), end - c))
                    prev_cam, c = v.track_key, end
            t = nxt
        for au in externals:                                      # sunetul extern continuu, pe pistele lui
            ac = cut(au, a, b, cursor)
            if ac is not None:
                plan.items.append(replace(ac, track_index=a_idx[au.track_key], whole_start=None, link_key=""))
        cursor += b - a

    for name, start, length in pieces:                           # zonele pe momente, lipite când se continuă
        if plan.moments and plan.moments[-1].name == name and \
                abs(plan.moments[-1].record_sec + plan.moments[-1].length_sec - start) < 0.05:
            m = plan.moments[-1]
            plan.moments[-1] = replace(m, length_sec=m.length_sec + length)
        else:
            plan.moments.append(MomentSpan(name, start, length, colors.get(name, "Orange")))
    plan.items = _merge_contiguous(plan.items)
    plan.total_seconds = cursor
    n_v = sum(1 for it in plan.items if it.kind == "video")
    cams_used = sorted({v.track_key for v in videos})
    if len(cams_used) == 1:
        cam_text = (f"o singură cameră ({cams_used[0]}): nu are ce alterna, tăieturile cad între clipuri și la capăt "
                    "de frază")
    else:
        cam_text = f"{switches} schimbări de cameră"
    notes.append(f"Film principal: {cursor / 60:.1f} min din {len(kept)} bucăți, {n_v} planuri video, "
                 f"{cam_text}; pauzele și timpii morți dintre ele scoși.")
    if cursor < options.min_seconds - 1:
        notes.append(f"⚠ Filmul are doar {cursor / 60:.1f} min (ai cerut {options.min_seconds / 60:g}–"
                     f"{options.target_seconds / 60:g} min): nu s-a filmat destul în afara părților obligatorii.")
        plan.warnings.append(notes[-1])
    if not spans:
        plan.warnings.append("Nicio frază transcrisă: filmul are doar momentele obligatorii.")
    log(notes[-1])
    plan.notes = notes
    return plan


def _merge_contiguous(items: List[PlacedClip]) -> List[PlacedClip]:
    """Bucățile aceluiași fișier, pe aceeași pistă, care continuă exact una pe alta devin una (un plan lung al
    aceleiași camere nu e tăiat degeaba)."""
    out: List[PlacedClip] = []
    last: Dict[Tuple[str, int], int] = {}
    for it in sorted(items, key=lambda it: (it.record_sec, it.kind != "video")):
        key = (it.kind, it.track_index)
        k = last.get(key)
        if k is not None:
            p = out[k]
            if (p.media.path == it.media.path and abs(p.record_sec + p.length_sec - it.record_sec) < 1e-3
                    and abs(p.src_in_sec + p.length_sec - it.src_in_sec) < 1e-3):
                out[k] = replace(p, length_sec=p.length_sec + it.length_sec)
                continue
        last[key] = len(out)
        out.append(it)
    return out


def write_transcript(plan_notes: List[str], spans: List[Span], path: str) -> str:
    """Transcrierea pe ore, ca text local (vorbele clienților: rămâne doar pe PC)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = ["FILM PRINCIPAL — transcriere (doar local)", ""] + plan_notes + [""]
    for s in spans:
        h, rem = divmod(int(s.start), 3600)
        lines.append(f"[{h:02d}:{rem // 60:02d}:{rem % 60:02d}] {os.path.basename(s.source)}: {s.text}")
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return path
