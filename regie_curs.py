"""v8.9.0 — „Stil Regie Curs” (storytelling și chirurgia muzicii). Rulează DOAR cu bifa pusă (implicit debifată);
fără ea, niciun apel nu ajunge aici și montajul e cel din v8.8.0.

Lucrează pe planul gata montat: hook la început, final în crescendo, valuri (vorbire / imagine pe muzică), B-roll pe o
pistă separată peste tăieturile din discursuri, „spirală” la jurăminte și primul dans, muzică decalată față de imagine
și filtrul anti-horă. Fără PyQt, fără OpenCV.
"""
import os
import re
import unicodedata
from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

BROLL_TRACK = "Regie Curs · B-roll"
HOOK_MOMENT, FINAL_MOMENT = "00_Hook", "99_Final"

HOOK_SECONDS = 22.0           # 15–30 s
HOOK_SHOT = 2.5
FINAL_SECONDS = 60.0          # 45–90 s
FINAL_MIN = 45.0
FINAL_SHOT = 3.0
FINAL_COUPLE = 3              # cadre din ședința foto care pot reveni la final
TALK_MAX = 90.0               # vorbire neîntreruptă peste atât → bloc vizual
TALK_AT = 75.0
WAVE_SECONDS = 36.0           # 30–60 s
WAVE_SHOT = 3.0
WAVE_NEAR = 600.0             # blocul vizual: cadre filmate cu cel mult 10 min înainte
BROLL_SECONDS = 2.8
SPIRAL_SHOT = 2.5
SPIRAL_MAX = 180.0
CUT_OFFSET_FRAMES = 16        # 12–20 de cadre între lipitura audio și tăietura video
CUT_NEAR_FRAMES = 12
AMBIENT_DB = -17.0            # ambianța sălii sub muzică: −14 … −20 dB

VOW_RE = re.compile(r"juramant|promit|te iau|de (ti|tie) (sotie|sot)\b|se cununa|se logodeste|de buna voie|nesilit|"
                    r"te iubesc|de azi inainte")
CLIMAX_RE = re.compile(r"verighet|inel(ul|ele)|sarut|aplauz|casa de piatra|declar .{0,20}sot|sot si sotie")
IMPACT_RE = re.compile(r"declar .{0,20}(sot|casatorit)|sot si sotie|casa de piatra|aplauz|sa traiasca")
HORA_RE = re.compile(r"\bhor[ae]\b|\bhorele\b|\bsarb[ae]\b|dans(uri)? popular|muzica populara|joc popular|"
                     r"folk danc|circle dance|danc\w* in a (circle|ring)|hands? in a circle")
FUN_RE = re.compile(r"laugh|smil|hug|embrac|kiss|cheer|danc|firework|sparkler|bouquet|cake|confetti|toast|happy|joy")
PARTY_RE = re.compile(r"restaurant|petrecere|recep|dans|tort|discurs|toast|buchet|artificii")
PHOTO_RE = re.compile(r"sedinta|foto|portret|first.?look")
PREP_RE = re.compile(r"pregatir")
CHURCH_RE = re.compile(r"biseric|cununi|ceremon|slujb")
DANCE_RE = re.compile(r"dans")
DRONE_RE = re.compile(r"drona|drone")


def _plain(text: str) -> str:
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()


def _norm(path: str) -> str:
    return os.path.normcase(path)


def _note(visuals: dict, path: str) -> str:
    v = (visuals or {}).get(path)
    return _plain(getattr(v, "note", "")) if v is not None else ""


# ---------------------------------------------------------------------------
# filtrul anti-horă
# ---------------------------------------------------------------------------

def hora_clips(base, spans, visuals: dict) -> Set[str]:
    """Clipurile de horă / dans popular: după numele momentului sau al fișierului, descrierea AI a cadrului sau cuvintele
    auzite în timpul clipului (strigăturile / anunțul). Detecția nu e sigură: o horă nedescrisă și neanunțată scapă."""
    heard = [(s.start, s.end) for s in spans if HORA_RE.search(_plain(s.text))]
    out = set()
    for c in base.items:
        if c.kind != "video":
            continue
        if HORA_RE.search(_plain(c.moment + " " + c.media.filename)) or HORA_RE.search(_note(visuals, c.media.path)):
            out.add(_norm(c.media.path))
        elif PARTY_RE.search(_plain(c.moment)):
            lo, hi = c.record_sec, c.record_sec + c.length_sec
            if any(a < hi + 30 and b > lo - 30 for a, b in heard):
                out.add(_norm(c.media.path))
    return out


def plan_hora(plan, hora: Set[str]) -> List[Tuple[float, float]]:
    """Intervalele de pe timeline în care imaginea e de horă: acolo nu intră muzica din afară."""
    return [(i.record_sec, i.record_sec + i.length_sec) for i in plan.items
            if i.kind == "video" and _norm(i.media.path) in hora]


# ---------------------------------------------------------------------------
# rezervorul: cadrele cu cel mai mare scor vizual / emoțional
# ---------------------------------------------------------------------------

def shot_score(path: str, visuals: dict, stars: int = 0) -> float:
    v = (visuals or {}).get(path)
    s = 10.0 * stars
    if v is None:
        return s
    s += v.quality / 2.0 + (4.0 if v.emotional else 0.0) + (2.0 if v.people else 0.0)
    s += 3.0 if FUN_RE.search(_plain(v.note)) else 0.0
    s += 1.0 if v.camera not in ("static", "") else 0.0
    return s


@dataclass
class Pick:
    clip: object          # clipul video din planul de bază
    at: float             # secunda din fișier
    length: float
    score: float

    @property
    def base_t(self) -> float:
        return self.clip.record_sec + (self.at - self.clip.src_in_sec)


class Reservoir:
    def __init__(self, base, visuals: dict, stars_of: Callable, hora: Set[str], used: Sequence = ()):
        self.visuals, self.stars_of, self.hora = visuals or {}, stars_of, hora
        self.clips = [c for c in base.items if c.kind == "video" and _norm(c.media.path) not in hora]
        self.used: Dict[str, List[Tuple[float, float]]] = {}
        for it in used:
            if it.kind == "video":
                self.used.setdefault(_norm(it.media.path), []).append((it.src_in_sec, it.src_in_sec + it.length_sec))

    def free(self, c, length: float) -> Optional[float]:
        """Un început liber în clip pentru `length` secunde, cât mai spre mijloc."""
        lo, hi = c.src_in_sec, c.src_in_sec + c.length_sec - length
        if hi < lo - 1e-6:
            return None
        busy = self.used.get(_norm(c.media.path), [])
        mid = (lo + hi) / 2
        for x in sorted([mid, lo, hi] + [b for _a, b in busy], key=lambda x: abs(x - mid)):
            if lo - 1e-6 <= x <= hi + 1e-6 and all(x + length <= a or x >= b for a, b in busy):
                return x
        return None

    def take(self, length: float, count: int, want: Callable = lambda c: True, reuse: bool = False) -> List[Pick]:
        found = []
        for c in self.clips:
            if not want(c):
                continue
            score = shot_score(c.media.path, self.visuals, self.stars_of(c.media))
            if score <= 0:
                continue
            if reuse:
                x = c.src_in_sec + max(0.0, (c.length_sec - length) / 2) if c.length_sec >= length else None
            else:
                x = self.free(c, length)
            if x is not None:
                found.append(Pick(c, x, length, score))
        found.sort(key=lambda p: (-p.score, p.base_t))
        out = found[:count]
        for p in out:
            self.used.setdefault(_norm(p.clip.media.path), []).append((p.at, p.at + p.length))
        return out


# ---------------------------------------------------------------------------
# lucrul cu planul
# ---------------------------------------------------------------------------

def open_gap(plan, at: float, length: float) -> None:
    """Face loc pe timeline la `at`: tot ce e după se mută cu `length`; ce trece peste `at` se taie în două."""
    items = []
    for it in plan.items:
        a, b = it.record_sec, it.record_sec + it.length_sec
        if a >= at - 1e-6:
            items.append(replace(it, record_sec=a + length))
        elif b <= at + 1e-6:
            items.append(it)
        else:
            items.append(replace(it, length_sec=at - a, fade_out_frames=0))
            items.append(replace(it, record_sec=at + length, src_in_sec=it.src_in_sec + (at - a) * it.speed,
                                 length_sec=b - at, xfade_frames=0))
    plan.items = items
    moments = []
    for m in plan.moments:
        a, b = m.record_sec, m.record_sec + m.length_sec
        if a >= at - 1e-6:
            moments.append(replace(m, record_sec=a + length))
        elif b <= at + 1e-6:
            moments.append(m)
        else:
            moments.append(replace(m, length_sec=at - a))
            moments.append(replace(m, record_sec=at + length, length_sec=b - at))
    plan.moments = moments
    plan.total_seconds += length


def _track(plan, key: str) -> int:
    if key not in plan.audio_tracks:
        plan.audio_tracks.append(key)
    return plan.audio_tracks.index(key) + 1


def place(plan, base, picks: Sequence[Pick], at: float, sound: bool = True) -> float:
    """Pune cadrele unul după altul pe V1 (cu sunetul camerei lor). Întoarce secunda de după ultimul."""
    video_key = plan.video_tracks[0] if plan.video_tracks else "Video"
    if not plan.video_tracks:
        plan.video_tracks = [video_key]
    cams = {_norm(i.media.path): i for i in base.items
            if i.kind == "audio" and i.media.file_type == "Video" and i.track_key.startswith("Camera · ")}
    have = next((i.track_key for i in plan.items if i.kind == "audio" and i.media.file_type == "Video" and i.enabled),
                "Camera · Video")
    pos = at
    for p in picks:
        c = p.clip
        plan.items.append(replace(c, record_sec=pos, src_in_sec=p.at, length_sec=p.length, track_key=video_key,
                                  track_index=1, sync_info="regie curs", link_key="", speed=1.0, transition_frames=0))
        cam = cams.get(_norm(c.media.path))
        if sound and cam is not None:
            bt = p.base_t
            plan.items.append(replace(cam, record_sec=pos, src_in_sec=cam.src_in_sec + (bt - cam.record_sec),
                                      length_sec=p.length, track_key=have, track_index=_track(plan, have),
                                      link_key="", speed=1.0, gain_db=0.0))
        pos += p.length
    return pos


def overlay(plan, pick: Pick, at: float, why: str) -> None:
    """Un cadru pe pista de B-roll (doar imagine, peste V1); sunetul de dedesubt rămâne neatins."""
    if BROLL_TRACK not in plan.video_tracks:
        if not plan.video_tracks:
            plan.video_tracks = ["Video"]
        plan.video_tracks.append(BROLL_TRACK)
    plan.items.append(replace(pick.clip, record_sec=at, src_in_sec=pick.at, length_sec=pick.length, track_key=BROLL_TRACK,
                              track_index=plan.video_tracks.index(BROLL_TRACK) + 1, sync_info=why, link_key="",
                              speed=1.0, transition_frames=0))


def _free_overlay(plan, a: float, b: float) -> bool:
    return all(not (i.record_sec < b and i.record_sec + i.length_sec > a) for i in plan.items
               if i.kind == "video" and i.track_key == BROLL_TRACK)


def _moment_at(plan, t: float) -> str:
    return next((m.name for m in plan.moments if m.record_sec - 1e-6 <= t < m.record_sec + m.length_sec), "")


def _offsets(base) -> Dict[str, float]:
    return {_norm(c.media.path): c.record_sec - c.src_in_sec for c in base.items if c.kind == "video"}


# ---------------------------------------------------------------------------
# hook, final, valuri
# ---------------------------------------------------------------------------

def key_line(spans) -> Optional[object]:
    """Replica-cheie pentru hook: o frază scurtă de jurământ / declarație."""
    found = [s for s in spans if VOW_RE.search(_plain(s.text)) and 2.0 <= s.end - s.start <= 9.0]
    return max(found, key=lambda s: (bool(IMPACT_RE.search(_plain(s.text))), s.end - s.start)) if found else None


def add_hook(plan, base, res: Reservoir, spans, notes: List[str]) -> float:
    picks = res.take(HOOK_SHOT, int(round(HOOK_SECONDS / HOOK_SHOT)),
                     lambda c: not DRONE_RE.search(_plain(c.media.filename)))
    drone = res.take(HOOK_SHOT + 1.0, 1, lambda c: getattr(c.media, "is_drone", False), reuse=True)
    picks = drone + picks
    total = sum(p.length for p in picks)
    if total < 15.0:
        notes.append("Regie curs: prea puține cadre cu scor pentru hook (sub 15 s) — fără hook.")
        return 0.0
    picks = picks[:1] + sorted(picks[1:], key=lambda p: p.score)         # crește spre cel mai puternic
    open_gap(plan, 0.0, total)
    place(plan, base, picks, 0.0, sound=False)
    plan.moments.insert(0, _span(HOOK_MOMENT, 0.0, total, "Yellow"))
    line = key_line(spans)
    said = False
    if line is not None:
        for au in base.items:
            if au.kind == "audio" and au.media.file_type == "Audio" and \
                    getattr(au.media, "audio_category", "") in ("Lavaliera", "DJ") and \
                    au.record_sec <= line.start and au.record_sec + au.length_sec >= line.end:
                length = min(line.end - line.start, total - 4.0)
                plan.items.append(replace(au, record_sec=max(0.0, (total - length) / 2),
                                          src_in_sec=au.src_in_sec + (line.start - au.record_sec), length_sec=length,
                                          track_index=_track(plan, au.track_key), whole_start=None, link_key="",
                                          gain_db=0.0))
                said = True
                break
    notes.append(f"Regie curs — Hook: {total:.0f} s, {len(picks)} cadre din rezervor"
                 + (f", cu replica „{line.text.strip()[:60]}”." if said else ", fără replică-cheie găsită în transcriere."))
    return total


def _span(name, start, length, color):
    from resolve_timeline import MomentSpan
    return MomentSpan(name, start, length, color)


def add_finale(plan, base, res: Reservoir, notes: List[str]) -> float:
    couple = res.take(FINAL_SHOT, FINAL_COUPLE, lambda c: bool(PHOTO_RE.search(_plain(c.moment))), reuse=True)
    need = int(round((FINAL_SECONDS - len(couple) * FINAL_SHOT) / FINAL_SHOT))
    fun = res.take(FINAL_SHOT, need, lambda c: bool(PARTY_RE.search(_plain(c.moment))))
    picks = sorted(fun, key=lambda p: p.score) + couple                  # crescendo, apoi mirii
    total = sum(p.length for p in picks)
    if total < FINAL_MIN:
        notes.append(f"Regie curs: material de final prea puțin ({total:.0f} s din {FINAL_MIN:.0f}) — fără crescendo.")
        return 0.0
    start = plan.total_seconds
    place(plan, base, picks, start)
    plan.total_seconds = start + total
    plan.moments.append(_span(FINAL_MOMENT, start, total, "Yellow"))
    notes.append(f"Regie curs — Final în crescendo: {total:.0f} s ({len(fun)} cadre de bucurie, {len(couple)} cu mirii "
                 "din ședința foto).")
    return total


def talk_runs(speech: Sequence[Tuple[float, float]], join: float = 3.0) -> List[Tuple[float, float]]:
    out: List[List[float]] = []
    for a, b in sorted(speech):
        if out and a - out[-1][1] < join:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def add_waves(plan, base, res: Reservoir, speech: Sequence[Tuple[float, float]], notes: List[str]) -> int:
    """Vorbire peste 90 s fără oprire (în afara bisericii) → un bloc vizual de ~36 s la o tăietură de după ~75 s."""
    offsets, done, todo = _offsets(base), 0, []
    for a, b in talk_runs(speech):
        t = a
        while b - t > TALK_MAX:
            cuts = [i for i in plan.items if i.kind == "video" and i.track_index == 1
                    and t + 45 <= i.record_sec <= min(b - 20, t + TALK_MAX)]
            if not cuts:
                break
            cut = min(cuts, key=lambda i: abs(i.record_sec - (t + TALK_AT)))
            todo.append(cut)
            t = cut.record_sec
    for cut in sorted(todo, key=lambda i: -i.record_sec):                # de la coadă: pozițiile rămân valabile
        at = cut.record_sec
        moment = _moment_at(plan, at)
        if not moment or CHURCH_RE.search(_plain(moment)):
            continue
        now = offsets.get(_norm(cut.media.path), 0.0) + cut.src_in_sec   # doar cadre filmate înainte (cauză → efect)
        picks = res.take(WAVE_SHOT, int(round(WAVE_SECONDS / WAVE_SHOT)),
                         lambda c: c.moment == moment and now - WAVE_NEAR <= c.record_sec <= now)
        total = sum(p.length for p in picks)
        if total < 30.0:
            continue
        open_gap(plan, at, total)
        place(plan, base, sorted(picks, key=lambda p: p.base_t), at)
        done += 1
    if done:
        notes.append(f"Regie curs — Valuri: {done} blocuri vizuale după porțiuni lungi de vorbire.")
    return done


# ---------------------------------------------------------------------------
# B-roll: discursuri, jurăminte în spirală, primul dans
# ---------------------------------------------------------------------------

def add_broll(plan, base, res: Reservoir, rule: Callable, notes: List[str]) -> int:
    """Peste fiecare salt din sunetul discursului (pauză / bâlbă scoasă) pune pe B-roll o reacție din apropiere."""
    offsets = _offsets(base)
    voices: Dict[str, list] = {}
    for it in plan.items:
        if it.kind == "audio" and it.enabled and it.media.file_type == "Audio" and \
                getattr(it.media, "audio_category", "") in ("Lavaliera", "DJ"):
            voices.setdefault(it.track_key, []).append(it)
    cuts = set()
    for items in voices.values():
        items.sort(key=lambda i: i.record_sec)
        for a, b in zip(items, items[1:]):
            joined = abs(a.record_sec + a.length_sec - b.record_sec) < 0.1
            jump = b.src_in_sec - (a.src_in_sec + a.length_sec)
            if joined and (abs(jump) > 0.4 or _norm(a.media.path) != _norm(b.media.path)):
                cuts.add(round(b.record_sec, 2))
    n = 0
    for t in sorted(cuts):
        under = next((i for i in plan.items if i.kind == "video" and i.track_index == 1
                      and i.record_sec <= t < i.record_sec + i.length_sec), None)
        at = t - BROLL_SECONDS / 2
        if under is None or at < 0 or not _free_overlay(plan, at - 1, at + BROLL_SECONDS + 1):
            continue
        moment = _moment_at(plan, t)
        now = offsets.get(_norm(under.media.path), 0.0) + under.src_in_sec
        windows, barriers = rule(moment) or ((60.0,), [])
        lo = max((b for b in barriers if b <= now), default=float("-inf"))
        hi = min((b for b in barriers if b > now), default=float("inf"))
        for w in windows:
            picks = res.take(BROLL_SECONDS, 1, lambda c: c.moment == moment
                             and _norm(c.media.path) != _norm(under.media.path)
                             and max(lo, now - w) <= c.record_sec <= min(hi, now + w))
            if picks:
                overlay(plan, picks[0], at, "B-roll de reacție")
                n += 1
                break
    if n:
        notes.append(f"Regie curs — B-roll: {n} reacții pe V2 peste tăieturile din discursuri.")
    return n


def add_spiral(plan, base, res: Reservoir, spans_on_plan: Sequence[Tuple[float, str]], notes: List[str]) -> int:
    """La jurăminte: peste vorbire, cadre din pregătiri / ședința foto, tot mai rar până la punctul culminant."""
    church = [m for m in plan.moments if CHURCH_RE.search(_plain(m.name))]
    for m in church:
        lo, hi = m.record_sec, m.record_sec + m.length_sec
        vows = [t for t, text in spans_on_plan if lo <= t < hi and VOW_RE.search(_plain(text))]
        if not vows:
            continue
        start = vows[0]
        peaks = [t for t, text in spans_on_plan if start + 30 <= t < hi and CLIMAX_RE.search(_plain(text))]
        end = min([hi, start + SPIRAL_MAX] + peaks[:1])
        if end - start < 30:
            continue
        wide = res.take(3.5, 1, lambda c: c.moment == m.name and getattr(res.visuals.get(c.media.path), "shot", "") == "wide",
                        reuse=True)
        if wide and _free_overlay(plan, start, start + 3.5):
            overlay(plan, wide[0], start, "spirală: cadru larg")
        memories = res.take(SPIRAL_SHOT, 8, lambda c: bool(PREP_RE.search(_plain(c.moment)) or PHOTO_RE.search(_plain(c.moment))),
                            reuse=True)
        t, gap, n = start + 8.0, 7.0, 0
        limit = start + 0.7 * (end - start)                # ultima treime: doar prezentul
        for p in memories:
            if t + p.length > limit:
                break
            overlay(plan, p, t, "spirală: amintire")
            t, gap, n = t + p.length + gap, gap * 1.6, n + 1
        if n:
            notes.append(f"Regie curs — Spirală: {n} amintiri peste jurăminte, rărite spre punctul culminant.")
        return n
    notes.append("Regie curs: n-am găsit jurămintele în transcriere — fără spirală la ceremonie.")
    return 0


def add_first_dance(plan, res: Reservoir, notes: List[str]) -> int:
    dance = next((m for m in plan.moments if DANCE_RE.search(_plain(m.name))), None)
    if dance is None:
        return 0
    picks = res.take(SPIRAL_SHOT, 4, lambda c: bool(PREP_RE.search(_plain(c.moment))), reuse=True)
    t = dance.record_sec + 1.0
    n = 0
    for p in picks:
        if t + p.length > dance.record_sec + dance.length_sec:
            break
        overlay(plan, p, t, "spirală: dimineața, la primul dans")
        t, n = t + p.length, n + 1
    if n:
        notes.append(f"Regie curs — Primul dans: {n} cadre din pregătiri la început.")
    return n


# ---------------------------------------------------------------------------
# muzica
# ---------------------------------------------------------------------------

def offset_music_cuts(plan, music_key: str, fps: float = 25.0) -> int:
    """Lipiturile muzicii care cad pe o tăietură video se mută cu 16 cadre după ea (muzica rămâne în timp: piesa de
    dinainte cântă mai mult, cea de după intră mai târziu în același loc)."""
    cuts = [i.record_sec for i in plan.items if i.kind == "video"]
    music = sorted((i for i in plan.items if i.track_key == music_key), key=lambda i: i.record_sec)
    moved = 0
    for k in range(len(music) - 1):
        a, b = music[k], music[k + 1]
        join = b.record_sec
        if abs(a.record_sec + a.length_sec - join) > 0.05:
            continue
        if _norm(a.media.path) == _norm(b.media.path) and abs(a.src_in_sec + a.length_sec - b.src_in_sec) < 0.05:
            continue                                        # doar o schimbare de volum, nu o lipitură
        near = [c for c in cuts if abs(c - join) <= CUT_NEAR_FRAMES / fps]
        if not near:
            continue
        d = min(near, key=lambda c: abs(c - join)) + CUT_OFFSET_FRAMES / fps - join
        if d <= 0 or b.length_sec <= d + 0.5 or a.src_in_sec + a.length_sec + d > (a.media.duration or 0.0):
            continue
        new_a = replace(a, length_sec=a.length_sec + d)
        new_b = replace(b, record_sec=b.record_sec + d, src_in_sec=b.src_in_sec + d, length_sec=b.length_sec - d)
        plan.items[plan.items.index(a)] = new_a
        plan.items[plan.items.index(b)] = new_b
        music[k], music[k + 1] = new_a, new_b
        moved += 1
    return moved


def duck_ambient(plan, music_key: str) -> int:
    """Unde muzica merge la volum plin, ambianța sălii stă la −17 dB."""
    loud = [(i.record_sec, i.record_sec + i.length_sec) for i in plan.items
            if i.track_key == music_key and i.gain_db >= -0.5]
    n = 0
    for k, it in enumerate(plan.items):
        if it.kind != "audio" or it.track_key == music_key or not it.enabled:
            continue
        ambient = getattr(it.media, "audio_category", "") == "Sunet Ambiental" or it.media.file_type == "Video" \
            or "Ambiental" in it.track_key
        if not ambient or it.length_sec <= 0:
            continue
        lo, hi = it.record_sec, it.record_sec + it.length_sec
        under = sum(max(0.0, min(hi, b) - max(lo, a)) for a, b in loud)
        if under > 0.5 * it.length_sec:
            plan.items[k] = replace(it, gain_db=AMBIENT_DB)
            n += 1
    return n


def impact_times(plan, spans, base) -> List[float]:
    """Secundele de pe timeline în care se aude un moment de impact (aplauze / „vă declar soț și soție”)."""
    out = []
    hits = [s for s in spans if IMPACT_RE.search(_plain(s.text))]
    externals = {_norm(a.media.path): a.record_sec - a.src_in_sec for a in base.items
                 if a.kind == "audio" and a.media.file_type == "Audio"}
    for it in plan.items:
        if it.kind != "audio" or not it.enabled or _norm(it.media.path) not in externals:
            continue
        lo = externals[_norm(it.media.path)] + it.src_in_sec
        out += [it.record_sec + (s.start - lo) for s in hits if lo <= s.start < lo + it.length_sec]
    return sorted(set(round(t, 2) for t in out))


def spans_on_plan(plan, spans, base) -> List[Tuple[float, str]]:
    """(secunda de pe timeline, textul) pentru frazele care se aud în film."""
    externals = {_norm(a.media.path): a.record_sec - a.src_in_sec for a in base.items
                 if a.kind == "audio" and a.media.file_type == "Audio"}
    out = set()
    for it in plan.items:
        if it.kind != "audio" or not it.enabled or _norm(it.media.path) not in externals:
            continue
        lo = externals[_norm(it.media.path)] + it.src_in_sec
        out |= {(round(it.record_sec + max(0.0, s.start - lo), 1), s.text) for s in spans
                if lo - 0.5 <= s.start < lo + it.length_sec}
    return sorted(out)


# ---------------------------------------------------------------------------
# tot pachetul, pe Film Principal
# ---------------------------------------------------------------------------

def apply_film(plan, base, spans, speech, visuals: dict, stars_of: Callable, rule: Callable, notes: List[str],
               log: Callable[[str], None] = lambda m: None) -> Set[str]:
    """Modifică planul (fără muzică; ea se pune după). Întoarce clipurile de horă."""
    first = len(notes)
    hora = hora_clips(base, spans, visuals)
    res = Reservoir(base, visuals, stars_of, hora, plan.items)
    if not visuals:
        notes.append("Regie curs: fără analiza vizuală, rezervorul are doar clipurile cu stele.")
    add_waves(plan, base, res, speech, notes)
    add_broll(plan, base, res, rule, notes)
    add_spiral(plan, base, res, spans_on_plan(plan, spans, base), notes)
    add_first_dance(plan, res, notes)
    add_finale(plan, base, res, notes)
    add_hook(plan, base, res, spans, notes)                 # ultimul: mută tot restul după el
    notes.append(f"Regie curs — anti-horă: {len(hora)} clipuri de horă / dans popular găsite"
                 + (": rămân pe sunetul formației." if hora else " (după descrieri și cuvinte; verifică petrecerea)."))
    plan.items.sort(key=lambda i: (i.record_sec, i.kind != "video", i.track_index))
    plan.moments.sort(key=lambda m: m.record_sec)
    for line in notes[first:]:
        log(line)
    return hora
