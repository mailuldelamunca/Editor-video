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
5. v8.2.0: momentele fără vorbire (Pregătiri, First Look, ședința foto) se montează din analiza vizuală locală
   (`regie_vizuala.py`): mini-secvențe larg → mediu → detaliu, fără jump cut-uri, cel mult 4 detalii statice pe moment,
   racord pe acțiune; alternativele pe V2 / V3 dezactivate. Slow-Mo: cel mult 15 cadre în tot filmul. Fără Cross
   Dissolve și fără duble scoase.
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
from typing import Callable, Dict, List, Optional, Tuple, Set

from media_organizer import MomentCluster, stars_of, ROLE_BODY, FFPROBE_BIN
from resolve_timeline import TimelinePlan, PlacedClip, MomentSpan, TimelineError, TimelineCancelled, FFMPEG_BIN
import film_longform as longform
import reteta
from app_paths import local_dir, roaming_dir

SPEECH_CATEGORIES = ("Lavaliere", "Recorder_DJ")          # ambientalul nu se transcrie (cererea utilizatorului)
# momentele cheie fără vorbire, recunoscute după nume: intră obligatoriu, chiar dacă nimeni nu vorbește
KEY_MOMENT_RE = re.compile(r"dans|dance|vals|waltz|tort|cake|artific|firework|buchet|bouquet|jartier|garter", re.I)
DANCE_RE = re.compile(r"dans|dance|vals|waltz", re.I)
# petrecerea: primește o parte garantată din film (`restaurant_seconds`), dacă există atâta material
PARTY_RE = re.compile(r"restaurant|petrecere|recep|discurs|toast", re.I)
ATMOSPHERE_RE = re.compile(r"preg[aă]tiri|first.?look|[sș]edin[tțţ]", re.I)    # v8.8.0: momente cu muzica lor
# anunțurile de la petrecere: nimic filmat după ele nu apare înaintea lor (fără diacritice)
ANCHOR_RE = re.compile(r"dansul (nasilor|miresei|mirilor)|invit\w* (pe )?nasii|\btort|\bbuchet")
CHURCH_WINDOWS = (20.0, 60.0)             # reacții la biserică: ±20 s, apoi cel mult ±60 s în același sub-moment
PARTY_WINDOWS = (20.0,)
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
    # v8.1.0: regia (cererea utilizatorului)
    slowmo: bool = True                   # 50p / 100p fără vorbire → viteza = fps timeline / fps clip (50% / 25%)
    slowmo_share: float = 0.3             # cel mult ~30% din bucățile de montaj ale unui moment în Slow-Mo
    slowmo_max: int = 15                  # v8.2.0: cel mult atâtea cadre Slow-Mo în TOT filmul
    slow_moments: str = r"first.?look|sedint|foto|photo|dans|dance|vals|waltz"   # unde e voie (fără diacritice)
    timeline_fps: float = 25.0            # timeline-ul e 25p, orice ar fi filmat (cererea utilizatorului)
    dedupe: bool = False                  # v8.2.0: dublele NU se mai șterg (alege anti-jump-cut-ul)
    dup_threshold: float = 0.92           # cât de asemănătoare (miniaturi) ca să fie aceeași dublă
    dup_gap: float = 120.0                # dublele sunt la cel mult 2 min una de alta
    calm_min_shot: float = 3.5            # în momentele calme niciun cadru sub 3,5 s
    cut_on_action: bool = True            # la mai multe camere: tăietura pe vârful de mișcare
    action_window: float = 1.5            # ... căutat în ±1,5 s
    transition_frames: int = 0            # v8.2.0: fără Cross Dissolve (doar tăieturi curate)
    xfade_frames: int = 8                 # crossfade audio pe ambient / muzică
    motion_fps: float = 5.0               # analiza de mișcare: cadre pe secundă
    ai_scores: Optional[Dict[str, int]] = None        # scorul AI pe clip (cale normcase) — alege dubla păstrată
    ai_categories: Optional[Dict[str, str]] = None    # categoria AI pe clip („details”, „venue”… → Slow-Mo)
    # v8.2.0: regia vizuală (AI local pe cadre) în momentele fără vorbire
    visuals: Optional[Dict[str, object]] = None       # {cale: regie_vizuala.Visual}; None = fără regie vizuală
    max_props: int = 3                    # v8.7.0: cel mult 3 detalii / decoruri pe moment
    scene_max_shot: float = 6.0           # un cadru din montajul vizual: cel mult 6 s
    # v8.3.0: profilul de stil învățat din filmele de referință (antrenare_stil.apply_profile); None = ca până acum
    style_profile: Optional[dict] = None
    # v8.7.0 „Long Form Film”
    reactions: bool = True                # J-Cut / L-Cut și cadre de reacție peste vorbire
    equalize: bool = True                 # lavalierele / DJ-ul cu vorbire la −20 LUFS (AudioVolume)
    music: Tuple[str, ...] = ()           # muzica de fundal (una sau mai multe melodii); gol = fără
    duck_db: float = -24.0                # muzica sub vorbe
    course: bool = False                  # v8.9.0: stil „Regie Curs” (bifă, implicit fără)
    recipe: Optional[dict] = None         # v8.8.0: rețeta de secvențe Long Film (bifă, implicit fără)
    music_folder: str = ""                # v8.8.0: folderul cu muzica licențiată
    moment_music: Tuple[Tuple[str, str], ...] = ()   # (moment de atmosferă, melodie sau "*" = automat din folder)
    avoid: Tuple[str, ...] = ()           # clipuri scoase de tine din montajele corectate
    prefer: Tuple[str, ...] = ()          # clipuri urcate / adăugate de tine
    short_dances: bool = True             # momentele de dans montate scurt (stil Long Form)
    dance_seconds: float = 210.0          # cel mult atât pe fiecare moment de dans
    restaurant_seconds: float = 420.0     # partea petrecerii (7 min), limitată de materialul filmat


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


def _run_worker(python_cmd: List[str], script: str, job_data: dict, work_dir: str, event_text: Callable[[dict], Optional[str]],
                log: Callable[[str], None], cancelled: Callable[[], bool], what: str, fail: str) -> dict:
    """Pornește un proces Python 3.13 separat (`script job.json rezultat.json`), îi arată progresul (JSON pe stdout) și
    întoarce rezultatul. „Anulează” oprește procesul; ce s-a terminat rămâne în cache."""
    os.makedirs(work_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="job_", dir=work_dir)
    job, result, errlog = (os.path.join(tmp, n) for n in ("job.json", "rezultat.json", "erori.txt"))
    with open(job, "w", encoding="utf-8") as fh:
        json.dump(job_data, fh, ensure_ascii=False)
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
                raise TimelineCancelled(f"Anulat în timpul {what} (ce s-a terminat rămâne în cache).")
            try:
                line = lines.get(timeout=0.5)
            except queue.Empty:
                continue
            if line is None:
                finished = True
                continue
            try:
                text = event_text(json.loads(line))
            except ValueError:
                text = line.rstrip()
            if text:
                log(text)
        code = proc.wait()
    if code != 0 or not os.path.exists(result):
        with open(errlog, encoding="utf-8", errors="replace") as fh:
            tail = fh.read()[-1500:]
        raise FilmError(f"{fail} a eșuat (cod {code}).\n{tail}")
    with open(result, encoding="utf-8") as fh:
        data = json.load(fh)
    shutil.rmtree(tmp, ignore_errors=True)
    return data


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
    job = {"files": paths, "model": options.model, "language": options.language, "cache_dir": work_dir,
           "device": "cuda", "ffmpeg": FFMPEG_BIN, "ffprobe": FFPROBE_BIN}
    return _run_worker(python_cmd, script, job, work_dir, _event_text, log, cancelled, "transcrierii", "Transcrierea")


# --- v8.1.0: analiza de mișcare (OpenCV), tot separat, prin Python 3.13 ---

def motion_script() -> str:
    root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "analiza_miscare.py")


def check_motion(python_cmd: List[str], timeout: float = 60.0) -> Optional[str]:
    """Versiunea OpenCV din Python 3.13, sau None dacă lipsește (filmul se face și fără, doar fără regia pe mișcare)."""
    try:
        r = subprocess.run(python_cmd + ["-I", "-X", "utf8", "-c", "import cv2, numpy; print(cv2.__version__)"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env=_child_env(), creationflags=_no_window())
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def motion_candidates(base: TimelinePlan, clusters: List[MomentCluster], short_dances: bool = True) -> List[str]:
    """Clipurile de analizat: cele din montaj (nu dansul / tortul și nu 🟡, care intră întregi). Biserica doar la mai
    multe camere (acolo contează tăietura pe mișcare)."""
    videos = [it for it in base.items if it.kind == "video"]
    key = {c.name for c in clusters if not c.is_drone and KEY_MOMENT_RE.search(c.name)
           and not (short_dances and DANCE_RE.search(c.name))}
    multicam = len({v.track_key for v in videos}) > 1
    out = []
    for v in videos:
        if v.moment in key or getattr(v.media, "scene_role", "") == ROLE_BODY:
            continue
        if is_church(v.moment) and not multicam:
            continue
        out.append(v.media.path)
    return sorted(set(out))


def _motion_event_text(ev: dict) -> Optional[str]:
    kind = ev.get("event")
    if kind == "start":
        return (f"Analiza de mișcare (OpenCV, pe placa video): {ev.get('files')} clipuri noi"
                + (f", {ev.get('cached')} din cache" if ev.get("cached") else "") + " ...")
    if kind == "progress":
        return f"  mișcare: {ev.get('file')}/{ev.get('files')} clipuri ({ev.get('seconds')} s)"
    if kind == "error":
        return f"  ⚠ {ev.get('name', '')} {ev.get('text', '')}".rstrip()
    if kind == "done":
        return f"Analiza de mișcare gata: {ev.get('files')} clipuri" + (
            f", {ev.get('errors')} cu erori." if ev.get("errors") else ".")
    return None


def run_motion(paths: List[str], options: FilmOptions, log: Callable[[str], None] = lambda m: None,
               cancelled: Callable[[], bool] = lambda: False, python_cmd: Optional[List[str]] = None,
               script: Optional[str] = None, work_dir: Optional[str] = None) -> dict:
    """Analiza de mișcare în Python 3.13 (OpenCV). Întoarce {"files": {cale: {...}}, "errors": {...}}."""
    python_cmd = python_cmd or find_python()
    if not python_cmd:
        raise FilmError("Nu găsesc Python 3.13 (cu OpenCV).")
    script = script or motion_script()
    if not os.path.isfile(script):
        raise FilmError(f"Lipsește scriptul de analiză a mișcării: {script}")
    work_dir = work_dir or local_dir("miscare")
    job = {"files": paths, "cache_dir": work_dir, "ffmpeg": FFMPEG_BIN, "sample_fps": options.motion_fps}
    return _run_worker(python_cmd, script, job, work_dir, _motion_event_text, log, cancelled, "analizei de mișcare",
                       "Analiza de mișcare")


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


def church_barriers(spans: List[Span], cover: List[Tuple[float, float]], ceremony: str, rituals: dict) -> List[float]:
    """Hotarele sub-momentelor slujbei pe axa mare (începutul fiecărui pas găsit în transcriere și al ieșirii)."""
    lo, hi = cover[0][0], cover[-1][1]
    here = [s for s in spans if lo - 60 <= s.start <= hi + 60]
    if ceremony not in ("ortodoxa", "catolica"):
        ceremony, _sure = guess_ceremony(here, rituals)
    steps = (rituals.get(ceremony) or DEFAULT_RITUALS[ceremony]).get("pasi", [])
    found = find_ritual(here, steps)
    out = []
    for st in steps:
        secs = float(st.get("secunde", 30))
        if st.get("final"):
            out.append(max(lo, hi - secs))
        elif st["cheie"] in found:
            out.append(found[st["cheie"]][0] - 0.25 * secs)
    return sorted(out)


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


def is_church(name: str) -> bool:
    return bool(CHURCH_RE.search(name or "")) and not NOT_CHURCH_RE.search(name or "")


# ---------------------------------------------------------------------------
# v8.1.0 — regia: mișcarea din cadru (OpenCV, proces separat), duble, Slow-Mo, tăietura pe mișcare, direcția camerei
# ---------------------------------------------------------------------------

def _ascii(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", (text or "").lower()) if not unicodedata.combining(ch))


VISUAL_RE = re.compile(r"pregatir|getting.?ready|detali|first.?look|sedint|foto|photo", re.I)   # fără diacritice
# v8.2.0: Întâmpinarea / Restaurantul — regie vizuală doar dacă nu au vorbire (altfel vorbirea întâi, montajul vechi)
QUIET_RE = re.compile(r"intampin|welcome|restaurant|recept", re.I)
QUIET_TALK_MAX = 10.0                     # secunde de vorbire în moment peste care rămâne montajul cu vorbirea


def visual_candidate(moment: str) -> bool:
    """Momentele ale căror clipuri merită analiza vizuală (AI local) înainte de planul filmului."""
    a = _ascii(moment)
    return bool(VISUAL_RE.search(a) or QUIET_RE.search(a))
CALM_RE = re.compile(r"preg[aă]tir|detali|props|loca[tț]i|venue|detail|decor|getting.?ready", re.I)  # momente calme
PREP_RE = re.compile(r"preg[aă]tir|getting.?ready", re.I)               # aici se caută dublele
SLOW_CATS = ("details", "venue")                                        # categoriile AI bune de Slow-Mo
SLOW_TRACK = "Slow-Mo · sunet (dezactivat)"
AMBIENT_CATEGORIES = ("Recorder_Ambiental", "Recorder_DJ")              # crossfade-uri doar pe ambient / muzică


@dataclass
class Piece:
    """O bucată de montaj, pe axa timeline-ului mare (secunde de material); `speed` < 1 = Slow-Mo."""
    x: float
    y: float
    clip: PlacedClip
    speed: float = 1.0
    transition: bool = False      # se leagă de bucata dinainte printr-o mișcare de cameră în aceeași direcție


class Motion:
    """Mișcarea măsurată de `analiza_miscare.py` (pe fișier, la `sample_fps`), citită pe axa timeline-ului mare."""

    def __init__(self, data: Optional[Dict[str, dict]] = None):
        self.data = {os.path.normcase(k): v for k, v in (data or {}).items()}
        self._median: Dict[str, float] = {}

    def has(self, clip: PlacedClip) -> bool:
        return os.path.normcase(clip.media.path) in self.data

    def _d(self, clip: PlacedClip) -> Optional[dict]:
        return self.data.get(os.path.normcase(clip.media.path))

    def _idx(self, d: dict, clip: PlacedClip, t: float) -> int:
        f = clip.src_in_sec + (t - clip.record_sec)
        return max(0, min(len(d["motion"]) - 1, int(round(f * d.get("sample_fps", 5)))))

    def level(self, clip: PlacedClip, t0: float, t1: float) -> Optional[float]:
        """Mișcarea medie în [t0, t1], față de mișcarea obișnuită a clipului (1 = obișnuit, 3 = mult mai mult)."""
        d = self._d(clip)
        if not d or not d.get("motion"):
            return None
        key = os.path.normcase(clip.media.path)
        if key not in self._median:
            m = sorted(d["motion"])
            self._median[key] = max(1e-4, m[len(m) // 2])
        i, j = self._idx(d, clip, t0), self._idx(d, clip, t1)
        seg = d["motion"][i:max(i + 1, j + 1)]
        return (sum(seg) / len(seg)) / self._median[key]

    def pan(self, clip: PlacedClip, t0: float, t1: float) -> Tuple[float, float]:
        """Cât s-a deplasat imaginea în [t0, t1] (pixeli din 160; mediană pe 3 ca să nu prindă un salt izolat)."""
        d = self._d(clip)
        if not d or not d.get("dx"):
            return 0.0, 0.0
        i, j = self._idx(d, clip, t0), self._idx(d, clip, t1)

        def med(xs, k):
            w = sorted(xs[max(0, k - 1):k + 2])
            return w[len(w) // 2] if w else 0.0
        return (sum(med(d["dx"], k) for k in range(i + 1, j + 1)),
                sum(med(d["dy"], k) for k in range(i + 1, j + 1)))

    def thumbs(self, clip: PlacedClip) -> List[List[int]]:
        d = self._d(clip)
        return d.get("thumbs", []) if d else []


def pan_direction(dx: float, dy: float, minimum: float = 8.0) -> Optional[str]:
    """Direcția unei mișcări de cameră rapide („stanga” / „dreapta” / „sus” / „jos”) sau None dacă e mică."""
    if max(abs(dx), abs(dy)) < minimum:
        return None
    if abs(dx) >= abs(dy):
        return "dreapta" if dx < 0 else "stanga"       # imaginea fuge spre stânga = camera merge spre dreapta
    return "jos" if dy < 0 else "sus"


def _corr(a: List[int], b: List[int]) -> float:
    n = min(len(a), len(b))
    if n < 4:
        return 0.0
    ma, mb = sum(a[:n]) / n, sum(b[:n]) / n
    va = sum((x - ma) ** 2 for x in a[:n]) ** 0.5
    vb = sum((y - mb) ** 2 for y in b[:n]) ** 0.5
    if va < 1e-6 or vb < 1e-6:
        return 1.0 if abs(ma - mb) < 8 else 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(a[:n], b[:n])) / (va * vb)


def similarity(motion: Motion, a: PlacedClip, b: PlacedClip) -> float:
    """Cât de asemănătoare sunt două clipuri (fundal / compoziție): cea mai bună potrivire între miniaturile lor."""
    ta, tb = motion.thumbs(a), motion.thumbs(b)
    return max((_corr(x, y) for x in ta for y in tb), default=0.0)


def drop_duplicates(clips: List[PlacedClip], motion: Motion, options: FilmOptions) -> Tuple[List[PlacedClip], List[str]]:
    """Dublele: clipuri la rând (aceeași cameră, la cel mult `dup_gap` s unul de altul) cu aceeași compoziție. Rămâne
    unul pe grup: cel cu stele, apoi cel cu scorul AI cel mai mare, apoi ultimul. Întoarce (clipurile rămase, notițe)."""
    scores = options.ai_scores or {}
    score = lambda v: scores.get(os.path.normcase(v.media.path), 0)
    groups: List[List[PlacedClip]] = []
    for v in sorted(clips, key=lambda v: v.record_sec):
        g = groups[-1] if groups else None
        if (g and motion.has(v) and motion.has(g[-1]) and v.track_key == g[-1].track_key
                and v.record_sec - (g[-1].record_sec + g[-1].length_sec) <= options.dup_gap
                and similarity(motion, g[-1], v) >= options.dup_threshold):
            g.append(v)
        else:
            groups.append([v])
    keep, notes = [], []
    for g in groups:
        best = max(g, key=lambda v: (stars_of(v.media), score(v), v.record_sec))
        keep.append(best)
        if len(g) > 1:
            notes.append(f"{best.media.filename} (din {len(g)} duble: "
                         + ", ".join(v.media.filename for v in g) + ")")
    return keep, notes


def slow_speed(clip: PlacedClip, moment: str, spans_cover: List[Tuple[float, float]], options: FilmOptions) -> float:
    """Slow-Mo pentru un clip 50p / 100p fără vorbire, din momentele calme sau din categoriile AI „details / venue”:
    0,5 (50p → 25p) sau 0,25 (100p → 25p). 1 = viteză normală."""
    if not options.slowmo:
        return 1.0
    fps = getattr(clip.media, "fps", None) or 0.0
    if fps < 47:
        return 1.0
    speed = round(options.timeline_fps / fps, 4)          # 50p → 0,5; 60p → 0,4167; 100p → 0,25
    if not re.search(options.slow_moments, _ascii(moment), re.I):   # v8.2.0: doar First Look / ședința foto / dans
        return 1.0
    cat = (options.ai_categories or {}).get(os.path.normcase(clip.media.path), "")
    if not (CALM_RE.search(moment or "") or cat in SLOW_CATS):
        return 1.0
    if intersect([(clip.record_sec, clip.record_sec + clip.length_sec)], spans_cover):
        return 1.0                                       # are vorbire: rămâne la viteza reală
    return speed


def _slow_pick(clips: List[PlacedClip], moment: str, spans_cover: List[Tuple[float, float]], need: float,
               options: FilmOptions) -> set:
    """Care clipuri ale momentului pot fi Slow-Mo: cel mult `slowmo_share` din bucățile de montaj, întâi cele cu
    categoria AI „details / venue”, apoi cele cu stele și cu scorul AI cel mai mare (ca filmul să nu fie tot încetinit)."""
    cand = [v for v in clips if slow_speed(v, moment, spans_cover, options) < 1.0]
    if not cand:
        return set()
    cats, scores = options.ai_categories or {}, options.ai_scores or {}
    key = lambda v: (cats.get(os.path.normcase(v.media.path), "") in SLOW_CATS, stars_of(v.media),
                     scores.get(os.path.normcase(v.media.path), 0))
    n = max(1, int(round(options.slowmo_share * need / max(1.0, options.piece_seconds))))
    return {id(v) for v in sorted(cand, key=key, reverse=True)[:n]}


def _window(clip: PlacedClip, a: float, b: float, length: float, motion: Motion, prev_dir: Optional[str],
            target: float) -> Tuple[float, bool]:
    """Unde începe bucata de `length` s de material în [a, b]: începutul și sfârșitul în mișcare (nu pe cadre statice),
    aproape de `target` (cadrul marcat / mijlocul), iar dacă bucata dinainte se termină cu o panoramare, de preferință
    începând cu o panoramare în aceeași direcție. Întoarce (început, s-a legat direcția)."""
    lo, hi = a, max(a, b - length)
    if not motion.has(clip) or hi - lo < 0.2:
        return min(max(lo, target - length / 2), hi), False
    best, best_x, matched = None, lo, False
    edge = min(0.6, length / 3)
    steps = max(1, int((hi - lo) / 0.2))
    for k in range(steps + 1):
        x = lo + (hi - lo) * k / steps
        s0 = motion.level(clip, x, x + edge) or 0.0
        s1 = motion.level(clip, x + length - edge, x + length) or 0.0
        score = min(s0, s1) + 0.25 * (s0 + s1) - 0.6 * abs((x + length / 2) - target) / max(1.0, b - a)
        match = bool(prev_dir) and pan_direction(*motion.pan(clip, x, x + edge)) == prev_dir
        if match:
            score += 1.5
        if best is None or score > best:
            best, best_x, matched = score, x, match
    return best_x, matched


def _montage(clips: List[PlacedClip], avail: List[Tuple[float, float]], need: float, piece: float,
             min_piece: float = 2.0, speed_of: Callable[[PlacedClip], float] = lambda v: 1.0,
             motion: Optional[Motion] = None, prefer: frozenset = frozenset()) -> List[Piece]:
    """Montajul unui moment fără destulă vorbire: bucăți de ~`piece` s PE TIMELINE, întâi din clipurile cu stele (în
    jurul cadrului marcat), apoi răspândite pe tot momentul. Un clip Slow-Mo dă de 2× (4×) mai mult timp pe timeline
    din același material. Cu mișcarea măsurată: bucățile încep și se termină în mișcare și se leagă panoramările."""
    motion = motion or Motion()
    parts, taken = [], []
    for v in sorted(clips, key=lambda v: v.record_sec):
        p = subtract(intersect([(v.record_sec, v.record_sec + v.length_sec)], avail), union(taken))
        p = [x for x in p if x[1] - x[0] >= 0.5]
        sp = speed_of(v)
        if p and total(p) / sp >= min(min_piece, 1.0) and max(y - x for x, y in p) / sp >= min_piece - 1e-6:
            parts.append((v, p, sp))
            taken += p
    if not parts or need < 1.0:
        return []
    lens = [max(y - x for x, y in p) / sp for _v, p, sp in parts]          # pe timeline, în bucata cea mai lungă
    base = [min(L, piece) for L in lens]
    starred = sorted((i for i in range(len(parts)) if stars_of(parts[i][0].media)
                      or os.path.normcase(parts[i][0].media.path) in prefer),
                     key=lambda i: -stars_of(parts[i][0].media))
    rest = [i for i in range(len(parts)) if i not in starred]
    if sum(base) >= need:
        pick, got = [], 0.0
        for i in starred:
            if got >= need:
                break
            pick.append(i)
            got += base[i]
        sel: List[int] = []
        k = 0
        while got < need and k < len(rest):
            k += 1
            sel = sorted({rest[round(j * (len(rest) - 1) / max(1, k - 1))] for j in range(k)}) if k > 1 else \
                [rest[len(rest) // 2]]
            got = sum(base[i] for i in pick) + sum(base[i] for i in sel)
        alloc = {i: base[i] for i in pick + sel}
        over = sum(alloc.values()) - need
        if over > 0 and alloc:                             # ultima bucată scurtată, dar nu sub minimul cadrului
            last = max(alloc, key=lambda i: (i not in starred, alloc[i]))
            alloc[last] = max(min_piece, alloc[last] - over)
    else:
        alloc = {i: base[i] for i in range(len(parts))}
        room = {i: lens[i] - base[i] for i in range(len(parts))}
        for i, e in _water_fill(need - sum(base), room, room).items():
            alloc[i] += e
    out: List[Piece] = []
    prev_dir: Optional[str] = None
    for i in sorted(alloc, key=lambda i: parts[i][0].record_sec):
        v, p, sp = parts[i]
        a, b = max(p, key=lambda x: x[1] - x[0])
        at = getattr(v.media, "wow_at", None)
        target = v.record_sec + (at - v.src_in_sec) if stars_of(v.media) and at is not None else (a + b) / 2
        src_len = min(alloc[i] * sp, b - a)
        x, matched = _window(v, a, b, src_len, motion, prev_dir, target)
        out.append(Piece(x, x + src_len, v, sp, matched))
        edge = min(0.6, src_len / 3)
        prev_dir = pan_direction(*motion.pan(v, x + src_len - edge, x + src_len))
    return out


def action_cut(cut: float, lo: float, hi: float, level: Callable[[float], Optional[float]],
               window: float = 1.5) -> float:
    """Tăietura pe mișcare (la mai multe camere): în ±`window` s în jurul tăieturii, vârful de mișcare (o mână
    ridicată, o întoarcere, un pas). Rămâne pe loc dacă nu se mișcă nimic sau dacă nu e un vârf clar."""
    best_t, best_v, vals = cut, None, []
    t = max(lo, cut - window)
    while t <= min(hi, cut + window) + 1e-6:
        v = level(t)
        if v is not None:
            vals.append(v)
            if best_v is None or v > best_v:
                best_t, best_v = t, v
        t += 0.2
    if best_v is None or len(vals) < 3:
        return cut
    vals.sort()
    if best_v < 1.2 or best_v < 1.4 * vals[len(vals) // 2]:     # nemișcat sau fără vârf: tăietura rămâne
        return cut
    return best_t


def choose(base: TimelinePlan, clusters: List[MomentCluster], spans: List[Span], options: FilmOptions,
           log: Callable[[str], None] = lambda m: None, motion: Optional[Motion] = None) -> dict:
    """Ce intră în film, pe axa timeline-ului mare: obligatoriu dansul / tortul… și 🟡 Cuprins (întregi), biserica din
    momentele slujbei (`church_seconds`), iar restul duratei împărțit pe celelalte momente după cât s-a filmat în ele
    (vorbirea lor întâi, apoi montajul din cele mai bune cadre: fără duble, Slow-Mo, tăiat pe mișcare).
    Întoarce {"kept": intervale la viteză normală, "slow": bucățile Slow-Mo, "links": începuturile legate prin
    direcția camerei, "yellow", "notes"}."""
    motion = motion or Motion()
    videos = [it for it in base.items if it.kind == "video"]
    key_names = [c.name for c in clusters if not c.is_drone and KEY_MOMENT_RE.search(c.name)]
    # v8.7.0: dansurile mai lungi de `dance_seconds` nu mai intră întregi: planuri scurte peste sunetul din sală
    dance_names = [m for m in key_names if options.short_dances and DANCE_RE.search(m)
                   and total(union([(v.record_sec, v.record_sec + v.length_sec) for v in videos if v.moment == m]))
                   > options.dance_seconds]
    key_names = [m for m in key_names if m not in dance_names]
    key_spans = union([(v.record_sec, v.record_sec + v.length_sec) for v in videos if v.moment in key_names])
    yellow = [v for v in videos if getattr(v.media, "scene_role", "") == ROLE_BODY]
    required = union(key_spans + [(v.record_sec, v.record_sec + v.length_sec) for v in yellow])
    blocks = speech_blocks(spans, options)
    spans_cover = union([(s.start, s.end) for s in spans])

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

    externals = [it for it in base.items if it.kind == "audio" and it.media.file_type == "Audio"]
    dances = []                                         # (moment, planuri, început sunet, are sunet extern)
    avoid = {os.path.normcase(p) for p in options.avoid}
    prefer = frozenset(os.path.normcase(p) for p in options.prefer)
    for m in dance_names:
        clips = [v for v in by_moment[m] if os.path.normcase(v.media.path) not in avoid and v not in yellow]
        limit = options.dance_seconds
        if options.course:                       # Regie Curs: dansul redus la ~1/3 din ce s-a filmat
            limit = min(limit, max(90.0, total(cover[m]) / 3.0))
        shots = longform.dance_shots(clips, limit, motion, stars_of, prefer)
        if shots:
            length = sum(ln for _c, _x, ln in shots)
            start, has_ext = longform.dance_window(cover[m], externals, length)
            dances.append((m, shots, start, has_ext))
            notes.append(f"Dans scurt: {m} {length / 60:.1f} min din {total(cover[m]) / 60:.1f} min filmate, "
                         f"{len(shots)} planuri, sunet continuu din "
                         + ("sală / DJ." if has_ext else "cameră (nu există sunet de reportofon aici)."))
    dance_total = sum(ln for _m, shots, _s, _e in dances for _c, _x, ln in shots)
    church = [m for m in order if is_church(m) and m not in key_names and m not in dance_names]
    church_kept: List[Tuple[float, float]] = []
    barriers: List[float] = []
    if church:
        c_cover = union([x for m in church for x in avail[m]])
        budget = min(options.church_seconds, total(c_cover), options.target_seconds - total(required) - dance_total)
        if budget < 10.0:
            notes.append("Biserica nu mai încape: părțile obligatorii umplu deja durata cerută.")
        else:
            rituals = load_rituals(options.rituals_path, log)
            church_kept, c_notes = church_intervals(spans, c_cover, budget, options.ceremony, rituals, blocks, videos)
            notes += c_notes
            barriers = church_barriers(spans, c_cover, options.ceremony, rituals)
    else:
        notes.append("Nu am găsit momentul bisericii după nume (biserică / cununie / slujbă / ceremonie): "
                     "toate momentele se împart la fel.")

    others = [m for m in order if m not in church and m not in key_names and m not in dance_names
              and total(avail[m]) >= 1.0]
    # v8.7.0: cel mult `max_props` detalii pe moment; ce ai scos tu din montajul corectat nu se mai alege
    n_props = 0
    for m in others:
        clips = [v for v in by_moment[m] if os.path.normcase(v.media.path) not in avoid]
        clips, dropped = longform.limit_props(clips, options.visuals, options.max_props, stars_of, options.ai_scores)
        n_props += dropped
        if len(clips) != len(by_moment[m]):
            by_moment[m] = clips
            avail[m] = subtract(union([(v.record_sec, v.record_sec + v.length_sec) for v in clips]), required)
    others = [m for m in others if total(avail[m]) >= 1.0]
    anchors = sorted(s.start for s in spans if ANCHOR_RE.search(_ascii(s.text)))
    if anchors and any(PARTY_RE.search(m) for m in others):
        notes.append(f"Petrecere: {len(anchors)} anunțuri găsite în transcriere (dansuri, tort, buchet); niciun cadru "
                     "nu trece de ele.")
    if n_props:
        notes.append(f"Detalii / decoruri: cel mult {options.max_props} pe moment ({n_props} clipuri lăsate deoparte).")
    dup_notes: List[str] = []
    if options.dedupe and motion.data:
        for m in others:
            if PREP_RE.search(m):
                kept_clips, dn = drop_duplicates(by_moment[m], motion, options)
                if dn:
                    by_moment[m] = kept_clips
                    avail[m] = subtract(union([(v.record_sec, v.record_sec + v.length_sec) for v in kept_clips]),
                                        required)
                    dup_notes += [f"   {m}: {n}" for n in dn]
    left = options.target_seconds - total(union(required + church_kept)) - dance_total
    filmed = {m: total(avail[m]) for m in others}
    share = options.montage_share
    party = {m: min(options.restaurant_seconds, max(share, options.montage_share_max) * filmed[m])
             for m in others if PARTY_RE.search(m)}
    reserved = min(max(0.0, left), sum(party.values()))
    scale = reserved / sum(party.values()) if sum(party.values()) else 0.0
    party = {m: s * scale for m, s in party.items()}
    rest_names = [m for m in others if m not in party]

    def split(share_: float) -> Dict[str, float]:
        how = {m: filmed[m] for m in rest_names}
        if options.recipe:
            how = reteta.weights(options.recipe, rest_names, how)
        got = _water_fill(max(0.0, left - reserved), {m: share_ * filmed[m] for m in rest_names}, how)
        return {**got, **party}
    for m, s in party.items():
        notes.append(f"Petrecere: {m} primește {s / 60:.1f} min (din {filmed[m] / 60:.1f} min filmate).")
    alloc = split(share)
    projected = total(union(required + church_kept)) + dance_total + sum(alloc.values())
    if projected < options.fill_seconds - 1 and options.montage_share_max > share:
        notes.append(f"Cu {share:.0%} din fiecare moment filmul ieșea {projected / 60:.1f} min (sub "
                     f"{options.fill_seconds / 60:g}): iau până la {options.montage_share_max:.0%} din cadrele bune.")
        share = options.montage_share_max
        alloc = split(share)

    kept_other: List[Tuple[float, float]] = []
    slow: List[Piece] = []
    links: List[float] = []
    lines = []
    scenes = []                                         # v8.2.0: (poziția pe axa mare, ScenePlan)
    curves: Dict[str, object] = {}
    corrections: Dict[str, dict] = {}
    if options.visuals:
        import regie_vizuala as rv
        corrections = rv.load_corrections()
        for v in videos:
            curves[v.media.path] = rv.Curve.from_motion(motion._d(v))
    talk_cover = union([(a, b) for a, b, _t in blocks])
    for m in others:
        need = alloc.get(m, 0.0)
        if need < 1.0:
            continue
        visual_ok = bool(VISUAL_RE.search(_ascii(m)))
        if not visual_ok and QUIET_RE.search(_ascii(m)):
            talk = total(intersect(talk_cover, avail[m]))
            visual_ok = talk < QUIET_TALK_MAX
            if not visual_ok and options.visuals:
                notes.append(f"   {m}: are vorbire ({talk:.0f} s) — vorbirea întâi, montajul obișnuit (fără regie vizuală).")
        party_fill = False
        if options.visuals and visual_ok and any(v.media.path in options.visuals for v in by_moment[m]):
            req = required
            clips = [v for v in by_moment[m] if subtract([(v.record_sec, v.record_sec + v.length_sec)], req)]
            sc = rv.scene_plan(m, clips, options.visuals, curves, need, motion.thumbs, _corr, stars_of,
                               min_shot=options.calm_min_shot, max_shot=options.scene_max_shot,
                               corrections=corrections, max_props=options.max_props,
                               timeline_fps=options.timeline_fps, size_flow=_size_flow(options.recipe, m))
            if PARTY_RE.search(m):               # petrecerea rămâne în ordinea strictă a filmării
                sc.shots.sort(key=lambda sh: sh.clip.record_sec + sh.window.start - sh.clip.src_in_sec)
            on_tl = sum(sh.tl_len for sh in sc.shots)
            # petrecerea filmată mult: regia vizuală dă un cadru pe compoziție și nu umple bugetul → montaj pe bucăți
            party_fill = m in party and on_tl < 0.6 * need
        if not party_fill and options.visuals and visual_ok and any(v.media.path in options.visuals for v in by_moment[m]):
            scenes.append((min(v.record_sec for v in clips), sc))
            lines.append(f"   {m}: {on_tl / 60:.1f} min, regie vizuală: {len(sc.shots)} cadre, "
                         f"{len(sc.alternatives)} alternative pe V2+ din {filmed[m] / 60:.1f} min filmate")
            continue
        mine = union(kept_other + church_kept + required + [(p.x, p.y) for p in slow])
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
        calm = bool(CALM_RE.search(m))
        slow_ok = _slow_pick(by_moment[m], m, spans_cover, need - used, options)
        if len(slow) + len(slow_ok) > options.slowmo_max:                   # plafonul pe tot filmul
            slow_ok = set(list(slow_ok)[:max(0, options.slowmo_max - len(slow))])
        piece_len = options.piece_seconds
        pool = by_moment[m]
        if m in party:                              # clipurile lungi dau mai multe planuri scurte, nu unul lung
            piece_len = max(piece_len, 5.0)
            pool = longform.slices(pool, 2 * piece_len)
        pieces = _montage(pool, subtract(own, union(speech)), need - used, piece_len,
                          options.calm_min_shot if calm else 2.0,
                          lambda v, m=m: slow_speed(v, m, spans_cover, options) if id(v) in slow_ok else 1.0,
                          motion, prefer)
        normal = [(p.x, p.y) for p in pieces if p.speed == 1.0]
        slow += [p for p in pieces if p.speed != 1.0]
        links += [p.x for p in pieces if p.transition and p.speed == 1.0]
        kept_other += union(speech + normal)
        on_tl = used + sum((p.y - p.x) / p.speed for p in pieces)
        n_slow = sum(1 for p in pieces if p.speed != 1.0)
        lines.append(f"   {m}: {on_tl / 60:.1f} min" + (f" (vorbire {used / 60:.1f} min)" if used >= 1 else "")
                     + (f", {n_slow} Slow-Mo" if n_slow else "") + f" din {filmed[m] / 60:.1f} min filmate")
    if scenes:
        n_old = len(slow)
        n_sc = rv.apply_slowmo([sc for _x, sc in scenes], curves, stars_of,
                               max(0, options.slowmo_max - n_old) if options.slowmo else 0, options.timeline_fps,
                               options.calm_min_shot, options.scene_max_shot,
                               re.compile(options.slow_moments, re.I))
        for _x, sc in scenes:
            notes.append("   " + sc.notes[0])
        notes.append(f"Slow-Mo: {n_sc + n_old} cadre în tot filmul (cel mult {options.slowmo_max}; doar 50p+ în "
                     "First Look / ședința foto / dans, niciodată două la rând).")
    if lines:
        notes.append(f"Celelalte momente (cel mult {share:.0%} din fiecare, după cât s-a filmat; vorbirea întâi, "
                     "apoi montaj din cadrele cu stele și din tot momentul):")
        notes += lines
    if dup_notes:
        notes.append(f"Duble scoase (aceeași compoziție, la rând): rămâne cea cu stele / scorul AI cel mai bun / ultima:")
        notes += dup_notes
    if total(required) > options.target_seconds:
        notes.append(f"⚠ Doar părțile obligatorii au {total(required) / 60:.1f} min, peste durata cerută "
                     f"({options.target_seconds / 60:g} min); intră oricum toate.")
    slow_iv = union([(p.x, p.y) for p in slow])
    kept = subtract(union(required + church_kept + kept_other), slow_iv)
    for n in notes:
        log(n)
    return {"kept": kept, "slow": sorted(slow, key=lambda p: p.x), "links": links, "yellow": yellow, "notes": notes,
            "scenes": sorted(scenes, key=lambda s: s[0]), "dances": dances,
            "barriers": {"church": barriers, "party": anchors}}


def choose_intervals(base: TimelinePlan, clusters: List[MomentCluster], spans: List[Span], options: FilmOptions,
                     log: Callable[[str], None] = lambda m: None):
    """Ca `choose`, dar întoarce doar (toate intervalele păstrate — și cele Slow-Mo —, clipurile 🟡, notițe)."""
    ch = choose(base, clusters, spans, options, log)
    return union(ch["kept"] + [(p.x, p.y) for p in ch["slow"]]), ch["yellow"], ch["notes"]


def _cuts(a: float, b: float, ends: List[float], options: FilmOptions,
          adjust: Optional[Callable[[float, float, float], float]] = None) -> List[Tuple[float, float]]:
    """Împarte [a, b] în planuri de shot_min–shot_max, tăiate la capăt de frază când se poate; cu `adjust`
    (mai multe camere + mișcarea măsurată), tăietura se mută pe vârful de mișcare din jur."""
    shots, t = [], a
    while b - t > 1e-6:
        if b - t <= options.shot_max or b - t < options.shot_min + options.shot_shortest:
            shots.append((t, b))
            break
        good = [e for e in ends if t + options.shot_min <= e <= t + options.shot_max and b - e >= options.shot_shortest]
        cut = good[-1] if good else t + options.shot_max
        if adjust is not None:
            cut = adjust(cut, t + options.shot_shortest, min(b - options.shot_shortest,
                                                              t + options.shot_max + options.action_window))
        if b - cut < options.shot_shortest:
            cut = b
        shots.append((t, cut))
        t = cut
    return shots


def build_film_plan(base: TimelinePlan, clusters: List[MomentCluster], transcripts: Dict[str, dict],
                    options: FilmOptions, log: Callable[[str], None] = lambda m: None,
                    motion: Optional[Motion] = None) -> TimelinePlan:
    """Planul Filmului Principal. v8.7.0: cu planurile scurte din profil, dacă materialul nu ajunge la durata minimă,
    planurile se lungesc și biserica primește mai mult (fără cadre repetate), ca filmul să se apropie de 25–30 min."""
    plan = _build_film_plan(base, clusters, transcripts, options, log, motion)
    deficit = options.min_seconds - plan.total_seconds
    if not options.style_profile or deficit <= 60.0:
        return plan
    longer = replace(options, scene_max_shot=max(options.scene_max_shot, 6.0),
                     calm_min_shot=max(options.calm_min_shot, 3.0), piece_seconds=max(options.piece_seconds, 4.0),
                     montage_share_max=max(options.montage_share_max, 0.7),
                     church_seconds=max(options.church_seconds, min(12 * 60.0, options.church_seconds + deficit)))
    log(f"Cu planurile scurte din profil filmul are {plan.total_seconds / 60:.1f} min: refac cu planuri mai lungi și "
        "mai mult din biserică ...")
    second = _build_film_plan(base, clusters, transcripts, longer, log, motion)
    if second.total_seconds <= plan.total_seconds + 30.0:
        return plan
    second.notes.insert(0, f"Ritmul profilului dădea {plan.total_seconds / 60:.1f} min: am lungit planurile (până la "
                        f"{longer.scene_max_shot:.0f} s) și am dat bisericii {longer.church_seconds / 60:.0f} min.")
    return second


def _build_film_plan(base: TimelinePlan, clusters: List[MomentCluster], transcripts: Dict[str, dict],
                    options: FilmOptions, log: Callable[[str], None] = lambda m: None,
                    motion: Optional[Motion] = None) -> TimelinePlan:
    """Planul timeline-ului `02_Film_Principal_30min` (pe V1, camerele alternând; sunetul extern continuu; Slow-Mo cu
    sunetul camerei pe pista lui, dezactivat; tranziții scurte unde se leagă mișcările de cameră)."""
    motion = motion or Motion()
    spans = spans_on_timeline(base, transcripts)
    ch = choose(base, clusters, spans, options, log, motion)
    kept, yellow, notes, slow = ch["kept"], ch["yellow"], ch["notes"], ch["slow"]
    links = ch["links"]
    scenes = ch.get("scenes", [])
    videos = sorted((it for it in base.items if it.kind == "video"), key=lambda it: (it.record_sec, it.track_index))
    cams = {(it.media.path, it.track_key): it for it in base.items
            if it.kind == "audio" and it.media.file_type == "Video" and it.track_key.startswith("Camera · ")}
    externals = [it for it in base.items if it.kind == "audio" and it.media.file_type == "Audio"]
    ext_keys = [k for k in base.audio_tracks if not k.startswith("Camera · ")]
    ends = sorted(s.end + options.pad for s in spans)
    colors = {m.name: m.color for m in base.moments}
    multicam = len({v.track_key for v in videos}) > 1

    plan = TimelinePlan(markers=False)
    plan.video_tracks = [VIDEO_TRACK]
    scene_slow = any(sh.speed != 1.0 for _x, sc in scenes for sh in sc.shots)
    plan.audio_tracks = [CAMERA_TRACK] + ext_keys + ([SLOW_TRACK] if slow or scene_slow else [])
    a_idx = {k: i + 1 for i, k in enumerate(plan.audio_tracks)}

    def cut(it: PlacedClip, x: float, y: float, rec: float) -> Optional[PlacedClip]:
        xs, xe = max(x, it.record_sec), min(y, it.record_sec + it.length_sec)
        if xe - xs < 0.04:
            return None
        return replace(it, record_sec=rec + (xs - x), src_in_sec=it.src_in_sec + (xs - it.record_sec), length_sec=xe - xs)

    def place_video(it: PlacedClip, x: float, y: float, rec: float, info: str, transition: bool = False) -> None:
        vc = cut(it, x, y, rec)
        if vc is None:
            return
        plan.items.append(replace(vc, track_key=VIDEO_TRACK, track_index=1, sync_info=info, link_key="",
                                  transition_frames=options.transition_frames if transition else 0))
        cam = cams.get((it.media.path, f"Camera · {it.track_key}"))
        if cam is not None:
            ac = cut(cam, x, y, rec)
            if ac is not None:
                plan.items.append(replace(ac, track_key=CAMERA_TRACK, track_index=a_idx[CAMERA_TRACK], link_key=""))

    def level(t: float) -> Optional[float]:
        vals = [motion.level(v, t - 0.2, t + 0.2) for v in videos
                if v.record_sec <= t < v.record_sec + v.length_sec]
        vals = [x for x in vals if x is not None]
        return max(vals) if vals else None

    action_cuts = [0]

    def adjust(c: float, lo: float, hi: float) -> float:
        new = action_cut(c, lo, hi, level, options.action_window)
        if abs(new - c) > 0.05:
            action_cuts[0] += 1
        return new

    use_action = multicam and options.cut_on_action and bool(motion.data)
    segments = [("n", a, b, None) for a, b in kept] + [("s", p.x, p.y, p) for p in slow] \
        + [("v", x, x, sc) for x, sc in scenes] + [("d", d[2], d[2], d) for d in ch.get("dances", [])]
    segments.sort(key=lambda s: s[1])
    cursor, prev_cam, switches, n_links = 0.0, None, 0, 0
    pieces: List[Tuple[str, float, float]] = []
    n_alt = 0
    for kind, a, b, piece in segments:
        if kind == "v":                                            # v8.2.0: scena montată din analiza vizuală
            import regie_vizuala as rv
            tl = rv.scene_timeline(piece, base, options.xfade_frames, colors.get(piece.moment, "Orange"))
            for it in tl.items:
                if it.kind == "video":
                    if it.track_index >= 2:
                        n_alt += 1
                        while len(plan.video_tracks) < it.track_index:
                            plan.video_tracks.append(rv.ALT_TRACK.format(n=len(plan.video_tracks) + 1))
                    plan.items.append(replace(it, record_sec=it.record_sec + cursor))
                else:
                    plan.items.append(replace(it, record_sec=it.record_sec + cursor, track_index=a_idx[it.track_key]))
            pieces.append((piece.moment, cursor, tl.total_seconds))
            prev_cam = None
            cursor += tl.total_seconds
            continue
        if kind == "d":                                            # v8.7.0: dans scurt
            moment, shots, start, has_ext = piece
            t = cursor
            for v, x, ln in shots:
                vc = cut(v, x, x + ln, t)
                if vc is None:
                    continue
                plan.items.append(replace(vc, track_key=VIDEO_TRACK, track_index=1, sync_info="dans", link_key=""))
                t += vc.length_sec
            length = t - cursor
            bed = []
            if has_ext:                                            # sunetul din sală / DJ, continuu
                for au in externals:
                    ac = cut(au, start, start + length, cursor)
                    if ac is not None:
                        bed.append(replace(ac, track_index=a_idx[au.track_key], whole_start=None, link_key=""))
            else:                                                  # fără reportofon: sunetul camerei, dintr-un clip
                v = max((s[0] for s in shots), key=lambda c: c.length_sec)
                cam = cams.get((v.media.path, f"Camera · {v.track_key}"))
                if cam is not None:
                    ac = cut(cam, cam.record_sec, cam.record_sec + length, cursor)
                    if ac is not None:
                        bed.append(replace(ac, track_key=CAMERA_TRACK, track_index=a_idx[CAMERA_TRACK], link_key=""))
            plan.items += [replace(b, fade_out_frames=longform.DANCE_FADE)
                           if abs(b.record_sec + b.length_sec - t) < 0.1 else b for b in bed]
            pieces.append((moment, cursor, length))
            prev_cam = None
            cursor = t
            continue
        if kind == "s":                                            # Slow-Mo: viteza în Resolve, sunetul dezactivat
            v, sp = piece.clip, piece.speed
            length = (b - a) / sp
            src = v.src_in_sec + (a - v.record_sec)
            plan.items.append(replace(v, record_sec=cursor, src_in_sec=src, length_sec=length, track_key=VIDEO_TRACK,
                                      track_index=1, sync_info=f"Slow-Mo {sp:.0%}", link_key="", speed=sp,
                                      transition_frames=options.transition_frames if piece.transition else 0))
            cam = cams.get((v.media.path, f"Camera · {v.track_key}"))
            if cam is not None:
                plan.items.append(replace(cam, record_sec=cursor, src_in_sec=cam.src_in_sec + (a - cam.record_sec),
                                          length_sec=length, track_key=SLOW_TRACK, track_index=a_idx[SLOW_TRACK],
                                          link_key="", speed=sp, enabled=False))
            n_links += int(piece.transition)
            pieces.append((v.moment, cursor, length))
            prev_cam = v.track_key
            cursor += length
            continue
        locked = sorted((v for v in yellow if v.record_sec < b - 0.04 and v.record_sec + v.length_sec > a + 0.04),
                        key=lambda v: v.record_sec)
        link_here = any(abs(a - x) < 0.05 for x in links)
        n_links += int(link_here)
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
            for x, y in _cuts(t, nxt, ends, options, adjust if use_action else None):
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
                    place_video(v, c, end, cursor + (c - a), f"cameră {v.track_key}", link_here and c == a)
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
    n_xfade = _add_crossfades(plan.items, options.xfade_frames)
    plan.total_seconds = cursor
    if options.recipe:
        n_blocks = reteta.alternate_prep(plan, float(options.recipe.get("alternation", {}).get("block_seconds") or 0))
        notes.append("Rețeta Long Film aplicată: ponderile momentelor și tiparul de cadre"
                     + (f"; Mireasă ↔ Mire întrețesute în {n_blocks} blocuri." if n_blocks else "."))
        log(notes[-1])
    _long_form(plan, base, spans, options, notes, log, ch.get("barriers") or {})
    n_v = sum(1 for it in plan.items if it.kind == "video")
    cams_used = sorted({v.track_key for v in videos})
    if len(cams_used) == 1:
        cam_text = (f"o singură cameră ({cams_used[0]}): nu are ce alterna, tăieturile cad între clipuri și la capăt "
                    "de frază")
    else:
        cam_text = f"{switches} schimbări de cameră" + (f", {action_cuts[0]} mutate pe mișcare" if use_action else "")
    regie = []
    if slow:
        regie.append(f"{len(slow)} bucăți Slow-Mo (50p/100p → 25p, fără vorbire; sunetul lor pe „{SLOW_TRACK}”, "
                     "dezactivat)")
    if scenes:
        n_slow_sc = sum(1 for _x, sc in scenes for sh in sc.shots if sh.speed != 1.0)
        regie.append(f"{len(scenes)} momente montate din analiza vizuală ({sum(len(sc.shots) for _x, sc in scenes)} "
                     f"cadre, {n_slow_sc} Slow-Mo, {n_alt} alternative dezactivate pe V2+)")
    if n_links and options.transition_frames:
        regie.append(f"{n_links} legături de mișcare a camerei în aceeași direcție (Cross Dissolve "
                     f"{options.transition_frames} cadre)")
    if n_xfade:
        regie.append(f"{n_xfade} crossfade-uri audio de {options.xfade_frames} cadre pe ambient / muzică")
    if not motion.data:
        regie.append("fără analiza de mișcare (OpenCV): bucățile luate din mijlocul clipurilor, fără duble scoase")
    if regie:
        notes.append("Regie: " + "; ".join(regie) + ".")
        log(notes[-1])
    notes.append(f"Film principal: {cursor / 60:.1f} min din {len(segments)} bucăți, {n_v} planuri video, "
                 f"{cam_text}; pauzele și timpii morți dintre ele scoși.")
    if cursor < options.min_seconds - 1:
        notes.append(f"⚠ Filmul are doar {cursor / 60:.1f} min (ai cerut {options.min_seconds / 60:g}–"
                     f"{options.target_seconds / 60:g} min): atât material bun s-a găsit. Filmul nu se lungește cu "
                     "umplutură (cadre repetate sau slabe) doar ca să ajungă la durată.")
        plan.warnings.append(notes[-1])
    if not spans:
        plan.warnings.append("Nicio frază transcrisă: filmul are doar momentele obligatorii.")
    log(notes[-1])
    plan.notes = notes
    return plan


def _size_flow(recipe: Optional[dict], moment: str) -> Optional[dict]:
    key = reteta.moment_key(moment) if recipe else None
    return (recipe.get("shots") or {}).get(key) if key else None


def _near_rule(barriers: dict) -> Callable[[str], Optional[tuple]]:
    """v8.8.0: la biserică și petrecere reacțiile vin doar din vecinătate; în celelalte momente, ca înainte."""
    def rule(moment: str) -> Optional[tuple]:
        if is_church(moment):
            return CHURCH_WINDOWS, barriers.get("church", [])
        if PARTY_RE.search(moment):
            return PARTY_WINDOWS, barriers.get("party", [])
        return None
    return rule


def _long_form(plan: TimelinePlan, base: TimelinePlan, spans: List[Span], options: FilmOptions, notes: List[str],
               log: Callable[[str], None], barriers: Optional[dict] = None) -> None:
    """v8.7.0: reacții J / L, egalizarea vorbirii și muzica de fundal, pe planul gata montat."""
    speech = longform.film_speech(plan, base, spans)
    if options.reactions:
        got = longform.add_reactions(plan, base, speech, [(s.start, s.end) for s in spans], options.visuals,
                                     hold=max(4.0, min(7.0, options.shot_max)), rule=_near_rule(barriers or {}))
        if any(got.values()):
            notes.append(f"Reacții peste vorbire: {got['J-Cut']} J-Cut, {got['L-Cut']} L-Cut, {got['reacție']} în "
                         "interior (doar imaginea se schimbă; sunetul merge neîntrerupt).")
            log(notes[-1])
    hora: Set[str] = set()
    if options.course:                           # v8.9.0: hook, valuri, B-roll, spirală, final; muzica vine după
        import regie_curs
        hora = regie_curs.apply_film(plan, base, spans, speech, options.visuals or {}, stars_of,
                                     _near_rule(barriers or {}), notes, log)
        speech = longform.film_speech(plan, base, spans)
    if options.equalize and speech:
        speaking: set = set()                    # indicii se iau după reacții (ordinea bucăților s-a schimbat)
        longform.film_speech(plan, base, spans, speaking)
        done, missing, capped = longform.equalize_speech(plan, speaking, FFMPEG_BIN)
        if done:
            notes.append(f"Vorbire egalizată la −20 LUFS pe {done} bucăți de lavalieră / DJ"
                         + (f" ({capped} la plafonul de +20 dB)" if capped else "") + ".")
            log(notes[-1])
        if missing:
            plan.warnings.append(f"Vorbire: {missing} bucăți fără nivel măsurat; volumul lor a rămas neschimbat.")
    own: List[Tuple[float, float]] = []          # v8.8.0: momentele cu muzica lor (cea de fundal le ocolește)
    if options.moment_music:
        own = _moment_music(plan, options, speech, notes, log)
    if options.music:
        import muzica_beats
        songs = []
        for path in options.music:
            try:
                songs.append((path, float(muzica_beats.analyze(path)["duration"])))
            except Exception as e:
                plan.warnings.append(f"Muzica „{os.path.basename(path)}” nu se poate citi: {e}")
        quiet = [(m.record_sec, m.record_sec + m.length_sec) for m in plan.moments if KEY_MOMENT_RE.search(m.name)]
        quiet += own
        impacts: Sequence[float] = ()
        if options.course:
            quiet += regie_curs.plan_hora(plan, hora)                      # peste hore nu intră muzică din afară
            impacts = regie_curs.impact_times(plan, spans, base)
        n = longform.add_music(plan, songs, longform.music_segments(speech, quiet, plan.total_seconds, options.duck_db),
                               impacts)
        if n:
            notes.append(f"Muzică de fundal: {n} segmente, {options.duck_db:.0f} dB sub vorbe (pauze sub 3 s: rămâne "
                         "jos), oprită în dans / tort / artificii.")
            log(notes[-1])
    if options.course:
        moved = regie_curs.offset_music_cuts(plan, longform.MUSIC_TRACK, options.timeline_fps)
        low = regie_curs.duck_ambient(plan, longform.MUSIC_TRACK)
        notes.append(f"Regie curs — muzică: {moved} lipituri decalate cu {regie_curs.CUT_OFFSET_FRAMES} cadre după "
                     f"tăietura video; ambianța la {regie_curs.AMBIENT_DB:.0f} dB pe {low} bucăți.")
        log(notes[-1])


def _music_spans(moments, choices: Dict[str, str]) -> Tuple[Dict[str, Tuple[float, float]], Dict[str, str]]:
    """{moment: (început, sfârșit)} pentru momentele cu muzică. Momentele întrețesute de rețetă (același nume în mai
    multe blocuri) primesc o singură întindere comună, cu muzica primului dintre ele ales: fără fade la fiecare bloc."""
    ordered = sorted((m for m in moments), key=lambda m: m.record_sec)
    names = [m.name for m in ordered]
    woven = {n for n in names if names.count(n) > 1}
    runs: List[list] = []                                   # [nume, început, sfârșit] pentru blocurile întrețesute
    spans: Dict[str, Tuple[float, float]] = {}
    for m in ordered:
        a, b = m.record_sec, m.record_sec + m.length_sec
        if m.name not in woven:
            if m.name in choices:
                spans[m.name] = (a, b)
        elif runs and abs(runs[-1][2] - a) < 0.1:
            runs[-1][0].append(m.name)
            runs[-1][2] = b
        else:
            runs.append([[m.name], a, b])
    out = {n: c for n, c in choices.items() if n not in woven}
    for parts, a, b in runs:
        chosen = [n for n in dict.fromkeys(parts) if choices.get(n)]
        if chosen:
            label = " + ".join(dict.fromkeys(parts))
            spans[label] = (a, b)
            out[label] = choices[chosen[0]]
    return spans, out


def _moment_music(plan: TimelinePlan, options: FilmOptions, speech, notes: List[str],
                  log: Callable[[str], None]) -> List[Tuple[float, float]]:
    """v8.8.0: melodia fiecărui moment de atmosferă. Întoarce intervalele care au primit muzică."""
    import muzica_beats
    choices = dict(options.moment_music)
    spans, choices = _music_spans(plan.moments, choices)
    paths = longform.folder_songs(options.music_folder) if options.music_folder else []
    paths += [p for p in choices.values() if p != longform.AUTO and p not in paths]
    durations: Dict[str, float] = {}
    for path in paths:
        try:
            durations[path] = float(muzica_beats.analyze(path)["duration"])
        except Exception as e:
            plan.warnings.append(f"Muzica „{os.path.basename(path)}” nu se poate citi: {e}")
    picked, short = longform.pick_songs(choices, {m: b - a for m, (a, b) in spans.items()},
                                        list(durations.items()), durations)
    order = sorted(picked, key=lambda m: spans[m][0])
    if options.course:                           # chirurgia muzicii: melodia mai lungă decât momentul
        for m in order:
            need = spans[m][1] - spans[m][0]
            path, dur = picked[m][0]
            if dur > need + 1.0:
                picked[m] = [(path, dur, src, ln) for src, ln in
                             muzica_beats.surgery(muzica_beats.analyze(path), need)]
    longform.add_moment_music(plan, [(*spans[m], picked[m]) for m in order], speech, options.duck_db)
    for m in order:
        notes.append(f"Muzică {m}: " + ", ".join(dict.fromkeys(os.path.basename(e[0]) for e in picked[m])))
        log(notes[-1])
    if short:
        plan.warnings.append("Muzică lipsă sau prea puțină (fără repetiții) pentru: " + ", ".join(short))
    return [spans[m] for m in order]


def _add_crossfades(items: List[PlacedClip], frames: int) -> int:
    """Crossfade audio scurt la fiecare tăietură de pe pistele de ambient / muzică (unde o bucată începe exact unde
    s-a terminat alta), ca sunetul să nu sară brusc."""
    if not frames:
        return 0
    n = 0
    by_track: Dict[int, List[PlacedClip]] = {}
    for it in items:
        if it.kind == "audio" and it.enabled and getattr(it.media, "audio_category", "") in AMBIENT_CATEGORIES:
            by_track.setdefault(it.track_index, []).append(it)
    for lst in by_track.values():
        lst.sort(key=lambda it: it.record_sec)
        for prev, it in zip(lst, lst[1:]):
            if abs(prev.record_sec + prev.length_sec - it.record_sec) < 0.05:
                it.xfade_frames = frames
                n += 1
    return n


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
                    and abs(p.src_in_sec + p.length_sec - it.src_in_sec) < 1e-3
                    and p.speed == 1.0 and it.speed == 1.0 and p.enabled == it.enabled and not it.transition_frames):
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
