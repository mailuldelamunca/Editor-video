"""v7.1: „Propune momente” — găsește singur momentele unui eveniment.

1. Blocuri după pauzele de filmare: unde toate camerele au fost oprite mai mult de `gap_minutes`, începe alt moment.
2. Câte 7 cadre din fiecare bloc (v7.51), răspândite egal pe durata blocului, fiecare cu ora lui, cu ffmpeg, în
   %LOCALAPPDATA% (nu lângă material). Utilizatorul poate începe un moment nou de la clipul oricărui cadru (`splits`).
3. Opțional, numele momentelor din imagini, cu Claude (API Anthropic). Pleacă imagini mici de la eveniment, doar la cererea
   utilizatorului. Fără cheie / fără internet, utilizatorul pune numele uitându-se la cadre.
Nimic din folderul media nu se modifică.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable, List, Optional

from media_organizer import ClusteringEngine, MediaFile

CLAUDE_MODEL = "claude-opus-5-5"
FRAMES_PER_BLOCK = 7
AI_FRAMES_PER_BLOCK = 3       # câte cadre pleacă la Claude din fiecare bloc (început · mijloc · sfârșit)

# nume tipice, pentru completare automată în fereastră și ca exemple pentru AI
TYPICAL_NAMES = {
    "nunta": ["Pregatiri_Mireasa", "Pregatiri_Mire", "Plecarea_dupa_Mireasa", "Luatul_Miresei", "First_Look",
              "Cununia_Civila", "Cununia_Religioasa", "Iesirea_din_Biserica", "Sedinta_Foto", "Sosirea_la_Restaurant",
              "Detalii_Sala", "Intrarea_Mirilor", "Dansul_Mirilor", "Petrecere", "Tort", "Aruncarea_Buchetului",
              "Traditii", "Furatul_Miresei", "Dezbracatul_Miresei"],
    "botez": ["Pregatiri_Acasa", "Sosirea_la_Biserica", "Slujba_de_Botez", "Iesirea_din_Biserica", "Sedinta_Foto",
              "Sosirea_la_Restaurant", "Detalii_Sala", "Petrecere", "Tort", "Ursitoare", "Traditii"],
}


@dataclass
class Frame:
    path: str
    time: datetime                     # ora cadrului (normalizată ca blocul)
    file: MediaFile                    # clipul din care e cadrul
    clip_start: datetime               # ora de început a clipului


@dataclass
class Block:
    index: int
    start: datetime                    # ora (normalizată ca în ClusteringEngine) a primului clip
    end: datetime
    files: List[MediaFile]
    gap_before_min: Optional[float]    # pauza față de blocul anterior; None la primul
    frames: List[str] = field(default_factory=list)
    name: str = ""                     # numele propus (AI sau utilizator)
    description: str = ""              # ce se vede, în câteva cuvinte (de la AI)
    spans: list = field(default_factory=list)          # [(start, end, MediaFile)] normalizate, în ordinea orei
    frame_info: List[Frame] = field(default_factory=list)
    split_by_user: bool = False        # începe la un clip ales de utilizator

    @property
    def videos(self) -> List[MediaFile]:
        return [f for f in self.files if f.file_type == "Video"]

    @property
    def minutes(self) -> int:
        return round((self.end - self.start).total_seconds() / 60)

    def slot_time(self) -> str:
        """Ora de început pusă în tabelul de momente: puțin înaintea primului clip (cât jumătate din pauză, max 5 min),
        ca sunetele pornite cu un minut-două înainte să intre tot aici."""
        margin = timedelta(minutes=max(0.0, min(5.0, (self.gap_before_min or 0) / 2)))
        t = self.start - margin
        return t.strftime("%H:%M:%S")


def detect_blocks(files: List[MediaFile], gap_minutes: float = 15.0, splits=()) -> List[Block]:
    """Blocuri continue de filmare. Drona nu intră. Dacă nu există video, se folosesc sunetele.
    `splits`: căile clipurilor de la care utilizatorul a cerut un moment nou (chiar fără pauză)."""
    splits = set(splits)
    regular = [f for f in files if not f.is_drone]
    work = [w for w in ClusteringEngine._normalize_working_time(regular, True) if w[0]]
    active = [w for w in work if w[2].file_type in ("Video", "Foto")] or work
    active.sort(key=lambda w: w[0])
    if not active:
        return []
    groups = []
    s0, e0, f0 = active[0]
    cur = {"start": s0, "end": e0 or s0, "files": [f0], "gap": None, "spans": [(s0, e0 or s0, f0)], "user": False}
    for s, e, f in active[1:]:
        e = e or s
        gap = (s - cur["end"]).total_seconds() / 60
        if gap > gap_minutes or f.path in splits:
            groups.append(cur)
            cur = {"start": s, "end": e, "files": [f], "gap": gap, "spans": [(s, e, f)],
                   "user": gap <= gap_minutes}
        else:
            cur["end"] = max(cur["end"], e)
            cur["files"].append(f)
            cur["spans"].append((s, e, f))
    groups.append(cur)
    return [Block(i + 1, g["start"], g["end"], g["files"], g["gap"], spans=g["spans"], split_by_user=g["user"])
            for i, g in enumerate(groups)]


def frame_points(block: Block, n: int = FRAMES_PER_BLOCK) -> List[tuple]:
    """Până la `n` puncte (clip, secunda din clip, ora, început clip) răspândite egal pe timpul filmat din bloc.
    Fiecare punct cade într-un clip video care filma atunci; în pauze se ia cel mai apropiat clip.
    Fără puncte repetate (același clip la mai puțin de 2 s)."""
    vids = [(s, e, f) for s, e, f in block.spans if f.file_type == "Video"]
    if not vids and block.videos:
        vids = [(block.start, block.end, f) for f in block.videos]
    if not vids:
        return []
    # timpul filmat (intervalele video unite): punctele se împart pe ce s-a filmat, nu și pe pauzele din moment
    merged = []
    for s_, e_, _ in sorted(vids, key=lambda v: v[0]):
        if merged and s_ <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e_)
        else:
            merged.append([s_, e_])
    total = sum((e_ - s_).total_seconds() for s_, e_ in merged)

    def at_filmed(sec):
        for s_, e_ in merged:
            span = (e_ - s_).total_seconds()
            if sec <= span:
                return s_ + timedelta(seconds=sec)
            sec -= span
        return merged[-1][1]

    out, seen = [], []
    for k in range(n):
        t = at_filmed(total * (k + 0.5) / n) if total > 0 else merged[0][0]
        covering = [(s, e, f) for s, e, f in vids if s <= t <= e]
        if covering:
            s, e, f = covering[k % len(covering)]        # mai multe camere deodată: pe rând, unghiuri diferite
            off = (t - s).total_seconds()
        else:                          # pauză: cel mai apropiat capăt de clip (sfârșitul celui dinainte / începutul celui de după)
            def dist(v):
                return (v[0] - t).total_seconds() if t < v[0] else (t - v[1]).total_seconds()
            s, e, f = min(vids, key=dist)
            off = 0.0 if t < s else (e - s).total_seconds()
        dur = f.duration or (e - s).total_seconds() or 0.0
        off = min(max(off, min(3.0, dur / 2)), max(0.0, dur - 1.0)) if dur > 0 else 0.0
        if any(p == f.path and abs(o - off) < 2.0 for p, o in seen):
            continue
        seen.append((f.path, off))
        out.append((f, off, s + timedelta(seconds=off), s))
    out.sort(key=lambda p: p[2])
    return out


def frames_dir() -> str:
    from app_paths import local_dir
    return local_dir("cadre")


def extract_frames(block: Block, ffmpeg: str, out_dir: Optional[str] = None, width: int = 480,
                   cancelled: Callable[[], bool] = lambda: False) -> List[str]:
    """Până la 7 cadre din bloc (`frame_points`), fiecare cu ora lui (`block.frame_info`). Cadrele rămân în cache."""
    out_dir = out_dir or frames_dir()
    os.makedirs(out_dir, exist_ok=True)
    out, info = [], []
    for f, at, when, clip_start in frame_points(block):
        if cancelled():
            break
        dst = cached_frame(f.path, at, ffmpeg, out_dir, width)
        if dst:
            out.append(dst)
            info.append(Frame(dst, when, f, clip_start))
    block.frames = out
    block.frame_info = info
    return out


def cached_frame(path: str, at: float, ffmpeg: str, out_dir: Optional[str] = None, width: int = 480) -> Optional[str]:
    """Un cadru (JPG) din clip la secunda `at`, în cache-ul de cadre (același nume pentru același clip și secundă,
    deci „Propune momente” și „Recomandă stele” își folosesc cadrele unul altuia). None dacă ffmpeg nu reușește."""
    out_dir = out_dir or frames_dir()
    os.makedirs(out_dir, exist_ok=True)
    size = os.path.getsize(path) if os.path.exists(path) else 0
    key = hashlib.sha1(f"{path}|{size}|{at:.1f}".encode("utf-8")).hexdigest()[:16]
    dst = os.path.join(out_dir, f"{key}.jpg")
    if not os.path.exists(dst):
        try:
            subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-ss", f"{at:.2f}", "-i", path, "-frames:v", "1",
                            "-vf", f"scale={width}:-2", "-q:v", "4", "-y", dst],
                           timeout=60, capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError):
            return None
    return dst if os.path.exists(dst) else None


def ai_frames(block: Block) -> List[str]:
    """Cadrele trimise la Claude: început, mijloc și sfârșit (ca să rămână costul mic)."""
    fr = block.frames
    if len(fr) <= AI_FRAMES_PER_BLOCK:
        return list(fr)
    return [fr[0], fr[len(fr) // 2], fr[-1]]


# ---------------------------------------------------------------- numele din imagini (Claude)
_SCHEMA = {
    "type": "object",
    "properties": {
        "moments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "block": {"type": "integer"},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                },
                "required": ["block", "name", "description"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["moments"],
    "additionalProperties": False,
}


def _prompt(event: str) -> str:
    examples = ", ".join(TYPICAL_NAMES.get(event, TYPICAL_NAMES["nunta"]))
    kind = "botez" if event == "botez" else "nuntă"
    return (
        f"Ești asistentul unui videograf care montează un {kind} din România. Mai jos sunt blocuri de filmare în ordinea "
        "orei: fiecare bloc are ora, câte clipuri are și 2-3 cadre (început, mijloc, sfârșit). Pentru fiecare bloc dă un "
        "nume scurt de moment, în română fără diacritice, cu cuvintele legate prin _ (ex.: " + examples + "). "
        "Uită-te atent la cine apare: rochia de mireasă, voalul, machiajul și detaliile feminine înseamnă mireasa; "
        "costumul, papionul, butonierele înseamnă mirele. Folosește ordinea orelor ca indiciu (biserica vine după "
        "pregătiri, restaurantul la final). Dacă nu ești sigur, alege numele cel mai probabil și spune în descriere de "
        "ce. Câmpul description: ce se vede, în maxim 12 cuvinte, în română. Răspunde pentru toate blocurile."
    )


def build_request_content(blocks: List[Block], event: str) -> list:
    content: list = [{"type": "text", "text": _prompt(event)}]
    for b in blocks:
        content.append({"type": "text", "text": f"Blocul {b.index}: {b.start:%H:%M}–{b.end:%H:%M}, "
                                                f"{len(b.files)} clipuri, {b.minutes} min."})
        for path in ai_frames(b):
            with open(path, "rb") as fh:
                data = base64.standard_b64encode(fh.read()).decode("ascii")
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}})
    return content


class NamingError(Exception):
    pass


def name_blocks_with_claude(blocks: List[Block], event: str = "nunta", api_key: Optional[str] = None,
                            client=None) -> List[Block]:
    """Pune `name` și `description` pe blocuri. `client` se poate da din teste."""
    try:
        import anthropic
    except ImportError as e:            # pragma: no cover - lipsă din build
        raise NamingError("Biblioteca „anthropic” nu e instalată.") from e
    if client is None:
        try:
            client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        except Exception as e:  # noqa: BLE001 - fără nicio cheie configurată
            raise NamingError("Nu am găsit nicio cheie API Anthropic. Pune cheia în fereastră "
                              "(sau setează ANTHROPIC_API_KEY).") from e
    with_frames = [b for b in blocks if b.frames]
    if not with_frames:
        raise NamingError("Nu am cadre din clipuri video, deci nu am ce arăta.")
    try:
        response = client.beta.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": _SCHEMA}},
            messages=[{"role": "user", "content": build_request_content(with_frames, event)}],
        )
    except anthropic.AuthenticationError as e:
        raise NamingError("Cheia API nu e bună (refuzată de Anthropic).") from e
    except anthropic.PermissionDeniedError as e:
        raise NamingError("Cheia API nu are drept să folosească acest model.") from e
    except anthropic.RateLimitError as e:
        raise NamingError("Prea multe cereri sau credit epuizat. Încearcă peste un minut.") from e
    except anthropic.APIStatusError as e:
        raise NamingError(f"Eroare de la Anthropic ({e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise NamingError("Nu mă pot conecta la internet / la Anthropic.") from e
    if response.stop_reason == "refusal":
        raise NamingError("Modelul a refuzat cererea.")
    text = next((b.text for b in response.content if getattr(b, "type", "") == "text"), "")
    try:
        data = json.loads(text)
    except ValueError as e:
        raise NamingError("Răspuns neînțeles de la AI.") from e
    by_index = {b.index: b for b in blocks}
    for m in data.get("moments", []):
        b = by_index.get(int(m.get("block", -1)))
        if b is not None:
            b.name = clean_name(m.get("name", "")) or b.name
            b.description = str(m.get("description", "")).strip()
    return blocks


def clean_name(name: str) -> str:
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^\w\-]+", "_", s).strip("_")
    s = re.sub(r"^\d{1,3}_", "", s)
    return s[:60]


def default_name(block: Block) -> str:
    return f"Moment_{block.start:%H-%M}"
