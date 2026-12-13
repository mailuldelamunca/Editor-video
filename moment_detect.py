"""v7.1: „Propune momente” — găsește singur momentele unui eveniment.

1. Blocuri după pauzele de filmare: unde toate camerele au fost oprite mai mult de `gap_minutes`, începe alt moment.
2. Câte 3 cadre din fiecare bloc (primul, mijlocul și ultimul clip video), cu ffmpeg, în %LOCALAPPDATA% (nu lângă material).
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
FRAMES_PER_BLOCK = 3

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
class Block:
    index: int
    start: datetime                    # ora (normalizată ca în ClusteringEngine) a primului clip
    end: datetime
    files: List[MediaFile]
    gap_before_min: Optional[float]    # pauza față de blocul anterior; None la primul
    frames: List[str] = field(default_factory=list)
    name: str = ""                     # numele propus (AI sau utilizator)
    description: str = ""              # ce se vede, în câteva cuvinte (de la AI)

    @property
    def videos(self) -> List[MediaFile]:
        return [f for f in self.files if f.file_type == "Video"]

    @property
    def minutes(self) -> int:
        return round((self.end - self.start).total_seconds() / 60)

    def slot_time(self) -> str:
        """Ora de început pusă în tabelul de momente: puțin înaintea primului clip (cât jumătate din pauză, max 5 min),
        ca sunetele pornite cu un minut-două înainte să intre tot aici."""
        margin = timedelta(minutes=min(5.0, (self.gap_before_min or 0) / 2))
        t = self.start - margin
        return t.strftime("%H:%M:%S")


def detect_blocks(files: List[MediaFile], gap_minutes: float = 15.0) -> List[Block]:
    """Blocuri continue de filmare. Drona nu intră. Dacă nu există video, se folosesc sunetele."""
    regular = [f for f in files if not f.is_drone]
    work = [w for w in ClusteringEngine._normalize_working_time(regular, True) if w[0]]
    active = [w for w in work if w[2].file_type in ("Video", "Foto")] or work
    active.sort(key=lambda w: w[0])
    if not active:
        return []
    groups = []
    cur = {"start": active[0][0], "end": active[0][1] or active[0][0], "files": [active[0][2]], "gap": None}
    for s, e, f in active[1:]:
        e = e or s
        gap = (s - cur["end"]).total_seconds() / 60
        if gap > gap_minutes:
            groups.append(cur)
            cur = {"start": s, "end": e, "files": [f], "gap": gap}
        else:
            cur["end"] = max(cur["end"], e)
            cur["files"].append(f)
    groups.append(cur)
    return [Block(i + 1, g["start"], g["end"], g["files"], g["gap"]) for i, g in enumerate(groups)]


def frames_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "OrganizareMedia", "Varianta07", "cadre")


def extract_frames(block: Block, ffmpeg: str, out_dir: Optional[str] = None, width: int = 480,
                   cancelled: Callable[[], bool] = lambda: False) -> List[str]:
    """Primul, mijlocul și ultimul clip video din bloc, câte un cadru (la secunda 3 sau la jumătate, dacă e mai scurt)."""
    out_dir = out_dir or frames_dir()
    os.makedirs(out_dir, exist_ok=True)
    vids = block.videos
    if not vids:
        block.frames = []
        return []
    picks = [vids[0], vids[len(vids) // 2], vids[-1]][:FRAMES_PER_BLOCK]
    seen, out = set(), []
    for f in picks:
        if f.path in seen or cancelled():
            continue
        seen.add(f.path)
        key = hashlib.sha1(f"{f.path}|{os.path.getsize(f.path) if os.path.exists(f.path) else 0}".encode("utf-8")).hexdigest()[:16]
        dst = os.path.join(out_dir, f"{key}.jpg")
        if not os.path.exists(dst):
            at = min(3.0, max(0.0, (f.duration or 0) / 2))
            try:
                subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-ss", f"{at:.2f}", "-i", f.path, "-frames:v", "1",
                                "-vf", f"scale={width}:-2", "-q:v", "4", "-y", dst],
                               timeout=60, capture_output=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, subprocess.SubprocessError):
                continue
        if os.path.exists(dst):
            out.append(dst)
    block.frames = out
    return out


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
        for path in b.frames:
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
