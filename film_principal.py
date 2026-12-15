"""
Varianta 08 — „🎬 Generează Film Principal (30 min)”: timeline-ul `02_Film_Principal_30min` construit din vorbire.

1. Transcrierea (lavaliere + DJ; ambientalul nu) se face SEPARAT, prin Python 3.13 cu faster-whisper pe placa video
   (`transcriere_whisper.py`, proces copil; EXE-ul nu conține Whisper). Rezultatul stă în cache, doar local.
2. Fiecare frază primește ora ei pe axa timeline-ului mare (`build_plan`, sincronizarea existentă).
3. Se păstrează: blocurile vorbite (frazele lipite când pauza e sub 1,5 s, cu 0,3 s margine), OBLIGATORIU momentele cheie
   fără vorbire (după nume: dans, tort, artificii…) și clipurile 🟡 Cuprins (ÎNTREGI, netăiate). Pauzele și timpii morți
   dintre blocuri se scot. Dacă e prea mult, rămân blocurile vorbite cu scorul cel mai mare, până la durata cerută.
4. Camerele alternează (Cam A / Cam B…) la capăt de frază, planuri de ~4–10 s; sunetul extern merge continuu dedesubt.
Fără PyQt și fără faster-whisper aici: modulul intră în EXE și doar pornește procesul de transcriere.
"""
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Optional, Tuple

from media_organizer import MomentCluster, stars_of, ROLE_BODY, FFPROBE_BIN
from resolve_timeline import TimelinePlan, PlacedClip, MomentSpan, TimelineError, TimelineCancelled, FFMPEG_BIN
from app_paths import local_dir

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


def choose_intervals(base: TimelinePlan, clusters: List[MomentCluster], spans: List[Span], options: FilmOptions,
                     log: Callable[[str], None] = lambda m: None):
    """Ce intră în film, pe axa timeline-ului mare. Întoarce (intervale păstrate, clipurile 🟡, notițe)."""
    videos = [it for it in base.items if it.kind == "video"]
    cover = union([(v.record_sec, v.record_sec + v.length_sec) for v in videos])
    key_names = [c.name for c in clusters if not c.is_drone and KEY_MOMENT_RE.search(c.name)]
    key_spans = union([(v.record_sec, v.record_sec + v.length_sec) for v in videos if v.moment in key_names])
    yellow = [v for v in videos if getattr(v.media, "scene_role", "") == ROLE_BODY]
    required = union(key_spans + [(v.record_sec, v.record_sec + v.length_sec) for v in yellow])

    blocks = speech_blocks(spans, options)
    cands = []
    for a, b, texts in blocks:
        for x, y in subtract(intersect([(a, b)], cover), required):
            if y - x >= options.min_block:
                cands.append((_score(x, y, texts, videos), x, y))
    budget = options.target_seconds - total(required)
    chosen, used = [], 0.0
    for score, x, y in sorted(cands, key=lambda c: -c[0]):
        if used + (y - x) <= budget + 1e-6:
            chosen.append((x, y))
            used += y - x
    kept = union(required + chosen)
    speech_total = total(union([(x, y) for _s, x, y in cands]))
    notes = [f"Vorbire găsită: {len(spans)} fraze în {len(blocks)} blocuri, {speech_total / 60:.1f} min cu imagine; "
             f"intră {used / 60:.1f} min ({len(chosen)} din {len(cands)} blocuri, cele mai importante).",
             f"Obligatorii: {len(key_names)} momente cheie fără vorbire"
             + (f" ({', '.join(key_names)})" if key_names else "") + f", {len(yellow)} clipuri 🟡 Cuprins întregi — "
             f"{total(required) / 60:.1f} min."]
    if budget < 0:
        notes.append(f"⚠ Doar părțile obligatorii au {total(required) / 60:.1f} min, peste durata cerută "
                     f"({options.target_seconds / 60:g} min); intră oricum toate, fără blocuri vorbite.")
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
    notes.append(f"Film principal: {cursor / 60:.1f} min din {len(kept)} bucăți, {n_v} planuri video, "
                 f"{switches} schimbări de cameră; pauzele și timpii morți dintre ele scoși.")
    if cursor < options.min_seconds - 1:
        notes.append(f"⚠ Filmul are doar {cursor / 60:.1f} min (ai cerut {options.min_seconds / 60:g}–"
                     f"{options.target_seconds / 60:g} min): nu e destulă vorbire cu imagine.")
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
