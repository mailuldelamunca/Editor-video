# -*- coding: utf-8 -*-
"""v8.7.0 — Film Principal în stil „Long Form Film” (fără PyQt, intră în EXE).

- `limit_props`: cel mult 3 detalii / decoruri pe moment (din analiza vizuală deja în cache);
- `add_reactions`: J-Cut / L-Cut și cadre de reacție peste vorbire (biserică, discursuri). Se schimbă DOAR imaginea:
  sunetul camerei și lavalierele merg neîntrerupt, deci sincronul rămâne;
- `equalize_speech`: lavalierele / DJ-ul cu vorbire aduse la același nivel (−20 LUFS, `AudioVolume`);
- `add_music`: muzica de fundal, −24 dB sub vorbe (pauze sub 3 s: rămâne jos), oprită în dans / tort / artificii.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import montaj_beat as mb
import resolve_timeline as rt
from montaj_zi import _is_prop

SPEECH_CATEGORIES = ("Lavaliere", "Recorder_DJ")
MUSIC_TRACK = mb.MUSIC_TRACK
J_LEAD = 1.6          # vocea începe peste un cadru de reacție
L_TAIL = 1.8          # ... și se încheie peste unul
REACTION = 2.2        # un cadru de reacție în interiorul vorbirii
MIN_KEEP = 2.0        # vorbitorul rămâne pe ecran cel puțin atât între două reacții
MIN_ITEM = 5.0        # sub atât, planul rămâne întreg
EPS = 1e-6

Interval = Tuple[float, float]


def _norm(path: str) -> str:
    return os.path.normcase(path)


def limit_props(clips: list, visuals: Optional[dict], limit: int, stars_of: Callable,
                scores: Optional[dict] = None) -> Tuple[list, int]:
    """Din clipurile unui moment păstrează cel mult `limit` detalii / decoruri (întâi cele cu stele, apoi scorul AI).
    Întoarce (clipurile rămase, câte au fost lăsate deoparte). Clipurile neanalizate nu se ating."""
    if not visuals or limit <= 0:
        return clips, 0
    props = [v for v in clips if _is_prop(visuals.get(v.media.path))]
    if len(props) <= limit:
        return clips, 0
    scores = scores or {}
    best = sorted(props, key=lambda v: (-stars_of(v.media), -scores.get(_norm(v.media.path), 0), v.record_sec))[:limit]
    drop = {id(v) for v in props} - {id(v) for v in best}
    return [v for v in clips if id(v) not in drop], len(drop)


# ---------------------------------------------------------------------------
# vorbirea pe axa filmului
# ---------------------------------------------------------------------------

def film_speech(plan, base, spans: Sequence, speaking: Optional[set] = None) -> List[Interval]:
    """Unde se aude vorbire în film: frazele (axa timeline-ului mare) mutate acolo unde ajung bucățile de lavalieră / DJ.
    În `speaking` se adună indicii bucăților care au vorbire în propriul fișier."""
    offset: Dict[str, float] = {}
    for it in base.items:
        if it.kind == "audio" and getattr(it.media, "audio_category", "") in SPEECH_CATEGORIES:
            offset.setdefault(_norm(it.media.path), it.record_sec - it.src_in_sec)
    by_file: Dict[str, List[Interval]] = {}
    for s in spans:
        key = _norm(s.source)
        if key in offset:
            by_file.setdefault(key, []).append((s.start - offset[key], s.end - offset[key]))
    out: List[Interval] = []
    for i, it in enumerate(plan.items):
        if it.kind != "audio" or not it.enabled or it.speed != 1.0:
            continue
        for a, b in by_file.get(_norm(it.media.path), ()):
            x, y = max(a, it.src_in_sec), min(b, it.src_in_sec + it.length_sec)
            if y - x > 0.2:
                out.append((it.record_sec + x - it.src_in_sec, it.record_sec + y - it.src_in_sec))
                if speaking is not None:
                    speaking.add(i)
    merged: List[List[float]] = []
    for a, b in sorted(out):
        if merged and a - merged[-1][1] <= 1.5:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(a, b) for a, b in merged]


# ---------------------------------------------------------------------------
# J-Cut / L-Cut și reacții
# ---------------------------------------------------------------------------

def _windows(s: float, e: float, speech: Sequence[Interval], hold: float) -> List[Tuple[float, float, str]]:
    """Unde intră reacțiile într-un plan [s, e] (timp de film)."""
    inside = [(a, b) for a, b in speech if b > s + 0.5 and a < e - 0.5]
    if not inside or e - s < MIN_ITEM:
        return []
    out: List[Tuple[float, float, str]] = []
    lo, hi = s, e
    if any(s - 0.3 <= a <= s + 0.8 for a, _b in inside):
        out.append((s, s + J_LEAD, "J-Cut"))
        lo = s + J_LEAD
    tail = None
    if any(e - 0.8 <= b <= e + 0.3 for _a, b in inside) and e - L_TAIL - lo >= MIN_KEEP:
        tail = (e - L_TAIL, e, "L-Cut")
        hi = tail[0]
    t = lo + hold
    while t + REACTION + MIN_KEEP <= hi + EPS:
        if any(a <= t + REACTION / 2 <= b for a, b in inside):
            out.append((t, t + REACTION, "reacție"))
        t += REACTION + hold
    if tail:
        out.append(tail)
    return out


class _Pool:
    """Cadrele de reacție ale unui moment: oameni, fără detalii; fiecare bucată de material se folosește o singură dată."""

    def __init__(self, base, plan, visuals: dict, base_speech: Sequence[Interval]):
        self.visuals = visuals
        self.base_speech = base_speech
        self.clips = [it for it in base.items if it.kind == "video" and it.media.path in visuals
                      and not _is_prop(visuals[it.media.path])]
        self.used: Dict[str, List[Interval]] = {}
        for it in plan.items:
            if it.kind == "video":
                self.used.setdefault(_norm(it.media.path), []).append((it.src_in_sec, it.src_in_sec + it.length_sec))

    def take_near(self, moment: str, base_t: float, spoken: Interval, length: float, avoid_path: str,
                  windows: Sequence[float], barriers: Sequence[float]):
        """v8.8.0: reacție doar din vecinătate. `spoken` = clipul vorbit pe axa mare, `windows` = treptele (± secunde),
        `barriers` = hotarele de sub-moment / anunțurile peste care nu se trece. None → rămâne cadrul pe vorbitor."""
        seg_lo = max((b for b in barriers if b <= base_t), default=float("-inf"))
        seg_hi = min((b for b in barriers if b > base_t), default=float("inf"))
        for w in windows:
            found = []
            for c in self.clips:
                if c.moment != moment or _norm(c.media.path) == _norm(avoid_path):
                    continue
                offset = c.record_sec - c.src_in_sec              # secunda din fișier + offset = axa mare
                lo = max(c.src_in_sec, spoken[0] - w - offset, seg_lo - offset)
                hi = min(c.src_in_sec + c.length_sec, spoken[1] + w - offset, seg_hi - offset)
                busy = self.used.get(_norm(c.media.path), [])
                starts = [min(max(base_t - offset, lo), hi - length), lo] + [b for _a, b in busy]
                for x in starts:
                    if x >= lo - EPS and x + length <= hi + EPS and all(x + length <= a or x >= b for a, b in busy):
                        v = self.visuals[c.media.path]
                        talking = any(a < x + offset + length and b > x + offset for a, b in self.base_speech)
                        found.append(((talking, not getattr(v, "emotional", False), abs(x + offset - base_t)), c, x))
                        break
            if found:
                _key, c, x = min(found, key=lambda t: t[0])
                self.used.setdefault(_norm(c.media.path), []).append((x, x + length))
                return c, x
        return None

    def take(self, moment: str, near: float, length: float, avoid_path: str):
        def rank(c):
            v = self.visuals[c.media.path]
            talking = any(a < c.record_sec + c.length_sec and b > c.record_sec for a, b in self.base_speech)
            seen = _norm(c.media.path) in self.used
            return (seen, talking, not getattr(v, "emotional", False), abs(c.record_sec - near))
        for c in sorted((c for c in self.clips if c.moment == moment and _norm(c.media.path) != _norm(avoid_path)),
                        key=rank):
            lo, hi = c.src_in_sec, c.src_in_sec + c.length_sec
            busy = self.used.get(_norm(c.media.path), [])
            start = lo + max(0.0, min(0.5, (hi - lo - length) / 2))
            for x in [start] + [b for _a, b in busy]:
                if x >= lo - EPS and x + length <= hi + EPS and all(x + length <= a or x >= b for a, b in busy):
                    self.used.setdefault(_norm(c.media.path), []).append((x, x + length))
                    return c, x
        return None


def add_reactions(plan, base, speech: Sequence[Interval], base_speech: Sequence[Interval], visuals: Optional[dict],
                  hold: float = 5.0, rule: Optional[Callable] = None) -> Dict[str, int]:
    """Taie imaginea planurilor lungi cu vorbire și pune reacții în ferestrele J / L și din interior. Modifică
    `plan.items`; sunetul nu se atinge."""
    counts = {"J-Cut": 0, "L-Cut": 0, "reacție": 0}
    if not visuals or not speech:
        return counts
    pool = _Pool(base, plan, visuals, base_speech)
    moment_of = {_norm(it.media.path): it.moment for it in base.items if it.kind == "video"}
    offset_of = {_norm(it.media.path): it.record_sec - it.src_in_sec for it in base.items if it.kind == "video"}
    out = []
    for it in sorted(plan.items, key=lambda i: (i.record_sec, i.kind != "video")):
        if it.kind != "video" or it.track_index != 1 or not it.enabled or it.speed != 1.0 \
                or (it.sync_info or "").startswith("🟡"):
            out.append(it)
            continue
        s, e = it.record_sec, it.record_sec + it.length_sec
        cursor = s
        for a, b, kind in _windows(s, e, speech, hold):
            moment = moment_of.get(_norm(it.media.path), it.moment)
            strict = rule(moment) if rule else None           # (trepte, bariere) pentru Biserică / petrecere
            if strict is None:
                got = pool.take(moment, it.record_sec, b - a, it.media.path)
            else:
                at = offset_of.get(_norm(it.media.path), 0.0) + it.src_in_sec
                got = pool.take_near(moment, at + (a - s), (at, at + it.length_sec), b - a, it.media.path, *strict)
            if got is None:
                continue
            clip, src = got
            if a - cursor > 0.04:
                out.append(replace(it, record_sec=cursor, src_in_sec=it.src_in_sec + cursor - s, length_sec=a - cursor))
            out.append(replace(clip, record_sec=a, src_in_sec=src, length_sec=b - a, track_key=it.track_key,
                               track_index=1, sync_info=kind, link_key="", speed=1.0, enabled=True,
                               transition_frames=0, moment=it.moment, color=it.color, whole_start=None))
            counts[kind] += 1
            cursor = b
        if cursor == s:
            out.append(it)
        elif e - cursor > 0.04:
            out.append(replace(it, record_sec=cursor, src_in_sec=it.src_in_sec + cursor - s, length_sec=e - cursor))
    plan.items = sorted(out, key=lambda i: (i.record_sec, i.kind != "video"))
    return counts


# ---------------------------------------------------------------------------
# sunet
# ---------------------------------------------------------------------------

def equalize_speech(plan, speaking: set, ffmpeg: str,
                    measure: Callable = mb.measure_speech) -> Tuple[int, int, int]:
    """Gain pe bucățile de lavalieră / DJ care au vorbire. Întoarce (egalizate, nemăsurate, plafonate)."""
    idx = sorted(speaking)
    with ThreadPoolExecutor(max_workers=6) as ex:
        got = list(ex.map(lambda i: measure(plan.items[i].media.path, plan.items[i].src_in_sec,
                                            plan.items[i].length_sec, ffmpeg), idx))
    done = missing = capped = 0
    for i, level in zip(idx, got):
        if level is None:
            missing += 1
            continue
        gain = mb.speech_gain(*level)
        plan.items[i] = replace(plan.items[i], gain_db=gain)
        done += 1
        capped += int(gain >= mb.SPEECH_GAIN_MAX)
    return done, missing, capped


def music_segments(speech: Sequence[Interval], quiet: Sequence[Interval], end: float,
                   duck_db: float) -> List[Tuple[float, float, float]]:
    """(început, sfârșit, dB) pentru muzică: jos sub vorbe, deloc în `quiet` (dans, tort…)."""
    segs = mb.duck_segments([(a, b - a) for a, b in speech], end, duck_db)
    out = []
    for a, b, g in segs:
        parts = [(a, b)]
        for x, y in quiet:
            parts = [p for s, e in parts for p in ((s, min(e, x)), (max(s, y), e)) if p[1] - p[0] > 0.2]
        out += [(s, e, g) for s, e in parts]
    return out


def add_music(plan, songs: Sequence[Tuple[str, float]], segments: Sequence[Tuple[float, float, float]],
              impacts: Sequence[float] = ()) -> int:
    """Melodiile (cale, durată) una după alta, reluate până la sfârșitul filmului, tăiate după `segments`."""
    songs = [(p, d) for p, d in songs if d > 1.0]
    if not songs or not segments:
        return 0
    spans, t, k = [], 0.0, 0
    while t < plan.total_seconds - EPS:
        path, dur = songs[k % len(songs)]
        stop = t + dur
        if len(songs) > 1:          # Regie Curs: melodia următoare intră pe un moment de impact din ultimele 20 s
            hit = [x for x in impacts if stop - 20.0 <= x <= stop and x > t + 30.0]
            stop = hit[-1] if hit else stop
        spans.append((t, stop, mb._music_media(path, dur)))
        t = stop
        k += 1
    if MUSIC_TRACK not in plan.audio_tracks:
        plan.audio_tracks.append(MUSIC_TRACK)
    index = plan.audio_tracks.index(MUSIC_TRACK) + 1
    n, prev_end = 0, None
    for a, b, g in segments:
        for s, e, media in spans:
            x, y = max(a, s), min(b, e)
            if y - x < 0.2:
                continue
            joined = prev_end is not None and abs(prev_end - x) < 0.05
            plan.items.append(rt.PlacedClip(media=media, kind="audio", track_key=MUSIC_TRACK, track_index=index,
                                            record_sec=x, src_in_sec=x - s, length_sec=y - x, moment="Muzica",
                                            color="Blue", gain_db=g, xfade_frames=mb.DUCK_XFADE if joined else 0))
            prev_end, n = y, n + 1
    if n:
        last = plan.items[-1]
        plan.items[-1] = replace(last, fade_out_frames=mb.FADE_OUT_FRAMES)
    return n


# v8.8.0: muzică pe momentele de atmosferă
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")
AUTO = "*"             # „alege automat din folder, fără repetiții”


def folder_songs(folder: str) -> List[str]:
    try:
        names = sorted(os.listdir(folder), key=str.lower)
    except OSError:
        return []
    return [os.path.join(folder, n) for n in names if n.lower().endswith(AUDIO_EXT)]


def pick_songs(choices: Dict[str, str], lengths: Dict[str, float], songs: Sequence[Tuple[str, float]],
               durations: Dict[str, float]) -> Tuple[Dict[str, list], List[str]]:
    """{moment: [(cale, durată)]} pentru momentele din film. `choices`: moment → cale sau AUTO. Cele automate iau din
    folder melodii nefolosite (se înlănțuie până acoperă momentul). Întoarce și momentele rămase fără muzică destulă."""
    taken = {_norm(p) for p in choices.values() if p and p != AUTO}
    free = [(p, d) for p, d in songs if _norm(p) not in taken and d > 1.0]
    out, short = {}, []
    for moment, choice in choices.items():
        need = lengths.get(moment, 0.0)
        if need <= 1.0 or not choice:
            continue
        if choice != AUTO:
            got = [(choice, durations[choice])] if durations.get(choice, 0) > 1.0 else []
        else:
            got, have = [], 0.0
            while free and have < need - 1.0:
                # prima care acoperă singură restul; altfel prima din listă
                k = next((i for i, (_p, d) in enumerate(free) if d >= need - have), 0)
                got.append(free.pop(k))
                have += got[-1][1]
        if got:
            out[moment] = got
        if sum(d for _p, d in got) < need - 1.0:
            short.append(moment)
    return out, short


def add_moment_music(plan, spans: Sequence[Tuple[float, float, list]], speech: Sequence[Interval],
                     duck_db: float) -> int:
    """Fiecare moment (început, sfârșit, melodii) cu fade-in și fade-out proprii și ducking sub vorbe."""
    if MUSIC_TRACK not in plan.audio_tracks:
        if not spans:
            return 0
        plan.audio_tracks.append(MUSIC_TRACK)
    index = plan.audio_tracks.index(MUSIC_TRACK) + 1
    levels = music_segments(speech, [], max([plan.total_seconds] + [end for _s, end, _m in spans]), duck_db)
    total_n = 0
    for start, end, songs in spans:
        pieces, t = [], start
        for entry in songs:                      # (cale, durată) sau (cale, durată, din secunda, cât) la chirurgie
            if t >= end - 0.2:
                break
            path, dur = entry[0], entry[1]
            src, length = entry[2:4] if len(entry) > 2 else (0.0, dur)
            media = mb._music_media(path, dur)
            stop = min(end, t + length)
            for a, b, g in levels:
                x, y = max(a, t), min(b, stop)
                if y - x >= 0.2:
                    pieces.append(rt.PlacedClip(media=media, kind="audio", track_key=MUSIC_TRACK, track_index=index,
                                                record_sec=x, src_in_sec=src + x - t, length_sec=y - x, moment="Muzica",
                                                color="Blue", gain_db=g,
                                                xfade_frames=mb.DUCK_XFADE if pieces else mb.FADE_OUT_FRAMES))
            t = stop
        if pieces:
            pieces[-1] = replace(pieces[-1], fade_out_frames=mb.FADE_OUT_FRAMES)
            plan.items += pieces
            total_n += len(pieces)
    return total_n


# ---------------------------------------------------------------------------
# momente de dans scurte
# ---------------------------------------------------------------------------

DANCE_PIECE = 5.0      # secunde pe plan în dans
DANCE_FADE = 50        # cadre: sunetul dansului se stinge la sfârșit


def dance_shots(clips: list, length: float, motion, stars_of: Callable, prefer: frozenset = frozenset(),
                piece: float = DANCE_PIECE) -> List[tuple]:
    """Alege din clipurile unui dans planuri de ~`piece` s, în total `length`: cele cu stele și cu cea mai multă
    mișcare, fiecare din altă porțiune de material, în ordinea filmării. Întoarce [(clip, început pe axa mare, durată)]."""
    slot = 2 * piece
    cand = []
    for c in clips:
        n = max(1, int(c.length_sec // slot))
        size = c.length_sec / n
        for k in range(n):
            x = c.record_sec + k * size
            level = (motion.level(c, x, x + size) or 0.0) if motion is not None and motion.has(c) else 0.0
            liked = stars_of(c.media) * 10 + (5 if _norm(c.media.path) in prefer else 0)
            cand.append((liked + level, -abs(k - (n - 1) / 2), x, size, c))
    if not cand:
        return []
    want = int(round(length / piece))
    if len(cand) < want:                                    # puține porțiuni: planuri mai lungi
        piece = length / len(cand)
    cand.sort(key=lambda t: (-t[0], -t[1], t[2]))
    out, left = [], length
    for _score, _mid, x, size, c in cand:
        if left < 1.0:
            break
        ln = min(piece, size, left)
        if left - ln < 2.0:                                 # fără un plan final de o clipă
            ln = min(size, left)
        out.append((c, x + (size - ln) / 2, ln))
        left -= ln
    return sorted(out, key=lambda t: t[1])


def slices(clips: list, size: float) -> list:
    """Fiecare clip tăiat în porțiuni de ~`size` s (aceleași imagini, mai multe locuri din care se poate alege)."""
    out = []
    for c in clips:
        n = max(1, int(c.length_sec // size))
        part = c.length_sec / n
        out += [replace(c, record_sec=c.record_sec + k * part, src_in_sec=c.src_in_sec + k * part, length_sec=part)
                for k in range(n)]
    return out


def dance_window(cover: Sequence[Interval], externals: list, length: float) -> Tuple[float, bool]:
    """De unde ia sunetul (continuu, `length` s): primul început de porțiune filmată acoperit de reportofoane / DJ.
    Întoarce (început pe axa mare, are sunet extern)."""
    def covered(x: float) -> float:
        spans = sorted((max(x, a.record_sec), min(x + length, a.record_sec + a.length_sec)) for a in externals)
        got, end = 0.0, x
        for a, b in spans:
            if b > max(a, end):
                got += b - max(a, end)
                end = b
        return got
    starts = [a for a, _b in cover] or [0.0]
    for x in starts:
        if covered(x) >= 0.9 * length:
            return x, True
    best = max(starts, key=covered)
    return best, covered(best) >= 0.5 * length
