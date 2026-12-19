"""
Varianta 08 (v8.4.0) — Highlights pe muzică: rețeaua de tăieturi pe beat, Speech-urile peste muzică și ducking-ul.
Logică pură (fără PyQt, fără Resolve, fără OpenCV): intră în EXE.

- `build_cut_grid`: tăieturile cad pe beat-urile melodiei (cadru la 25p), cu durata planului în beat-uri după secțiunea
  melodiei (intro / build / drop / breakdown / outro); ultimul plan se termină odată cu melodia. Fără beat clar →
  durate în secunde pe energie / secțiuni.
- `speech_candidates` / `place_speeches`: fraze întregi din transcrieri (3–15 s), așezate la început de măsură, de
  preferat pe părțile liniștite ale melodiei.
- `duck_envelope`: cât se coboară muzica sub fiecare Speech (atac / ținere / revenire), ca date + `apply_duck` pentru
  semnal. Hotărâre nouă (2026-12-17): muzica SE coboară sub Speech; valoarea se poate pune pe 0 dB.
"""
import hashlib
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import muzica_beats as mb

FPS = 25.0
BURST_SHORT = 0.8         # plan „scurt” (s)
BURST_MAX = 3             # cel mult atâtea planuri scurte la rând (cu stilul învățat)
BURST_CALM = 1.2          # planul așezat de după rafală, fără muzică (s)
MIN_SHOT = 0.4            # niciun plan sub 0,4 s (10 cadre)

# durata planului în beat-uri pe secțiune (învățat din referințe în v8.4.0 prin profil["music"]["beats_by_label"])
DEFAULT_BEATS = {"intro": 4, "build": 2, "drop": 1, "breakdown": 2, "outro": 4}
# fără beat clar: durata planului în secunde pe secțiune
DEFAULT_SECONDS = {"intro": 3.0, "build": 2.0, "drop": 1.2, "breakdown": 2.2, "outro": 3.2}
QUIET_SCORE = {"breakdown": 1.0, "intro": 0.7, "outro": 0.6, "build": 0.3, "drop": 0.05}

SPEECH_WORDS = ("promit", "jur", "te iubesc", "iubesc", "noroc", "sănătate", "sanatate", "mulțumesc", "multumesc",
                "felicit", "dragi", "viața", "viata", "împreună", "impreuna", "familie", "mamă", "mama", "tată", "tata",
                "fericire", "dragoste")


def snap(t: float, fps: float = FPS) -> float:
    """Cel mai apropiat cadru al timeline-ului (la 25p)."""
    return round(t * fps) / fps


def section_at(sections: List[dict], t: float) -> dict:
    for s in sections:
        if s["start"] <= t < s["end"]:
            return s
    return sections[-1]


def _label_beats(label: str, p: float, table: Dict[str, int]) -> int:
    """Câte beat-uri are un plan în secțiunea `label`, la poziția relativă `p` (0–1) în secțiune. Build-up: se accelerează."""
    if label == "build":
        base = table.get("build", 2)
        return 4 if p < 0.34 and base >= 2 else 2 if p < 0.67 else 1
    return table.get(label, 2)


def build_cut_grid(analysis: dict, avail: Sequence[float], total: Optional[float] = None, fps: float = FPS,
                   beats_by_label: Optional[Dict[str, int]] = None, seconds_by_label: Optional[Dict[str, float]] = None,
                   min_shot: float = MIN_SHOT, shot_range: Optional[Tuple[float, float]] = None) -> dict:
    """Pentru clipurile în ordine (cu `avail[i]` = cât se poate lua din clipul i), planurile pe beat.
    Întoarce {"cuts": [{"clip": i, "start": s, "length": l, "beats": k, "section": label, "on_beat": bool}], "skipped": [i],
    "end": secunde, "mode": "beat"|"seconds"}. Toate începuturile / lungimile sunt pe cadre."""
    end = snap(min(total, analysis["duration"]) if total else analysis["duration"], fps)
    secs = analysis["sections"]
    table = {**DEFAULT_BEATS, **(beats_by_label or {})}
    sec_table = {**DEFAULT_SECONDS, **(seconds_by_label or {})}
    use_beats = mb.beat_confident(analysis)
    cuts, skipped = [], []
    clip = 0
    n = len(avail)
    bt = analysis["beats"]
    downs = set(round(d, 3) for d in analysis["downbeats"])
    if shot_range:                                     # stil învățat: și fără beat clar, duratele stau în intervalul lui
        sec_table = {k: min(shot_range[1], max(shot_range[0], v)) for k, v in sec_table.items()}
    pos = 0.0
    short_run = 0                                      # câte planuri sub BURST_SHORT s-au legat (doar cu stil învățat)
    bi = 0                                             # indicele beat-ului curent (primul beat ≥ pos)

    def end_of(sec: dict) -> float:
        return sec["end"]

    while clip < n and pos < end - 1e-6:
        calm = bool(shot_range) and short_run >= BURST_MAX
        sec = section_at(secs, pos)
        p = (pos - sec["start"]) / max(1e-6, sec["end"] - sec["start"])
        if use_beats:
            while bi < len(bt) and bt[bi] < pos - 1e-3:
                bi += 1
            spb = 60.0 / analysis["bpm"]
            k = _label_beats(sec["label"], p, table)
            while k * spb < min_shot:
                k *= 2
            if shot_range:                             # ritmul învățat: k beat-uri cât mai aproape de intervalul lui
                while k * spb < shot_range[0] * 0.8:
                    k *= 2
                while k > 1 and k * spb > shot_range[1] * 1.15:
                    k //= 2
            # primul plan pornește de la 0 și se leagă de primul beat: cere cel puțin un beat întreg
            first_boundary = bi
            if pos == 0.0 and bt and bt[0] > 1e-3:
                first_boundary = 0                       # intro scurt (înainte de primul beat) cade în primul plan
            idx = first_boundary
            # alinierea: planurile lungi (≥ 4 beat-uri) se termină la început de măsură
            def target_index(kk: int) -> int:
                j = idx + kk
                if kk >= 4:
                    while j < len(bt) and round(bt[j], 3) not in downs and j - idx < kk + 3:
                        j += 1
                return j
            while True:
                j = target_index(k)
                if j >= len(bt):
                    cut_end = end
                else:
                    cut_end = min(end, snap(bt[j], fps))
                length = cut_end - pos
                if length <= avail[clip] + 1e-6 or k == 1:
                    break
                k //= 2 if k > 1 else 1
            if calm:                                    # după 3 planuri scurte: unul așezat, până la schimbarea de măsură
                fits = [m for m in range(idx + 1, len(bt)) if BURST_SHORT - 1e-6 <= snap(bt[m], fps) - pos <= min(avail[clip], 3.5) + 1e-6]
                on_bar = [m for m in fits if round(bt[m], 3) in downs]
                if on_bar or fits:
                    j = (on_bar or fits[-1:])[0]
                    cut_end = min(end, snap(bt[j], fps))
                    length, k = cut_end - pos, j - idx + 1
                elif end - pos > BURST_SHORT:
                    skipped.append(clip)                # clipul e prea scurt pentru planul așezat: luăm următorul
                    clip += 1
                    continue
            if length > avail[clip] + 1e-6:
                skipped.append(clip)                    # nici un beat nu încape în clip: clipul nu se folosește
                clip += 1
                continue
            on_beat = j < len(bt)
            # dacă restul melodiei e mai mic decât un plan scurt, ultimul plan se lungește până la sfârșit (dacă încape)
            if end - cut_end < min_shot and cut_end < end and end - pos <= avail[clip] + 1e-6:
                cut_end, on_beat = end, False
                length = cut_end - pos
            short_run = short_run + 1 if length < BURST_SHORT - 1e-6 else 0
            cuts.append({"clip": clip, "start": round(pos, 4), "length": round(length, 4), "beats": k,
                         "section": sec["label"], "on_beat": on_beat})
            pos = cut_end
            bi = j
        else:
            dur = sec_table.get(sec["label"], 2.0)
            if calm:
                dur = max(dur, BURST_CALM)
            cut_end = min(end, snap(pos + dur, fps))
            length = cut_end - pos
            if length > avail[clip] + 1e-6:
                length = snap(avail[clip], fps) if avail[clip] >= min_shot else 0.0
                cut_end = pos + length
            if length <= 0:
                skipped.append(clip)
                clip += 1
                continue
            if end - cut_end < min_shot and end - pos <= avail[clip] + 1e-6:
                cut_end = end
                length = cut_end - pos
            short_run = short_run + 1 if length < BURST_SHORT - 1e-6 else 0
            cuts.append({"clip": clip, "start": round(pos, 4), "length": round(length, 4), "beats": 0,
                         "section": sec["label"], "on_beat": False})
            pos = cut_end
        clip += 1
    return {"cuts": cuts, "skipped": skipped, "end": end, "mode": "beat" if use_beats else "seconds",
            "reached_end": pos >= end - 1e-6}


def calm_bursts(plan, fps: float = FPS):
    """Fără muzică (stil învățat): după BURST_MAX planuri scurte la rând, următorul primește ≥ BURST_CALM secunde (cât
    permite sursa); dacă sursa nu ajunge nici la BURST_SHORT, planul se scoate. Planurile de după se mută în consecință;
    clipurile care merg deodată (aceeași poziție: camere paralele, sunetul camerei) se schimbă împreună."""
    from dataclasses import replace
    starts = sorted({round(it.record_sec, 3) for it in plan.items if it.kind == "video"})
    if not starts:
        return plan
    out, moves, cursor, run, used = [], [], starts[0], 0, set()
    for s in starts:
        group = [it for it in plan.items if abs(it.record_sec - s) < 2e-3]
        used.update(id(it) for it in group)
        vids = [it for it in group if it.kind == "video"]
        old = max(it.length_sec for it in vids)
        new = old
        if run >= BURST_MAX and old < BURST_SHORT:
            room = min(it.media.duration or 0.0 for it in vids)      # intrarea în sursă se poate muta mai devreme
            new = snap(min(BURST_CALM, room), fps)
            if new < BURST_SHORT - 1e-6:
                moves.append((s, cursor, old, 0.0))
                continue
        for it in group:
            ln = new if abs(it.length_sec - old) < 2e-3 else it.length_sec
            src = it.src_in_sec
            if ln > it.length_sec and it.media.duration:
                src = max(0.0, min(src, it.media.duration - ln))
            out.append(replace(it, record_sec=cursor, length_sec=ln, src_in_sec=src))
        moves.append((s, cursor, old, new))
        run = run + 1 if new < BURST_SHORT - 1e-6 else 0
        cursor += new

    def at(t: float) -> float:                  # poziția veche -> cea nouă (pentru momente)
        res = t
        for old_s, new_s, old_len, new_len in moves:
            if t >= old_s - 2e-3:
                res = new_s + min(max(0.0, t - old_s), new_len) + max(0.0, t - old_s - old_len)
        return res

    out += [replace(it, record_sec=at(it.record_sec)) for it in plan.items if id(it) not in used]
    plan.moments = [replace(m, record_sec=at(m.record_sec), length_sec=at(m.record_sec + m.length_sec) - at(m.record_sec))
                    for m in plan.moments]
    plan.items = sorted(out, key=lambda it: (it.record_sec, it.kind != "video"))
    plan.total_seconds = max((it.record_sec + it.length_sec for it in plan.items), default=0.0)
    return plan


# ---------------------------------------------------------------------------
# Speech-urile
# ---------------------------------------------------------------------------

@dataclass
class Phrase:
    start: float          # secunde în fișierul sursă / pe axa transcrierii
    end: float
    text: str
    source: str = ""
    score: float = 0.0

    @property
    def length(self) -> float:
        return self.end - self.start


def _plain(text: str) -> str:
    """Litere mici, fără diacritice (Whisper le pune inconsecvent)."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


# fără diacritice; potrivire la început de cuvânt
VOW_WORDS = ("promit", r"jur\b", "iti jur", r"te iubesc", r"va iubesc", r"da,? vreau", "spun da", "zis da", "casa de piatra",
             r"noroc", "felicit", "la multi ani", r"va urez", r"va uram", "toast", "ciocnim", "miri", r"nasii", "de cand te")
LITURGY_WORDS = (r"amin\b", "aleluia", "evanghel", r"(robul|roaba|robii|robilor|roabei|robului)\b", "domnului sa ne rugam",
                 "doamne miluieste", r"sfant", r"sfint", "altar", r"tatalui si", r"(si )?fiului si", "vecii vecilor",
                 r"binecuvint", r"binecuvant", "mantui", r"cunun[ae] ", "insotire", "un trup", r"pre\b", "stapane",
                 "dumnezeul nostru", "ne rugam", "iisus", "hristos", r"ceres[ct]", "parintele (nostru|cel)", r"slava\b", "slujeau", "slujau", "nunta lor", "patul lor",
                 "indurator", r"va lasa (omul|barbatul)", "imparati")


def speech_candidates(spans, min_len: float = 3.0, max_len: float = 15.0, merge_gap: float = 0.6,
                      keywords: Sequence[str] = SPEECH_WORDS) -> List[Phrase]:
    # (scorul e pentru Highlights: jurăminte / discursuri sus, formulele de slujbă jos)
    """Fraze întregi din segmentele transcrierii (obiecte cu .start / .end / .text / .source): segmentele apropiate se
    lipesc până la `max_len`; o frază începe și se termină la graniță de segment (nu în mijlocul unui cuvânt). Scorul:
    lungime potrivită (6–10 s), ritm de vorbire firesc, cuvinte-cheie."""
    phrases: List[Phrase] = []
    cur: Optional[Phrase] = None
    for s in sorted(spans, key=lambda x: (getattr(x, "source", ""), x.start)):
        if cur and s.source == cur.source and s.start - cur.end <= merge_gap and s.end - cur.start <= max_len:
            cur.end, cur.text = s.end, (cur.text + " " + s.text).strip()
        else:
            if cur:
                phrases.append(cur)
            cur = Phrase(s.start, s.end, str(s.text).strip(), getattr(s, "source", ""))
    if cur:
        phrases.append(cur)
    out = []
    for p in phrases:
        if p.length < min_len or p.length > max_len:
            continue
        words = len(p.text.split())
        rate = words / p.length
        low = p.text.lower()
        hits = sum(1 for k in keywords if re.search(r"\b" + re.escape(k), low))
        plain = _plain(p.text)
        vows = sum(1 for k in VOW_WORDS if re.search(r"\b" + k, plain))
        liturgy = sum(1 for k in LITURGY_WORDS if re.search(r"\b" + k, plain))
        if liturgy:
            hits = 0                                        # „tată”, „mamă”, „viață” din slujbă nu contează
        len_score = 1.0 - min(1.0, abs(p.length - 8.0) / 8.0)
        rate_score = 1.0 if 1.5 <= rate <= 4.0 else 0.3
        ends = 0.5 if re.search(r"[.!?…]$", p.text) else 0.0
        p.score = round(len_score + rate_score + 0.8 * hits + 2.0 * vows + ends - (4.0 + liturgy if liturgy else 0.0), 3)
        out.append(p)
    return sorted(out, key=lambda p: -p.score)


@dataclass
class Seg:
    start: float
    end: float
    text: str
    source: str


def _whisper_key(path: str, model: str, language: str) -> str:
    """Aceeași cheie ca în transcriere_whisper.cache_key (cache-ul se citește fără Whisper, fără placa video)."""
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}|{model}|{language}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def backfill_paths(cache_dir: str, candidates: Sequence[str], model: str = "large-v3", language: str = "ro") -> int:
    """Transcrierile din cache făcute înainte de v8.4.0 nu știu al cui e fișierul. Pentru fiecare fișier candidat (din
    scanare / Media Pool / folderul proiectului) cu transcriere în cache, scrie `path` în JSON. Întoarce câte s-au completat."""
    n = 0
    for p in candidates:
        try:
            f = os.path.join(cache_dir, _whisper_key(p, model, language) + ".json")
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if data.get("path") != p:
            data["path"] = p
            tmp = f + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False)
            os.replace(tmp, f)
            n += 1
    return n


def orphan_count(cache_dir: str) -> int:
    """Câte transcrieri din cache nu au (încă) fișierul asociat."""
    n = 0
    try:
        for name in os.listdir(cache_dir):
            if name.endswith(".json"):
                try:
                    with open(os.path.join(cache_dir, name), encoding="utf-8") as fh:
                        n += 0 if json.load(fh).get("path") else 1
                except (OSError, ValueError):
                    pass
    except OSError:
        pass
    return n


def all_cached_segments(cache_dir: str, only_paths: Optional[Sequence[str]] = None) -> List[Seg]:
    """Toate segmentele din cache care știu al cui e fișierul (și fișierul mai există); `only_paths` = doar acelea."""
    keep = {os.path.normcase(os.path.abspath(p)) for p in only_paths} if only_paths else None
    out: List[Seg] = []
    try:
        names = sorted(os.listdir(cache_dir))
    except OSError:
        return out
    for name in names:
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(cache_dir, name), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        p = data.get("path")
        if not p or not os.path.isfile(p) or (keep and os.path.normcase(os.path.abspath(p)) not in keep):
            continue
        out += [Seg(float(x[0]), float(x[1]), str(x[2]), p) for x in data.get("segments", [])]
    return out


def cached_segments(paths: Sequence[str], cache_dir: str, model: str = "large-v3", language: str = "ro") -> List[Seg]:
    """Segmentele deja transcrise (din cache-ul Film Principal) ale fișierelor date; ce nu e transcris se sare."""
    out: List[Seg] = []
    for p in paths:
        try:
            f = os.path.join(cache_dir, _whisper_key(p, model, language) + ".json")
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        for a, b, t in ((x[0], x[1], x[2]) for x in data.get("segments", [])):
            out.append(Seg(float(a), float(b), str(t), p))
    return out


def place_speeches(lengths: Sequence[float], analysis: dict, total: Optional[float] = None, first_after: float = 8.0,
                   min_gap: float = 6.0, tail: float = 4.0, fps: float = FPS,
                   min_quiet: float = 0.25) -> List[Tuple[int, float]]:
    """Unde pe timeline intră fiecare Speech (în ordinea dată): (indice, început). La început de măsură (downbeat), pe cât
    posibil pe părți liniștite ale melodiei, fără suprapuneri, cu pauză între ele. Ce nu încape (sau ar cădea peste un refren) nu se plasează; ordinea se păstrează."""
    end = min(total, analysis["duration"]) if total else analysis["duration"]
    secs = analysis["sections"]
    downs = analysis["downbeats"] or [first_after]
    placed: List[Tuple[int, float]] = []
    cursor = first_after
    for i, ln in enumerate(lengths):
        best, best_cost = None, 1e9
        for d in downs:
            if d < cursor or d + ln > end - tail:
                continue
            if d - cursor > 90:                       # nu căuta prea departe: ajungem la finalul melodiei
                break
            # cât de liniștită e melodia pe durata Speech-ului (medie ponderată pe secțiuni)
            q, t = 0.0, d
            while t < d + ln:
                sec = section_at(secs, t)
                nxt = min(sec["end"], d + ln)
                q += QUIET_SCORE.get(sec["label"], 0.3) * (nxt - t)
                t = nxt if nxt > t else d + ln
            if q / ln < min_quiet:                    # peste un refren nu punem vorbe: mai bine lipsă decât acoperită
                continue
            cost = (1.0 - q / ln) + 0.004 * (d - cursor)
            if cost < best_cost:
                best, best_cost = d, cost
        if best is None:
            continue                                  # acest Speech nu are loc; încearcă următorul
        start = snap(best, fps)
        placed.append((i, start))
        cursor = start + ln + min_gap
    return placed


def duck_envelope(placements: Sequence[Tuple[float, float]], duck_db: float = -24.0, attack: float = 0.3,
                  release: float = 0.8, total: Optional[float] = None) -> List[Tuple[float, float]]:
    """Puncte (secundă, câștig dB) pentru pista de muzică: coboară cu `attack` ÎNAINTE de Speech, ține cât durează,
    revine în `release` după. Speech-uri la mai puțin de 3 s unul de altul țin muzica jos între ele.
    `placements` = [(început, lungime)]. Cu duck_db ≥ 0 nu se face nimic."""
    if duck_db >= 0 or not placements:
        return []
    spans = sorted((max(0.0, s - attack), s + ln + release, s, s + ln) for s, ln in placements)
    merged: List[List[float]] = []
    for a, b, s, e in spans:
        if merged and (a <= merged[-1][1] or s - merged[-1][3] < DUCK_HOLD_GAP - 1e-6):
            merged[-1][1] = max(merged[-1][1], b)
            merged[-1][3] = max(merged[-1][3], e)
        else:
            merged.append([a, b, s, e])
    pts: List[Tuple[float, float]] = [(0.0, 0.0)]
    for a, b, s, e in merged:
        pts += [(a, 0.0), (s, duck_db), (e, duck_db), (b, 0.0)]
    pts.append((total if total else pts[-1][0] + 1.0, 0.0))
    out: List[Tuple[float, float]] = []
    for t, g in pts:                                    # fără puncte duplicate
        if not out or abs(out[-1][0] - t) > 1e-6 or out[-1][1] != g:
            out.append((round(t, 4), g))
    return out


def gain_at(env: Sequence[Tuple[float, float]], t: float) -> float:
    """Câștigul (dB) la secunda t, interpolat liniar între punctele plicului."""
    if not env:
        return 0.0
    if t <= env[0][0]:
        return env[0][1]
    for (t0, g0), (t1, g1) in zip(env, env[1:]):
        if t0 <= t <= t1:
            return g0 if t1 == t0 else g0 + (g1 - g0) * (t - t0) / (t1 - t0)
    return env[-1][1]


def apply_duck(samples, sr: int, env: Sequence[Tuple[float, float]]):
    """Semnalul (numpy) cu plicul aplicat (randare / test)."""
    import numpy as np
    if not env:
        return samples
    t = np.arange(len(samples)) / float(sr)
    xs = np.array([p[0] for p in env])
    gs = np.array([p[1] for p in env])
    return samples * (10.0 ** (np.interp(t, xs, gs) / 20.0)).astype(samples.dtype)


# ---------------------------------------------------------------------------
# în planul Highlights
# ---------------------------------------------------------------------------

MUSIC_TRACK = "Muzica"


def _music_media(path: str, duration: float):
    from media_organizer import MediaFile
    import os
    return MediaFile(path=path, filename=os.path.basename(path), file_type="Audio", audio_category="Muzica",
                     device_category="Audio_Recorder", device_name="", role_label="Muzica", duration=duration,
                     start_time=None, end_time=None, timecode=None, time_reference=None, sample_rate=None,
                     bit_depth=None, channels=2, resolution=None, fps=None, davinci_color="Blue")


CAMERA_OFF = "Camera · sunet (dezactivat)"
SPEECH_TRACK = "Vorbe"
DUCK_BUFFER = 0.75       # secunde de muzică jos înainte / după fiecare Speech
FADE_OUT_FRAMES = 50      # 2 s la 25p
DUCK_XFADE = 20          # cadre de Cross Fade la fiecare schimbare de volum (18–24)
DUCK_HOLD_GAP = 3.0      # v8.6.0: Speech-uri la mai puțin de 3 s unul de altul → muzica rămâne jos între ele (fără „pompaj”)
# v8.6.0: egalizarea Speech-urilor. −20 LUFS pune vârfurile vorbirii de lavalieră la circa −6 dB; −14 LUFS ar da
# distorsiuni (vârfuri peste 0 dB), pentru că AudioVolume e doar gain, fără limiter.
SPEECH_LUFS = -20.0
SPEECH_PEAK_MAX = -1.0   # dBFS: plafonul vârfurilor după gain
SPEECH_GAIN_MAX = 20.0   # dB: peste atât s-ar ridica și zgomotul de fond


def measure_speech(path: str, start: float, length: float, ffmpeg: str) -> Optional[Tuple[float, float]]:
    """(loudness LUFS, vârf dBFS) pentru bucata [start, start+length] din fișier; None dacă nu se poate măsura.
    Vârful e percentila 99,99: un singur pocnet în microfon nu trage tot Speech-ul în jos."""
    import re
    import subprocess
    import numpy as np
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-ss", str(start), "-t", str(length), "-i", path,
                            "-vn", "-af", "ebur128=framelog=verbose", "-f", "f32le", "-"],
                           capture_output=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode("utf-8", "replace"))
    x = np.abs(np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], np.float32))
    if r.returncode or not found or not len(x) or not x.max():
        return None
    lufs = float(found[-1])
    if lufs <= -69.0:                                   # liniște: ebur128 dă −70
        return None
    return lufs, float(20.0 * np.log10(np.percentile(x, 99.99) + 1e-12))


def speech_gain(lufs: float, peak: float) -> float:
    """Gain-ul (dB) care aduce Speech-ul la SPEECH_LUFS, fără să treacă de plafonul de vârf și de +20 dB."""
    return round(min(SPEECH_LUFS - lufs, SPEECH_PEAK_MAX - peak, SPEECH_GAIN_MAX), 1)


def load_speeches(picks: Sequence[Tuple[str, float, float]], items) -> List[dict]:
    """Speech-urile alese ((fișier, început, sfârșit) în fișier) legate de MediaFile-ul lor din planul de bază.
    Întoarce [{media, start, length}]; cele fără fișier cunoscut se sar."""
    by_path = {it.media.path: it.media for it in items if getattr(it, "kind", "") == "audio"}
    out = []
    for pick in picks or ():
        path, a, b = pick[0], pick[1], pick[2]
        show = bool(pick[3]) if len(pick) > 3 else True          # v8.4.1: „arată imaginea (sincron + reacție)”
        m = by_path.get(path)
        if m is not None and b - a > 0.5:
            out.append({"media": m, "start": float(a), "length": float(b - a), "show": show})
    return out


def duck_segments(placements: Sequence[Tuple[float, float]], end: float, duck_db: float, buffer: float = DUCK_BUFFER,
                  fps: float = FPS) -> List[Tuple[float, float, float]]:
    """Muzica ca segmente (început, sfârșit, dB), fără goluri, pe cadre: normal / jos sub fiecare Speech cu `buffer` secunde
    înainte și după. Speech-uri cu pauză sub 3 s țin muzica jos între ele. duck_db ≥ 0 sau fără Speech → un singur segment."""
    if duck_db >= 0 or not placements:
        return [(0.0, snap(end, fps), 0.0)]
    spans = sorted((max(0.0, s - buffer), min(end, s + ln + buffer)) for s, ln in placements)
    merged: List[List[float]] = []
    for a, b in spans:
        if merged and a - merged[-1][1] < DUCK_HOLD_GAP - 2 * buffer - 1e-6:     # pauză sub 3 s între Speech-uri
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    segs, pos, last = [], 0.0, snap(end, fps)
    for a, b in merged:
        a, b = snap(a, fps), min(snap(b, fps), last)
        if a > pos + 1e-6:
            segs.append((pos, a, 0.0))
        if b > a + 1e-6:
            segs.append((max(a, pos), b, float(duck_db)))
        pos = max(pos, b)
    if pos < last - 1e-6:
        segs.append((pos, last, 0.0))
    return segs


def finish_music(plan, new_items, placed, end: float, options, analysis: dict, music: str):
    """Pune pista „Muzica” (segmente coborâte sub fiecare Speech din `placed`), fade-out, piste, indici și plicul."""
    from dataclasses import replace
    import resolve_timeline as rt
    duck_db = float(options.highlight_duck_db)
    segs = duck_segments(placed, end, duck_db)
    parts = analysis.get("parts") or [{"path": music, "start": 0.0, "src": 0.0, "length": analysis["duration"],
                                        "file_duration": analysis["duration"]}]
    medias = {p["path"]: _music_media(p["path"], p["file_duration"]) for p in parts}
    k = 0
    for part in parts:                                  # v8.8.0: mai multe melodii, una după alta
        stop = segs[-1][1] if part is parts[-1] else part["start"] + part["length"]   # ultima: până la capătul filmului
        for a, b, g in segs:
            x, y = max(a, part["start"]), min(b, stop)
            if y - x < 0.02:
                continue
            new_items.append(rt.PlacedClip(media=medias[part["path"]], kind="audio", track_key=MUSIC_TRACK,
                                           record_sec=x, src_in_sec=part["src"] + x - part["start"], length_sec=y - x,
                                           moment="Muzica", color="Blue", gain_db=g,
                                           xfade_frames=DUCK_XFADE if k else 0))
            k += 1
    # melodia mai lungă decât filmul: fade-out de ~2 s la capătul ei
    cut_short = parts[-1]["src"] + parts[-1]["length"] < parts[-1]["file_duration"] - 0.2
    if end < analysis["duration"] - 0.2 or cut_short:
        last = max((i for i, it in enumerate(new_items) if it.track_key == MUSIC_TRACK), key=lambda i: new_items[i].record_sec)
        new_items[last] = replace(new_items[last], fade_out_frames=FADE_OUT_FRAMES)
        plan.notes.append("Muzica: fade-out de 2 s la final (filmul e mai scurt decât melodia).")
    # v8.6.0: Speech-urile la același nivel (gain pe clip = AudioVolume)
    levels, unmeasured = [], 0
    for k, it in enumerate(new_items):
        if it.track_key != SPEECH_TRACK:
            continue
        got = measure_speech(it.media.path, it.src_in_sec, it.length_sec, rt.FFMPEG_BIN)
        if got is None:
            unmeasured += 1
            continue
        gain = speech_gain(*got)
        new_items[k] = replace(it, gain_db=gain)
        levels.append((got[0], gain))
    if levels:
        after = [lufs + g for lufs, g in levels]
        plan.notes.append(f"Speech-uri egalizate (AudioVolume): {min(g for _, g in levels):+.1f} … {max(g for _, g in levels):+.1f} dB; "
                          f"nivel rezultat {min(after):.0f} … {max(after):.0f} LUFS (ținta {SPEECH_LUFS:.0f}).")
    if unmeasured:
        plan.warnings.append(f"Speech-uri: {unmeasured} fără nivel măsurat; volumul lor a rămas neschimbat.")
    # v8.6.0: cu sunet aud doar „Muzica” și „Vorbe”; restul rămâne în timeline, dezactivat
    if options.highlight_camera_sound_off:
        new_items = [replace(it, enabled=False) if it.kind == "audio" and it.track_key not in (MUSIC_TRACK, SPEECH_TRACK)
                     else it for it in new_items]
    # piste și indici
    keys = []
    for it in new_items:
        if it.kind == "audio" and it.track_key not in keys:
            keys.append(it.track_key)
    ext = [k for k in keys if k not in (CAMERA_OFF, SPEECH_TRACK, MUSIC_TRACK) and not k.startswith("Camera · ")]
    cams = [k for k in keys if k.startswith("Camera · ") and k != CAMERA_OFF]
    plan.audio_tracks = ([CAMERA_OFF] if CAMERA_OFF in keys else []) + cams + ext + \
        ([SPEECH_TRACK] if SPEECH_TRACK in keys else []) + [MUSIC_TRACK]
    a_idx = {k: i + 1 for i, k in enumerate(plan.audio_tracks)}
    plan.items = [replace(it, track_index=a_idx[it.track_key]) if it.kind == "audio" else it for it in new_items]
    plan.items.sort(key=lambda it: (it.record_sec, it.kind != "video"))
    plan.muted_tracks = [k for k in plan.audio_tracks if k not in (MUSIC_TRACK, SPEECH_TRACK)] \
        if options.highlight_camera_sound_off else []
    plan.total_seconds = end
    plan.music_covered = end
    plan.music_duck = duck_envelope(placed, duck_db, attack=DUCK_BUFFER * 0.4, release=DUCK_BUFFER, total=end) if placed else []


def apply_music_to_plan(plan, options, analysis: dict, log=lambda m: None, speeches: Sequence = (), music: str = "",
                        use_length: Optional[bool] = None, total: Optional[float] = None):
    """Planul (Highlights / Best Moment: clipurile alese, în ordine) → planurile retăiate pe beat-urile melodiei. Adaugă:
    - pista „Muzica”, tăiată în segmente: jos (`highlight_duck_db`) sub fiecare Speech, cu Cross Fade de 20 de cadre la
      fiecare schimbare de volum (ușor de ajustat de mână în timeline);
    - pista „Vorbe” cu Speech-urile (`speeches` = [{media, start, length}] sau [(început, lungime)] doar pentru plic),
      așezate la început de măsură, pe părți liniștite;
    - sunetul camerelor pe „Camera · sunet (dezactivat)” (dezactivat: nu intră în mix), dacă `highlight_camera_sound_off`.
    Clipurile rămase fără loc se scot. `plan.music_duck` păstrează plicul (secundă, dB) pentru rapoarte."""
    from dataclasses import replace
    import resolve_timeline as rt
    music = music or options.highlight_music[0]
    use_length = options.highlight_music_length if use_length is None else use_length
    if total is None and not use_length:
        total = options.highlight_total_seconds
    videos = sorted((it for it in plan.items if it.kind == "video"), key=lambda i: (i.record_sec, i.track_index))
    if not videos:
        plan.warnings.append("Muzica: nu există clipuri video de montat pe beat.")
        return plan
    avail = []
    for v in videos:
        rem = (v.media.duration or 0.0) - v.src_in_sec
        avail.append(max(v.length_sec, rem if rem > 0 else v.length_sec))
    grid = build_cut_grid(analysis, avail, None if use_length else (total or None), beats_by_label=options.highlight_beats,
                          shot_range=options.highlight_style)
    audios = [it for it in plan.items if it.kind == "audio"]
    new_items, used = [], set()
    cam_off = options.highlight_camera_sound_off
    for c in grid["cuts"]:
        v = videos[c["clip"]]
        old_rec, old_len = v.record_sec, v.length_sec
        pair = [a for a in audios if id(a) not in used and abs(a.record_sec - old_rec) < 1e-3 and abs(a.length_sec - old_len) < 1e-3]
        new_items.append(replace(v, record_sec=c["start"], length_sec=c["length"]))
        for a in pair:
            used.add(id(a))
            na = replace(a, record_sec=c["start"], length_sec=c["length"])
            if cam_off and a.track_key.startswith("Camera · ") and a.media.file_type == "Video":
                na = replace(na, track_key=CAMERA_OFF, enabled=False)
            new_items.append(na)
    end = grid["end"]
    # Speech-uri
    dicts = [x for x in speeches if isinstance(x, dict)]
    pairs = [x for x in speeches if not isinstance(x, dict)]
    placed = []
    if dicts:
        pl = place_speeches([d["length"] for d in dicts], analysis, end)
        for i, start in pl:
            d = dicts[i]
            placed.append((start, d["length"]))
            new_items.append(rt.PlacedClip(media=d["media"], kind="audio", track_key=SPEECH_TRACK, record_sec=start,
                                           src_in_sec=d["start"], length_sec=d["length"], moment="Speech", color="Green"))
        if len(pl) < len(dicts):
            plan.warnings.append(f"Speech-uri: {len(dicts) - len(pl)} din {len(dicts)} nu au loc (melodia e prea scurtă / "
                                 f"prea multe părți cu refren); le-am lăsat pe dinafară.")
    placed += [(float(a), float(b)) for a, b in pairs]
    duck_db = float(options.highlight_duck_db)
    finish_music(plan, new_items, placed, end, options, analysis, music)
    for path, secs in zip(options.highlight_music if analysis.get("parts") else (), analysis.get("song_seconds", ())):
        plan.notes.append(f"Muzica {os.path.basename(path)}: {secs:.0f} s, încheiată pe început de măsură.")
    segs = duck_segments(placed, end, duck_db)
    plan.music_covered = (grid["cuts"][-1]["start"] + grid["cuts"][-1]["length"]) if grid["cuts"] else 0.0
    on_beat = sum(1 for c in grid["cuts"] if c["on_beat"])
    plan.notes.append(f"Muzica: {analysis['bpm']:.0f} BPM (încredere {analysis['confidence']:.2f}), "
                      f"{'tăieturi pe beat' if grid['mode'] == 'beat' else 'fără beat clar: durate pe secțiuni'}; "
                      f"{len(grid['cuts'])} planuri ({on_beat} pe beat), {len(grid['skipped'])} clipuri sărite; "
                      f"{len(placed)} Speech-uri, {sum(1 for s in segs if s[2])} segmente de muzică coborâte.")
    if grid["mode"] != "beat":
        plan.warnings.append("Muzica: melodia nu are beat clar (lentă / rubato) — tăieturile urmează secțiunile, nu beat-urile.")
    if not grid["reached_end"]:
        plan.warnings.append(f"Muzica: clipurile nu ajung până la sfârșitul melodiei (filmul se oprește la "
                             f"{plan.music_covered:.0f} s din {end:.0f} s); mai adaugă clipuri.")
    log(plan.notes[-1])
    return plan
