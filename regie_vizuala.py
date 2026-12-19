"""
Varianta 08 · v8.2.0 — regia vizuală a Filmului Principal (fără PyQt).

1. `describe_clips`: ce e în cadru, cu AI-ul LOCAL (Ollama, aceleași modele ca la stele; nimic nu pleacă din PC):
   2 cadre pe clip (la 1/3 și 2/3) → subiectul (rochie, pantofi, machiaj…), mărimea cadrului (larg / mediu / detaliu),
   dacă se mișcă camera sau subiectul, dacă e un moment emoționant, calitatea. Cache local (descrierile sunt despre
   clienți: rămân în %LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\vizual, nu intră în repo).
2. `action_window`: unde se taie un clip (cutting on action), din curba de mișcare a lui `analiza_miscare.py` v2:
   In / Out în mijlocul unei mișcări constante (camera merge uniform sau subiectul face ceva), fără capetele unde camera
   pornește, se oprește sau stă înghețată.
3. `scene_plan`: mini-secvențele unei scene fără vorbire (Pregătiri): grupuri în ordinea cerută de utilizator, în
   fiecare subiect de la larg la detaliu, cel mult 4 cadre pe subiect, din unghiuri diferite; restul clipurilor bune =
   alternativele (V2 / V3, dezactivate).
"""

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from app_paths import local_dir, roaming_dir

CORRECTIONS_FILE = "regie_corectii.json"   # corecturile omului peste AI (subiectul / mărimea unui clip), ținute minte

# --- ce poate fi în cadru (cheile în engleză pentru model; textul românesc pentru tabel) ---
SUBJECTS: Dict[str, str] = {
    "venue": "locația (exterior / clădire)", "room": "camera / atmosfera", "makeup": "machiaj", "hair": "coafură",
    "dress": "rochia", "shoes": "pantofii", "rings": "verighetele", "perfume": "parfumul",
    "invitation": "invitația", "bouquet": "buchetul", "jewelry": "bijuterii", "accessories": "accesorii (voal…)",
    "dressing": "îmbrăcatul rochiei", "bride": "mireasa (look-ul)", "mirror": "mireasa în oglindă",
    "groom": "mirele", "people": "familie / prieteni / invitați", "other": "altceva",
    "suit": "costumul mirelui (nepurtat: pe umeraș, cămașa, cravata, butonii)", "couple": "mirii împreună",
}
SHOTS: Dict[str, str] = {"wide": "larg", "medium": "mediu", "close": "detaliu"}
SHOT_ORDER = {"wide": 0, "medium": 1, "close": 2}
PERSON_RE = re.compile(r"\b(bride|groom|woman|women|girl|man|men|person|people|hands?|she|her|he|his|mother|"
                       r"father|bridesmaids?|friends?|family|face|eyes?|lips|makeup|hair|smil\w*|makeup artist|hairdresser)\b", re.I)
PEOPLE_SUBJECTS = ("makeup", "hair", "dressing", "bride", "mirror", "people", "groom", "couple")
# detaliile statice (props): cel mult `max_props` cadre pe tot momentul (cererea utilizatorului: 3–4, nu 15)
PROP_SUBJECTS = ("dress", "shoes", "rings", "jewelry", "perfume", "invitation", "bouquet", "accessories", "suit")

# ordinea grupurilor la Pregătiri (aleasă de utilizator, 2026-12-16)
PREP_GROUPS: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("locatie", "1. Locația / atmosfera", ("venue", "room")),
    ("machiaj", "2. Machiaj și coafură", ("makeup", "hair")),
    ("detalii", "3. Detalii", ("dress", "shoes", "rings", "jewelry", "perfume", "invitation", "bouquet",
                               "accessories")),
    ("imbracat", "4. Îmbrăcatul rochiei", ("dressing",)),
    ("look", "5. Look-ul final", ("bride", "mirror")),
]
# Pregătirile mirelui
GROOM_GROUPS: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("locatie", "1. Locația / atmosfera", ("venue", "room")),
    ("detalii", "2. Detalii", ("suit", "shoes", "jewelry", "perfume", "accessories", "rings", "invitation",
                               "bouquet", "dress")),
    ("imbracat", "3. Îmbrăcatul", ("dressing",)),
    ("look", "4. Look-ul final", ("groom", "mirror", "people", "couple")),
]
# momentele care se desfășoară ca o poveste (First Look, ședința foto): ordinea filmării, fără grupuri
STORY_GROUPS: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("poveste", "În ordinea filmării", ("venue", "room", "groom", "bride", "mirror", "couple", "people", "dressing",
                                       "makeup", "hair", "dress", "suit", "shoes", "rings", "jewelry", "perfume",
                                       "invitation", "bouquet", "accessories")),
]
# v8.2.0: Restaurantul (fără vorbire): întâi locul, apoi detaliile decorului, apoi oamenii
RESTAURANT_GROUPS: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("locatie", "1. Locația / decorul", ("venue", "room")),
    ("detalii", "2. Detalii (mese, aranjamente)", ("accessories", "bouquet", "invitation", "jewelry", "rings", "dress",
                                                   "shoes", "perfume", "suit")),
    ("oameni", "3. Mirii și invitații", ("couple", "bride", "groom", "people", "mirror", "dressing", "makeup", "hair")),
]
OTHER_GROUP = ("altele", "Altele (doar alternative)", ("people", "groom", "other"))

VISION_SCHEMA = {
    "type": "object",
    "properties": {
        "subject": {"type": "string", "enum": list(SUBJECTS)},
        "shot": {"type": "string", "enum": list(SHOTS)},
        "camera": {"type": "string", "enum": ["static", "pan", "tilt", "push", "pull", "handheld"]},
        "subject_moves": {"type": "boolean"},
        "emotional": {"type": "boolean"},
        "bride_in_dress": {"type": "boolean"},
        "people": {"type": "boolean"},
        "quality": {"type": "integer", "minimum": 0, "maximum": 10},
        "note": {"type": "string"},
    },
    "required": ["subject", "shot", "camera", "subject_moves", "emotional", "bride_in_dress", "people", "quality",
                 "note"],
}

VISION_SYSTEM = (
    "You are an assistant editor for wedding films. You get 2 frames (at 1/3 and 2/3) from ONE video clip filmed "
    "during the wedding day. Describe the clip as an editor needs it, as JSON:\n"
    "- subject: the MAIN thing the shot shows. venue = building / exterior; room = the room and its atmosphere or "
    "decorations (balloons, letters, flowers, a window) with no detail in focus; makeup = make-up being applied, or "
    "the bride's face / portrait while still in a robe or getting ready; hair = hairstyling or the hairdo seen from "
    "behind; dress = the wedding dress NOT worn "
    "(hanging, laid out, fabric details); shoes; rings; perfume; invitation; bouquet; jewelry (earrings, necklace); "
    "accessories (veil, garter, hair pins); suit = the groom's suit, shirt, tie, bow tie or cufflinks NOT worn "
    "(hanging, laid out); dressing = the bride or the groom getting dressed: helped into the dress, buttoning a shirt, "
    "lacing, tying a tie, putting on cufflinks, shoes, a jacket or the veil; bride = the bride READY in her wedding dress (final look); mirror = the bride seen in "
    "a mirror; a box or tray with rings = rings; "
    "groom = the groom alone (portrait, ready); couple = the bride and the groom together; people = family / "
    "friends / guests; other.\n"
    "- shot: wide (whole room or whole person with space), medium (waist up, or an object with context), "
    "close (detail: a hand, an earring, shoes, fabric).\n"
    "- camera: how the camera moves between the 2 frames (static, pan, tilt, push = moving closer, pull = moving "
    "away, handheld = small shaky moves).\n"
    "- subject_moves: true if a person or object visibly moves (hands working, turning, walking).\n"
    "- emotional: true only for a real emotion (tears, big laughter, a hug, a parent seeing the bride).\n"
    "- bride_in_dress: true only if the bride is visibly WEARING the wedding dress (not a robe, not the dress on a "
    "hanger).\n"
    "- people: true if a person (or part of a person: hands, face) is visible.\n"
    "- quality: 0-10 how usable the shot is (subject sharp, nice composition). A shallow depth of field with a "
    "blurred background or foreground is GOOD, not a defect. The footage is flat / low-contrast log: do not lower "
    "the quality for that. Only if the MAIN subject is out of focus in both frames, or the image is shaky: <= 3.\n"
    "- note: max 8 words, what happens.")


@dataclass
class Visual:
    subject: str = "other"
    shot: str = "medium"
    camera: str = "static"
    subject_moves: bool = False
    emotional: bool = False
    quality: int = 5
    note: str = ""
    bride_in_dress: bool = False
    people: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "Visual":
        v = cls()
        v.subject = d.get("subject") if d.get("subject") in SUBJECTS else "other"
        v.shot = d.get("shot") if d.get("shot") in SHOTS else "medium"
        v.camera = d.get("camera") or "static"
        v.subject_moves = bool(d.get("subject_moves"))
        v.emotional = bool(d.get("emotional"))
        try:
            v.quality = max(0, min(10, int(d.get("quality", 5))))
        except (TypeError, ValueError):
            v.quality = 5
        v.note = str(d.get("note") or "")[:80]
        v.bride_in_dress = bool(d.get("bride_in_dress"))
        # câmpul „people” al modelului e nesigur (spune „nu” și când mireasa e în cadru): decide și descrierea lui,
        # fără textul scris în imagine (ex. literele „BRIDE”)
        bare = re.sub(r"['\"‘’“”][^'\"‘’“”]*['\"‘’“”]", " ", v.note)
        v.people = bool(d.get("people")) or bool(PERSON_RE.search(bare))
        # mireasa: în rochie = look-ul final; încă în halat = pregătiri (machiaj / coafură)
        if v.subject in ("bride", "mirror", "makeup", "hair", "groom", "couple") and not v.people:
            v.subject = "room" if v.shot == "wide" else "accessories"   # ex. literele „BRIDE”, o cutie: decor / detaliu
        elif v.subject in ("bride", "mirror") and not v.bride_in_dress:
            v.subject = "makeup"
        elif v.subject in ("makeup", "hair") and v.bride_in_dress:
            v.subject = "bride"
        if v.subject in ("venue", "room") and v.shot == "close":
            v.subject = "accessories"                    # un detaliu de decor nu e cadru de deschidere
        return v


def load_corrections() -> Dict[str, dict]:
    """{cale normcase: {"subject": ..., "shot": ...}} — ce a corectat omul la AI (ex. C0553 = verighete)."""
    try:
        with open(roaming_dir(CORRECTIONS_FILE), encoding="utf-8") as fh:
            return {os.path.normcase(k): v for k, v in (json.load(fh).get("clips") or {}).items()}
    except (OSError, ValueError):
        return {}


def save_corrections(corr: Dict[str, dict]) -> None:
    path = roaming_dir(CORRECTIONS_FILE)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"clips": corr}, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def apply_corrections(visuals: Dict[str, "Visual"], corr: Dict[str, dict]) -> Dict[str, "Visual"]:
    out = {}
    for path, v in visuals.items():
        c = corr.get(os.path.normcase(path))
        if c:
            v = Visual(**{**v.__dict__, **{k: c[k] for k in ("subject", "shot", "emotional", "quality") if k in c}})
            v.note = (v.note + " · corectat de tine").strip(" ·")
        out[path] = v
    return out


def vision_dir() -> str:
    return local_dir("vizual")


def _cache_path(path: str, model: str, cache_dir: Optional[str]) -> str:
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}|{model}|v2"
    return os.path.join(cache_dir or vision_dir(), hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20] + ".json")


def describe_clips(files, ffmpeg: str, model: Optional[str] = None, log: Callable[[str], None] = lambda m: None,
                   cancelled: Callable[[], bool] = lambda: False, chat=None,
                   cache_dir: Optional[str] = None) -> Dict[str, Visual]:
    """Descrierea vizuală a fiecărui clip video (MediaFile). Cele din cache nu se mai trimit la model."""
    import modul_ai_stele as ai
    from moment_detect import cached_frame
    model = model or ai.DEFAULT_MODEL
    chat = chat or ai.ollama_chat
    os.makedirs(cache_dir or vision_dir(), exist_ok=True)
    out: Dict[str, Visual] = {}
    todo = []
    for f in files:
        try:
            cp = _cache_path(f.path, model, cache_dir)
        except OSError:
            continue
        if os.path.exists(cp):
            with open(cp, encoding="utf-8") as fh:
                out[f.path] = Visual.from_dict(json.load(fh))
        else:
            todo.append((f, cp))
    if todo:
        log(f"Analiza vizuală (AI local, {model}): {len(todo)} clipuri noi, {len(out)} din cache ...")
    fails = 0
    for k, (f, cp) in enumerate(todo, 1):
        if cancelled():
            break
        dur = max(0.5, float(f.duration or 1.0))
        imgs = [p for p in (cached_frame(f.path, dur * q, ffmpeg) for q in (1 / 3, 2 / 3)) if p]
        if not imgs:
            continue
        try:
            ans = chat(model, VISION_SYSTEM, f"Clip: {f.filename}, {dur:.1f} s. Frame 1 at 1/3, frame 2 at 2/3.",
                       images=imgs, schema=VISION_SCHEMA)
            fails = 0
        except Exception as e:                        # Ollama căzut / model lipsă: oprește după câteva erori la rând
            fails += 1
            log(f"  ⚠ {f.filename}: {e}")
            if fails >= 5:
                log("Analiza vizuală oprită: 5 erori la rând.")
                break
            continue
        out[f.path] = Visual.from_dict(ans)
        tmp = cp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(ans, fh, ensure_ascii=False)
        os.replace(tmp, cp)
        if k % 10 == 0 or k == len(todo):
            log(f"  vizual: {k}/{len(todo)} clipuri")
    return out


# ---------------------------------------------------------------------------------------------------------------
# tăietura pe mișcare (cutting on action)
# ---------------------------------------------------------------------------------------------------------------

@dataclass
class Curve:
    """Curba de mișcare a unui clip, pe secunde din fișier (din `analiza_miscare.py` v2)."""
    fps: float
    cam: List[float]           # viteza camerei (px pe cadru de analiză, imagine de 160 px)
    cdx: List[float]
    cdy: List[float]
    zoom: List[float]
    subj: List[float]          # mișcarea subiectului (după ce s-a scos camera)
    moving: List[bool] = field(default_factory=list)   # camera chiar se mișcă (aceeași direcție ~1 s)
    net: List[float] = field(default_factory=list)     # viteza netă a camerei (px / s), doar unde se mișcă
    act: float = 0.15                                  # pragul de „acțiune” al subiectului (relativ la zgomot)

    @classmethod
    def from_motion(cls, d: Optional[dict]) -> Optional["Curve"]:
        if not d or "subj" not in d:
            return None
        cdx, cdy, z = d["cam_dx"], d["cam_dy"], d["cam_zoom"]
        fps = d.get("sample_fps", 5)
        cam = [(x * x + y * y) ** 0.5 + abs(zz) * 0.08 for x, y, zz in zip(cdx, cdy, z)]
        c = cls(fps, _smooth(cam), _smooth(cdx), _smooth(cdy), _smooth(z), _smooth(d["subj"]))
        # o mișcare reală de cameră are aceeași direcție ~1 s; zgomotul (cadru pe trepied, blur) sare în toate părțile
        h = max(2, int(round(fps * 0.6)))
        n = len(cdx)
        for i in range(n):
            a, b = max(1, i - h), min(n, i + h + 1)
            sx, sy, sz = sum(cdx[a:b]), sum(cdy[a:b]), sum(z[a:b])
            path = sum(cam[a:b]) or 1e-6
            secs = max(1e-6, (b - a) / fps)
            net = ((sx * sx + sy * sy) ** 0.5 + abs(sz) * 0.08) / secs
            ok = net >= MOVE_MIN and ((sx * sx + sy * sy) ** 0.5 + abs(sz) * 0.08) / path >= 0.6
            c.moving.append(ok)
            c.net.append(net if ok else 0.0)
        q = sorted(c.subj)
        c.act = max(0.15, 1.5 * q[len(q) // 5]) if q else 0.15
        return c

    def idx(self, t: float) -> int:
        return max(0, min(len(self.cam) - 1, int(round(t * self.fps))))

    def seg(self, a: float, b: float) -> Tuple[int, int]:
        return self.idx(a), max(self.idx(a) + 1, self.idx(b))

    def direction(self, a: float, b: float) -> Optional[str]:
        i, j = self.seg(a, b)
        x, y = sum(self.cdx[i:j]), sum(self.cdy[i:j])
        z = sum(self.zoom[i:j])
        if max(abs(x), abs(y)) < 2.0 and abs(z) < 15:
            return None
        if abs(z) * 0.15 > max(abs(x), abs(y)):
            return "apropiere" if z > 0 else "depărtare"
        if abs(x) >= abs(y):
            return "dreapta" if x < 0 else "stânga"     # imaginea fuge spre stânga = camera merge spre dreapta
        return "jos" if y < 0 else "sus"


def _smooth(xs: List[float], k: int = 2) -> List[float]:
    """Mediană pe 2k+1 puncte (scoate salturile izolate ale fluxului optic)."""
    out = []
    for i in range(len(xs)):
        w = sorted(xs[max(0, i - k):i + k + 1])
        out.append(w[len(w) // 2])
    return out


MOVE_MIN = 0.8         # px / s (imagine de 160 px ≈ 20 px / s în 4K): sub atât camera „stă”


@dataclass
class Window:
    start: float               # secunde în fișier
    end: float
    score: float
    kind: str                  # „mișcare de cameră” / „acțiune în cadru” / „cadru static”
    direction: Optional[str]   # direcția camerei în ultima parte (pentru legarea cu următorul cadru)
    dir_in: Optional[str]      # direcția camerei la început


def action_window(curve: Optional[Curve], duration: float, length: float, target: Optional[float] = None,
                  edge: float = 0.5) -> Window:
    """Bucata de `length` s din clip (secunde în fișier) tăiată pe mișcare: camera are în toată bucata aceeași stare
    (se mișcă uniform, fără pornire / oprire, sau stă și subiectul face ceva la ambele capete); se evită primele / ultimele
    `edge` s (camera pornește / se oprește la înregistrare) și cadrele înghețate. Fără curbă: mijlocul clipului."""
    lo, hi = min(edge, max(0.0, duration - length) / 2), max(0.0, duration - length - min(edge, duration / 4))
    hi = max(lo, hi)
    mid = (lo + hi) / 2 if target is None else min(max(lo, target - length / 2), hi)
    if curve is None or len(curve.cam) < 4:
        return Window(mid, mid + length, 0.0, "fără analiză", None, None)
    best = None
    steps = max(1, int((hi - lo) / 0.2))
    for k in range(steps + 1):
        x = lo + (hi - lo) * k / steps
        i, j = curve.seg(x, x + length)
        net, subj = curve.net[i:j + 1], curve.subj[i:j + 1]
        moving = curve.moving[i:j + 1]
        frac = sum(moving) / len(moving)
        e = max(1, len(net) // 5)                       # capetele bucății (~20%)
        if frac >= 0.85:                                 # camera se mișcă în toată bucata
            mv = [x for x in net if x > 0]
            mean = sum(mv) / len(mv)
            var = (sum((x - mean) ** 2 for x in mv) / len(mv)) ** 0.5 / max(mean, 1e-3)
            score, kind = 3.0 - 2.0 * min(1.0, var), "mișcare de cameră"
            if not all(moving[:e] + moving[-e:]):        # pornește / se oprește chiar la tăietură
                score -= 1.5
        elif frac <= 0.15:                               # camera stă: contează acțiunea din cadru la tăieturi
            s0, s1 = sum(subj[:e]) / e, sum(subj[-e:]) / e
            act = min(s0, s1) / curve.act
            score, kind = min(2.6, 0.6 + act), ("acțiune în cadru" if act >= 1 else "cadru static")
        else:                                            # camera și se mișcă, și stă în bucată
            m0, m1 = sum(moving[:e]) / e, sum(moving[-e:]) / e
            if m0 >= 0.5 and m1 >= 0.5:                  # tăieturile cad tot în mișcare: acceptabil
                score, kind = 1.6, "mișcare de cameră (cu o pauză)"
            else:                                        # o tăietură cade unde camera pornește / se oprește
                score, kind = 0.3 + 0.6 * (m0 + m1), "camera pornește / se oprește"
        score -= 0.4 * abs((x + length / 2) - (mid + length / 2)) / max(1.0, duration)
        if best is None or score > best[0]:
            best = (score, x, kind)
    s, x, kind = best
    tail = min(0.8, length / 3)
    return Window(x, x + length, s, kind, curve.direction(x + length - tail, x + length), curve.direction(x, x + tail))


def trim_stops(curve: Optional[Curve], w: Window, speed: float = 1.0, min_tl: float = 3.5,
               max_cut: float = 0.8) -> Tuple[Window, str]:
    """Taie capătul (capetele) unde camera pornește / se oprește: tăietura se mută spre interior până unde camera chiar
    se mișcă (cel mult `max_cut` s), fără ca bucata să scadă sub `min_tl` s pe timeline. Întoarce (bucata, ce s-a tăiat)."""
    if curve is None or not curve.moving:
        return w, ""
    i, j = curve.seg(w.start, w.end)
    mv = curve.moving[i:j + 1]
    e = max(1, len(mv) // 5)
    if sum(mv) == 0 or (all(mv[:e]) and all(mv[-e:])):
        return w, ""
    room = max(0.0, (w.end - w.start) - min_tl * speed)
    start, end, done = w.start, w.end, []
    step = 1.0 / curve.fps
    if not all(mv[:e]):                              # pornește: tăietura de intrare după pornire
        k = next((n for n, m in enumerate(mv) if m), 0)
        cut = min(k * step, max_cut, room)
        if cut >= 0.1:
            start += cut
            room -= cut
            done.append(f"−{cut:.1f} s la început")
    if not all(mv[-e:]):                             # se oprește: tăietura de ieșire înainte de oprire
        k = next((n for n, m in enumerate(reversed(mv)) if m), 0)
        cut = min(k * step, max_cut, room)
        if cut >= 0.1:
            end -= cut
            done.append(f"−{cut:.1f} s la sfârșit")
    if not done:
        return w, ""
    return Window(start, end, w.score, w.kind, w.direction, w.dir_in), ", ".join(done)


# ---------------------------------------------------------------------------------------------------------------
# mini-secvențele unei scene
# ---------------------------------------------------------------------------------------------------------------

@dataclass
class Shot:
    clip: object               # PlacedClip (din planul de bază)
    visual: Visual
    window: Window
    group: str
    speed: float = 1.0
    why: str = ""

    @property
    def tl_len(self) -> float:
        return (self.window.end - self.window.start) / self.speed


@dataclass
class ScenePlan:
    moment: str
    budget: float
    shots: List[Shot] = field(default_factory=list)          # V1, în ordine
    alternatives: List[Shot] = field(default_factory=list)   # V2 / V3, dezactivate, în ordinea filmării
    dropped: List[Tuple[object, str]] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


def group_of(v: Visual, groups=PREP_GROUPS) -> Tuple[str, str]:
    for key, label, subs in groups:
        if v.subject in subs:
            return key, label
    return OTHER_GROUP[0], OTHER_GROUP[1]


def _similar(a, b, thumbs: Callable[[object], List[List[int]]], corr) -> float:
    return max((corr(x, y) for x in thumbs(a) for y in thumbs(b)), default=0.0)


def groups_for(moment: str):
    """Grupurile unei scene după numele momentului: pregătirile miresei / ale mirelui (grupuri în ordinea cerută),
    Restaurantul pe grupuri (locul → detaliile → oamenii), altfel povestea în ordinea filmării (First Look, ședința
    foto, Întâmpinarea)."""
    n = _plain(moment)
    if re.search(r"pregatir|getting.?ready|detali", n):
        if re.search(r"mire(?!as)|groom", n) and not re.search(r"mireas|bride", n):
            return GROOM_GROUPS
        return PREP_GROUPS
    if re.search(r"restaurant|recept", n):
        return RESTAURANT_GROUPS
    return STORY_GROUPS


def _plain(text: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", (text or "").lower()) if not unicodedata.combining(ch))


def is_jump(a: "Shot", b: "Shot", thumbs, corr, threshold: float = 0.85) -> bool:
    """Jump cut: două cadre la rând cu același subiect ȘI aceeași mărime, sau din practic același unghi."""
    if a.visual.subject == b.visual.subject and a.visual.shot == b.visual.shot:
        return True
    return _similar(a.clip, b.clip, thumbs, corr) >= threshold


def order_shots(desired: List["Shot"], prev: Optional["Shot"], thumbs, corr, threshold: float = 0.85
                ) -> Tuple[List["Shot"], List["Shot"]]:
    """Ordinea fără jump cut-uri: se ia pe rând primul cadru din ordinea dorită care NU face jump cut cu cel de dinainte
    (așa se întrepătrund subiectele: machiaj mediu → coafură mediu → machiaj detaliu…). Ce nu se mai poate lega deloc
    iese de pe V1 (rămâne alternativă): cel mai bun dintre cadrele asemănătoare e deja pus. Întoarce (ordinea, scoasele)."""
    left, out, out_of_v1 = list(desired), [], []
    last = prev
    while left:
        k = next((i for i, sh in enumerate(left) if last is None or not is_jump(last, sh, thumbs, corr, threshold)),
                 None)
        if k is None:
            out_of_v1.append(left.pop(0))
            continue
        sh = left.pop(k)
        out.append(sh)
        last = sh
    return out, out_of_v1


def _peak(curve: Optional[Curve], a: float, b: float) -> Optional[Tuple[float, float]]:
    """(secunda, valoarea) celui mai puternic gest al subiectului în [a, b] (camera scoasă)."""
    if curve is None or b - a < 0.2:
        return None
    i, j = curve.seg(a, b)
    vals = curve.subj[i:j + 1]
    if not vals:
        return None
    k = max(range(len(vals)), key=lambda n: vals[n])
    return (i + k) / curve.fps, vals[k]


def match_action(a: "Shot", b: "Shot", curves: Dict[str, Optional[Curve]], min_shot: float = 3.5,
                 reach: float = 1.0, gap: float = 120.0) -> bool:
    """Racordul în mișcare: două cadre la rând cu aceeași acțiune din încadraturi diferite (același subiect, filmate la
    cel mult `gap` s una de alta, subiectul se mișcă în amândouă). Tăietura se pune în mijlocul gestului: primul cadru se
    termină pe vârful de mișcare, al doilea începe chiar înainte de vârful lui, ca gestul să continue. True = s-a legat."""
    if a.speed != 1.0 or b.speed != 1.0 or a.visual.subject != b.visual.subject or a.visual.shot == b.visual.shot:
        return False
    if not (a.visual.subject_moves and b.visual.subject_moves):
        return False
    if abs(b.clip.record_sec - a.clip.record_sec) > gap + a.clip.length_sec:
        return False
    ca, cb = curves.get(a.clip.media.path), curves.get(b.clip.media.path)
    if ca is None or cb is None:
        return False
    wa, wb = a.window, b.window
    pa = _peak(ca, max(0.7 + min_shot, wa.start + min_shot - reach), min(wa.end + reach, a.clip.length_sec - 0.3))
    pb = _peak(cb, max(0.3, wb.start - 1.5 * reach), min(wb.start + 1.5 * reach, b.clip.length_sec - min_shot - 0.3))
    if not pa or not pb or pa[1] < 1.5 * ca.act or pb[1] < 1.5 * cb.act:
        return False                                   # nu e un gest clar în ambele: tăietura rămâne pe mișcare
    lb = wb.end - wb.start
    nb = max(0.3, pb[0] - 0.12)                        # al doilea cadru intră cu ~3 cadre înainte de vârf
    if nb + lb > b.clip.length_sec - 0.3:
        lb = b.clip.length_sec - 0.3 - nb
    sa = max(0.5, min(wa.start, pa[0] - min_shot))     # primul cadru poate începe mai devreme, ca să țină destul
    if pa[0] - sa < min_shot - 1e-6 or lb < min_shot:
        return False
    a.window = Window(sa, pa[0], wa.score, wa.kind, wa.direction, wa.dir_in)
    b.window = Window(nb, nb + lb, wb.score, wb.kind, wb.direction, wb.dir_in)
    return True


def scene_plan(moment: str, clips: List, visuals: Dict[str, Visual], curves: Dict[str, Optional[Curve]],
               budget: float, thumbs: Callable[[object], List[List[int]]], corr, stars_of,
               min_shot: float = 3.5, shot_len: float = 4.5, max_per_subject: int = 4,
               timeline_fps: float = 25.0, min_quality: int = 4, dup_threshold: float = 0.92,
               groups=None, max_shot: float = 6.0, drop_below: int = 3,
               corrections: Optional[Dict[str, dict]] = None, max_props: int = 4,
               jump_threshold: float = 0.85, people_per_size: int = 6, people_cap: int = 12,
               size_flow: Optional[dict] = None) -> ScenePlan:
    """Planul unei scene fără vorbire: cadrele pe grupuri (sau povestea în ordinea filmării), în fiecare subiect
    mini-secvențe larg → mediu → detaliu, tăiate pe mișcare, cât încape în `budget` secunde pe timeline.
    Reguli (cererea utilizatorului): niciodată două cadre la rând cu același subiect și aceeași mărime (sau din același
    unghi); detaliile statice (props) cel mult `max_props` pe moment; racord pe acțiune între cadrele aceleiași acțiuni;
    capetele unde camera pornește / se oprește tăiate. Slow-Mo NU se pune aici (vezi `apply_slowmo`, pe tot filmul).
    Restul clipurilor bune devin alternative."""
    groups = groups or groups_for(moment)
    story = groups is STORY_GROUPS
    plan = ScenePlan(moment, budget)
    visuals = apply_corrections(visuals, corrections or {})
    usable, info = [], {}
    for c in clips:
        v = visuals.get(c.media.path)
        if v is None:
            plan.dropped.append((c, "fără analiză vizuală"))
            continue
        if v.quality < drop_below:
            plan.dropped.append((c, f"calitate {v.quality}/10 ({v.note})"))
            continue
        usable.append(c)
        info[id(c)] = (v,) + group_of(v, groups)
    # fără cadre de locație: cel mai bun cadru larg fără oameni (rochia în cameră, decorul) deschide scena
    if not story and groups and not any(info[id(c)][1] == groups[0][0] for c in usable):
        wide = [c for c in usable if info[id(c)][0].shot == "wide" and not info[id(c)][0].people
                and info[id(c)][0].quality >= min_quality]
        for c in sorted(wide, key=lambda c: -info[id(c)][0].quality)[:2]:
            v = info[id(c)][0]
            info[id(c)] = (v, groups[0][0], groups[0][1])
            v.note = (v.note + " · cadru de deschidere").strip(" ·")

    def window_for(c, length):
        return action_window(curves.get(c.media.path), c.length_sec, length,
                             (getattr(c.media, "wow_at", None) if stars_of(c.media) else None), edge=0.7)

    # candidații pe subiect: cei mai buni întâi (stele, calitate, mișcare bună), unghiuri diferite
    by_subject: Dict[str, List] = {}
    for c in usable:
        by_subject.setdefault(info[id(c)][0].subject, []).append(c)
    picked_by_subject: Dict[str, List[Shot]] = {}
    for subj, cs in by_subject.items():
        ranked = []
        for c in cs:
            v = info[id(c)][0]
            if v.quality < min_quality:                  # calitate slabă: doar ca alternativă
                continue
            w = window_for(c, min(shot_len, c.length_sec))
            ranked.append((stars_of(c.media) * 3 + v.quality + w.score + (2 if v.emotional else 0), c, v, w))
        ranked.sort(key=lambda r: -r[0])
        # obiectele (rochie, pantofi…): un singur cadru pe mărime (cel mai bun) — două close-up-uri cu pantofii ar fi
        # jump cut; oamenii în acțiune (machiaj, îmbrăcat…) sunt momente diferite: până la 6 pe mărime (ordinea le
        # întrepătrunde cu alte subiecte, deci tot fără jump cut)
        people = subj in PEOPLE_SUBJECTS
        cap = people_cap if people else min(max_per_subject, 3)
        size_cap = people_per_size if people else 1
        chosen: List[Shot] = []
        for _s, c, v, w in ranked:
            if c.length_sec < min_shot:
                continue
            if any(_similar(c, o.clip, thumbs, corr) >= dup_threshold for o in chosen):
                continue                                 # același unghi ca unul deja ales → alternativă
            if sum(1 for o in chosen if o.visual.shot == v.shot) >= size_cap:
                continue
            chosen.append(Shot(c, v, w, info[id(c)][1]))
            if len(chosen) >= cap:
                break
        picked_by_subject[subj] = chosen

    # bugetul: pe rând, câte un cadru din fiecare subiect (cel mai bun), apoi al doilea…; detaliile statice (props)
    # cel mult `max_props` pe tot momentul
    order = [(gk, gl, s) for gk, gl, subs in groups for s in subs]
    taken: Dict[str, List[Shot]] = {s: [] for _gk, _gl, s in order}
    used, props, rnd = 0.0, 0, 0
    while used < budget - min_shot / 2:
        added = False
        for _gk, _gl, s in order:
            pool = picked_by_subject.get(s, [])
            if rnd < len(pool) and used < budget - min_shot / 2:
                if s in PROP_SUBJECTS:
                    if props >= max_props:
                        continue
                    props += 1
                sh = pool[rnd]
                taken[s].append(sh)
                used += sh.window.end - sh.window.start
                added = True
        rnd += 1
        if not added:
            break

    # durata rămasă: cadrele cu o mișcare curată de cameră / acțiune țin mai mult (până la `max_shot`)
    if used < budget - 0.5:
        ext = []
        for s in taken:
            for sh in taken[s]:
                for L in sorted({max_shot, 5.5, 5.0}, reverse=True):
                    if L <= sh.window.end - sh.window.start + 0.05 or L > sh.clip.length_sec - 0.4:
                        continue
                    w = window_for(sh.clip, L)
                    if w.score >= 1.6 and w.kind != "camera pornește / se oprește" and w.kind != "cadru static":
                        ext.append((w.score, sh, w))
                        break
        for _sc, sh, w in sorted(ext, key=lambda e: -e[0]):
            extra = (w.end - w.start) - (sh.window.end - sh.window.start)
            if used + extra > budget + 1.0:
                continue
            sh.window, used = w, used + extra

    all_taken = [sh for s in taken for sh in taken[s]]
    trims = {}
    for sh in all_taken:                             # capetele unde camera pornește / se oprește: tăiate
        if sh.window.kind not in ("camera pornește / se oprește", "mișcare de cameră (cu o pauză)"):
            continue
        sh.window, t = trim_stops(curves.get(sh.clip.media.path), sh.window, sh.speed, min_shot)
        if t:
            trims[id(sh)] = t

    # ordinea pe V1: grupurile în ordinea cerută; în grup, subiectele în ordinea listei, fiecare larg → mediu → detaliu
    # (povestea: în ordinea filmării); apoi fără jump cut-uri
    out_of_v1: List[Shot] = []
    for gk, gl, subs in groups:
        if story:
            desired = sorted((sh for s in subs for sh in taken.get(s, [])), key=lambda sh: sh.clip.record_sec)
        else:
            desired = [sh for s in subs for sh in sorted(taken.get(s, []), key=lambda sh: (
                SHOT_ORDER.get(sh.visual.shot, 1), sh.clip.record_sec))]
            if size_flow:                            # v8.8.0: tiparul de mărimi din rețetă
                import reteta
                desired = reteta.follow_sizes(desired, lambda sh: sh.visual.shot, size_flow)
        good, bad = order_shots(desired, plan.shots[-1] if plan.shots else None, thumbs, corr, jump_threshold)
        plan.shots += good
        out_of_v1 += bad
    matched = set()
    for a, b in zip(plan.shots, plan.shots[1:]):
        if match_action(a, b, curves, min_shot):
            matched.add(id(b))
    for k, sh in enumerate(plan.shots):
        prev = plan.shots[k - 1] if k else None
        why = [f"{SHOTS.get(sh.visual.shot)}", sh.window.kind]
        if id(sh) in matched:
            why.append("racord pe acțiune: gestul continuă din cadrul dinainte")
        elif prev and prev.window.direction and prev.window.direction == sh.window.dir_in:
            why.append(f"continuă mișcarea spre {prev.window.direction}")
        if id(sh) in trims:
            why.append(f"capătul cu camera oprită tăiat ({trims[id(sh)]})")
        if stars_of(sh.clip.media):
            why.append("⭐" * stars_of(sh.clip.media))
        sh.why = ", ".join(why)

    in_v1 = {id(sh.clip) for sh in plan.shots}
    for c in sorted(usable, key=lambda c: c.record_sec):
        if id(c) in in_v1:
            continue
        v, gk, gl = info[id(c)]
        w = window_for(c, min(shot_len, c.length_sec))
        extra = " (scos de pe V1: ar fi fost jump cut)" if any(sh.clip is c for sh in out_of_v1) else ""
        plan.alternatives.append(Shot(c, v, w, gk, why=f"{SUBJECTS.get(v.subject)}, {SHOTS.get(v.shot)}{extra}"))
    total = sum(sh.tl_len for sh in plan.shots)
    n_props = sum(1 for sh in plan.shots if sh.visual.subject in PROP_SUBJECTS)
    plan.notes.append(f"{moment}: {len(plan.shots)} cadre pe V1 = {total:.0f} s (buget {budget:.0f} s), "
                      f"{n_props} detalii statice, {len(matched)} racorduri pe acțiune, "
                      f"{len(plan.alternatives)} alternative pe V2, {len(plan.dropped)} lăsate deoparte.")
    return plan


SLOW_MOMENT_RE = re.compile(r"first.?look|sedint|foto|photo|dans|dance|vals|waltz", re.I)


def apply_slowmo(plans: List[ScenePlan], curves: Dict[str, Optional[Curve]], stars_of, max_total: int = 15,
                 timeline_fps: float = 25.0, min_shot: float = 3.5, max_shot: float = 6.0,
                 moment_re=SLOW_MOMENT_RE) -> int:
    """Slow-Mo pe TOT filmul (cererea utilizatorului): cel mult `max_total` cadre, doar clipuri filmate nativ la 50p+
    (viteza = fps timeline / fps clip: 50p → 50%, 100p → 25%), doar în momentele emoționante (First Look, ședința foto,
    dans), niciodată două la rând și nu în primele 2 cadre ale unei scene. Întâi cadrele emoționante, apoi cele cu stele,
    apoi mirii foarte frumoși. Întoarce câte s-au pus."""
    cands = []
    for p in plans:
        if not moment_re.search(_plain(p.moment)):
            continue
        for k, sh in enumerate(p.shots):
            fps = getattr(sh.clip.media, "fps", None) or 0.0
            if fps < 47 or k < 2:
                continue
            v = sh.visual
            stars = stars_of(sh.clip.media)
            if not (v.emotional or stars or (v.quality >= 7 and v.subject in ("couple", "bride", "groom"))):
                continue
            cands.append(((v.emotional, stars, v.quality), p, k, sh))
    n = 0
    for _key, p, k, sh in sorted(cands, key=lambda c: c[0], reverse=True):
        if n >= max_total:
            break
        near = [p.shots[i] for i in (k - 1, k + 1) if 0 <= i < len(p.shots)]
        if any(o.speed != 1.0 for o in near):
            continue                                     # niciodată în cascadă
        speed = round(timeline_fps / sh.clip.media.fps, 4)
        src = min(max_shot * speed, max(min_shot * speed, (sh.window.end - sh.window.start) * speed))
        sh.speed = speed
        sh.window = action_window(curves.get(sh.clip.media.path), sh.clip.length_sec, min(src, sh.clip.length_sec),
                                  edge=0.7)
        sh.why = (sh.why + f", Slow-Mo {speed:.0%} (emoție)").strip(", ")
        n += 1
    return n


# ---------------------------------------------------------------------------------------------------------------
# scena → timeline (V1 montajul, alternativele pe V2 / V3 dezactivate)
# ---------------------------------------------------------------------------------------------------------------

ALT_TRACK = "Alternative {n} (dezactivate)"
SCENE_VIDEO = "Video"
SCENE_CAMERA = "Camera · Video"
SCENE_SLOW = "Slow-Mo · sunet (dezactivat)"
AMBIENT = ("Recorder_Ambiental", "Recorder_DJ")


def scene_timeline(plan: ScenePlan, base, xfade_frames: int = 8, color: str = "Orange"):
    """Planul de timeline al unei scene: V1 = cadrele alese, în ordine (cu viteza lor); A1 = sunetul camerei; sunetele
    externe tăiate cât fiecare cadru (sunet sincron, crossfade de `xfade_frames` pe ambient); Slow-Mo: sunetul camerei
    pe pista lui, dezactivat, fără sunet extern. Alternativele, în ordinea filmării, pe V2 / V3… dezactivate, în zona
    scenei."""
    from dataclasses import replace
    from resolve_timeline import TimelinePlan, MomentSpan
    cams = {(it.media.path, it.track_key): it for it in base.items
            if it.kind == "audio" and it.media.file_type == "Video" and it.track_key.startswith("Camera · ")}
    externals = [it for it in base.items if it.kind == "audio" and it.media.file_type == "Audio"]
    ext_keys = [k for k in base.audio_tracks if not k.startswith("Camera · ")]
    tl = TimelinePlan(markers=False)
    tl.audio_tracks = [SCENE_CAMERA] + ext_keys
    if any(sh.speed != 1.0 for sh in plan.shots):
        tl.audio_tracks.append(SCENE_SLOW)
    a_idx = {k: i + 1 for i, k in enumerate(tl.audio_tracks)}

    def base_time(c, file_sec):                       # secunda din fișier → poziția pe timeline-ul mare
        return c.record_sec + (file_sec - c.src_in_sec)

    pos = 0.0
    for sh in plan.shots:
        c, L = sh.clip, sh.tl_len
        info = sh.why
        tl.items.append(replace(c, record_sec=pos, src_in_sec=sh.window.start, length_sec=L, track_key=SCENE_VIDEO,
                                track_index=1, sync_info=info, link_key="", speed=sh.speed))
        cam = cams.get((c.media.path, f"Camera · {c.track_key}"))
        bt = base_time(c, sh.window.start)
        if cam is not None:
            tl.items.append(replace(cam, record_sec=pos, src_in_sec=cam.src_in_sec + (bt - cam.record_sec),
                                    length_sec=L, track_key=SCENE_SLOW if sh.speed != 1.0 else SCENE_CAMERA,
                                    track_index=a_idx[SCENE_SLOW if sh.speed != 1.0 else SCENE_CAMERA], link_key="",
                                    speed=sh.speed, enabled=sh.speed == 1.0))
        if sh.speed == 1.0:
            for au in externals:
                if au.record_sec <= bt and bt + L <= au.record_sec + au.length_sec:
                    tl.items.append(replace(au, record_sec=pos, src_in_sec=au.src_in_sec + (bt - au.record_sec),
                                            length_sec=L, track_index=a_idx[au.track_key], whole_start=None,
                                            link_key=""))
        pos += L
    # crossfade la fiecare tăietură pe ambient; dacă scena n-are sunet extern (recorderele pornite mai târziu), pe
    # sunetul camerei, care altfel ar sări la fiecare cadru
    has_amb = any(it.kind == "audio" and getattr(it.media, "audio_category", "") in AMBIENT for it in tl.items)
    by_track: Dict[int, List] = {}
    for it in tl.items:
        if it.kind == "audio" and it.enabled and (
                getattr(it.media, "audio_category", "") in AMBIENT
                or (not has_amb and it.track_key == SCENE_CAMERA)):
            by_track.setdefault(it.track_index, []).append(it)
    for lst in by_track.values():
        lst.sort(key=lambda it: it.record_sec)
        for prev, it in zip(lst, lst[1:]):
            if abs(prev.record_sec + prev.length_sec - it.record_sec) < 0.05:
                it.xfade_frames = xfade_frames

    # alternativele: în ordinea filmării, pe benzi (V2, V3…) în zona scenei [0, pos]
    lanes: List[float] = []
    for sh in plan.alternatives:
        L = sh.window.end - sh.window.start
        lane = next((n for n, end in enumerate(lanes) if end + L <= pos + 0.01), None)
        if lane is None:
            lanes.append(0.0)
            lane = len(lanes) - 1
        tl.items.append(replace(sh.clip, record_sec=lanes[lane], src_in_sec=sh.window.start, length_sec=L,
                                track_key=ALT_TRACK.format(n=lane + 2), track_index=lane + 2,
                                sync_info=f"alternativă: {sh.why}", link_key="", enabled=False))
        lanes[lane] += L
    tl.video_tracks = [SCENE_VIDEO] + [ALT_TRACK.format(n=n + 2) for n in range(len(lanes))]
    used = [k for k in tl.audio_tracks if any(it.kind == "audio" and it.track_index == a_idx[k] for it in tl.items)]
    if used != tl.audio_tracks:                       # fără piste de sunet goale (ex. recorderele n-au prins scena)
        new = {a_idx[k]: i + 1 for i, k in enumerate(used)}
        for it in tl.items:
            if it.kind == "audio":
                it.track_index = new[it.track_index]
        tl.audio_tracks = used
    tl.moments = [MomentSpan(plan.moment, 0.0, pos, color)]
    tl.total_seconds = pos
    tl.notes = list(plan.notes)
    return tl
