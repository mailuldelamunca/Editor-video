# -*- coding: utf-8 -*-
"""
Timeline liniar sincronizat pentru DaVinci Resolve (v1.0)

Ce face:
  1. Așază momentele unul după altul, cu camere și înregistratoare pe piste dedicate.
  2. Sincronizarea poate folosi SMPTE TC, BWF time_reference, metadate, waveform GCC-PHAT
     sau TC/BWF împreună cu waveform. Corecția waveform se estimează per ceas de dispozitiv,
     nu per fișier, ca o potrivire izolată să nu reordoneze clipuri din aceeași cameră.
  3. Construiește timeline-ul în DaVinci Resolve Studio prin API-ul de scripting.

Cerințe: numpy, ffmpeg (lângă ffprobe), DaVinci Resolve Studio pornit cu
Preferences > General > External scripting using = Local.
"""

import os
import sys
import json
import heapq
import math
import random
import re
import subprocess
import statistics
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime, date, timedelta
from typing import Callable, Dict, List, Optional, Tuple

from media_organizer import (MediaFile, MomentCluster, FFPROBE_BIN, media_tags, WOW_KEYWORD, stars_of,
                             TIMELINE_SYNC, TIMELINE_PACKED, ROLE_START, ROLE_BODY, ROLE_END, ROLE_COLORS, ROLE_TEXT,
                             base_color, role_from_resolve_color, set_scene_role)

try:
    import numpy as np
except ImportError:  # numpy e necesar doar pentru sincronizarea pe forma de undă
    np = None

_REF_DATE = date(2025, 1, 1)  # aceeași normalizare „ora din zi” ca în ClusteringEngine

_ffdir = os.path.dirname(FFPROBE_BIN)
_ffmpeg_candidate = os.path.join(_ffdir, "ffmpeg.exe") if _ffdir else ""
FFMPEG_BIN = _ffmpeg_candidate if _ffmpeg_candidate and os.path.exists(_ffmpeg_candidate) else "ffmpeg"

AUDIO_PRIORITY = {"Camera": 0, "Lavaliere": 1, "Recorder_DJ": 2, "Recorder_Ambiental": 3, "Sunet_General": 4}
MASTER_CHOICES = ["Lavaliere", "Recorder_DJ", "Recorder_Ambiental", "Orice"]

SYNC_WAVEFORM = "waveform"
SYNC_METADATA = "metadata"  # compatibilitate pentru proiectele vechi / fallback rapid
SYNC_TIMECODE = "timecode"
SYNC_COMBINED = "combined"


class TimelineError(Exception):
    pass


class TimelineCancelled(TimelineError):
    """Utilizatorul a apăsat „Anulează” în timpul construirii în Resolve.
    `timeline_name` = numele timeline-ului neterminat rămas în proiect (cu sufixul _ANULAT), sau None dacă nu apucase
    să fie creat; `placed` / `total` = câte clipuri ajunseseră pe el din câte erau planificate."""

    def __init__(self, message: str = "Anulat de utilizator.", timeline_name: Optional[str] = None,
                 placed: int = 0, total: int = 0):
        super().__init__(message)
        self.timeline_name = timeline_name
        self.placed = placed
        self.total = total


@dataclass
class TimelineOptions:
    name: str = "Timeline_Sincron"
    sync_mode: str = SYNC_COMBINED
    master_category: str = "Lavaliere"   # sursa audio principală; una din MASTER_CHOICES
    gap_seconds: float = 2.0             # pauza dintre sfârșitul evenimentului și clipurile de dronă
    include_drone: bool = True           # pune clipurile din „Drona” la sfârșitul timeline-ului principal (doar acolo)
    timeline_clip_max_seconds: Optional[float] = None  # plafon pe segmentul plasat; None = clip complet
    close_gaps: bool = False             # v7.5 (căsuță, nebifată implicit): timeline-ul mare fără golurile în care nu filmează nicio cameră (blocurile lipite)
    cut_audio_sources: Tuple[str, ...] = ()   # sursele de sunet (vezi `audio_sources`) tăiate cât clipurile; restul rămân întregi
    include_camera_audio: bool = True    # sunetul camerelor, pe câte o pistă audio per cameră
    skip_ltc_channel: bool = True        # dacă un canal al camerei are timecode (LTC), folosește canalul normal pe L și R
    camera_channel: int = 1              # canalul audio al camerei pus pe L și R (stereo) pe pista ei, fără timecode
    make_main: bool = True              # v8.4.1: timeline-ul mare (panoul 02); False = se sar peste el, rămân cele bifate
    # al doilea timeline: toate clipurile, ca secvențe scurte lipite una de alta (fără gap), pe 3 piste video + 3 audio
    make_highlights: bool = True
    highlight_limit_details: bool = True       # v8.5.0 (pe muzică): cel mult 3 detalii / decoruri pe moment
    highlight_name: str = "Timeline_Highlights"
    highlight_min_clip_seconds: float = 1.0    # clipurile mai scurte de atât sunt ignorate
    highlight_short_seconds: float = 1.0       # secvența pentru un clip de 3 s sau mai scurt
    highlight_long_seconds: float = 2.5        # secvența pentru un clip de 8 s sau mai lung
    highlight_range_from: float = 3.0          # între 3 s și 8 s secvența crește liniar de la 1 la 2,5 s
    highlight_range_to: float = 8.0
    highlight_total_seconds: Optional[float] = None   # durata întregului timeline; None = toate clipurile, fără țintă
    highlight_stay: float = 0.55               # din clipurile unei zone rămân în zona ei...
    highlight_near: float = 0.15               # ...câte 15% merg în fiecare zonă vecină (±1)...
    highlight_far: float = 0.075               # ...și câte 7,5% în fiecare zonă de la distanța 2
    # al treilea timeline, „Best Moment": mai puține inserții, doar din zonele următoare, cu durate alese pe zonă
    make_best_moment: bool = False
    best_name: str = "Best_Moment"
    best_default_min_seconds: float = 1.5      # durata minimă a unei secvențe (clip de 3 s sau mai scurt)
    best_default_max_seconds: float = 4.0      # durata maximă (clip de 8 s sau mai lung)
    best_clip_max_seconds: float = 4.0         # plafon global pentru un segment Best Moment
    best_total_seconds: Optional[float] = None        # durata întregului timeline Best Moment; None = toate clipurile
    min_segment_seconds: float = 1.5     # la durată țintă: clipurile mai scurte de atât nu se folosesc
    best_zone_ranges: Optional[Dict[str, Tuple[float, float]]] = None   # nume zonă -> (min s, max s)
    best_max_from_next: int = 7                # o zonă primește cel mult atâtea clipuri din cele 2 zone următoare
    best_first_from_last: int = 2              # prima zonă primește atâtea clipuri din ultima
    best_last_from_first: int = 3              # ultima zonă primește atâtea clipuri din prima
    highlight_seed: Optional[int] = None  # același număr = aceeași alegere; None = de fiecare dată altceva
    # v7.7: momentele „TOT” intră întregi (clipuri netăiate, cu tot sunetul) în Highlights și Best Moment, la locul lor
    whole_moments: Tuple[str, ...] = ()
    whole_count_seconds: float = 10.0     # cât se socotește un moment TOT la împărțirea duratei cerute
    highlight_single_track: bool = False  # v7.7: Highlights pe o singură pistă video (momentele TOT: camerele una sub alta)
    best_single_track: bool = False       # v7.7: la fel pentru Best Moment
    # v8.4.0: Highlights pe muzică (analiza + montajul pe beat: montaj_beat.py / muzica_beats.py). () = ca până acum
    highlight_music: Tuple[str, ...] = ()           # v8.8.0: cel mult 4 melodii, în ordine (fișiere, rămân pe disc)
    highlight_course: bool = False                  # v8.9.0: stil „Regie Curs” (bifă, implicit fără); doar pe muzică
    highlight_recipe: Optional[dict] = None         # v8.8.0: rețeta de secvențe (bifă, implicit fără); doar pe muzică
    highlight_music_length: bool = True             # durata = melodia (altfel `highlight_total_seconds`, cu fade-out)
    highlight_duck_db: float = -24.0                # cât coboară muzica sub un Speech (0 = deloc)
    highlight_beats: Optional[Dict[str, int]] = None  # beat-uri pe plan pe secțiune (învățat din referințe); None = implicit
    highlight_speeches: Tuple[Tuple[str, float, float], ...] = ()   # Speech-uri alese: (fișier, început, sfârșit) în fișier
    highlight_style: Optional[Tuple[float, float]] = None   # stil învățat (plan scurt, lung) pt. Highlights / Best Moment; None = Standard
    highlight_camera_sound_off: bool = True         # cu muzică: sunetul camerelor pe o pistă „Camera · sunet (dezactivat)”
    best_music: Tuple[str, ...] = ()                # la fel pentru Best Moment (muzica, Speech-urile și ducking-ul sunt comune)
    best_music_length: bool = True
    ref_seconds: float = 45.0            # cât din sunetul camerei se folosește la căutare
    search_windows: Tuple[float, ...] = (60.0, 300.0, 900.0)  # ± secunde în jurul orei din metadate
    min_confidence: float = 7.0
    sample_rate: int = 8000
    # alinierea fina: dupa corectia pe dispozitiv, fiecare fisier audio extern se compara cu sunetul camerei pe
    # zona in care se suprapun si se muta cu diferenta gasita (deriva ceasurilor recorderelor: 0,1-0,2 s)
    fine_align_audio: bool = True
    fine_min_confidence: float = 12.0
    fine_search_seconds: float = 3.0     # cat de mult se poate muta un fisier la aliniere fina


@dataclass
class PlacedClip:
    media: MediaFile
    kind: str            # "video" | "audio"
    track_key: str
    record_sec: float    # poziția în timeline (secunde de la începutul timeline-ului)
    src_in_sec: float    # punctul de intrare în fișierul sursă
    length_sec: float
    moment: str
    color: str
    sync_info: str = ""
    track_index: int = 0  # 1-based, completat după alocarea pistelor
    channel_pick: Optional[int] = None  # canal sursă (1-based, global) pus pe L și R; None = maparea implicită
    channel_map: Optional[Tuple[int, int]] = None  # (canal pe L, canal pe R), 1-based; None = maparea implicită
    whole_start: Optional[float] = None  # bucată tăiată dintr-o înregistrare: unde ar începe pe timeline înregistrarea întreagă
    tail: str = ""        # fișier fără pereche, pus la sfârșit: numele markerului său; gol = la locul lui în timeline
    tail_block: int = 0   # fișierele cu același număr sunt înregistrate simultan și rămân unul sub altul
    packed: bool = False  # se lipește de clipul „packed” dinainte, după lungimea lui reală din Resolve (clipurile de dronă)
    link_key: str = ""    # clipurile cu aceeași cheie se leagă (Link) în Resolve; gol = doar video + sunetul camerei lui
    speed: float = 1.0    # v8.1.0: viteza în Resolve (0.5 = Slow-Mo 50p→25p); lungimea pe timeline rămâne `length_sec`
    enabled: bool = True  # v8.1.0: False = clipul dezactivat în Resolve (pista rămâne activă)
    transition_frames: int = 0  # v8.1.0: Cross Dissolve la începutul clipului video (cadre); 0 = tăietură
    xfade_frames: int = 0       # v8.1.0: Cross Fade audio la începutul bucății de sunet (cadre); 0 = fără
    fade_out_frames: int = 0    # v8.4.0: fade-out audio la sfârșitul clipului (Cross Fade la capăt, cadre); 0 = fără
    gain_db: float = 0.0        # v8.4.0: volumul clipului audio în Resolve (muzica sub Speech: −24 dB; Speech: egalizare); 0 = neschimbat


@dataclass
class MomentSpan:
    name: str
    record_sec: float
    length_sec: float
    color: str


@dataclass
class TimelinePlan:
    items: List[PlacedClip] = field(default_factory=list)
    video_tracks: List[str] = field(default_factory=list)
    audio_tracks: List[str] = field(default_factory=list)
    moments: List[MomentSpan] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    total_seconds: float = 0.0
    sound_notes: List[str] = field(default_factory=list)   # cum a fost pus sunetul în timeline-ul mare și ce a rămas fără pereche
    notes: List[str] = field(default_factory=list)   # rezumat afișat utilizatorului (ex. procentele reale pe zone)
    markers: bool = False                             # v7: fără markere pe timeline (cererea utilizatorului); True = un marker pe moment
    music_duck: List[Tuple[float, float]] = field(default_factory=list)   # v8.4.0: plicul muzicii sub Speech-uri (secundă, dB)
    muted_tracks: List[str] = field(default_factory=list)   # v8.6.0: pistele audio puse pe Mute în Resolve

    def to_dict(self) -> dict:
        return {
            "total_seconds": round(self.total_seconds, 2),
            "video_tracks": self.video_tracks,
            "audio_tracks": self.audio_tracks,
            "warnings": self.warnings,
            "music_duck": [[round(t, 3), g] for t, g in self.music_duck],
            **({"muted_tracks": self.muted_tracks} if self.muted_tracks else {}),
            "moments": [vars(m) for m in self.moments],
            "items": [
                {
                    "file": it.media.path, "kind": it.kind, "track": it.track_index,
                    "track_name": it.track_key, "record_sec": round(it.record_sec, 3),
                    "src_in_sec": round(it.src_in_sec, 3), "length_sec": round(it.length_sec, 3),
                    "moment": it.moment, "sync": it.sync_info, "channel_pick": it.channel_pick, "channel_map": it.channel_map,
                    **({"speed": it.speed} if it.speed != 1.0 else {}), **({"enabled": False} if not it.enabled else {}),
                    **({"transition": it.transition_frames} if it.transition_frames else {}),
                    **({"xfade": it.xfade_frames} if it.xfade_frames else {}),
                    **({"gain_db": it.gain_db} if it.gain_db else {}),
                    **({"fade_out": it.fade_out_frames} if it.fade_out_frames else {}),
                }
                for it in self.items
            ],
        }


# ---------------------------------------------------------------------------
# Sincronizare pe forma de undă
# ---------------------------------------------------------------------------

def decode_mono(path: str, start: float, duration: Optional[float], sr: int,
                stream: Optional[int] = None, channel: Optional[int] = None) -> Optional["np.ndarray"]:
    """Decodează o porțiune dintr-un fișier ca mono float32 la `sr` Hz. None dacă nu are audio.
    Cu `channel` (0-based, în `stream`) se extrage doar acel canal, fără mixaj cu celelalte."""
    cmd = [FFMPEG_BIN, "-v", "quiet", "-nostdin"]
    if start > 0:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", path]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    if channel is not None:
        cmd += ["-map", f"0:a:{stream or 0}", "-af", f"pan=mono|c0=c{channel}", "-ar", str(sr), "-f", "f32le", "-"]
    else:
        cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    flags = 0x08000000 if os.name == "nt" else 0  # fără fereastră de consolă pe Windows
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
    except FileNotFoundError:
        raise TimelineError("Nu găsesc ffmpeg. Pune ffmpeg.exe lângă ffprobe.exe sau în PATH.")
    if res.returncode != 0 or not res.stdout:
        return None
    return np.frombuffer(res.stdout, dtype=np.float32).copy()


def gcc_phat_locate(ref: "np.ndarray", sig: "np.ndarray", sr: int) -> Tuple[float, float]:
    """
    Găsește unde începe `ref` în `sig`. Returnează (poziție_în_secunde, încredere).
    Poziția poate fi negativă dacă `ref` începe înainte de `sig`.
    GCC-PHAT, limitat la 100-3500 Hz, e robust când microfoanele sunt diferite (cameră vs lavalieră).
    """
    n = 1
    while n < len(sig) + len(ref):
        n *= 2
    ref = ref - ref.mean()
    sig = sig - sig.mean()
    S = np.fft.rfft(sig, n)
    R = np.fft.rfft(ref, n)
    cross = S * np.conj(R)
    mag = np.abs(cross)
    cross = cross / (mag + 1e-3 * (mag.mean() + 1e-12))
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    cross[(freqs < 100) | (freqs > 3500)] = 0
    cc = np.fft.irfft(cross, n)

    # lag k: ref începe la poziția k în sig; k ∈ [-(len(ref)-1), len(sig)-1]
    neg = cc[n - (len(ref) - 1):] if len(ref) > 1 else cc[:0]
    pos = cc[:len(sig)]
    cc_lin = np.concatenate([neg, pos])
    lags = np.arange(-(len(neg)), len(pos))

    peak_i = int(np.argmax(cc_lin))
    peak = float(cc_lin[peak_i])
    med = float(np.median(cc_lin))
    std = float(cc_lin.std()) + 1e-12
    confidence = (peak - med) / std
    return lags[peak_i] / sr, confidence


# ---------------------------------------------------------------------------
# Detectarea canalului cu timecode (LTC) din sunetul camerelor
# ---------------------------------------------------------------------------

@dataclass
class ChannelInfo:
    total: int = 0                                   # canale audio în tot fișierul
    ltc: Optional[int] = None                        # canalul global (1-based) cu LTC, dacă există
    good: Optional[int] = None                       # canalul normal ales (1-based), doar dacă s-a găsit LTC
    layout: List[Tuple[int, int]] = field(default_factory=list)  # (stream, canal în stream) pentru fiecare canal global


def looks_like_ltc(x: "np.ndarray", sr: int) -> bool:
    """
    LTC = cod biphase-mark, aproape undă pătrată: treceri prin zero la intervale de T/2 sau T
    (doi timpi în raport 1:2). Un sunet normal (voce, muzică) nu are nici forma, nici regularitatea asta.
    """
    if len(x) < sr:
        return False
    x = x - float(x.mean())
    peak = float(np.abs(x).max())
    rms = float(np.sqrt(np.mean(x * x)))
    if peak < 1e-3 or rms < 1e-3 or peak / rms > 3.5:   # undă aproape pătrată (cu AAC apar supraoscilații)
        return False
    thr = 0.1 * peak
    idx = np.flatnonzero(np.abs(x) > thr)
    if len(idx) < 400:
        return False
    sign = x[idx] > 0
    pos = idx[1:][sign[1:] != sign[:-1]]               # momentele trecerilor prin zero
    iv = np.diff(pos).astype(np.float64)
    if len(iv) < 200:
        return False
    s = float(np.percentile(iv, 5))                    # semicelula scurtă (bit „1”)
    if not (3 <= s <= 30):                             # 24-60 fps la 48 kHz
        return False
    near_s = np.abs(iv - s) <= 0.25 * s
    near_l = np.abs(iv - 2 * s) <= 0.25 * (2 * s)
    return bool((near_s | near_l).mean() >= 0.9 and near_s.mean() >= 0.1 and near_l.mean() >= 0.1)


def _probe_audio_streams(path: str) -> List[int]:
    cmd = [FFPROBE_BIN, "-v", "quiet", "-select_streams", "a", "-show_entries", "stream=channels", "-of", "json", path]
    flags = 0x08000000 if os.name == "nt" else 0
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
        data = json.loads(res.stdout.decode("utf-8", "ignore") or "{}")
        return [int(s.get("channels", 0)) for s in data.get("streams", []) if int(s.get("channels", 0)) > 0]
    except Exception:
        return []


def analyze_channels(path: str, sr: int = 48000, seconds: float = 8.0) -> ChannelInfo:
    """Citește primele secunde din fiecare canal audio al fișierului și caută canalul cu LTC."""
    streams = _probe_audio_streams(path)
    info = ChannelInfo(total=sum(streams))
    if info.total < 2 or np is None:
        return info

    flags = 0x08000000 if os.name == "nt" else 0
    chans: List["np.ndarray"] = []
    for si, nch in enumerate(streams):
        cmd = [FFMPEG_BIN, "-v", "quiet", "-nostdin", "-i", path, "-t", f"{seconds:.1f}",
               "-map", f"0:a:{si}", "-ar", str(sr), "-f", "f32le", "-"]
        try:
            raw = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags).stdout
        except FileNotFoundError:
            raise TimelineError("Nu găsesc ffmpeg. Pune ffmpeg.exe lângă ffprobe.exe sau în PATH.")
        arr = np.frombuffer(raw, dtype=np.float32)
        arr = arr[: len(arr) // nch * nch].reshape(-1, nch) if len(arr) >= nch else np.zeros((0, nch), np.float32)
        for c in range(nch):
            chans.append(arr[:, c])
            info.layout.append((si, c))

    ltc = [i for i, ch in enumerate(chans) if looks_like_ltc(ch, sr)]
    if ltc:
        info.ltc = ltc[0] + 1
        rest = [(float(np.sqrt(np.mean(ch * ch))) if len(ch) else 0.0, -i)
                for i, ch in enumerate(chans) if i not in ltc]
        if rest:
            info.good = -max(rest)[1] + 1               # cel mai puternic canal normal (la egalitate, cel mai mic)
    return info


class CameraAudio:
    """Cache pentru analiza canalelor, per fișier video."""

    def __init__(self, options: "TimelineOptions"):
        self.enabled = options.skip_ltc_channel and np is not None
        self._cache: Dict[str, ChannelInfo] = {}

    def info(self, video: MediaFile) -> ChannelInfo:
        if not self.enabled:
            return ChannelInfo()
        if video.path not in self._cache:
            self._cache[video.path] = analyze_channels(video.path)
        return self._cache[video.path]


def _tod(dt: Optional[datetime]) -> Optional[datetime]:
    return datetime.combine(_REF_DATE, dt.time()) if dt else None


def _seconds_of_day(value: datetime) -> float:
    return value.hour * 3600.0 + value.minute * 60.0 + value.second + value.microsecond / 1e6


def _timecode_seconds(media: MediaFile) -> Optional[float]:
    """Convert SMPTE HH:MM:SS:FF to elapsed seconds using the media frame rate."""
    raw = (media.timecode or "").strip()
    match = re.search(r"(\d{1,2}):(\d{2}):(\d{2})[:;](\d{2,3})$", raw)
    if not match:
        return None
    hours, minutes, seconds, frames = map(int, match.groups())
    fps = float(media.fps or 25.0)
    nominal = max(1, int(round(fps)))
    if frames >= nominal:
        return None
    frame_count = ((hours * 3600 + minutes * 60 + seconds) * nominal) + frames
    if ";" in raw and abs(fps - 29.97) < 0.02:
        frame_count -= 2 * (hours * 60 + minutes - (hours * 60 + minutes) // 10)
    elif ";" in raw and abs(fps - 59.94) < 0.03:
        frame_count -= 4 * (hours * 60 + minutes - (hours * 60 + minutes) // 10)
    return (frame_count / fps) % 86400.0


def _clock_seconds(media: MediaFile, use_timecode: bool) -> Optional[float]:
    """Choose an absolute local clock: SMPTE TC, BWF sample reference, then metadata time."""
    if use_timecode:
        tc = _timecode_seconds(media)
        if tc is not None:
            return tc
        if media.time_reference is not None and media.sample_rate:
            return (media.time_reference / float(media.sample_rate)) % 86400.0
    return _seconds_of_day(media.start_time) if media.start_time else None


def _clock_delta(value: float, origin: float) -> float:
    """Shortest signed time-of-day difference, including recordings crossing midnight."""
    return ((value - origin + 43200.0) % 86400.0) - 43200.0


def _rec_run_groups(files: List[MediaFile]) -> List[str]:
    """
    Camerele al căror timecode merge doar cât se înregistrează (Rec Run): între două clipuri TC-ul avansează mult mai puțin
    decât timpul real (deloc, dacă nu lipsește niciun clip). Un asemenea TC nu e o oră și nu poate așeza clipurile pe zi.
    """
    by_group: Dict[str, List[MediaFile]] = {}
    for f in files:
        if f.file_type == "Video" and f.start_time and f.duration > 0 and _timecode_seconds(f) is not None:
            by_group.setdefault(_sync_group(f), []).append(f)
    found = []
    for group, clips in by_group.items():
        clips.sort(key=lambda f: f.start_time)
        continued = pauses = 0
        for a, b in zip(clips, clips[1:]):
            pause = (b.start_time - a.start_time).total_seconds() - a.duration
            if pause <= 10.0:
                continue                                   # filmate una după alta: nu spune nimic despre TC
            pauses += 1
            step = _clock_delta(_timecode_seconds(b), _timecode_seconds(a)) - a.duration
            continued += -1.0 <= step < min(0.8 * pause, pause - 5.0)
        if pauses and continued > pauses / 2:
            found.append(group)
    return found


TC_JUMP_SECONDS = 120.0     # un clip al cărui TC se abate cu mai mult de atât de la ceasul obișnuit al camerei are TC-ul greșit


def _format_tc(seconds: float, fps: Optional[float]) -> str:
    nominal = max(1, int(round(float(fps or 25.0))))
    seconds %= 86400.0
    whole = int(seconds)
    frames = min(nominal - 1, int((seconds - whole) * nominal))
    return f"{whole // 3600:02d}:{whole // 60 % 60:02d}:{whole % 60:02d}:{frames:02d}"


def _tc_jumps(files: List[MediaFile]) -> Tuple[Dict[str, str], List[str]]:
    """
    Clipurile unei camere al căror timecode nu se potrivește cu restul camerei. Pentru fiecare clip, diferența
    TC − ora filmării e aceeași pe toată ziua (ceasul camerei); dacă la câteva clipuri sare (TC schimbat/resetat
    pentru un timp), TC-ul lor nu spune unde sunt în zi. Le dau TC-ul calculat din ora filmării + diferența obișnuită.
    Întoarce {cale: TC nou} și mesajele pentru utilizator. Nu face nimic dacă orele filmării nu sunt credibile.
    """
    by_group: Dict[str, List[MediaFile]] = {}
    for f in files:
        if f.file_type == "Video" and f.start_time and _timecode_seconds(f) is not None:
            by_group.setdefault(_sync_group(f), []).append(f)
    fixed: Dict[str, str] = {}
    messages: List[str] = []
    for group, clips in by_group.items():
        if len(clips) < 3:
            continue
        days = [_seconds_of_day(f.start_time) for f in clips]
        if max(days) - min(days) < 60.0:
            continue                              # orele filmării nu se deosebesc (ex. data copierii): nu am reper
        offs = [_clock_delta(_timecode_seconds(f), d) for f, d in zip(clips, days)]
        best = max(offs, key=lambda o: sum(abs(_clock_delta(p, o)) <= TC_JUMP_SECONDS for p in offs))
        close = [_clock_delta(p, best) for p in offs if abs(_clock_delta(p, best)) <= TC_JUMP_SECONDS]
        if len(close) < 0.6 * len(clips):
            continue                              # nu există un ceas obișnuit clar
        usual = best + statistics.median(close)
        odd = [(f, d, o) for f, d, o in zip(clips, days, offs) if abs(_clock_delta(o, usual)) > TC_JUMP_SECONDS]
        if not odd:
            continue
        for f, d, _ in odd:
            fixed[f.path] = _format_tc(d + usual, f.fps)
        odd.sort(key=lambda x: x[0].filename)
        jump = statistics.median(_clock_delta(o, usual) for _, _, o in odd)
        names = odd[0][0].filename if len(odd) == 1 else f"{odd[0][0].filename} … {odd[-1][0].filename}"
        sign = "înainte" if jump > 0 else "în urmă"
        messages.append(f"{group}: {len(odd)} clipuri ({names}) au timecode-ul cu {abs(jump) / 60:.0f} min {sign} față de "
                        f"restul camerei; le-am așezat după ora filmării (Start TC-ul din Resolve nu se schimbă).")
    return fixed, messages


def _sync_group(media: MediaFile) -> str:
    # All files from one camera/recorder share a clock correction. This preserves their
    # recorded order instead of allowing a bad individual correlation to create extra tracks.
    return _video_label(media) if media.file_type == "Video" else _audio_label(media)


def _weighted_median(samples: List[Tuple[float, float]]) -> float:
    ordered = sorted(samples, key=lambda item: item[0])
    total = sum(max(0.0, weight) for _, weight in ordered)
    if not ordered or total <= 0:
        return statistics.median(value for value, _ in ordered) if ordered else 0.0
    running = 0.0
    for value, weight in ordered:
        running += max(0.0, weight)
        if running >= total / 2:
            return value
    return ordered[-1][0]


class _Locator:
    """Calculează (și ține în cache) poziția începutului unui video în fișierele audio."""

    def __init__(self, opt: TimelineOptions, log: Callable[[str], None], cam_audio: "CameraAudio"):
        self.opt = opt
        self.log = log
        self.cam_audio = cam_audio
        self._ref_cache: Dict[str, Optional["np.ndarray"]] = {}
        self._pair_cache: Dict[Tuple[str, str], Optional[Tuple[float, float]]] = {}

    def _ref(self, video: MediaFile):
        if video.path not in self._ref_cache:
            ci = self.cam_audio.info(video)
            if ci.ltc and ci.good:   # fără canalul cu timecode, ca să nu strice corelația
                si, ch = ci.layout[ci.good - 1]
                ref = decode_mono(video.path, 0.0, self.opt.ref_seconds, self.opt.sample_rate, stream=si, channel=ch)
            else:
                ref = decode_mono(video.path, 0.0, self.opt.ref_seconds, self.opt.sample_rate)
            if ref is not None and (len(ref) < 3 * self.opt.sample_rate or float(np.abs(ref).max()) < 1e-4):
                ref = None  # prea scurt sau mut
            self._ref_cache[video.path] = ref
        return self._ref_cache[video.path]

    def locate(self, video: MediaFile, audio: MediaFile, expected: float) -> Optional[Tuple[float, float]]:
        """Poziția (secunde în fișierul audio) la care începe video-ul + încrederea. None dacă nu se poate."""
        key = (video.path, audio.path)
        if key in self._pair_cache:
            return self._pair_cache[key]

        ref = self._ref(video)
        result = None
        if ref is not None:
            sr = self.opt.sample_rate
            ref_len = len(ref) / sr
            best = None
            full_duration = max(0.0, audio.duration)
            # Căutare în ferestre progresiv mai largi centrate pe expected; nu mai căutăm
            # niciodată fișierul întreg — asta reducea GCC-PHAT la zgomot pe fișiere lungi.
            for w in self.opt.search_windows:
                win_start = max(0.0, expected - w)
                win_end = min(full_duration, expected + ref_len + w) if full_duration > 0 else expected + ref_len + w
                win_len = win_end - win_start
                if win_len < min(ref_len * 0.5, 1.0):
                    continue
                sig = decode_mono(audio.path, win_start, win_len, sr)
                if sig is None or len(sig) < len(ref) // 2:
                    continue
                pos, conf = gcc_phat_locate(ref, sig, sr)
                cand = (win_start + pos, conf)
                if best is None or conf > best[1]:
                    best = cand
                if conf >= self.opt.min_confidence:
                    break
            result = best
        self._pair_cache[key] = result
        return result


# ---------------------------------------------------------------------------
# Ceasul fiecărui aparat față de cameră, măsurat din sunet pe toată ziua
# ---------------------------------------------------------------------------

NEAR_CLOCK = 1200.0          # întâi se caută ceasuri greșite cu cel mult 20 de minute, apoi oricât
CLOCK_AGREE = 1.5            # două clipuri „spun același lucru” dacă diferă cu atât (ora clipului e la secundă întreagă)
PROBE_SECONDS = 24.0


def _search_many(refs: List["np.ndarray"], sig: "np.ndarray", sr: int,
                 cancelled: Callable[[], bool] = lambda: False) -> List[Tuple[float, float]]:
    """
    Caută fiecare bucată din `refs` în tot `sig` (GCC-PHAT pe blocuri) -> [(poziție s, încredere)]. Spectrul unui bloc se
    calculează o singură dată pentru toate bucățile, deci o oră de sunet cu zeci de bucăți durează secunde, nu minute.
    """
    n = 1 << 20
    longest = max(len(x) for x in refs)
    hop = n - longest
    band = slice(int(100 * n / sr), int(3500 * n / sr))

    def whiten(x: "np.ndarray") -> "np.ndarray":
        spec = np.fft.rfft(x - x.mean(), n)
        mag = np.abs(spec)
        spec = spec / (mag + 1e-2 * float(mag.mean()) + 1e-12)
        out = np.zeros(len(spec), dtype=np.complex64)
        out[band] = spec[band]
        return out

    spectra = [np.conj(whiten(x)) for x in refs]
    pad = longest // 2                                    # clipul poate începe înaintea fișierului sau trece de sfârșitul lui
    padded = np.concatenate([np.zeros(pad, np.float32), sig, np.zeros(pad, np.float32)])
    best = [(0.0, 0.0)] * len(refs)
    for start in range(0, max(1, len(padded) - longest + 1), hop):
        if cancelled():
            raise TimelineError("Anulat de utilizator.")
        block = padded[start:start + n]
        if float(np.abs(block).max()) < 1e-4:
            continue
        spec = whiten(block)
        for i, ref_spec in enumerate(spectra):
            cc = np.fft.irfft(spec * ref_spec, n)[:hop]
            k = int(np.argmax(cc))
            conf = float(cc[k]) / (float(cc.std()) + 1e-12)
            if conf > best[i][1]:
                best[i] = ((start + k - pad) / sr, conf)
    return best


def _agreed_offset(votes: List[Tuple[str, float, float]], min_count: int) -> Optional[Tuple[float, int]]:
    """
    Diferența de ceas pe care o confirmă mai multe clipuri diferite -> (secunde, câte clipuri). Un singur vârf fals poate avea
    încredere mai mare decât potrivirile bune (muzica se repetă), deci contează acordul, nu cel mai mare vârf.
    votes: (clip, diferență, încredere).
    """
    def support(center: float) -> Dict[str, Tuple[float, float]]:
        near: Dict[str, Tuple[float, float]] = {}
        for clip, value, conf in votes:
            if abs(_clock_delta(value, center)) <= CLOCK_AGREE and conf > near.get(clip, (0.0, 0.0))[1]:
                near[clip] = (center + _clock_delta(value, center), conf)
        return near

    if not votes:
        return None
    groups = [support(value) for _, value, _ in votes]
    best = max(groups, key=lambda g: (len(g), sum(c for _, c in g.values())))
    center = _weighted_median([(v, min(c, 60.0)) for v, c in best.values()])
    rivals = [len(g) for g, (_, value, _) in zip(groups, votes) if abs(_clock_delta(value, center)) > 2 * CLOCK_AGREE + 0.5]
    strong = sum(c >= 25.0 for _, c in best.values())
    if len(best) <= max(rivals, default=0) or not (len(best) >= min_count or (min_count <= 3 and strong >= 2)):
        return None
    return center, len(best)


def _probe_clips(videos: List[MediaFile], per_bin: int = 2, bin_seconds: float = 600.0) -> List[MediaFile]:
    """Câteva clipuri lungi din fiecare 10 minute de filmare: destule pentru orice aparat, oriunde ar cădea pe zi."""
    bins: Dict[Tuple[str, int], List[MediaFile]] = {}
    for v in videos:
        if v.channels and v.duration >= 8.0:
            bins.setdefault((str(v.start_time.date()), int(_seconds_of_day(v.start_time) // bin_seconds)), []).append(v)
    return [v for members in bins.values() for v in sorted(members, key=lambda f: -f.duration)[:per_bin]]


_CLOCK_CACHE: Dict[tuple, tuple] = {}        # aceleași fișiere, rescanate cu alt program al zilei, nu se mai măsoară o dată


def _measure_clocks(camera: List[MediaFile], targets: Dict[str, List[MediaFile]], use_timecode: bool, options: TimelineOptions,
                    cam_audio: "CameraAudio", log: Callable[[str], None], cancelled: Callable[[], bool]
                    ) -> Tuple[Dict[str, Tuple[float, int]], Dict[str, float]]:
    """
    Cu cât e ceasul camerei înaintea fiecărui aparat din `targets` (grup -> fișiere audio).
    -> (grup -> (secunde, câte clipuri confirmă), fișier -> secunde, doar la fișierele care diferă clar de grupul lor).
    """
    sr = options.sample_rate
    probes = _probe_clips(camera)

    def load(v: MediaFile) -> Optional["np.ndarray"]:
        if cancelled():
            return None
        ci = cam_audio.info(v)
        kw = dict(stream=ci.layout[ci.good - 1][0], channel=ci.layout[ci.good - 1][1]) if ci.ltc and ci.good else {}
        x = decode_mono(v.path, 0.0, min(PROBE_SECONDS, v.duration), sr, **kw)
        return x if x is not None and len(x) >= 6 * sr and float(np.abs(x).max()) >= 1e-4 else None

    clock = {f.path: _clock_seconds(f, use_timecode) for f in probes + [a for files in targets.values() for a in files]}
    key = (tuple(sorted(clock.items())), tuple(sorted((g, tuple(sorted(f.path for f in files))) for g, files in targets.items())))
    if key in _CLOCK_CACHE:
        return _CLOCK_CACHE[key]
    votes: Dict[str, List[Tuple[str, float, float]]] = {}             # fișier audio -> voturi
    found: Dict[str, Tuple[float, int]] = {}
    workers = max(2, min(6, (os.cpu_count() or 4) // 2))
    with ThreadPoolExecutor(workers) as pool:
        loaded = [(v, x) for v, x in zip(probes, pool.map(load, probes)) if x is not None]
        if cancelled():
            raise TimelineError("Anulat de utilizator.")

        def search(job: Tuple[MediaFile, List[Tuple[MediaFile, "np.ndarray"]]]) -> List[Tuple[str, float, float]]:
            audio, clips = job
            sig = decode_mono(audio.path, 0.0, None, sr)
            if sig is None or len(sig) < 5 * sr or float(np.abs(sig).max()) < 1e-4:
                return []
            return [(v.path, _clock_delta(clock[v.path], clock[audio.path] + pos), conf)
                    for (v, _), (pos, conf) in zip(clips, _search_many([x for _, x in clips], sig, sr, cancelled)) if conf >= 10.0]

        for near in (True, False):
            jobs = []
            for group, files in targets.items():
                if group in found:
                    continue
                for a in files:
                    if a.duration < 5.0:
                        continue
                    clips = [(v, x) for v, x in loaded if not near or
                             -NEAR_CLOCK - v.duration <= _clock_delta(clock[v.path], clock[a.path]) <= a.duration + NEAR_CLOCK]
                    if clips:
                        jobs.append((a, clips))
            if jobs:
                log(f"Caut ceasul aparatelor de sunet {'aproape de ora lor' if near else 'pe toată ziua'}: "
                    f"{len(jobs)} fișiere, {len({v.path for _, c in jobs for v, _ in c})} clipuri de probă ...")
            for (a, _), result in zip(jobs, pool.map(search, jobs)):
                votes[a.path] = [vote for vote in result if not near or abs(vote[1]) <= NEAR_CLOCK]
            for group, files in targets.items():
                if group not in found:
                    agreed = _agreed_offset([vote for a in files for vote in votes.get(a.path, [])], 3 if near else 4)
                    if agreed:
                        found[group] = agreed

    own: Dict[str, float] = {}
    for group, (center, _) in found.items():
        for a in targets[group]:
            alone = _agreed_offset(votes.get(a.path, []), 4)          # alt aparat ajuns în același grup
            if alone and abs(_clock_delta(alone[0], center)) > 4.0:
                own[a.path] = alone[0]
                continue
            sure = [(center + _clock_delta(value, center), conf) for _, value, conf in votes.get(a.path, [])
                    if conf >= 25.0 and abs(_clock_delta(value, center)) <= 4.0]
            if len(sure) >= 2:
                value = _weighted_median([(x, min(c, 60.0)) for x, c in sure])
                if abs(value - center) > 0.5 and sum(abs(x - value) <= 0.7 for x, _ in sure) >= max(2, 0.7 * len(sure)):
                    own[a.path] = value
    if cancelled():
        raise TimelineError("Anulat de utilizator.")
    _CLOCK_CACHE[key] = (found, own)
    return found, own


def _shift_clock(media: MediaFile, seconds: float) -> MediaFile:
    """Același fișier, cu ora mutată (fișierul de pe disc rămâne neatins)."""
    rate = media.sample_rate or 0
    delta = timedelta(seconds=seconds)
    tc = _timecode_seconds(media)
    if media.time_reference is not None and rate:
        reference = int(round(media.time_reference + seconds * rate)) % int(86400 * rate)
    elif tc is not None and rate:
        reference = int(round(((tc + seconds) % 86400.0) * rate))
    else:
        reference = media.time_reference
    return replace(media, start_time=media.start_time + delta, end_time=media.end_time + delta if media.end_time else None,
                   time_reference=reference, timecode=None)


def _correct_clocks(clusters: List[MomentCluster], plan: "TimelinePlan", use_timecode: bool, options: TimelineOptions,
                    cam_audio: "CameraAudio", log: Callable[[str], None], cancelled: Callable[[], bool]
                    ) -> Tuple[List[MomentCluster], Dict[str, float], set, Dict[str, float]]:
    """
    Aduce toate aparatele la același ceas înainte de sincronizarea pe momente: fiecare recorder are ceasul lui, uneori greșit cu
    minute sau ore. -> (momente cu orele corectate, fișier -> secunde mutate, fișierele cu ceas măsurat,
    cameră -> corecția ei pe toată ziua, pentru momentele în care nu a mers niciun recorder)
    """
    cameras: Dict[str, List[MediaFile]] = {}
    recorders: Dict[str, List[MediaFile]] = {}
    for f in {f.path: f for cl in clusters for f in cl.files if _usable(f)}.values():
        if f.file_type == "Video":
            cameras.setdefault(_sync_group(f), []).append(f)
        elif f.file_type == "Audio":
            recorders.setdefault(_sync_group(f), []).append(f)
    if not cameras or not recorders:
        return clusters, {}, set(), {}
    main = max(cameras, key=lambda g: sum(f.duration for f in cameras[g]))
    found, own = _measure_clocks(cameras[main], recorders, use_timecode, options, cam_audio, log, cancelled)

    # Reperul: ceasul BWF comun (recordere sincronizate între ele), altfel recorderul BWF apropiat de cameră, altfel camera.
    bwf = {g: found[g][0] for g in found if any(f.time_reference is not None for f in recorders[g])}
    frame = 0.0
    if bwf:
        agree = {g: [x for x in bwf.values() if abs(_clock_delta(x, value)) <= 2.0] for g, value in bwf.items()}
        most = max(agree, key=lambda g: (len(agree[g]), -abs(bwf[g])))
        if len(agree[most]) >= 2:
            frame = statistics.median(agree[most])
        elif abs(bwf[most]) <= 60.0:
            frame = bwf[most]

    shifts: Dict[str, float] = {}
    for group, files in recorders.items():
        if group not in found:
            continue
        for f in files:
            value = own.get(f.path, found[group][0]) - frame
            if abs(value) > 0.5:
                shifts[f.path] = value
        log(f"Ceasul {group}: {-found[group][0]:+.1f}s față de camera {main}, confirmat de {found[group][1]} clipuri.")
        if abs(found[group][0] - frame) > 60.0:
            hours, rest = divmod(int(round(abs(found[group][0]))), 3600)
            plan.notes.append(f"{group}: ceasul aparatului e {'în urmă' if found[group][0] > 0 else 'înainte'} cu "
                              f"{hours} h {rest // 60:02d} min {rest % 60:02d} s față de cameră; l-am corectat după sunet.")
    for group, files in recorders.items():
        if group not in found and sum(f.duration for f in files) >= 10.0:
            plan.warnings.append(f"{group}: nu am găsit același sunet și la cameră, deci nu-i pot verifica ceasul; "
                                 "îl așez după ora lui. Verifică-l pe timeline.")

    usual: Dict[str, float] = {main: 0.0 if abs(frame) > 60.0 else -frame} if found else {}
    if abs(frame) > 60.0:
        shifts.update({f.path: -frame for f in cameras[main]})
    linked = {f.path for g in found for f in recorders[g]}
    if linked:
        linked.update(f.path for f in cameras[main])
        heard = {f.path: (_shift_clock(f, shifts[f.path]) if f.path in shifts else f)
                 for g in found for f in recorders[g]}
        for group, files in cameras.items():           # celelalte camere, față de recorderele deja puse la același ceas
            if group == main:
                continue
            log(f"Verific ceasul camerei {group} ...")
            other, _ = _measure_clocks(files, {g: [heard[f.path] for f in recorders[g]] for g in found},
                                       use_timecode, options, cam_audio, log, cancelled)
            if other:
                linked.update(f.path for f in files)
                value = max(other.values(), key=lambda x: x[1])[0]
                usual[group] = 0.0 if abs(value) > 60.0 else -value
                if abs(value) > 60.0:                  # sub un minut se ocupă corecția pe momente, mai fină
                    shifts.update({f.path: -value for f in files})
                    plan.notes.append(f"{group}: ceasul camerei diferă cu {value:+.0f} s; l-am corectat după sunet.")
    if not shifts:
        return clusters, shifts, linked, usual

    fixed = [replace(cl, files=[_shift_clock(f, shifts[f.path]) if f.path in shifts else f for f in cl.files]) for cl in clusters]

    # Momentele au fost făcute după ceasul greșit: un fișier mutat trece la momentul în care s-a înregistrat de fapt. Dacă nu se
    # suprapune cu niciunul, la cel mai apropiat, dar nu mai departe de o jumătate de oră. Un moment se întinde cât clipurile camerei
    # principale sau, dacă nu are, cât celelalte fișiere cu ora bună.
    cam_shift = shifts.get(cameras[main][0].path, 0.0)
    wrong = {f.path for cl in fixed for f in cl.files if f.path in linked and abs(shifts.get(f.path, 0.0) - cam_shift) > 60.0}
    spans = []
    for cl in fixed:
        timed = [f for f in cl.files if _usable(f) and _clock_seconds(f, use_timecode) is not None]
        good = [f for f in timed if f.file_type == "Video" and _sync_group(f) == main] or [
            f for f in timed if f.path not in wrong or abs(shifts.get(f.path, 0.0) - cam_shift) <= 1800.0]
        if good:
            origin = _clock_seconds(good[0], use_timecode)
            ends = [(_clock_delta(_clock_seconds(f, use_timecode), origin), f.duration) for f in good]
            spans.append((cl, origin + min(x for x, _ in ends), max(x + d for x, d in ends) - min(x for x, _ in ends)))
    for cl in fixed:
        for f in list(cl.files):
            if f.path not in wrong or not spans:
                continue
            start = _clock_seconds(f, use_timecode)

            def common(span) -> float:
                begin = _clock_delta(start, span[1])
                return min(begin + f.duration, span[2]) - max(begin, 0.0)
            best = max(spans, key=common)
            if best[0] is not cl and common(best) > -1800.0:
                cl.files.remove(f)
                best[0].files.append(f)
    return fixed, shifts, linked, usual


def correct_moments(clusters: List[MomentCluster], log: Callable[[str], None] = lambda m: None,
                    cancelled: Callable[[], bool] = lambda: False) -> Tuple[List[MomentCluster], List[str]]:
    """
    Momentele de după scanare, cu fiecare înregistrare în momentul în care s-a făcut de fapt, nu în cel dat de ceasul greșit al
    aparatului. Fișierele rămân aceleași obiecte, cu ora lor; abaterea măsurată se notează în `clock_offset`. Momentele rămase goale
    dispar. -> (momente, mesaje despre ceasurile corectate). Fără numpy sau fără recordere, momentele rămân cum sunt.
    """
    drone = [cl for cl in clusters if cl.is_drone]
    rest = [cl for cl in clusters if not cl.is_drone]
    original = {f.path: f for cl in rest for f in cl.files}
    for f in original.values():
        f.clock_offset = None
    if np is None:
        return clusters, []
    options, plan = TimelineOptions(), TimelinePlan()
    fixed, shifts, linked, usual = _correct_clocks(rest, plan, False, options, CameraAudio(options), log, cancelled)
    if cancelled():
        raise TimelineError("Anulat de utilizator.")
    if not linked:
        return clusters, plan.notes
    main = next(iter(usual))                                     # prima intrare e camera principală
    cam = next(f.path for f in original.values() if f.file_type == "Video" and _sync_group(f) == main)
    for path in linked:
        original[path].clock_offset = shifts.get(path, 0.0) - shifts.get(cam, 0.0) - usual[main]

    out, moved = [], 0
    for old, new in zip(rest, fixed):
        before, after = {f.path for f in old.files}, {f.path for f in new.files}
        if before == after:
            out.append(old)
            continue
        arrived = after - before
        moved += len(arrived)
        if not after:
            log(f"Momentul „{old.name}” a rămas gol (avea doar înregistrări cu ceasul greșit) și a fost scos.")
            continue
        files = [original[f.path] for f in new.files]
        for f in files:
            if f.path in arrived:
                log(f"{f.filename}: mutat în „{old.name}”, unde s-a înregistrat de fapt.")
                if not f.is_wow_moment:
                    f.davinci_color = old.color
        begin, end = old.start_time, old.end_time
        if begin:
            anchor, spans = _seconds_of_day(begin), []
            for f in files:
                if f.start_time:
                    at = _clock_delta(_seconds_of_day(f.start_time) + (f.clock_offset or 0.0), anchor)
                    spans.append((at, at + f.duration))
            if spans:
                begin, end = begin + timedelta(seconds=min(s for s, _ in spans)), begin + timedelta(seconds=max(e for _, e in spans))
        out.append(replace(old, files=files, start_time=begin, end_time=end))
    if moved:
        log(f"{moved} înregistrări au trecut în momentul corect.")
    return out + drone, plan.notes


def _settle_together(plan: "TimelinePlan", free_clips: set, options: TimelineOptions, cam_audio: "CameraAudio",
                     log: Callable[[str], None], cancelled: Callable[[], bool]) -> int:
    """
    Potrivirea fină a tuturor clipurilor și înregistrărilor deodată. Fiecare clip se compară cu fiecare înregistrare externă cu care
    se suprapune, apoi se caută pozițiile care împacă toate măsurătorile (cele mai mici pătrate, cu măsurătorile nepotrivite scoase).
    Altfel un clip se lipește de un recorder, vecinul lui de altul, iar diferența dintre recordere rămâne între ele.
    `free_clips`: clipurile care se pot muta (cele fără TC); celelalte rămân pe loc și se mută doar înregistrările.
    """
    sr, margin = options.sample_rate, 2.0
    external = [it for it in plan.items if it.kind == "audio" and it.media.file_type == "Audio"]
    cams = [it for it in plan.items if it.kind == "video" and it.media.channels and it.length_sec >= 3.0]

    def measure(v: PlacedClip) -> List[Tuple[str, str, float, float]]:
        near = [a for a in external if min(a.record_sec + a.length_sec, v.record_sec + v.length_sec) - max(a.record_sec, v.record_sec) >= 3.0]
        if not near or cancelled():
            return []
        size = min(20.0, v.length_sec)
        ci = cam_audio.info(v.media)
        kw = dict(stream=ci.layout[ci.good - 1][0], channel=ci.layout[ci.good - 1][1]) if ci.ltc and ci.good else {}
        refs: Dict[float, Optional["np.ndarray"]] = {}
        out = []
        for a in near:
            best = None
            for at in sorted({0.0, (v.length_sec - size) / 2.0, v.length_sec - size}):      # început, mijloc, sfârșit
                nominal = v.record_sec + at - a.record_sec + a.src_in_sec
                if nominal < 0 or nominal + size > a.media.duration:
                    continue
                if at not in refs:
                    x = decode_mono(v.media.path, at, size, sr, **kw)
                    refs[at] = x if x is not None and len(x) >= 2.5 * sr and float(np.abs(x).max()) >= 1e-4 else None
                if refs[at] is None:
                    continue
                begin = max(0.0, nominal - margin)
                sig = decode_mono(a.media.path, begin, nominal - begin + size + margin, sr)
                if sig is None or len(sig) < len(refs[at]):
                    continue
                pos, conf = gcc_phat_locate(refs[at], sig, sr)
                if abs(begin + pos - nominal) <= margin - 0.05 and (best is None or conf > best[1]):
                    best = (begin + pos - nominal, conf)
                if conf >= 2 * options.fine_min_confidence:
                    break                                  # destul de sigur: nu mai decodez și restul clipului
            if best and best[1] >= options.fine_min_confidence:
                out.append((v.media.path, a.media.path, best[0], best[1]))
        return out

    log(f"Potrivire fină: {len(cams)} clipuri față de {len(external)} înregistrări externe ...")
    with ThreadPoolExecutor(max(2, min(8, (os.cpu_count() or 4) // 2))) as pool:
        rows = [row for part in pool.map(measure, cams) for row in part]
    if cancelled():
        raise TimelineError("Anulat de utilizator.")
    if not rows:
        return 0

    # lag > 0: clipul e cu `lag` prea devreme față de înregistrare -> mutare(clip) - mutare(înregistrare) = lag
    names = sorted({a for _, a, _, _ in rows} | {v for v, _, _, _ in rows if v in free_clips})
    index = {n: i for i, n in enumerate(names)}
    move = np.zeros(len(names))
    active = list(rows)
    for _ in range(8):
        matrix = np.zeros((len(active) + len(names), len(names)))
        target = np.zeros(len(active) + len(names))
        for k, (v, a, lag, conf) in enumerate(active):
            w = math.sqrt(min(conf, 60.0))
            matrix[k, index[a]] = -w
            if v in index:
                matrix[k, index[v]] = w
            target[k] = w * lag
        for i in range(len(names)):                        # fără altă dovadă, rămâne unde e
            matrix[len(active) + i, i] = 0.05
        move = np.linalg.lstsq(matrix, target, rcond=None)[0]
        miss = [abs((move[index[v]] if v in index else 0.0) - move[index[a]] - lag) for v, a, lag, _ in active]
        limit = max(0.06, 3.0 * statistics.median(miss))
        kept = [row for row, e in zip(active, miss) if e <= limit]
        if len(kept) == len(active):
            break
        active = kept
    proven = {n for v, a, _, _ in active for n in (v, a)}
    final = {name: float(move[i]) for name, i in index.items() if name in proven}
    # o înregistrare fără potrivire proprie (ex. ultima bucată, unde nu mai vorbește nimeni) urmează cea mai apropiată
    # înregistrare a aceluiași aparat: altfel s-ar suprapune cu ea sau ar lăsa un gol
    for it in external:
        sure = [o for o in external if o.media.path in proven and _sync_group(o.media) == _sync_group(it.media)]
        if it.media.path not in proven and sure:
            final[it.media.path] = final[min(sure, key=lambda o: max(
                it.record_sec - o.record_sec - o.length_sec, o.record_sec - it.record_sec - it.length_sec)).media.path]
    moved = 0
    for name, value in final.items():
        if abs(value) < 0.002:
            continue
        moved += 1
        for it in plan.items:
            if it.media.path == name:
                it.record_sec += value
                if it.kind == "video" or it.media.file_type == "Audio":
                    it.sync_info += f" · fin {value:+.3f}s"
    log(f"Potrivire fină: {len(active)} din {len(rows)} măsurători concordă; am mutat {moved} fișiere.")
    return moved


# ---------------------------------------------------------------------------
# Construirea planului
# ---------------------------------------------------------------------------

def _usable(f: MediaFile) -> bool:
    return f.duration > 0 and f.start_time is not None and os.path.exists(f.path)


def _video_label(f: MediaFile) -> str:
    return f"{f.device_name} {f.role_label}".strip() if f.role_label else f.device_name


def _audio_label(f: MediaFile) -> str:
    name = f"{f.device_name} {f.role_label}".strip() if f.role_label else f.device_name
    parent = os.path.basename(os.path.dirname(f.path)).strip().replace("_", " ")
    unit = getattr(f, "source_unit", "") or ""
    pro_match = re.match(r"(?i)^pro\s*0?(\d+)$", parent)
    client_match = re.match(r"(?i)^client[-_ ]?0?(\d+)_", f.filename)
    if not unit and pro_match:
        unit = f"PRO {int(pro_match.group(1)):02d}"
    elif not unit and client_match:
        unit = f"Client {int(client_match.group(1)):02d}"
    if unit:
        name += f" · {unit}"
    return f"{f.audio_category or 'Audio'} · {name}"


def _fine_align_external_audio(
    plan: "TimelinePlan",
    options: "TimelineOptions",
    cam_audio: "CameraAudio",
    log: Callable[[str], None],
    cancelled: Callable[[], bool],
) -> List["PlacedClip"]:
    """
    Aliniere fina a fiecarui fisier audio extern la sunetul camerei, pe zonele unde se suprapun pe timeline.
    Ceasurile recorderelor deriva fata de camera (zeci de ppm, deci 0,1-0,2 s pe cateva ore), iar corectia pe
    dispozitiv e o singura valoare. Aici se masoara decalajul real (GCC-PHAT, pe ferestre de 30 s) si fisierul se muta
    doar daca ferestrele concorda; un varf izolat sau fals nu muta nimic. Toate copiile aceluiasi fisier se muta la fel.
    """
    if np is None:
        return []
    sr = options.sample_rate
    margin = float(options.fine_search_seconds)
    cams = [it for it in plan.items if it.kind == "video"]
    by_path: Dict[str, List[PlacedClip]] = {}
    for it in plan.items:
        if it.kind == "audio" and it.media.file_type == "Audio":
            by_path.setdefault(it.media.path, []).append(it)
    if not cams or not by_path:
        return []

    window = 30.0
    shifted: List[PlacedClip] = []
    log(f"Aliniere fina a {len(by_path)} fisiere audio externe la sunetul camerei ...")
    for path, copies in by_path.items():
        if cancelled():
            raise TimelineError("Anulat de utilizator.")
        a = copies[0]
        a0, a1 = a.record_sec, a.record_sec + a.length_sec
        samples: List[Tuple[float, float]] = []
        for v in cams:
            lo, hi = max(a0, v.record_sec), min(a1, v.record_sec + v.length_sec)
            if hi - lo < 25.0:
                continue
            starts = [lo + 1.0] if hi - lo <= window + 3.0 else [lo + 2.0, (lo + hi) / 2.0 - window / 2.0, hi - window - 2.0]
            ci = cam_audio.info(v.media)
            for t0 in starts:
                d = min(window, hi - t0)
                cam_start = t0 - v.record_sec + v.src_in_sec
                if ci.ltc and ci.good:
                    si, ch = ci.layout[ci.good - 1]
                    ref = decode_mono(v.media.path, cam_start, d, sr, stream=si, channel=ch)
                else:
                    ref = decode_mono(v.media.path, cam_start, d, sr)
                nominal = t0 - a0 + a.src_in_sec            # unde ar trebui sa fie in fisierul extern, daca e sincron
                ext_start = max(0.0, nominal - margin)
                sig = decode_mono(a.media.path, ext_start, d + 2 * margin, sr)
                if ref is None or sig is None or len(ref) < 10 * sr or len(sig) < len(ref):
                    continue
                pos, conf = gcc_phat_locate(ref, sig, sr)
                lag = (ext_start + pos) - nominal            # > 0: fisierul extern e intarziat fata de camera
                if conf >= options.fine_min_confidence and abs(lag) <= margin - 0.05:
                    samples.append((lag, conf))
        if len(samples) < 2:
            continue
        med = _weighted_median(samples)
        good = [(lag, conf) for lag, conf in samples if abs(lag - med) <= 0.08]
        if len(good) < 2 or len(good) < 0.6 * len(samples):
            log(f"[aliniere fina] {a.media.filename}: ferestre neconcordante ({len(good)}/{len(samples)}), nu mut fisierul")
            continue
        delta = -_weighted_median(good)
        if abs(delta) < 0.02:
            continue
        for it in copies:
            new_rec = it.record_sec + delta
            if new_rec < 0:                                   # nu pot incepe inainte de 0: tai inceputul fisierului
                it.src_in_sec += -new_rec
                it.length_sec += new_rec
                new_rec = 0.0
            it.record_sec = new_rec
            it.sync_info += f" · aliniere fina {delta:+.3f}s"
            shifted.append(it)
        log(f"[aliniere fina] {a.media.filename}: {delta:+.3f}s ({len(good)} din {len(samples)} ferestre)")
    return shifted


def build_plan(
    clusters: List[MomentCluster],
    options: TimelineOptions,
    log: Callable[[str], None] = lambda m: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> TimelinePlan:
    waveform = options.sync_mode in {SYNC_WAVEFORM, SYNC_COMBINED}
    use_timecode = options.sync_mode in {SYNC_TIMECODE, SYNC_COMBINED}
    if waveform and np is None:
        raise TimelineError("Sincronizarea pe forma de undă are nevoie de numpy.\n"
                            "Instalează cu:  python -m pip install numpy")

    clusters = [cl for cl in clusters if not cl.is_drone]     # drona se adaugă separat (append_drone), nu se sincronizează
    plan = TimelinePlan()
    if use_timecode:
        rec_run = _rec_run_groups([f for cl in clusters for f in cl.files])
        if rec_run:
            for group in rec_run:
                message = f"{group}: timecode-ul merge doar cât înregistrezi (Rec Run), nu e ora reală; folosesc ora filmării."
                plan.warnings.append(message)
                log(message)
            clusters = [replace(cl, files=[replace(f, timecode=None) if f.file_type == "Video" and _sync_group(f) in rec_run else f
                                           for f in cl.files]) for cl in clusters]
        jumped, messages = _tc_jumps([f for cl in clusters for f in cl.files])
        for message in messages:
            plan.warnings.append(message)
            log(message)
        if jumped:
            clusters = [replace(cl, files=[replace(f, timecode=jumped[f.path]) if f.path in jumped else f
                                           for f in cl.files]) for cl in clusters]
    cam_audio = CameraAudio(options)
    locator = _Locator(options, log, cam_audio) if waveform else None
    clock_shift: Dict[str, float] = {}
    linked: set = set()
    usual: Dict[str, float] = {}
    if waveform:
        clusters, clock_shift, linked, usual = _correct_clocks(clusters, plan, use_timecode, options, cam_audio, log, cancelled)
    free_clips: set = set()            # clipuri fără TC dintr-o cameră legată de sunetul extern: se pot potrivi fiecare în parte

    # toate audio-urile, indiferent de momentul în care au fost grupate: o înregistrare lungă
    # de lavalieră acoperă mai multe momente
    all_audio: List[MediaFile] = []
    seen = set()
    for cl in clusters:
        for f in cl.files:
            if f.file_type == "Audio" and f.path not in seen:
                seen.add(f.path)
                if _usable(f):
                    all_audio.append(f)
                elif not os.path.exists(f.path):
                    plan.warnings.append(f"Lipsește pe disc: {f.filename}")

    video_occ: Dict[str, List[Tuple[float, float]]] = {}
    audio_occ: Dict[str, List[Tuple[float, float]]] = {}
    video_order: List[str] = []
    audio_first_seen: Dict[str, int] = {}

    def alloc(base: str, start: float, end: float, occ, order_list=None) -> str:
        n = 0
        while True:
            key = base if n == 0 else f"{base} #{n + 1}"
            spans = occ.setdefault(key, [])
            if all(end <= s + 0.2 or start >= e - 0.2 for s, e in spans):
                spans.append((start, end))
                if order_list is not None and key not in order_list:
                    order_list.append(key)
                return key
            n += 1

    # Folosim un singur ceas pentru întregul proiect. Aplatizarea fiecărui moment
    # separat (cursor += lungimea momentului) muta înregistrările lungi după ordinea
    # folderelor, chiar dacă TC/BWF indicau că aparțin în altă parte a zilei.
    all_media = [f for cl in clusters for f in cl.files if _usable(f)]
    clock_values = [_clock_seconds(f, use_timecode) for f in all_media]
    clock_values = [v for v in clock_values if v is not None]
    # În modul TC/combinat, axa timeline-ului pornește de la prima înregistrare BWF
    # disponibilă. Timecode-ul camerei poate fi din altă zi/bază de ceas și nu include
    # data; alegerea minimului din toate dispozitivele muta întregul proiect cu diferența
    # dintre ceasul camerei și cel al recorderului (448 s în materialul de referință).
    bwf_values = [
        (f.time_reference / float(f.sample_rate)) % 86400.0
        for f in all_media
        if f.file_type == "Audio" and f.time_reference is not None and f.sample_rate
    ] if use_timecode else []

    def first_after_largest_gap(values: List[float]) -> float:
        """Începutul zilei de filmare: valoarea imediat după cel mai mare gol circular."""
        ordered = sorted(v % 86400.0 for v in values)
        if not ordered:
            return 0.0
        gaps = [(ordered[(i + 1) % len(ordered)] - ordered[i]) % 86400.0 for i in range(len(ordered))]
        return ordered[(gaps.index(max(gaps)) + 1) % len(ordered)]

    # Ziua se desfășoară de la începutul filmării, până la 24 h. O diferență „cea mai scurtă” (±12 h) trimitea la
    # începutul timeline-ului tot ce era la peste 12 ore după prima înregistrare (petrecerea de după miezul nopții).
    day_start = first_after_largest_gap(clock_values)
    project_origin = first_after_largest_gap(bwf_values or clock_values)

    def project_off(media: MediaFile) -> float:
        value = _clock_seconds(media, use_timecode)
        if value is None:
            return 0.0
        return (value - day_start) % 86400.0 - (project_origin - day_start) % 86400.0

    cursor = 0.0
    placed_audio: set = set()          # o înregistrare lungă acoperă mai multe momente, dar se pune o singură dată
    day_offsets: Dict[str, List[float]] = {}   # corectiile camerei din momentele deja calculate (ceasul e stabil pe zi)
    for cl in clusters:
        if cancelled():
            raise TimelineError("Anulat de utilizator.")

        videos = [f for f in cl.files if f.file_type == "Video" and _usable(f)]
        for f in cl.files:
            if f.file_type == "Video" and not os.path.exists(f.path):
                plan.warnings.append(f"Lipsește pe disc: {f.filename}")
        if not videos and not any(f.file_type == "Audio" and _usable(f) for f in cl.files):
            continue

        own_audio = [f for f in cl.files if f.file_type == "Audio" and _usable(f)]
        ref_files = videos or own_audio
        meta_origin = _seconds_of_day(ref_files[0].start_time)

        def meta_off(media: MediaFile) -> float:
            return _clock_delta(_seconds_of_day(media.start_time), meta_origin)

        clock_origin = project_origin

        def off(media: MediaFile) -> float:
            value = _clock_seconds(media, use_timecode)
            return project_off(media) if value is not None else meta_off(media)

        meta_video_starts = [meta_off(v) for v in ref_files]
        meta_lo = min(meta_video_starts)
        meta_hi = max(meta_off(f) + f.duration for f in ref_files)
        clock_video_starts = [off(v) for v in ref_files]
        clock_lo = min(clock_video_starts)
        clock_hi = max(off(f) + f.duration for f in ref_files)

        def overlaps(start: float, duration: float, lo: float, hi: float) -> bool:
            return start < hi and start + duration > lo

        own_paths = {a.path for a in own_audio}
        cand_audio = [a for a in all_audio if a.path in own_paths or
                      overlaps(meta_off(a), a.duration, meta_lo, meta_hi) or
                      overlaps(off(a), a.duration, clock_lo, clock_hi)]

        # Waveform gives one correction per recording clock/device, never a different correction
        # for every clip. A false peak therefore cannot move C0087 before C0086 or create #2 tracks.
        group_offsets: Dict[str, float] = {}
        group_confidence: Dict[str, float] = {}
        clip_matches: Dict[str, List[Tuple[str, float, float]]] = {}   # clip fără TC -> (grup audio, corecție, încredere)
        clip_offsets: Dict[str, float] = {}
        sync_note_v = {v.path: ("timecode" if _timecode_seconds(v) is not None else "ceas/metadate")
                       for v in videos}
        sync_note_a = {a.path: ("BWF time_reference" if a.time_reference is not None else
                                "timecode" if _timecode_seconds(a) is not None else "ceas/metadate")
                       for a in cand_audio}

        if waveform:
            assets = list({f.path: f for f in videos + cand_audio}.values())
            groups: Dict[str, List[MediaFile]] = {}
            for media in assets:
                groups.setdefault(_sync_group(media), []).append(media)
            preferred_groups = {
                group for group, members in groups.items()
                if options.master_category == "Orice" or any(
                    member.file_type == "Audio" and member.audio_category == options.master_category
                    for member in members)
            }

            # Each accepted edge says how far apart two device clocks must move to agree.
            # Always search the shorter clip inside the longer one, so the reference is a
            # compact, coherent segment and the target contains its echo somewhere.
            edges: List[Tuple[str, str, float, float]] = []
            for i, left in enumerate(assets):
                for right in assets[i + 1:]:
                    left_group, right_group = _sync_group(left), _sync_group(right)
                    if left_group == right_group or (left.file_type == right.file_type == "Audio" and
                                                     left.path in linked and right.path in linked):
                        continue                          # același aparat sau două recordere cu ceasul deja măsurat
                    # Choose reference (shorter) and target (longer)
                    if left.duration <= right.duration:
                        ref_clip, tgt_clip = left, right
                        swapped = False
                    else:
                        ref_clip, tgt_clip = right, left
                        swapped = True
                    # Plausible overlap check: ref must start within tgt ± max_clock_drift
                    max_clock_drift = 1200.0 if (ref_clip.file_type != tgt_clip.file_type) else 60.0
                    if ref_clip.path in linked and tgt_clip.path in linked:
                        max_clock_drift = min(max_clock_drift, 90.0)      # ceasul e deja măsurat pe toată ziua
                    expected_in_tgt = off(ref_clip) - off(tgt_clip)
                    if not (-max_clock_drift <= expected_in_tgt <= tgt_clip.duration + max_clock_drift):
                        continue
                    # Clamp expected to valid range so search windows expand from a reachable position
                    exp_pos = max(0.0, min(tgt_clip.duration, expected_in_tgt))
                    log(f"[{cl.name}] compar waveform: {ref_clip.filename} ↔ {tgt_clip.filename} ...")
                    located = locator.locate(ref_clip, tgt_clip, exp_pos)
                    if located:
                        pos, confidence = located
                        if confidence >= options.min_confidence:
                            residual = (pos - expected_in_tgt) * (1.0 if not swapped else -1.0)
                            edges.append((left_group, right_group, residual, confidence))
                            for clip, other, value in ((left, right, residual), (right, left, -residual)):
                                no_tc = not use_timecode or _timecode_seconds(clip) is None
                                if clip.file_type == "Video" and other.file_type == "Audio" and no_tc:
                                    clip_matches.setdefault(clip.path, []).append((_sync_group(other), value, confidence))
                            log(f"[{cl.name}]   legatura waveform {left_group} <-> {right_group}: "
                                f"reziduu {residual:+.3f}s, incredere {confidence:.1f}")
                    if cancelled():
                        raise TimelineError("Anulat de utilizator.")

            # --- Consensus filtering: for each pair of groups, keep only edges whose
            # residual is within 2.0 s of the weighted median. This eliminates false
            # peaks from repeated music or voices that passed the confidence threshold.
            pair_buckets: Dict[Tuple[str, str], List[Tuple[int, float, float]]] = {}
            for idx, (ga, gb, residual, confidence) in enumerate(edges):
                canon = (min(ga, gb), max(ga, gb))
                norm_res = residual if ga <= gb else -residual
                pair_buckets.setdefault(canon, []).append((idx, norm_res, confidence))

            clean_indices: set = set()
            for bucket in pair_buckets.values():
                if not bucket:
                    continue
                med = _weighted_median([(r, c) for _, r, c in bucket])
                for idx, norm_res, _ in bucket:
                    if abs(norm_res - med) <= 2.0:
                        clean_indices.add(idx)
            clean_edges = [edges[i] for i in sorted(clean_indices)]

            # BWF este ceasul principal al înregistratoarelor audio. Camera se corectează
            # prin waveform față de acesta; ancorarea pe cameră deplasa toate pistele BWF.
            bwf_groups = [_sync_group(a) for a in cand_audio if a.time_reference is not None]
            if bwf_groups:
                anchor_group = bwf_groups[0]
            elif videos:
                anchor_group = _sync_group(videos[0])
            else:
                preferred = [a for a in own_audio if options.master_category == "Orice" or
                             a.audio_category == options.master_category]
                anchor_group = _sync_group((preferred or own_audio)[0]) if (preferred or own_audio) else ""
            group_offsets = {anchor_group: usual.get(anchor_group, 0.0)} if anchor_group else {}

            # Maximum-confidence spanning tree (Dijkstra): propagă offset-ul de ceas
            # pe calea cu cel mai mare minim de încredere. Un singur vârf fals nu poate
            # deturna propagarea dacă există un drum alternativ cu corelații oneste.
            adj: Dict[str, List[Tuple[str, float, float]]] = {}
            for ga, gb, residual, confidence in clean_edges:
                weight = min(confidence, 30.0) * (1.25 if ga in preferred_groups or gb in preferred_groups else 1.0)
                adj.setdefault(ga, []).append((gb, residual, weight))
                adj.setdefault(gb, []).append((ga, -residual, weight))

            pq: List[Tuple[float, str, float]] = []
            if anchor_group and anchor_group in adj:
                for nxt, res, wt in adj[anchor_group]:
                    heapq.heappush(pq, (-wt, nxt, group_offsets[anchor_group] - res))

            while pq:
                neg_wt, dst, off_val = heapq.heappop(pq)
                if dst in group_offsets:
                    continue
                group_offsets[dst] = off_val
                group_confidence[dst] = -neg_wt
                for nxt, res, nxt_wt in adj.get(dst, []):
                    if nxt not in group_offsets:
                        heapq.heappush(pq, (-nxt_wt, nxt, off_val - res))

            # BWF time_reference este reperul absolut pentru recordere. Waveform-ul
            # poate rafina camerele, dar nu trebuie să rescrie ceasurile BWF corecte.
            for media in cand_audio:
                if media.time_reference is not None or media.path in linked:
                    group_offsets[_sync_group(media)] = 0.0

            # Camerele (grupurile fara BWF) se corecteaza DIRECT fata de recorderele BWF, ca mediana ponderata a
            # legaturilor cu fiecare recorder. Un drum prin graf aduna si diferentele dintre recordere, pe care
            # codul de mai sus le anuleaza (BWF = 0), deci le muta pe camera cu suma lor, diferit de la o rulare la
            # alta (la momentul 06: 1,28 s prea devreme).
            bwf_set = {_sync_group(m) for m in cand_audio if m.time_reference is not None or m.path in linked}
            for group in groups:
                if group in bwf_set or not bwf_set:
                    continue
                cands = [(group_offsets.get(b, 0.0) - res, wt)
                         for b in bwf_set for nxt, res, wt in adj.get(b, []) if nxt == group]
                if not cands:
                    continue
                direct = _weighted_median(cands)
                prior = day_offsets.setdefault(group, [usual[group]] if group in usual else [])
                if prior and abs(direct - statistics.median(prior)) > 1.5:
                    plan.warnings.append(
                        f"[{cl.name}] corectia waveform pentru {group} ({direct:+.3f}s) difera mult de cea din "
                        f"celelalte momente ({statistics.median(prior):+.3f}s); o folosesc pe aceasta din urma")
                    direct = statistics.median(prior)
                else:
                    prior.append(direct)
                path_value = group_offsets.get(group)
                if path_value is not None and abs(direct - path_value) > 0.05:
                    log(f"[{cl.name}] corectie camera {group}: prin graf {path_value:+.3f}s -> directa {direct:+.3f}s")
                group_offsets[group] = direct
                group_confidence[group] = max(wt for _, wt in cands)

            log(f"[{cl.name}] ancora waveform: {anchor_group}; corectii pe grupuri: " +
                ", ".join(f"{g} {o:+.3f}s" for g, o in sorted(group_offsets.items())))
            for group in groups:
                if group not in group_offsets:
                    group_offsets[group] = usual.get(group, 0.0)
                    if group in usual or any(m.path in linked for m in groups[group]):
                        continue                          # ceasul e deja măsurat pe toată ziua
                    representative = groups[group][0]
                    plan.warnings.append(
                        f"[{cl.name}] nu am găsit o legătură waveform sigură pentru {_sync_group(representative)}; "
                        "folosesc TC/BWF sau metadatele disponibile")

            # Fără TC, începutul clipului e știut doar la secundă întreagă, deci corecția camerei greșește până la ±0,5 s de la
            # un clip la altul. Unde potrivirea clipului e foarte sigură și apropiată de a camerei, o folosesc pe a lui.
            for media in videos:
                group = _sync_group(media)
                if not group_confidence.get(group) and group not in usual:
                    continue
                if not use_timecode or _timecode_seconds(media) is None:
                    free_clips.add(media.path)
                near = [(confidence, group_offsets.get(other, 0.0) + value)
                        for other, value, confidence in clip_matches.get(media.path, [])
                        if confidence >= options.fine_min_confidence
                        and abs(group_offsets.get(other, 0.0) + value - group_offsets[group]) <= 1.2]
                if near:
                    clip_offsets[media.path] = max(near)[1]
            if clip_offsets:
                log(f"[{cl.name}] {len(clip_offsets)} din {len(videos)} clipuri aliniate individual după sunet.")

            for media in videos:
                group = _sync_group(media)
                adjustment = clip_offsets.get(media.path, group_offsets.get(group, 0.0))
                sync_note_v[media.path] = (f"waveform {'clip' if media.path in clip_offsets else 'grup'} {adjustment:+.3f}s" if group_confidence.get(group)
                                           else sync_note_v[media.path] + " · fără legătură wave")
            for media in cand_audio:
                group = _sync_group(media)
                adjustment = group_offsets.get(group, 0.0)
                if group_confidence.get(group):
                    basis = "TC+waveform" if use_timecode else "waveform"
                    sync_note_a[media.path] = f"{basis} grup {adjustment:+.3f}s"
                elif use_timecode and media.time_reference is not None:
                    sync_note_a[media.path] = "BWF time_reference · fără legătură wave"
                else:
                    sync_note_a[media.path] += " · fără legătură wave"
        else:
            # Timecode-only uses each device's SMPTE/BWF clock. It is accurate across devices
            # when their clocks were jam-synced; otherwise the UI warns the user about this.
            for v in videos:
                if _timecode_seconds(v) is None:
                    sync_note_v[v.path] = "metadate (fără TC)"
            for a in cand_audio:
                if a.time_reference is None and _timecode_seconds(a) is None:
                    sync_note_a[a.path] = "metadate (fără TC/BWF)"

        # --- poziții pe axa globală a proiectului ---
        x_start_v = {v.path: off(v) + clip_offsets.get(v.path, group_offsets.get(_sync_group(v), 0.0)) for v in videos}
        if videos:
            x_lo = min(x_start_v.values())
            x_hi = max(x_start_v[v.path] + v.duration for v in videos)
        else:
            x_lo = min(off(a) for a in own_audio)
            x_hi = max(off(a) + a.duration for a in own_audio)
        length = x_hi - x_lo

        for v in videos:
            rec = x_start_v[v.path]
            key = alloc(_video_label(v), rec, rec + v.duration, video_occ, video_order)
            plan.items.append(PlacedClip(
                media=v, kind="video", track_key=key, record_sec=rec, src_in_sec=0.0,
                length_sec=v.duration, moment=cl.name,
                color="Green" if v.is_wow_moment else cl.color,
                sync_info=sync_note_v[v.path]))

            # canalul audio al camerei: un singur canal, făcut stereo (același pe L și R). Dacă un canal
            # are timecode (LTC), se folosește cel mai bun canal normal în locul canalului ales.
            cinfo = cam_audio.info(v)
            ltc_pick = cinfo.good if (cinfo.ltc and cinfo.good) else None
            pick = ltc_pick or max(1, int(options.camera_channel))
            if ltc_pick:
                log(f"[{cl.name}] {v.filename}: timecode (LTC) pe canalul {cinfo.ltc}; "
                    f"folosesc canalul {pick} pe stanga si dreapta")

            # sunetul camerei: pe pista audio cu ACELAȘI număr ca pista video a camerei (Video 1 -> Audio 1 etc.)
            if options.include_camera_audio and v.channels:
                akey = f"Camera · {key}"
                plan.items.append(PlacedClip(
                    media=v, kind="audio", track_key=akey, record_sec=rec, src_in_sec=0.0,
                    length_sec=v.duration, moment=cl.name,
                    color="Green" if v.is_wow_moment else cl.color,
                    sync_info=f"sunet camera (canal {pick} pe L+R)" + (f", LTC pe {cinfo.ltc}" if ltc_pick else ""),
                    channel_pick=pick, channel_map=(pick, pick)))

        # Audio-ul extern se taie pe segmentele video (reuniunea intervalelor clipurilor video), ca
        # limitele clipurilor să fie aceleași pe toate pistele. Golurile dintre clipuri rămân goale
        # peste tot și se pot șterge dintr-o mișcare. Unde audio-ul s-a înregistrat mai puțin,
        # segmentul e mai scurt.
        if videos:
            spans: List[List[float]] = []
            for s0, s1 in sorted((x_start_v[v.path], x_start_v[v.path] + v.duration) for v in videos):
                if spans and s0 <= spans[-1][1] + 0.04:
                    spans[-1][1] = max(spans[-1][1], s1)
                else:
                    spans.append([s0, s1])
        else:
            spans = [[x_lo, x_hi]]

        # Înregistrările audio externe rămân întregi pe timeline. Tăierea lor după
        # intervalele video ascundea începutul AV2 și scurta înregistrările Client/PRO;
        # în XML-ul bun acestea sunt clipuri întregi poziționate după ceasul recorderului.
        for a in cand_audio:
            if a.path in placed_audio:
                continue
            placed_audio.add(a.path)
            a_start_x = off(a) + group_offsets.get(_sync_group(a), 0.0)
            rec = a_start_x
            key = alloc(_audio_label(a), rec, rec + a.duration, audio_occ)
            audio_first_seen.setdefault(key, len(audio_first_seen))
            plan.items.append(PlacedClip(
                media=a, kind="audio", track_key=key, record_sec=rec,
                src_in_sec=0.0, length_sec=a.duration, moment=cl.name,
                color=cl.color, sync_info=sync_note_a[a.path] + (
                    f" · ceas corectat {clock_shift[a.path]:+.1f}s" if a.path in clock_shift else ""),
                channel_map=(1, 2) if (a.channels or 0) >= 2 else None))   # o singură pistă stereo per fișier

        plan.moments.append(MomentSpan(cl.name, x_lo, length, cl.color))

    # ce a început înaintea originii (ex. camera pornită înaintea recorderului) ar avea poziție negativă: mut tot
    # timeline-ul cu aceeași valoare, ca distanțele dintre clipuri să rămână
    lead = min([it.record_sec for it in plan.items] + [m.record_sec for m in plan.moments], default=0.0)
    if lead < 0:
        for placed_item in plan.items + plan.moments:
            placed_item.record_sec -= lead

    if waveform and options.fine_align_audio and free_clips:
        _settle_together(plan, free_clips, options, cam_audio, log, cancelled)
        back = min((it.record_sec for it in plan.items), default=0.0)
        if back < 0:
            for placed_item in plan.items + plan.moments:
                placed_item.record_sec -= back
    if waveform and options.fine_align_audio:
        shifted = _fine_align_external_audio(plan, options, cam_audio, log, cancelled)
        if shifted:
            # un fisier mutat poate acum sa se suprapuna cu vecinul de pe aceeasi pista: ii caut alta pista libera
            occ_now: Dict[str, List[PlacedClip]] = {}
            for it in plan.items:
                if it.kind == "audio" and it.media.file_type == "Audio":
                    occ_now.setdefault(it.track_key, []).append(it)

            def _free(key: str, it: PlacedClip) -> bool:
                s0, e0 = it.record_sec, it.record_sec + it.length_sec
                return all(e0 <= o.record_sec + 0.2 or s0 >= o.record_sec + o.length_sec - 0.2
                           for o in occ_now.get(key, []) if o is not it)

            for it in sorted(shifted, key=lambda x: x.record_sec):
                if _free(it.track_key, it):
                    continue
                base_key, n = _audio_label(it.media), 1
                while True:
                    key = base_key if n == 1 else f"{base_key} #{n}"
                    if _free(key, it):
                        break
                    n += 1
                occ_now[it.track_key].remove(it)
                it.track_key = key
                occ_now.setdefault(key, []).append(it)
                audio_first_seen.setdefault(key, len(audio_first_seen))

    plan.total_seconds = max((it.record_sec + it.length_sec for it in plan.items), default=0.0)

    # ordinea pistelor: video după prima apariție, audio după categorie
    plan.video_tracks = video_order
    # pistele audio ale camerelor au aceleași numere ca pistele video (Video 1 -> Audio 1, Video 2 -> Audio 2 ...),
    # apoi urmează fiecare sursă externă (lavalieră, DJ, ambiental) pe pista ei
    cam_tracks = [f"Camera · {k}" for k in plan.video_tracks] if options.include_camera_audio else []
    others = sorted((k for k in audio_first_seen if k not in cam_tracks),
                    key=lambda k: (AUDIO_PRIORITY.get(k.split(" · ")[0], 9), audio_first_seen[k]))
    plan.audio_tracks = cam_tracks + others
    v_idx = {k: i + 1 for i, k in enumerate(plan.video_tracks)}
    a_idx = {k: i + 1 for i, k in enumerate(plan.audio_tracks)}
    for it in plan.items:
        it.track_index = v_idx[it.track_key] if it.kind == "video" else a_idx[it.track_key]
    plan.items.sort(key=lambda it: (it.record_sec, it.kind != "video"))
    return plan


DRONE_TRACK = "Drona"
NO_VIDEO, NO_SOUND = "FĂRĂ VIDEO", "FĂRĂ SUNET"
TAIL_COLORS = {NO_VIDEO: "Chocolate", NO_SOUND: "Beige"}
MIN_OVERLAP = 0.1         # sub atât (secunde) un sunet nu se consideră sub un clip


def audio_sources(clusters: List[MomentCluster]) -> List[str]:
    """Sursele de sunet extern găsite la scanare, câte una pe aparat (pistele simultane ale unui recorder sunt o singură sursă)."""
    found: Dict[str, int] = {}
    for cl in clusters:
        for f in cl.files:
            if f.file_type == "Audio" and not f.is_drone and not cl.is_drone:
                found.setdefault(_audio_label(f), AUDIO_PRIORITY.get(f.audio_category or "Audio", 9))
    return sorted(found, key=lambda k: (found[k], k))


def _pieces_under(item: PlacedClip, spans: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Bucățile din înregistrare aflate sub clipuri, tăiate la marginile fiecărui clip. Unde două camere filmează deodată,
    sunetul nu se dublează."""
    start, end = item.record_sec, item.record_sec + item.length_sec
    out: List[Tuple[float, float]] = []
    done = start
    for s, e in spans:
        a, b = max(s, done), min(e, end)
        if b - a >= MIN_OVERLAP:
            out.append((a, b))
        done = max(done, b)
    return out


def arrange_main(base: TimelinePlan, options: TimelineOptions) -> TimelinePlan:
    """
    Planul timeline-ului mare: limita pe segment se aplică doar camerelor, fiecare sursă de sunet rămâne întreagă sau se taie
    cât clipurile (`cut_audio_sources`), iar fișierele fără pereche se adună compact la sfârșit, înaintea dronei: întâi
    sunetele fără niciun clip deasupra, apoi clipurile fără sunet și fără timecode. Planul primit rămâne neschimbat
    (din el se fac Highlights și Best Moment).
    """
    videos = [it for it in base.items if it.kind == "video"]
    if not videos:
        return base
    use_timecode = options.sync_mode in {SYNC_TIMECODE, SYNC_COMBINED}
    cap = options.timeline_clip_max_seconds
    silent = {it.media.path for it in videos
              if not it.media.channels and not (use_timecode and _timecode_seconds(it.media) is not None)}

    items: List[PlacedClip] = []
    lost_video: List[PlacedClip] = []
    sounds: List[PlacedClip] = []
    for it in base.items:
        if it.kind == "audio" and it.media.file_type == "Audio":
            sounds.append(it)
            continue
        if cap is not None:
            it = replace(it, length_sec=min(it.length_sec, cap))
        (lost_video if it.media.path in silent else items).append(it)

    spans = sorted((it.record_sec, it.record_sec + it.length_sec) for it in items if it.kind == "video")
    cut = set(options.cut_audio_sources)
    lost_sound: List[PlacedClip] = []
    for it in sounds:
        pieces = _pieces_under(it, spans)
        if not pieces:
            lost_sound.append(it)
        elif _audio_label(it.media) in cut:
            items += [replace(it, record_sec=a, length_sec=b - a, src_in_sec=it.src_in_sec + a - it.record_sec,
                              whole_start=it.record_sec) for a, b in pieces]
        else:
            items.append(it)

    # markerele momentelor: rămân cele care mai au ceva la locul lor
    moments = []
    for m in base.moments:
        own = [it for it in items if it.moment == m.name]
        if lost_video and any(it.moment == m.name for it in lost_video):
            own = [it for it in own if it.kind == "video"] or own
            if own:
                lo = min(it.record_sec for it in own)
                m = replace(m, record_sec=lo, length_sec=max(it.record_sec + it.length_sec for it in own) - lo)
        if own or not any(it.moment == m.name for it in base.items):
            moments.append(m)

    # dacă începutul timeline-ului s-a golit, totul se mută împreună la stânga; distanțele rămân aceleași
    first = min((it.record_sec for it in items), default=0.0) - min(it.record_sec for it in base.items)
    if items and first > 1e-9:
        items = [replace(it, record_sec=it.record_sec - first,
                         whole_start=None if it.whole_start is None else it.whole_start - first) for it in items]
        moments = [replace(m, record_sec=max(0.0, m.record_sec - first),
                           length_sec=m.length_sec + min(0.0, m.record_sec - first)) for m in moments]

    gap_note = ""
    if options.close_gaps:
        items, moments, gap_note = _close_gaps(items, moments)

    cursor = max((it.record_sec + it.length_sec for it in items), default=0.0)
    block_no = 0
    for kind, lost in ((NO_VIDEO, lost_sound), (NO_SOUND, lost_video)):
        if not lost:
            continue
        if items:
            cursor += options.gap_seconds
        sources: Dict[str, List[PlacedClip]] = {}
        for it in sorted(lost, key=lambda x: (x.track_index, x.record_sec)):
            name = _audio_label(it.media) if kind == NO_VIDEO else it.track_key
            sources.setdefault(name, []).append(it)
        for name, files in sources.items():
            blocks: List[List[PlacedClip]] = []
            for it in sorted(files, key=lambda x: (x.record_sec, x.track_index)):
                together = blocks and any(
                    o.track_key != it.track_key and min(o.record_sec + o.length_sec, it.record_sec + it.length_sec)
                    - max(o.record_sec, it.record_sec) > 0.5 for o in blocks[-1])
                if together:
                    blocks[-1].append(it)
                else:
                    blocks.append([it])
            marker, begin = f"{kind} · {name}", cursor
            for block in blocks:
                block_no += 1
                lo = min(it.record_sec for it in block)
                items += [replace(it, record_sec=cursor + it.record_sec - lo, tail=marker, tail_block=block_no,
                                  color=TAIL_COLORS[kind]) for it in block]
                cursor += max(it.record_sec + it.length_sec for it in block) - lo
            moments.append(MomentSpan(marker, begin, cursor - begin, TAIL_COLORS[kind]))

    notes = [gap_note] if gap_note else []
    labels = list(dict.fromkeys(_audio_label(it.media) for it in sounds))
    groups = ((("Cât clipul", labels),) if options.close_gaps else
              (("Întregi", [n for n in labels if n not in cut]), ("Cât clipul", [n for n in labels if n in cut])))
    for title, names in groups:
        if names:
            notes.append(f"{title}: {', '.join(names)}")
    if lost_sound:
        notes.append(f"Sunete fără niciun clip video: {len(lost_sound)}, puse întregi la sfârșit")
    if lost_video:
        notes.append(f"Clipuri fără sunet și fără timecode: {len(lost_video)}, puse la sfârșit")
    items.sort(key=lambda it: (it.record_sec, it.kind != "video"))
    return replace(base, items=items, moments=moments, sound_notes=notes, warnings=list(base.warnings), total_seconds=cursor)


def _close_gaps(items: List[PlacedClip], moments: List[MomentSpan]) -> Tuple[List[PlacedClip], List[MomentSpan], str]:
    """
    Scoate golurile în care nu filmează nicio cameră. Un bloc = clipuri video care se ating sau se suprapun (mai multe
    camere filmând deodată); în bloc totul rămâne sincronizat, iar blocurile se lipesc unul după altul, în ordinea
    filmării. Cu o singură cameră, fiecare clip e blocul lui, deci clipurile ies lipite. Sunetele externe se taie cât
    clipurile de deasupra și se leagă (Link) de clipul lor, ca la „Lipite”; ce cade în goluri se pierde din acest
    timeline (fișierele rămân întregi pe disc și în celelalte timeline-uri).
    """
    videos = sorted((it for it in items if it.kind == "video"), key=lambda it: (it.record_sec, it.track_index))
    if not videos:
        return items, moments, ""
    blocks: List[List[float]] = []
    for v in videos:
        s0, s1 = v.record_sec, v.record_sec + v.length_sec
        if blocks and s0 <= blocks[-1][1] + 0.04:
            blocks[-1][1] = max(blocks[-1][1], s1)
        else:
            blocks.append([s0, s1])
    shifts: List[Tuple[float, float, float]] = []      # (început bloc, sfârșit bloc, mutare)
    cursor = 0.0
    for b0, b1 in blocks:
        shifts.append((b0, b1, cursor - b0))
        cursor += b1 - b0

    def shift_at(sec: float) -> float:
        for b0, b1, sh in shifts:
            if sec < b1 - 1e-6 or (b0, b1, sh) == shifts[-1]:
                return sh
        return shifts[-1][2]

    before = max(it.record_sec + it.length_sec for it in items) - min(it.record_sec for it in items)
    keys = {id(v): f"bloc{n + 1}" for n, v in enumerate(videos)}
    out: List[PlacedClip] = []
    for it in items:
        if it.kind == "video":
            out.append(replace(it, record_sec=it.record_sec + shift_at(it.record_sec), link_key=keys[id(it)]))
        elif it.media.file_type == "Video":       # sunetul camerei: același loc ca clipul lui
            out.append(replace(it, record_sec=it.record_sec + shift_at(it.record_sec)))
    for s in (it for it in items if it.kind == "audio" and it.media.file_type == "Audio"):
        s0, s1 = s.record_sec, s.record_sec + s.length_sec
        done = s0
        for v in videos:
            a, b = max(done, v.record_sec, s0), min(s1, v.record_sec + v.length_sec)
            if b - a < MIN_OVERLAP:
                continue
            done = max(done, b)
            sh = shift_at(v.record_sec)
            whole = s.whole_start if s.whole_start is not None else s.record_sec - s.src_in_sec
            out.append(replace(s, record_sec=a + sh, length_sec=b - a, src_in_sec=s.src_in_sec + a - s0,
                               whole_start=whole + sh, link_key=keys[id(v)]))
    new_moments = []
    for m in moments:
        own = [it for it in out if it.kind == "video" and it.moment == m.name]
        if own:
            lo = min(it.record_sec for it in own)
            m = replace(m, record_sec=lo, length_sec=max(it.record_sec + it.length_sec for it in own) - lo)
        new_moments.append(m)
    note = (f"Golurile dintre filmări scoase: {len(blocks)} blocuri lipite, "
            f"{cursor / 60:.0f} min în loc de {before / 60:.0f} min")
    return out, new_moments, note


def append_drone(plan: TimelinePlan, clusters: List[MomentCluster], options: TimelineOptions) -> TimelinePlan:
    """
    Planul principal cu clipurile de dronă la sfârșit: pauza `gap_seconds` după ultimul clip (video sau audio), apoi
    clipurile lipite unul de altul, pe pista lor. Întoarce un plan nou; cel primit rămâne fără dronă, ca Highlights și
    Best Moment să nu o vadă.
    """
    drone = [cl for cl in clusters if cl.is_drone]
    if not options.include_drone or not drone:
        return plan
    files = [(cl, f) for cl in drone for f in cl.files if f.file_type == "Video"]
    usable = [(cl, f) for cl, f in files if f.duration > 0 and os.path.exists(f.path)]
    out = replace(plan, items=list(plan.items), video_tracks=list(plan.video_tracks), audio_tracks=list(plan.audio_tracks),
                  moments=list(plan.moments), warnings=list(plan.warnings), notes=list(plan.notes))
    used = {id(f) for _, f in usable}
    out.warnings += [f"Drona: nu pot folosi {f.filename} (lipsește pe disc sau nu are durată)."
                     for _, f in files if id(f) not in used]
    if not usable:
        return out

    end = max((it.record_sec + it.length_sec for it in plan.items), default=0.0)
    start = cursor = end + options.gap_seconds if plan.items else 0.0
    out.video_tracks.append(DRONE_TRACK)
    v_index = len(out.video_tracks)
    a_key = f"Camera · {DRONE_TRACK}"
    with_sound = options.include_camera_audio and any(f.channels for _, f in usable)
    if with_sound:
        out.audio_tracks.append(a_key)
    for cl, f in usable:
        length = f.duration
        if options.timeline_clip_max_seconds is not None:
            length = min(length, options.timeline_clip_max_seconds)
        base = PlacedClip(media=f, kind="video", track_key=DRONE_TRACK, record_sec=cursor, src_in_sec=0.0,
                          length_sec=length, moment=cl.name, color="Green" if f.is_wow_moment else cl.color,
                          sync_info="dronă, în ordinea fișierelor", track_index=v_index, packed=True)
        out.items.append(base)
        if with_sound and f.channels:
            out.items.append(replace(base, kind="audio", track_key=a_key, track_index=len(out.audio_tracks)))
        cursor += length
    out.moments.append(MomentSpan(drone[0].name, start, cursor - start, drone[0].color))
    out.total_seconds = cursor
    return out


MOMENT_VIDEO_TRACK = "Video"
MOMENT_MODE_LABEL = {TIMELINE_SYNC: "Sincronizat", TIMELINE_PACKED: "Lipite"}


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return min(a1, b1) - max(a0, b0)


def _snap(seconds: float, fps: Optional[float], up: bool = False) -> float:
    """Secunde pe grila de cadre a timeline-ului (dacă știm frame rate-ul)."""
    if not fps:
        return seconds
    frames = math.ceil(seconds * fps - 1e-6) if up else math.floor(seconds * fps + 1e-6)
    return frames / fps


def moment_plan(base: TimelinePlan, cluster: MomentCluster, mode: str, options: TimelineOptions,
                fps: Optional[float] = None) -> TimelinePlan:
    """
    Timeline-ul separat al unui moment, din planul de bază (`build_plan`, clipuri întregi). Fiecare sursă de sunet extern
    rămâne pe pista ei. Intră sunetele momentului și orice înregistrare care se aude sub un clip al momentului.
      - „sincronizat”: fiecare clip la poziția lui reală, golurile păstrate, camerele suprapuse pe pistele lor; sunetele ÎNTREGI.
      - „lipite”: clipurile video unul după altul, fără gap, pe o singură pistă; fiecare sunet extern tăiat exact cât clipul
        sub care se aude, sincronizat cu el (mai scurt dacă înregistrarea nu acoperă tot clipul).
    `fps` (frame rate-ul timeline-ului din Resolve) ține lungimile clipurilor lipite pe cadre întregi, ca sunetul să cadă pe
    exact aceleași cadre ca imaginea. Drona: în ambele moduri clipurile ei lipite, în ordinea fișierelor.
    """
    name = cluster.name
    plan = TimelinePlan(warnings=[])
    if cluster.is_drone:
        drone = append_drone(TimelinePlan(), [cluster], replace(options, include_drone=True, timeline_clip_max_seconds=None))
        return replace(drone, moments=[replace(m, name=name) for m in drone.moments])

    videos = sorted((it for it in base.items if it.kind == "video" and it.moment == name),
                    key=lambda it: (it.record_sec, it.track_index))
    cam_of = {(it.media.path, round(it.record_sec, 6)): it for it in base.items
              if it.kind == "audio" and it.media.file_type == "Video" and it.moment == name}
    sounds = [it for it in base.items if it.kind == "audio" and it.media.file_type == "Audio"]
    spans = [(v.record_sec, v.record_sec + v.length_sec) for v in videos]
    own_sounds = [s for s in sounds if s.moment == name or any(
        _overlap(s.record_sec, s.record_sec + s.length_sec, a, b) >= MIN_OVERLAP for a, b in spans)]
    if not videos and not own_sounds:
        plan.warnings.append(f"{name}: nu are clipuri sau sunete de pus în timeline.")
        return plan

    items: List[PlacedClip] = []
    if mode == TIMELINE_PACKED:
        if not videos:
            plan.warnings.append(f"{name}: nu are clipuri video, deci nu are ce lipi (doar sunete).")
            return plan
        cursor = 0.0
        for n, v in enumerate(videos):
            length = _snap(v.length_sec, fps) or v.length_sec
            shift = cursor - v.record_sec
            key = f"lipit{n + 1}"          # clipul, sunetul camerei și bucățile de sunet de sub el se leagă împreună
            items.append(replace(v, record_sec=cursor, length_sec=length, track_key=MOMENT_VIDEO_TRACK, color=v.color,
                                 link_key=key))
            cam = cam_of.get((v.media.path, round(v.record_sec, 6)))
            if cam is not None:
                items.append(replace(cam, record_sec=cursor, length_sec=length, track_key=f"Camera · {MOMENT_VIDEO_TRACK}",
                                     link_key=key))
            for s in sounds:
                a = max(s.record_sec, v.record_sec)
                b = min(s.record_sec + s.length_sec, v.record_sec + length)
                if b - a < MIN_OVERLAP:
                    continue
                items.append(replace(s, record_sec=a + shift, length_sec=b - a, src_in_sec=s.src_in_sec + a - s.record_sec,
                                     whole_start=s.record_sec - s.src_in_sec + shift, moment=name, link_key=key))
            cursor += length
        video_keys = [MOMENT_VIDEO_TRACK]
    else:
        cams = [c for c in (cam_of.get((v.media.path, round(v.record_sec, 6))) for v in videos) if c is not None]
        chosen = videos + cams + own_sounds
        origin = _snap(min(it.record_sec for it in chosen), fps)
        items = [replace(it, record_sec=it.record_sec - origin) for it in chosen]
        video_keys = [k for k in base.video_tracks if any(v.track_key == k for v in videos)]

    cam_keys = [f"Camera · {k}" for k in video_keys if any(it.track_key == f"Camera · {k}" for it in items)]
    if cam_keys and options.include_camera_audio:
        cam_keys = [f"Camera · {k}" for k in video_keys]          # pista audio a camerei are același număr ca pista ei video
    ext_keys = [k for k in base.audio_tracks if not k.startswith("Camera · ") and any(it.track_key == k for it in items)]
    plan.video_tracks = video_keys
    plan.audio_tracks = cam_keys + ext_keys
    v_idx = {k: i + 1 for i, k in enumerate(plan.video_tracks)}
    a_idx = {k: i + 1 for i, k in enumerate(plan.audio_tracks)}
    items = [replace(it, track_index=(v_idx if it.kind == "video" else a_idx)[it.track_key]) for it in items]
    items.sort(key=lambda it: (it.record_sec, it.kind != "video"))
    plan.items = items
    plan.total_seconds = max(it.record_sec + it.length_sec for it in items)
    end = max((it.record_sec + it.length_sec for it in items if it.kind == "video"), default=plan.total_seconds)
    start = min((it.record_sec for it in items if it.kind == "video"), default=0.0)
    plan.moments = [MomentSpan(name, start, end - start, cluster.color)]
    plan.sound_notes = [f"{MOMENT_MODE_LABEL.get(mode, mode)}: {sum(1 for it in items if it.kind == 'video')} clipuri video, "
                        f"{sum(1 for it in items if it.kind == 'audio' and it.media.file_type == 'Audio')} bucăți de sunet extern "
                        f"pe {len(ext_keys)} piste"]
    return plan


def moment_timeline_name(cluster: MomentCluster) -> str:
    return f"{cluster.name} - {MOMENT_MODE_LABEL.get(cluster.timeline_mode, cluster.timeline_mode)}"


# ---------------------------------------------------------------------------
# Timeline de highlight-uri: toate clipurile, secvențe scurte, fără gap, pe 3 piste video + 3 audio
# ---------------------------------------------------------------------------

HL_VIDEO_TRACKS = ["Propriu", "Vecin apropiat", "Vecin îndepărtat"]
HL_CAMERA_AUDIO_TRACKS = [f"Camera · {k}" for k in HL_VIDEO_TRACKS]
HL_EXTRA_AUDIO_TRACKS = ["Melodii", "SFX"]
WHOLE_COUNT_TEXT = "10 s"   # v7.7: textul din raport pentru cât se socotește un moment TOT   # piste goale, după sursele externe de sunet (lavaliere etc.)


def scaled_clip_length(duration: float, lo: float, hi: float, a: float = 3.0, b: float = 8.0) -> float:
    """Cât se păstrează dintr-un clip: `lo` pentru clipuri de până la `a` s, `hi` de la `b` s în sus, liniar între ele.
    Un clip mai scurt decât `lo` se păstrează întreg."""
    if hi < lo:
        lo, hi = hi, lo
    if duration <= a:
        length = lo
    elif duration >= b:
        length = hi
    else:
        length = lo + (duration - a) / (b - a) * (hi - lo)
    return min(length, duration)


def highlight_clip_length(duration: float, o: TimelineOptions) -> Optional[float]:
    """Cât se păstrează dintr-un clip. None = clipul se ignoră (prea scurt)."""
    if duration < o.highlight_min_clip_seconds:
        return None
    return scaled_clip_length(duration, o.highlight_short_seconds, o.highlight_long_seconds,
                              o.highlight_range_from, o.highlight_range_to)


def highlight_donation_weights(z: int, n: int, stay: float = 0.55, near: float = 0.15, far: float = 0.075) -> Dict[int, float]:
    """
    Cum își împarte zona z (din n) clipurile: `stay` rămân în ea, `near` merg în fiecare vecină directă și `far` în
    fiecare zonă de la distanța 2. Dacă o parte lipsește (capetele), partea ei se adaugă la cea de pe partea cealaltă,
    la aceeași distanță. Exemplu cu 5 zone: A = 55/30(B)/15(C), C = 55/15(B)/15(D)/7,5(A)/7,5(E).
    """
    w: Dict[int, float] = {z: stay}
    leftover = 0.0
    for dist, amount in ((1, near), (2, far)):
        left, right = z - dist, z + dist
        l_ok, r_ok = left >= 0, right < n
        if l_ok and r_ok:
            w[left] = w.get(left, 0.0) + amount
            w[right] = w.get(right, 0.0) + amount
        elif l_ok:
            w[left] = w.get(left, 0.0) + 2 * amount
        elif r_ok:
            w[right] = w.get(right, 0.0) + 2 * amount
        else:
            leftover += 2 * amount
    if leftover:
        others = {k: v for k, v in w.items() if k != z}
        if others:
            tot = sum(others.values())
            for k, v in others.items():
                w[k] = v + leftover * v / tot
        else:
            w[z] += leftover
    total = sum(w.values())
    return {k: v / total for k, v in w.items()}


def _split_counts(n: int, weights: Dict[int, float]) -> Dict[int, int]:
    """Împarte n clipuri după ponderi, în numere întregi care însumează exact n (metoda resturilor mari)."""
    raw = {k: n * v for k, v in weights.items()}
    counts = {k: int(x) for k, x in raw.items()}
    rest = n - sum(counts.values())
    for k in sorted(raw, key=lambda k: raw[k] - counts[k], reverse=True)[:rest]:
        counts[k] += 1
    return counts


STAR_OPEN_ZONE = "⭐⭐ Început"     # v7.6: clipurile ⭐⭐ deschid Highlights / Best Moment
STAR_CLOSE_ZONE = "⭐⭐⭐ Final"    # v7.6: clipurile ⭐⭐⭐ le încheie


def _role(it: PlacedClip) -> str:
    return getattr(it.media, "scene_role", "") or ""


def _take_star_clips(by_zone: Dict[int, List[PlacedClip]], extra: List[PlacedClip] = ()):
    """Scoate din momente clipurile de început și de final (apar o singură dată, în ordinea filmării).

    v8.0.0 — scenariul impus de om are prioritate 100% peste stelele AI:
      🔵 Început: primele, apoi ⭐⭐; 🔴 Final: ultimele, după ⭐⭐⭐; 🟡 Cuprins: rămâne în momentul lui, la locul lui.
    Clipurile cu rol intră sigur (`forced`). ⭐⭐ / ⭐⭐⭐ intră sigur doar dacă omul n-a ales clipuri pentru acel capăt;
    altfel completează timpul rămas. `extra` = clipurile din Drona cu stele sau rol (⭐ / ⭐⭐ → început, ⭐⭐⭐ → final).
    Întoarce (restul pe zone, început, final, id-urile clipurilor care intră sigur)."""
    m_open, m_close, a_open, a_close, rest, forced = [], [], [], [], {}, set()
    for z, lst in by_zone.items():
        rest[z] = []
        for it in lst:
            role, level = _role(it), stars_of(it.media)
            if role == ROLE_START:
                m_open.append(it)
            elif role == ROLE_END:
                m_close.append(it)
            elif role == ROLE_BODY:
                rest[z].append(it)
                forced.add(id(it))
            elif level == 2:
                a_open.append(it)
            elif level == 3:
                a_close.append(it)
            else:
                rest[z].append(it)
    for it in extra:                                   # Drona nu are moment: merge la început sau la final
        role, level = _role(it), stars_of(it.media)
        if role in (ROLE_START, ROLE_BODY):
            m_open.append(it)
        elif role == ROLE_END:
            m_close.append(it)
        elif level == 3:
            a_close.append(it)
        elif level:
            a_open.append(it)
    key = lambda it: it.record_sec
    m_open, m_close, a_open, a_close = (sorted(x, key=key) for x in (m_open, m_close, a_open, a_close))
    forced |= {id(it) for it in m_open + m_close}
    if not m_open:
        forced |= {id(it) for it in a_open}
    if not m_close:
        forced |= {id(it) for it in a_close}
    return rest, m_open + a_open, a_close + m_close, forced


def drone_star_items(base: TimelinePlan, clusters: List[MomentCluster], min_clip: float = 0.0) -> List[PlacedClip]:
    """v8.0.0: clipurile din Drona cu stele sau cu rol, pentru Highlights / Best Moment (înainte nu intrau deloc).
    Primesc o poziție pe axa timeline-ului mare după ora filmării (doar ca să fie în ordinea zilei); sunet extern nu primesc."""
    pairs = [(it.record_sec, it.media.start_time) for it in base.items if it.kind == "video" and it.media.start_time]
    offset = _weighted_median([(rec - _seconds_of_day(_tod(t)), 1.0) for rec, t in pairs]) if pairs else 0.0
    out = []
    for cl in clusters:
        if not cl.is_drone:
            continue
        for f in cl.files:
            if f.file_type != "Video" or not (stars_of(f) or getattr(f, "scene_role", "")):
                continue
            if f.duration <= 0 or f.duration < min_clip or not os.path.exists(f.path):
                continue
            rec = (_seconds_of_day(_tod(f.start_time)) + offset) if f.start_time else 0.0
            out.append(PlacedClip(media=f, kind="video", track_key=DRONE_TRACK, record_sec=rec, src_in_sec=0.0,
                                  length_sec=f.duration, moment=cl.name, color="Green" if f.is_wow_moment else cl.color,
                                  sync_info="dronă", track_index=1, packed=True))
    return out


def _with_star_zones(zones, own, received, opening, closing):
    """Adaugă zona „⭐⭐ Început” înaintea momentelor și „⭐⭐⭐ Final” după ele. Ele nu dau și nu primesc clipuri.
    Întoarce (zone, own, received, indicii zonelor fixe)."""
    shift = 1 if opening else 0
    new_zones = ([STAR_OPEN_ZONE] if opening else []) + list(zones) + ([STAR_CLOSE_ZONE] if closing else [])
    new_own = {z + shift: list(v) for z, v in own.items()}
    new_received = {z + shift: [(it, o + shift) for it, o in v] for z, v in received.items()}
    fixed = set()
    if opening:
        new_own[0], new_received[0] = list(opening), []
        fixed.add(0)
    if closing:
        last = len(new_zones) - 1
        new_own[last], new_received[last] = list(closing), []
        fixed.add(last)
    return new_zones, new_own, new_received, fixed


def _piece_offset(it: PlacedClip, length: float, random_off: float) -> float:
    """De unde se ia bucata din clip: la clipurile cu stea, în jurul cadrului marcat; altfel locul aleatoriu."""
    at = getattr(it.media, "wow_at", None)
    if stars_of(it.media) and at is not None:
        pos = at - it.src_in_sec
        if -0.5 <= pos <= it.length_sec + 0.5:
            return min(max(0.0, pos - length / 2.0), max(0.0, it.length_sec - length))
    return random_off


def whole_moment_warning(target: Optional[float], n_whole: int, label: str, count: float = 10.0) -> Optional[str]:
    """v7.7: avertisment când durata cerută e sub dublul sumei momentelor TOT (fiecare socotit `count` s)."""
    if not n_whole or target is None:
        return None
    counted = n_whole * count
    if target >= 2 * counted:
        return None
    return (f"⚠ {label}: ai cerut {target / 60:g} min ({target:g} s), iar cele {n_whole} momente TOT se socotesc "
            f"{counted:g} s (câte {count:g} s fiecare). Durata cerută e sub dublul lor ({2 * counted:g} s), deci pentru "
            f"celelalte momente rămân doar {max(0.0, target - counted):g} s. Momentele TOT intră oricum întregi, "
            f"deci timeline-ul iese mai lung decât ai cerut.")


def _whole_layout(base: TimelinePlan, name: str, skip: set):
    """
    v7.7: momentul TOT, ca bucată de pus în Highlights / Best Moment: toate clipurile lui video întregi, în ordinea
    filmării. Camerele care filmează deodată rămân sincronizate, una sub alta; golurile în care nu filmează nicio cameră
    se scot (ca la „Scoate golurile”). Sunetul camerei stă sub clipul lui, iar sunetele externe (lavaliere, DJ, ambiental)
    se taie cât clipurile de deasupra și se leagă (Link) de ele. Pozițiile încep de la 0.
    Întoarce (listă de (clip, culoar), lungime); culoarul 0 = prima pistă video, pentru sunet = cea a clipului lui.
    """
    vids = [it for it in base.items if it.kind == "video" and it.moment == name and id(it) not in skip and not it.tail]
    if not vids:
        return [], 0.0
    t0 = min(v.record_sec for v in vids)
    t1 = max(v.record_sec + v.length_sec for v in vids)
    cams = [au for au in base.items if au.kind == "audio" and au.media.file_type == "Video" and not au.tail
            and any(au.media.path == v.media.path and abs(au.record_sec - v.record_sec) < 0.05 for v in vids)]
    ext = [au for au in base.items if au.kind == "audio" and au.media.file_type == "Audio" and not au.tail
           and _overlap(au.record_sec, au.record_sec + au.length_sec, t0, t1) > MIN_OVERLAP]
    out, _moments, _note = _close_gaps(vids + cams + ext, [])
    tag = f"TOT·{name}·"
    out = [replace(it, link_key=tag + it.link_key) if it.link_key else it for it in out]
    videos = sorted((it for it in out if it.kind == "video"), key=lambda it: (it.record_sec, it.track_index))
    lane_end: List[float] = []
    cam_lane: Dict[str, int] = {}
    lanes: Dict[int, int] = {}
    for v in videos:
        start, end = v.record_sec, v.record_sec + v.length_sec
        pref = cam_lane.get(v.track_key)
        if pref is not None and lane_end[pref] <= start + 0.02:
            lane = pref
        else:
            lane = next((k for k, e in enumerate(lane_end) if e <= start + 0.02), len(lane_end))
            if lane == len(lane_end):
                lane_end.append(0.0)
        lane_end[lane] = end
        cam_lane[v.track_key] = lane
        lanes[id(v)] = lane
    placed = [(v, lanes[id(v)]) for v in videos]
    for au in out:
        if au.kind != "audio":
            continue
        if au.media.file_type == "Video":
            owner = next((v for v in videos if v.media.path == au.media.path and abs(v.record_sec - au.record_sec) < 0.05), None)
            placed.append((au, lanes[id(owner)] if owner is not None else 0))
        else:
            placed.append((au, -1))                       # sunet extern: pe pista lui
    length = max(it.record_sec + it.length_sec for it, _ in placed)
    return placed, length


def _usable_by_zone(base: TimelinePlan, min_clip: float):
    zones = [m.name for m in base.moments]
    by_zone: Dict[int, List[PlacedClip]] = {}
    ignored = 0
    for zi, name in enumerate(zones):
        lst = []
        for it in base.items:
            if it.kind != "video" or it.moment != name:
                continue
            if it.length_sec < min_clip:
                ignored += 1
                continue
            lst.append(it)
        by_zone[zi] = lst
    return zones, by_zone, ignored


def _assemble_highlight(
    base: TimelinePlan,
    rng: random.Random,
    zones: List[str],
    own: Dict[int, List[PlacedClip]],
    received: Dict[int, List[Tuple[PlacedClip, int]]],
    length_fn: Callable[[int, PlacedClip], float],
    ignored: int,
    min_clip: float,
    log: Callable[[str], None],
    whole: Optional[Dict[int, str]] = None,
    skip: frozenset = frozenset(),
    single_track: bool = False,
    zone_sort: Optional[Dict[int, Callable[[PlacedClip], tuple]]] = None,
) -> TimelinePlan:
    """
    v7.7: `whole` = {zonă: nume moment} pentru momentele TOT (puse întregi, vezi _whole_layout); `single_track` = toate
    bucățile pe prima pistă video (momentele TOT își păstrează camerele una sub alta).
    Pune zonele în ordine, fiecare cu clipurile ei (în ordinea în care s-au petrecut) și clipurile primite de la alte
    zone strecurate la locuri aleatorii. Totul lipit, fără gap, pe 3 piste video: 1 = clipurile zonei, 2 = din zona
    vecină directă, 3 = din zone mai îndepărtate. Sunetul fiecărui clip stă pe pista audio cu același număr; sunetul
    extern se taie exact pe secvență; după el vin pistele goale „Melodii" și „SFX".
    """
    hp = TimelinePlan(markers=False)
    whole = whole or {}
    layouts = {zi: _whole_layout(base, nm, set(skip)) for zi, nm in whole.items()}
    lanes = max([1] + [lane + 1 for placed, _l in layouts.values() for _it, lane in placed])
    ext_keys = [k for k in base.audio_tracks if not k.startswith("Camera · ")]
    if single_track:
        video_names = ["Video"] + [f"Video {k + 1}" for k in range(1, lanes)]
    else:
        video_names = list(HL_VIDEO_TRACKS) + [f"Video {k + 1}" for k in range(len(HL_VIDEO_TRACKS), lanes)]
    cam_names = [f"Camera · {k}" for k in video_names]
    hp.video_tracks = video_names
    hp.audio_tracks = cam_names + ext_keys + list(HL_EXTRA_AUDIO_TRACKS)
    v_idx = {k: i + 1 for i, k in enumerate(hp.video_tracks)}
    a_idx = {k: i + 1 for i, k in enumerate(hp.audio_tracks)}

    def cut(it: PlacedClip, a: float, b: float, rec: float) -> Optional[PlacedClip]:
        xs, xe = max(a, it.record_sec), min(b, it.record_sec + it.length_sec)
        if xe - xs < 0.04:
            return None
        return replace(it, record_sec=rec + (xs - a), src_in_sec=it.src_in_sec + (xs - it.record_sec),
                       length_sec=xe - xs)

    cursor = 0.0
    for zi, name in enumerate(zones):
        if zi in layouts:
            placed, length = layouts[zi]
            if not placed:
                continue
            for it, lane in placed:
                rec = it.record_sec + cursor
                if it.kind == "video":
                    hp.items.append(replace(it, record_sec=rec, track_key=video_names[lane], track_index=v_idx[video_names[lane]],
                                            sync_info=f"TOT {name}"))
                elif lane >= 0:
                    hp.items.append(replace(it, record_sec=rec, track_key=cam_names[lane], track_index=a_idx[cam_names[lane]]))
                else:
                    whole_at = it.whole_start + cursor if it.whole_start is not None else None
                    hp.items.append(replace(it, record_sec=rec, whole_start=whole_at, track_index=a_idx[it.track_key]))
            n_v = sum(1 for it, _ in placed if it.kind == "video")
            hp.notes.append(f"{name}: TOT, {n_v} clipuri întregi, {length:.0f} s "
                            f"({length / 60:.1f} min; în calculul duratei se socotește {WHOLE_COUNT_TEXT})")
            color = next((m.color for m in base.moments if m.name == name), "Green")
            hp.moments.append(MomentSpan(name, cursor, length, color))
            cursor += length
            continue
        mine = sorted(own.get(zi, []), key=(zone_sort or {}).get(zi, lambda it: it.record_sec))   # în ordinea petrecerii
        foreign = list(received.get(zi, []))
        rng.shuffle(foreign)
        total = len(mine) + len(foreign)
        if not total:
            continue
        slots = set(rng.sample(range(total), len(foreign)))             # unde se strecoară clipurile primite
        seq: List[Tuple[PlacedClip, int]] = []
        mi = fi = 0
        for k in range(total):
            if k in slots:
                seq.append(foreign[fi]); fi += 1
            else:
                seq.append((mine[mi], zi)); mi += 1

        zone_start = cursor
        origin_count: Dict[int, int] = {}
        for it, origin in seq:
            length = length_fn(zi, it)
            track = 0 if (origin == zi or single_track) else (1 if abs(origin - zi) == 1 else 2)
            off = _piece_offset(it, length, rng.uniform(0.0, max(0.0, it.length_sec - length)))
            a, b = it.record_sec + off, it.record_sec + off + length
            vkey, akey = video_names[track], cam_names[track]
            vc = cut(it, a, b, cursor)
            if vc is None:
                continue
            hp.items.append(replace(vc, track_key=vkey, track_index=v_idx[vkey], sync_info=f"din {zones[origin]}"))
            for au in base.items:
                if it.media.is_drone:                                    # drona nu primește sunetul altor surse
                    break
                if au.kind != "audio" or au.record_sec >= b or au.record_sec + au.length_sec <= a:
                    continue
                if au.media.file_type == "Audio":                        # sursă externă: pe pista ei
                    ac = cut(au, a, b, cursor)
                    if ac is not None:
                        hp.items.append(replace(ac, track_index=a_idx[ac.track_key]))
                elif au.track_key == f"Camera · {it.track_key}" and au.media.path == it.media.path:
                    ac = cut(au, a, b, cursor)
                    if ac is not None:
                        hp.items.append(replace(ac, track_key=akey, track_index=a_idx[akey]))
            origin_count[origin] = origin_count.get(origin, 0) + 1
            cursor += length

        n_block = sum(origin_count.values())
        parts = [f"{100.0 * origin_count.get(zi, 0) / n_block:.0f}% ale zonei"] if n_block else []
        for oz in sorted(k for k in origin_count if k != zi):
            parts.append(f"{origin_count[oz]} din {zones[oz]}")
        hp.notes.append(f"{name}: {n_block} clipuri, {cursor - zone_start:.0f} s - " + ", ".join(parts))
        color = next((m.color for m in base.moments if m.name == name), "Green")
        hp.moments.append(MomentSpan(name, zone_start, cursor - zone_start, color))

    hp.total_seconds = cursor
    if ignored:
        hp.notes.append(f"{ignored} clipuri sub {min_clip:g} s au fost ignorate.")
    for line in hp.notes:
        log(line)
    hp.items.sort(key=lambda it: (it.record_sec, it.kind != "video"))
    return hp


def _fit_to_duration(
    rng: random.Random,
    zones: List[str],
    own: Dict[int, List[PlacedClip]],
    received: Dict[int, List[Tuple[PlacedClip, int]]],
    bounds_fn: Callable[[int, PlacedClip], Tuple[float, float, float]],
    target: float,
    fixed=frozenset(),
    forced=None,
):
    """
    Alege din repartizarea completă atâtea clipuri cât să umple `target` secunde. Fiecare moment dă cel puțin un clip,
    restul vin proporțional (un moment cu mai mult material dă mai mult, iar amestecul dintre zone se păstrează).
    `bounds_fn(zonă, clip)` = (minim, preferat, maxim) pentru bucata luată din clip. La final lungimile se ajustează puțin,
    între minim și maxim, ca suma să dea exact `target`. Dacă materialul nu ajunge, se folosește tot, la maxim.
    Întoarce (own, received, {id(clip): lungime}, clipuri folosite, clipuri disponibile).
    """
    groups: Dict[Tuple[int, int], List[PlacedClip]] = {}          # (zona în care stă, zona din care vine)
    for z in range(len(zones)):
        for it in own.get(z, []):
            groups.setdefault((z, z), []).append(it)
        for it, origin in received.get(z, []):
            groups.setdefault((z, origin), []).append(it)

    # rangul relativ în grup: un prefix al listei sortate ia din fiecare grup aceeași proporție
    ranked: List[Tuple[float, int, int, PlacedClip]] = []
    for (z, origin), lst in sorted(groups.items()):
        lst = list(lst)
        rng.shuffle(lst)
        shift = rng.random()
        ranked += [((k + shift) / len(lst), z, origin, it) for k, it in enumerate(lst)]
    ranked.sort(key=lambda e: e[0])

    first, seen = [], set()                                        # câte un clip din fiecare moment, garantat
    for e in sorted(ranked, key=lambda e: e[1] != e[2]):           # de preferat unul rămas în momentul lui
        if e[2] not in seen:
            seen.add(e[2])
            first.append(e)
    # v7.6: ⭐⭐ / ⭐⭐⭐ (zonele fixe) intră sigur; ⭐ intră înaintea celorlalte
    # v8.0.0: `forced` = id-urile care intră sigur (scenariul omului; ⭐⭐ / ⭐⭐⭐ doar dacă omul n-a ales acel capăt)
    if forced is None:
        forced = {id(e[3]) for e in ranked if e[1] in fixed}
    must = [e for e in ranked if id(e[3]) in forced]
    starred = [e for e in ranked if id(e[3]) not in forced and (stars_of(e[3].media) >= 1 or e[1] in fixed)]
    head_ids = {id(e[3]) for e in must + starred}
    first = [e for e in first if id(e[3]) not in head_ids and e[2] not in fixed]
    first_ids = {id(e[3]) for e in first} | head_ids
    order = must + starred + first + [e for e in ranked if id(e[3]) not in first_ids]
    must_ids = {id(e[3]) for e in must}

    chosen, total = [], 0.0
    for e in order:
        if total >= target - 1e-9 and id(e[3]) not in must_ids:
            break
        bounds = bounds_fn(e[1], e[3])
        chosen.append((e, bounds))
        total += bounds[1]

    delta = target - total
    room = [(hi - pref) if delta > 0 else (pref - lo) for _, (lo, pref, hi) in chosen]
    share = min(1.0, abs(delta) / sum(room)) if sum(room) > 1e-9 else 0.0
    lengths: Dict[int, float] = {}
    new_own: Dict[int, List[PlacedClip]] = {z: [] for z in range(len(zones))}
    new_received: Dict[int, List[Tuple[PlacedClip, int]]] = {z: [] for z in range(len(zones))}
    for (e, (_lo, pref, _hi)), space in zip(chosen, room):
        _rank, z, origin, it = e
        lengths[id(it)] = pref + math.copysign(space * share, delta)
        if z == origin:
            new_own[z].append(it)
        else:
            new_received[z].append((it, origin))
    return new_own, new_received, lengths, len(chosen), len(order)


def _assemble_for_duration(base, rng, zones, own, received, bounds_fn, ignored, min_clip, target, label, log,
                           fixed=frozenset(), whole=None, skip=frozenset(), single_track=False,
                           count_seconds: float = 10.0, forced=None, zone_sort=None) -> TimelinePlan:
    whole = whole or {}
    rest_target = max(0.0, target - count_seconds * len(whole))   # v7.7: un moment TOT se socotește 10 s
    own, received, lengths, used, available = _fit_to_duration(rng, zones, own, received, bounds_fn, rest_target, fixed,
                                                               forced)
    plan = _assemble_highlight(base, rng, zones, own, received, lambda _z, it: lengths[id(it)], ignored, min_clip, log,
                               whole, skip, single_track, zone_sort)
    whole_len = sum(m.length_sec for m in plan.moments if m.name in set(whole.values()))
    rest_len = plan.total_seconds - whole_len
    notes = [f"Durată cerută {target / 60:g} min, obținută {plan.total_seconds / 60:.1f} min, din {used} clipuri "
             f"(din {available} disponibile)."]
    if whole:
        notes.append(f"Momente TOT: {len(whole)}, întregi, {whole_len / 60:.1f} min (socotite {count_seconds * len(whole):g} s); "
                     f"celelalte momente: {rest_len / 60:.1f} min din {rest_target / 60:.1f} min.")
    warn = whole_moment_warning(target, len(whole), label, count_seconds)
    if warn:
        notes.append(warn)
        plan.warnings.append(warn)
    if plan.items and rest_len < rest_target - 1.0:
        notes.append(f"⚠ {label}: materialul nu ajunge pentru {target / 60:g} min. Mărește „Max. segment” dacă vrei mai lung.")
    for line in notes:
        log(line)
    plan.notes = notes + plan.notes
    return plan


def _scenario(zones, fixed, opening, closing, forced, by_zone, log, label):
    """v8.0.0: ordinea în zonele de început / final (întâi rolul omului, apoi stelele) și un rând în raport."""
    first_zone, last_zone = (min(fixed) if opening else None), (max(fixed) if closing else None)
    zone_sort = {}
    if first_zone is not None:
        zone_sort[first_zone] = lambda it: (0 if _role(it) in (ROLE_START, ROLE_BODY) else 1, it.record_sec)
    if last_zone is not None:
        zone_sort[last_zone] = lambda it: (1 if _role(it) == ROLE_END else 0, it.record_sec)
    n = {r: sum(1 for it in opening + closing + [x for v in by_zone.values() for x in v] if _role(it) == r)
         for r in (ROLE_START, ROLE_BODY, ROLE_END)}
    drones = sum(1 for it in opening + closing if it.media.is_drone)
    parts = [f"{ROLE_TEXT[r]}: {k}" for r, k in n.items() if k]
    if parts or drones:
        log(f"{label} · scenariul tău: " + (", ".join(parts) if parts else "—")
            + (f" · din Drona: {drones}" if drones else "") + " (intră sigur, peste stelele AI).")
    return zone_sort


def _keep_body_home(by_zone, forced):
    """🟡 Cuprins: clipul rămâne în momentul lui (nu e dat altei zone). Întoarce (de împărțit, de păstrat)."""
    give = {z: [it for it in lst if id(it) not in forced] for z, lst in by_zone.items()}
    keep = {z: [it for it in lst if id(it) in forced] for z, lst in by_zone.items()}
    return give, keep


def _with_music(builder, base, options, log, extra, music, use_length, total_field):
    """v8.4.0: planul (Highlights / Best Moment) tăiat pe beat-urile melodiei. Planurile pe beat sunt mai lungi / mai
    scurte decât cele ale lui `builder`, așa că se cer atâtea clipuri cât să ajungă până la sfârșitul melodiei."""
    import montaj_beat
    import muzica_beats
    analysis = muzica_beats.playlist(music, None if use_length else getattr(options, total_field), FFMPEG_BIN)
    given = getattr(options, total_field)
    want = analysis["duration"] if use_length else (given or analysis["duration"])
    speeches = montaj_beat.load_speeches(options.highlight_speeches, base.items)
    target, result = want, None
    for k in range(4):
        inner = replace(options, highlight_music=(), best_music=(), **{total_field: target})
        result = montaj_beat.apply_music_to_plan(builder(base, inner, log, extra),
                                                 replace(options, highlight_music=tuple(music)), analysis,
                                                 (lambda m: None) if k < 3 else log, speeches=speeches, music=music[0],
                                                 use_length=use_length, total=given)
        covered = getattr(result, "music_covered", want)
        if covered >= want - 0.5:
            break
        target *= want / max(covered, 5.0) * 1.04
    if getattr(result, "music_covered", want) >= want - 0.5:
        log(result.notes[-1])
    return result


def build_highlight_plan(
    base: TimelinePlan,
    options: TimelineOptions,
    log: Callable[[str], None] = lambda m: None,
    extra: List[PlacedClip] = (),
) -> TimelinePlan:
    """
    „Highlights": toate clipurile, fiecare o singură dată, din fiecare o secvență scurtă (1 - 2,5 s după lungimea
    clipului), dintr-un loc aleatoriu. Fiecare zonă își păstrează ~55% din clipuri și le dă pe restul vecinilor
    (vezi highlight_donation_weights). Cu `highlight_total_seconds` se aleg doar atâtea clipuri cât încap în durata cerută
    (vezi _fit_to_duration).
    """
    if options.highlight_music:
        # v8.4.1: pe muzică, toată ziua în cote pe momente (fără TOT), cu Speech-urile sincron
        import montaj_beat
        import montaj_zi
        import muzica_beats
        music = options.highlight_music[0]
        analysis = muzica_beats.playlist(options.highlight_music,
                                         None if options.highlight_music_length else options.highlight_total_seconds,
                                         FFMPEG_BIN, course=options.highlight_course)
        visuals = montaj_zi.cached_visuals([it.media.path for it in base.items if it.kind == "video"])
        return montaj_zi.build_day_highlight(base, options, analysis, visuals,
                                             montaj_beat.load_speeches(options.highlight_speeches, base.items), extra, log,
                                             music, options.highlight_music_length, options.highlight_total_seconds)
    if options.highlight_style:
        import montaj_beat
        lo, hi = options.highlight_style
        plan = build_highlight_plan(base, replace(options, highlight_style=None, highlight_short_seconds=lo,
                                                  highlight_long_seconds=hi), log, extra)
        return montaj_beat.calm_bursts(plan)
    rng = random.Random(options.highlight_seed)
    target = options.highlight_total_seconds
    min_clip = options.highlight_min_clip_seconds if target is None else options.min_segment_seconds
    zones, by_zone, ignored = _usable_by_zone(base, min_clip)
    by_zone, opening, closing, forced = _take_star_clips(by_zone, [it for it in extra if it.length_sec >= min_clip])
    skip = frozenset(id(it) for it in opening + closing)
    by_zone, body = _keep_body_home(by_zone, forced)
    n_zones = len(zones)
    whole_set = set(options.whole_moments)
    active = [z for z in range(n_zones) if zones[z] not in whole_set]     # v7.7: momentele TOT nu dau și nu primesc
    own: Dict[int, List[PlacedClip]] = {z: [] for z in range(n_zones)}
    received: Dict[int, List[Tuple[PlacedClip, int]]] = {z: [] for z in range(n_zones)}
    for j, zi in enumerate(active):
        pool = list(by_zone[zi])
        rng.shuffle(pool)
        w = highlight_donation_weights(j, len(active), options.highlight_stay, options.highlight_near, options.highlight_far)
        counts = _split_counts(len(pool), w)
        pos = 0
        for dj in sorted(counts):
            dest = active[dj]
            chunk = pool[pos:pos + counts[dj]]
            pos += counts[dj]
            if dest == zi:
                own[zi].extend(chunk)
            else:
                received[dest].extend((it, zi) for it in chunk)
    for zi in active:
        own[zi].extend(body.get(zi, []))
    shift = 1 if opening else 0
    whole = {z + shift: zones[z] for z in range(n_zones) if zones[z] in whole_set}
    zones, own, received, fixed = _with_star_zones(zones, own, received, opening, closing)
    zone_sort = _scenario(zones, fixed, opening, closing, forced, body, log, "Highlight-uri")
    if target is not None:
        def bounds(_zi: int, it: PlacedClip) -> Tuple[float, float, float]:
            hi = min(options.highlight_long_seconds, it.length_sec)
            lo = min(options.highlight_short_seconds, hi)
            return lo, min(hi, max(lo, highlight_clip_length(it.length_sec, options) or lo)), hi
        return _assemble_for_duration(base, rng, zones, own, received, bounds, ignored, min_clip, target, "Highlight-uri", log,
                                      fixed, whole, skip, options.highlight_single_track, options.whole_count_seconds,
                                      forced, zone_sort)
    return _assemble_highlight(base, rng, zones, own, received,
                               lambda zi, it: highlight_clip_length(it.length_sec, options),
                               ignored, min_clip, log, whole, skip, options.highlight_single_track, zone_sort)


def best_moment_assignments(
    by_zone: Dict[int, List[PlacedClip]], n: int, rng: random.Random, o: TimelineOptions,
) -> Tuple[Dict[int, List[PlacedClip]], Dict[int, List[Tuple[PlacedClip, int]]]]:
    """
    Cine primește ce în „Best Moment" (fiecare clip rămâne într-un singur loc):
      - o zonă primește cel mult `best_max_from_next` clipuri, alese aleatoriu din cele două zone care urmează;
      - ultima zonă primește `best_last_from_first` clipuri din prima, iar prima primește `best_first_from_last`
        clipuri din ultima (circular). Zonele de la sfârșit au doar zonele care mai urmează, de ex. penultima doar din ultima.
    """
    pool = {z: list(by_zone[z]) for z in range(n)}
    for z in pool:
        rng.shuffle(pool[z])
    received: Dict[int, List[Tuple[PlacedClip, int]]] = {z: [] for z in range(n)}

    def draw(z: int, donors: List[int], k: int) -> None:
        union = [(it, d) for d in donors for it in pool[d]]
        rng.shuffle(union)
        chosen = union[:max(0, k)]
        used = {id(it) for it, _ in chosen}
        for d in donors:
            pool[d] = [it for it in pool[d] if id(it) not in used]
        received[z].extend(chosen)

    for z in range(n):
        forward = [d for d in (z + 1, z + 2) if d < n]
        if forward:
            draw(z, forward, o.best_max_from_next)
        if z == 0 and n > 1 and (n - 1) not in forward:
            draw(z, [n - 1], o.best_first_from_last)
        if z == n - 1 and n > 1:
            draw(z, [0], o.best_last_from_first)
    own = {z: pool[z] for z in range(n)}
    return own, received


def build_best_moment_plan(
    base: TimelinePlan,
    options: TimelineOptions,
    log: Callable[[str], None] = lambda m: None,
    extra: List[PlacedClip] = (),
) -> TimelinePlan:
    """
    „Best Moment": ca „Highlights" (fără gap, 3 piste video + 3 audio, culorile momentului de origine, fără markere), dar:
    inserțiile sunt puține și vin doar din zonele următoare (vezi best_moment_assignments), iar secvențele sunt mai lungi,
    cu minim și maxim alese pe fiecare zonă (`best_zone_ranges`, altfel valorile implicite). Cu `best_total_seconds` se aleg
    doar atâtea clipuri cât încap în durata cerută (vezi _fit_to_duration).
    """
    if options.best_music:
        return _with_music(build_best_moment_plan, base, options, log, extra, options.best_music,
                           options.best_music_length, "best_total_seconds")
    rng = random.Random(options.highlight_seed)
    target = options.best_total_seconds
    min_clip = options.highlight_min_clip_seconds if target is None else options.min_segment_seconds
    zones, by_zone, ignored = _usable_by_zone(base, min_clip)
    by_zone, opening, closing, forced = _take_star_clips(by_zone, [it for it in extra if it.length_sec >= min_clip])
    skip = frozenset(id(it) for it in opening + closing)
    by_zone, body = _keep_body_home(by_zone, forced)
    whole_set = set(options.whole_moments)
    active = [z for z in range(len(zones)) if zones[z] not in whole_set]   # v7.7: momentele TOT nu dau și nu primesc
    a_own, a_received = best_moment_assignments({j: by_zone[z] for j, z in enumerate(active)}, len(active), rng, options)
    own = {z: [] for z in range(len(zones))}
    received: Dict[int, List[Tuple[PlacedClip, int]]] = {z: [] for z in range(len(zones))}
    for j, z in enumerate(active):
        own[z] = a_own[j] + body.get(z, [])
        received[z] = [(it, active[o]) for it, o in a_received[j]]
    shift = 1 if opening else 0
    whole = {z + shift: zones[z] for z in range(len(zones)) if zones[z] in whole_set}
    zones, own, received, fixed = _with_star_zones(zones, own, received, opening, closing)
    zone_sort = _scenario(zones, fixed, opening, closing, forced, body, log, "Best Moment")
    ranges = options.best_zone_ranges or {}
    default = (options.best_default_min_seconds, options.best_default_max_seconds)

    def zone_range(zi: int) -> Tuple[float, float]:
        lo, hi = ranges.get(zones[zi], default)
        if options.highlight_style:                      # stilul învățat; limitele mai mici din tabel rămân
            lo, hi = min(lo, options.highlight_style[0]), min(hi, options.highlight_style[1])
        hi = min(hi, options.best_clip_max_seconds)
        return min(lo, hi), hi

    def length_fn(zi: int, it: PlacedClip) -> float:
        lo, hi = zone_range(zi)
        return scaled_clip_length(it.length_sec, lo, hi, options.highlight_range_from, options.highlight_range_to)

    if target is not None:
        def bounds(zi: int, it: PlacedClip) -> Tuple[float, float, float]:
            lo, hi = zone_range(zi)
            return min(lo, it.length_sec), length_fn(zi, it), min(hi, it.length_sec)
        plan = _assemble_for_duration(base, rng, zones, own, received, bounds, ignored, min_clip, target, "Best Moment", log,
                                      fixed, whole, skip, options.best_single_track, options.whole_count_seconds,
                                      forced, zone_sort)
    else:
        plan = _assemble_highlight(base, rng, zones, own, received, length_fn, ignored, min_clip, log,
                                   whole, skip, options.best_single_track, zone_sort)
    if options.highlight_style:
        import montaj_beat
        plan = montaj_beat.calm_bursts(plan)
    return plan


# ---------------------------------------------------------------------------
# DaVinci Resolve
# ---------------------------------------------------------------------------

def _load_resolve_module():
    try:
        import DaVinciResolveScript as dvr  # type: ignore
        return dvr
    except ImportError:
        pass
    if os.name == "nt":
        prog_data = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
        api = os.environ.get("RESOLVE_SCRIPT_API") or os.path.join(
            prog_data, "Blackmagic Design", "DaVinci Resolve", "Support", "Developer", "Scripting")
        lib = os.environ.get("RESOLVE_SCRIPT_LIB") or r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
    elif sys.platform == "darwin":
        api = os.environ.get("RESOLVE_SCRIPT_API") or "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"
        lib = os.environ.get("RESOLVE_SCRIPT_LIB") or "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so"
    else:
        api = os.environ.get("RESOLVE_SCRIPT_API") or "/opt/resolve/Developer/Scripting"
        lib = os.environ.get("RESOLVE_SCRIPT_LIB") or "/opt/resolve/libs/Fusion/fusionscript.so"
    os.environ["RESOLVE_SCRIPT_API"] = api
    os.environ["RESOLVE_SCRIPT_LIB"] = lib
    mod_path = os.path.join(api, "Modules")
    if mod_path not in sys.path:
        sys.path.append(mod_path)
    try:
        import DaVinciResolveScript as dvr  # type: ignore
        return dvr
    except ImportError:
        raise TimelineError(
            "Nu pot încărca modulul DaVinciResolveScript.\n"
            f"Am căutat în: {mod_path}\n"
            "Verifică instalarea DaVinci Resolve Studio.")


def connect_resolve():
    dvr = _load_resolve_module()
    resolve = dvr.scriptapp("Resolve")
    if resolve is None:
        raise TimelineError(
            "Nu mă pot conecta la DaVinci Resolve.\n"
            "• Pornește DaVinci Resolve Studio (versiunea gratuită nu permite scripting extern).\n"
            "• În Resolve: Preferences > System > General > External scripting using = Local.")
    return resolve


def _frame_at(sec: float, fps: float) -> int:
    """Cadrul unui moment, rotunjit stabil: o graniță de 37,5 cadre se rotunjește mereu în sus, chiar dacă o eroare de
    calcul de 1e-13 o face 37,4999999 într-un loc și 37,5000001 în altul (altfel apar gap-uri sau suprapuneri de 1 cadru)."""
    return int(math.floor(sec * fps + 0.5 + 1e-6))


# Resolve are alte culori pentru markere decât pentru clipuri (de ex. „Orange" nu există la markere și AddMarker eșuează)
_MARKER_COLOR = {"Orange": "Sand", "Apricot": "Sand", "Lime": "Lemon", "Olive": "Mint", "Teal": "Cyan",
                 "Navy": "Blue", "Violet": "Lavender", "Tan": "Cocoa", "Beige": "Cream", "Brown": "Cocoa",
                 "Chocolate": "Cocoa"}


def _marker_color(clip_color: str) -> str:
    return _MARKER_COLOR.get(clip_color, clip_color)


def _norm(p: str) -> str:
    return os.path.normcase(os.path.normpath(p))


def _file_sig(path: str) -> Optional[Tuple[str, int]]:
    """(nume, mărime): un hardlink are alt drum, dar același nume și aceeași mărime ca originalul."""
    try:
        return os.path.basename(path).lower(), os.path.getsize(path)
    except OSError:
        return None


def _walk_clips(folder):
    for c in folder.GetClipList() or []:
        yield c
    for sub in folder.GetSubFolderList() or []:
        yield from _walk_clips(sub)


def _walk_clips_with_folders(folder, path=()):
    current = path + (str(folder.GetName()),)
    for clip in folder.GetClipList() or []:
        yield clip, folder, current
    for sub in folder.GetSubFolderList() or []:
        yield from _walk_clips_with_folders(sub, current)


def cap_timeline_segments(plan: TimelinePlan, maximum: Optional[float]) -> TimelinePlan:
    """Return a timeline copy with each placed media segment capped, preserving record positions."""
    if maximum is None:
        return plan
    return replace(plan, items=[replace(item, length_sec=min(item.length_sec, maximum))
                                for item in plan.items])


def _ensure_bin_path(pool, root, names):
    folder = root
    for name in names:
        matches = [sub for sub in (folder.GetSubFolderList() or []) if sub.GetName() == name]
        folder = matches[0] if matches else pool.AddSubFolder(folder, name)
        if folder is None:
            raise TimelineError(f"Resolve nu a putut crea binul «{name}».")
    return folder


TIMELINES_BIN = "Timelines"       # singurul folder din Media Pool: aici stau toate timeline-urile create


def _pool_index(pool) -> Dict[str, object]:
    """Tot ce e deja în Media Pool, în orice bin: {cale normalizată: clip}."""
    items: Dict[str, object] = {}
    for c in _walk_clips(pool.GetRootFolder()):
        fp = c.GetClipProperty("File Path")
        if fp:
            items.setdefault(_norm(fp), c)
    return items


def _import_missing(pool, paths: List[str], pool_items: Dict[str, object], log: Callable[[str], None],
                    check_cancel: Callable[[str], None]) -> List[str]:
    """
    Importă direct în rădăcina Media Pool (fără binuri) fișierele care nu sunt deja în proiect. Un fișier deja importat, în
    orice bin, se refolosește, și la fel unul importat printr-un hardlink al lui dintr-o organizare veche (același nume și
    aceeași mărime). Fișierele rămân pe disc unde sunt. `pool_items` se completează pe loc. Întoarce ce nu s-a putut importa.
    """
    wanted: Dict[str, str] = {}
    for p in paths:
        wanted.setdefault(_norm(p), p)
    if any(n not in pool_items for n in wanted):
        by_sig: Dict[Tuple[str, int], object] = {}
        for n, c in list(pool_items.items()):
            sg = _file_sig(n)
            if sg:
                by_sig.setdefault(sg, c)
        reused = 0
        for n, p in wanted.items():
            if n not in pool_items:
                sg = _file_sig(p)
                if sg and sg in by_sig:
                    pool_items[n] = by_sig[sg]
                    reused += 1
        if reused:
            log(f"{reused} fișiere erau deja în Media Pool (același nume și aceeași mărime) - le refolosesc, nu le import din nou.")
    missing = [p for n, p in wanted.items() if n not in pool_items]
    if missing:
        log(f"Import {len(missing)} fișiere în Media Pool (direct în rădăcină; fișierele rămân pe disc unde sunt) ...")
        previous_folder = None
        try:
            previous_folder = pool.GetCurrentFolder()
        except Exception:
            pass
        try:
            pool.SetCurrentFolder(pool.GetRootFolder())
            for i in range(0, len(missing), 40):
                check_cancel("la importul în Media Pool")
                chunk = missing[i:i + 40]
                imported = pool.ImportMedia(chunk) or pool.ImportMedia([{"FilePath": p} for p in chunk]) or []
                for c in imported:
                    fp = c.GetClipProperty("File Path")
                    if fp:
                        pool_items[_norm(fp)] = c
        finally:
            if previous_folder:
                try:
                    pool.SetCurrentFolder(previous_folder)
                except Exception:
                    pass
    return [p for n, p in wanted.items() if n not in pool_items]


def tag_in_resolve(
    clusters: List[MomentCluster],
    log: Callable[[str], None] = lambda m: None,
    resolve=None,
    cancelled: Callable[[], bool] = lambda: False,
) -> dict:
    """
    Importă în proiectul deschis toate clipurile video și sunetele momentelor (fotografiile nu), fără să copieze sau să mute
    ceva pe disc, apoi pune pe fiecare Keywords = numele momentului (+ „00 MOMENTE WOW”) și Clip Color = culoarea momentului.
    Din Keywords, Resolve face câte un Smart Bin pe moment (opțiunea proiectului „Automatic smart bins” > Keywords).
    Creează folderul „Timelines”. Întoarce și `pool_items` + `resolve` (conexiunea lor): timeline-urile construite cu aceeași
    conexiune nu mai caută prin Media Pool.
    """
    def check_cancel(stage: str) -> None:
        if cancelled():
            log(f"⛔ Anulat {stage}.")
            raise TimelineCancelled()

    check_cancel("înainte de conectarea la Resolve")
    resolve = resolve or connect_resolve()
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise TimelineError("Nu e deschis niciun proiect în DaVinci Resolve.")
    pool = project.GetMediaPool()
    log(f"Proiect Resolve: {project.GetName()} | import și Keywords pe momente ...")

    tags = media_tags(clusters)
    warnings = [f"Lipsește pe disc: {os.path.basename(p)}" for p in tags if not os.path.exists(p)]
    paths = [p for p in tags if os.path.exists(p)]
    pool_items = _pool_index(pool)
    before = sum(1 for p in paths if _norm(p) in pool_items)
    not_imported = _import_missing(pool, paths, pool_items, log, check_cancel)
    warnings += [f"Nu s-a putut importa în Resolve: {os.path.basename(p)}" for p in not_imported]

    tagged, bad_kw, bad_color = 0, [], []
    by_path, bases = _role_maps(clusters)
    roles_read: Dict[str, str] = {}
    for i, p in enumerate(paths):
        if i % 40 == 0:
            check_cancel("la scrierea Keywords")
        item = pool_items.get(_norm(p))
        if item is None:
            continue
        words, color = tags[p]
        f = by_path.get(p)
        if f is not None:                     # v8.0.0: culoarea de scenariu pusă de om în Resolve nu se suprascrie
            role = f.scene_role if f.scene_role_fixed else _role_of_item(item, f, bases[p])
            if role != f.scene_role:
                set_scene_role(f, role)
                roles_read[p] = role
            color = ROLE_COLORS.get(f.scene_role) or bases[p]
        try:
            ok_kw = bool(item.SetMetadata("Keywords", ", ".join(words)))
        except Exception:
            ok_kw = False
        try:
            ok_color = bool(item.SetClipColor(color))
        except Exception:
            ok_color = False
        tagged += ok_kw
        if not ok_kw:
            bad_kw.append(os.path.basename(p))
        if not ok_color:
            bad_color.append(os.path.basename(p))
    if bad_kw:
        warnings.append(f"{len(bad_kw)} fișiere nu au primit Keywords (ex. {bad_kw[0]}).")
    if bad_color:
        warnings.append(f"{len(bad_color)} fișiere nu au primit culoarea (ex. {bad_color[0]}).")
    _ensure_bin_path(pool, pool.GetRootFolder(), (TIMELINES_BIN,))

    keywords = sorted({w for words, _c in tags.values() for w in words})
    wow = sum(1 for words, _c in tags.values() if WOW_KEYWORD in words)
    log(f"Media Pool: {len(paths) - before - len(not_imported)} fișiere importate acum, {before} erau deja; "
        f"{tagged} cu Keywords. Smart Bins: {len(keywords)} (unul pe moment" + (f", plus „{WOW_KEYWORD}” cu {wow} fișiere)." if wow else ")."))
    if roles_read:
        log(f"Scenariul citit din culorile din Resolve: {len(roles_read)} clipuri schimbate.")
    return {"pool_items": pool_items, "resolve": resolve, "files": len(paths), "imported": len(paths) - before - len(not_imported),
            "already": before, "tagged": tagged, "keywords": keywords, "wow_files": wow, "warnings": warnings,
            "project": project.GetName(), "roles_read": roles_read}


def _role_maps(clusters: List[MomentCluster]):
    """{cale: clip video} și {cale: culoarea pusă de program fără scenariu}."""
    by_path, bases = {}, {}
    for c in clusters:
        for f in c.files:
            if f.file_type == "Video":
                by_path.setdefault(f.path, f)
                bases.setdefault(f.path, base_color(f, c))
    return by_path, bases


def _role_of_item(item, f: MediaFile, base: str) -> str:
    try:
        current = str(item.GetClipColor() or "")
    except Exception:
        return f.scene_role
    return role_from_resolve_color(current, base, f.scene_role)


def role_color_warnings(clusters: List[MomentCluster]) -> List[str]:
    """Momentele care au o culoare de scenariu: în Resolve nu se poate deosebi clipul marcat de restul momentului."""
    out = []
    for c in clusters:
        if c.color in ROLE_COLORS.values():
            role = next(r for r, col in ROLE_COLORS.items() if col == c.color)
            out.append(f"Momentul „{c.name}” are culoarea {c.color}, aceeași cu „{ROLE_TEXT[role]}”: în Resolve nu pot "
                       "deosebi clipurile marcate de restul momentului. Schimbă-i culoarea în tab-ul 01.")
    return out


def read_roles_from_resolve(clusters: List[MomentCluster], log: Callable[[str], None] = lambda m: None,
                            resolve=None) -> dict:
    """v8.0.0: citește din Media Pool culorile puse de om (Blue = Început, Yellow = Cuprins, Pink = Final) și le pune pe
    clipuri (butonul „🎨”: Resolve are ultimul cuvânt, și peste alegerile din tab 03). Nu importă și nu schimbă nimic
    în Resolve. Întoarce {"roles": {cale: rol}, "found": n, "warnings": [...]}."""
    resolve = resolve or connect_resolve()
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise TimelineError("Nu e deschis niciun proiect în DaVinci Resolve.")
    pool_items = _pool_index(project.GetMediaPool())
    by_path, bases = _role_maps(clusters)
    changed, found = {}, 0
    for p, f in by_path.items():
        item = pool_items.get(_norm(p))
        if item is None:
            continue
        found += 1
        role = _role_of_item(item, f, bases[p])
        f.scene_role_fixed = False
        if role != f.scene_role:
            set_scene_role(f, role)
            changed[p] = role
    log(f"Resolve ({project.GetName()}): {found} clipuri găsite în Media Pool, {len(changed)} cu scenariul schimbat.")
    return {"roles": changed, "found": found, "warnings": role_color_warnings(clusters), "project": project.GetName()}


def _to_float(v, default: float) -> float:
    try:
        return float(str(v).split()[0])
    except Exception:
        return default


def build_in_resolve(
    plan: TimelinePlan,
    options: TimelineOptions,
    log: Callable[[str], None] = lambda m: None,
    resolve=None,
    cancelled: Callable[[], bool] = lambda: False,
    pool_items: Optional[Dict[str, object]] = None,
) -> dict:
    """Construiește timeline-ul în Resolve, în folderul „Timelines”. `cancelled()` se verifică între etape și între loturile de clipuri:
    la anulare nu se mai creează nimic nou; un timeline deja creat rămâne în proiect, redenumit `<nume>_ANULAT`
    (timeline-urile existente nu se ating niciodată). Fișierele deja importate rămân în Media Pool."""
    if not plan.items:
        raise TimelineError("Planul e gol: nu există clipuri de pus în timeline.")

    state = {"timeline": None, "name": None, "placed": 0}

    def check_cancel(stage: str) -> None:
        if not cancelled():
            return
        tl, left_name = state["timeline"], None
        if tl is not None:
            base = state["name"] or options.name
            for candidate in (f"{base}_ANULAT", f"{base}_ANULAT_{datetime.now().strftime('%H%M%S')}"):
                try:
                    if tl.SetName(candidate):
                        left_name = candidate
                        break
                except Exception:
                    pass
            if left_name is None:
                left_name = base
                log(f"⚠ Nu am putut redenumi timeline-ul neterminat; a rămas cu numele „{base}”.")
            log(f"⛔ Anulat {stage}: timeline-ul neterminat a rămas ca „{left_name}” "
                f"({state['placed']} din {len(plan.items)} clipuri plasate).")
        else:
            log(f"⛔ Anulat {stage}: timeline-ul nu apucase să fie creat.")
        raise TimelineCancelled(timeline_name=left_name, placed=state["placed"], total=len(plan.items))

    check_cancel("înainte de conectarea la Resolve")
    if resolve is None:
        # clipurile din `pool_items` aparțin conexiunii pe care au fost găsite: printr-o conexiune nouă, Resolve le acceptă
        # la Keywords, dar AppendToTimeline nu plasează nimic (măsurat în 21.2.1). Fără conexiunea lor, le caut din nou.
        pool_items = None
        resolve = connect_resolve()
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise TimelineError("Nu e deschis niciun proiect în DaVinci Resolve.")
    pool = project.GetMediaPool()

    tl_fps = _to_float(project.GetSetting("timelineFrameRate"), 25.0)
    log(f"Proiect Resolve: {project.GetName()} | frame rate timeline: {tl_fps:g} fps")

    # 1. Media Pool: fișierele lipsă se importă în rădăcină; nimic nu se mută dintr-un bin în altul
    check_cancel("la pregătirea Media Pool")
    if pool_items is None:
        pool_items = _pool_index(pool)
    not_imported = _import_missing(pool, [it.media.path for it in plan.items], pool_items, log, check_cancel)
    if not_imported:
        for p in not_imported:
            plan.warnings.append(f"Nu s-a putut importa în Resolve: {os.path.basename(p)}")
        log(f"⚠ {len(not_imported)} fișiere nu au putut fi importate.")

    # 2. timeline nou
    check_cancel("înainte de crearea timeline-ului")
    name = options.name
    previous_folder = None
    try:
        previous_folder = pool.GetCurrentFolder()
        pool.SetCurrentFolder(_ensure_bin_path(pool, pool.GetRootFolder(), (TIMELINES_BIN,)))   # timeline-ul nou apare aici
    except TimelineError:
        raise
    except Exception:
        pass
    try:
        timeline = pool.CreateEmptyTimeline(name)
        if timeline is None:
            name = f"{options.name}_{datetime.now().strftime('%H%M%S')}"
            timeline = pool.CreateEmptyTimeline(name)
    finally:
        if previous_folder:
            try:
                pool.SetCurrentFolder(previous_folder)
            except Exception:
                pass
    if timeline is None:
        raise TimelineError("Resolve a refuzat crearea timeline-ului.")
    state["timeline"], state["name"] = timeline, name
    project.SetCurrentTimeline(timeline)

    # 3. piste
    need_v, need_a = len(plan.video_tracks), len(plan.audio_tracks)
    while timeline.GetTrackCount("video") < need_v:
        timeline.AddTrack("video")
    while timeline.GetTrackCount("audio") < need_a:
        if not (timeline.AddTrack("audio", "stereo") or timeline.AddTrack("audio")):
            break
    for i, k in enumerate(plan.video_tracks, start=1):
        try:
            timeline.SetTrackName("video", i, k)
        except Exception:
            pass
    for i, k in enumerate(plan.audio_tracks, start=1):
        try:
            timeline.SetTrackName("audio", i, k)
        except Exception:
            pass

    tl_start = int(timeline.GetStartFrame() or 0)

    # 4. clipuri
    infos, meta = [], []
    n_tl_of: Dict[int, int] = {}
    ratio_of: Dict[int, float] = {}
    for it in plan.items:
        item = pool_items.get(_norm(it.media.path))
        if item is None or it.packed or it.tail:
            continue
        # poziție și lungime în cadre de timeline, calculate la fel pentru video și audio,
        # ca limitele clipurilor să cadă exact pe aceleași cadre pe toate pistele
        rec_f = _frame_at(it.record_sec, tl_fps)
        n_tl = max(1, _frame_at(it.record_sec + it.length_sec, tl_fps) - rec_f)
        # Resolve numără cadrele sursă în frame rate-ul clipului, și pentru audio (un MXF la 50p pe un
        # timeline la 25p: 130 de cadre sursă = doar 65 pe timeline). De aceea calculez la fel pentru ambele.
        default_fps = (it.media.fps if it.media.file_type == "Video" else None) or tl_fps
        clip_fps = _to_float(item.GetClipProperty("FPS"), default_fps)
        ratio = clip_fps / tl_fps
        n_src = max(1, int(round(n_tl * ratio)))
        # Măsurat în Resolve pe material 50p într-un timeline 25p: endFrame = startFrame + 100 dă exact 50 de cadre pe
        # timeline, iar startFrame + 99 doar 49 (limita e exclusivă). La același fps cu timeline-ul păstrez formula
        # inclusivă; orice diferență se corectează oricum la verificarea de după plasare.
        adj = 1 if abs(ratio - 1.0) < 1e-6 else 0
        sf = int(round(it.src_in_sec * clip_fps))
        if it.whole_start is not None:      # bucata tăiată cade pe exact aceleași cadre ca înregistrarea lăsată întreagă
            sf = max(0, int(round((rec_f - _frame_at(it.whole_start, tl_fps)) * ratio)))
        total = int(_to_float(item.GetClipProperty("Frames"), 0))     # nu cer mai mult decât are fișierul
        if total and sf + n_src > total:
            sf = max(0, total - n_src)
        ef = sf + n_src - adj
        media_type = 1 if it.kind == "video" else 2
        n_tl_of[id(it)] = n_tl
        ratio_of[id(it)] = ratio
        infos.append({
            "mediaPoolItem": item, "startFrame": sf, "endFrame": ef, "mediaType": media_type,
            "trackIndex": it.track_index, "recordFrame": tl_start + rec_f,
        })
        meta.append(it)

    # canal normal pe L și R (în loc de canalul cu timecode): o pistă stereo cu același canal de două ori
    ti_mapping: Dict[str, str] = {}
    logged_mapping = False
    tail = [it for it in plan.items if it.tail and _norm(it.media.path) in pool_items]
    for it in meta + tail:
        if it.kind != "audio" or not it.channel_map or _norm(it.media.path) in ti_mapping:
            continue
        mp_item = pool_items[_norm(it.media.path)]
        mapping = json.dumps({"track_mapping": {"1": {
            "channel_idx": list(it.channel_map), "mute": False, "type": "stereo"}}})
        ok = False
        try:
            ok = bool(mp_item.SetAudioMapping(mapping))
        except Exception:
            ok = False
        if ok:
            ti_mapping[_norm(it.media.path)] = ""   # aplicat pe clipul din media pool
            if not logged_mapping:
                logged_mapping = True
                try:
                    log(f"Mapare audio setată pe {it.media.filename}: {mp_item.GetAudioMapping()}")
                except Exception:
                    pass
        else:
            ti_mapping[_norm(it.media.path)] = mapping  # încerc pe clipul din timeline după plasare
    n_pool_mapped = sum(1 for v in ti_mapping.values() if v == "")
    if ti_mapping:
        log(f"Mapare audio (o singură pistă stereo per fișier): {n_pool_mapped}/{len(ti_mapping)} fișiere mapate în media pool.")

    placed, mismatches = 0, 0
    final_ti: Dict[int, object] = {}     # id(PlacedClip) -> clipul din timeline, după corecturi (pentru Link)
    placed_all = []     # (item din timeline, PlacedClip, info trimis) - pentru verificarea lungimii
    rejected: List[str] = []
    for i in range(0, len(infos), 40):
        check_cancel("la plasarea clipurilor")
        chunk, chunk_meta = infos[i:i + 40], meta[i:i + 40]
        result = pool.AppendToTimeline(chunk) or []
        if len(result) != len(chunk):
            log(f"⚠ Resolve a plasat {len(result)} din {len(chunk)} clipuri în lotul {i // 40 + 1}.")
        if not result:                      # v8.7.0: lot respins cu totul → pe rând, ca să nu rămână un gol
            log("Reîncerc lotul clip cu clip ...")
            result = [(pool.AppendToTimeline([info]) or [None])[0] for info in chunk]
        for j, (ti, it) in enumerate(zip(result, chunk_meta)):
            if ti is None:
                rejected.append(f"{it.media.filename} ({it.track_key}, {it.record_sec:.1f}s)")
                continue
            placed += 1
            state["placed"] = placed
            placed_all.append((ti, it, chunk[j]))
            final_ti[id(it)] = ti
            fallback = ti_mapping.get(_norm(it.media.path)) if it.kind == "audio" else None
            if fallback:
                try:
                    if not ti.SetSourceAudioChannelMapping(fallback):
                        plan.warnings.append(f"Nu am putut seta canalul audio pentru {it.media.filename}.")
                except Exception:
                    plan.warnings.append(f"Nu am putut seta canalul audio pentru {it.media.filename}.")
            try:
                ti.SetClipColor(it.color)
                want = tl_start + int(round(it.record_sec * tl_fps))
                if abs(int(ti.GetStart()) - want) > 2:
                    mismatches += 1
            except Exception:
                pass
        log(f"Plasat {min(i + 40, len(infos))}/{len(infos)} (video + audio) ...")

    if rejected:
        plan.warnings.append(f"⚠ Resolve nu a pus {len(rejected)} clipuri (ex. {rejected[0]}): pe timeline rămân goluri.")
        log(plan.warnings[-1])

    # verificare exactă: fiecare clip (video și audio) trebuie să aibă lungimea planificată, altfel apar gap-uri sau
    # suprapuneri între clipuri, iar sunetul iese din video. Ce nu se potrivește se plasează din nou, cu endFrame corectat.
    refixed, still_off = 0, []
    for k, (ti, it, info) in enumerate(placed_all):
        if k % 20 == 0:
            check_cancel("la verificarea lungimii clipurilor")
        want = n_tl_of.get(id(it))
        ratio = ratio_of.get(id(it), 1.0)
        try:
            got = int(ti.GetDuration())
        except Exception:
            continue
        if not want or got == want:
            continue
        cur_ti, cur_info, cur_got, fixed_ok = ti, dict(info), got, False
        for _attempt in range(4):
            delta = want - cur_got
            # pas în cadre ale sursei rotunjit în JOS (minim 1): la sursă 30p în timeline 25p un pas de 2 sărea peste țintă
            step = max(1, int(abs(delta) * ratio)) * (1 if delta > 0 else -1)
            cur_info["endFrame"] = max(cur_info["startFrame"] + 1, cur_info["endFrame"] + step)
            try:
                timeline.DeleteClips([cur_ti], False)
                again = pool.AppendToTimeline([cur_info]) or []
            except Exception:
                again = []
            if not again:
                break
            cur_ti = again[0]
            try:
                cur_got = int(cur_ti.GetDuration())
            except Exception:
                break
            if cur_got == want:
                fixed_ok = True
                break
        try:
            cur_ti.SetClipColor(it.color)
        except Exception:
            pass
        final_ti[id(it)] = cur_ti
        refixed += 1
        if not fixed_ok:
            still_off.append(f"{it.media.filename} ({it.track_key}, {it.record_sec:.1f}s: {cur_got} în loc de {want} cadre)")
    if still_off:
        plan.warnings.append(f"{len(still_off)} clipuri nu au lungimea planificată (ex. {still_off[0]}) - pot apărea gap-uri mici.")
    if refixed:
        log(f"Am corectat lungimea pentru {refixed} clipuri (video/audio), ca să nu rămână gap-uri sau depășiri.")

    # fișierele fără pereche: pe rând, fiecare fix unde s-a terminat precedentul (cele înregistrate simultan rămân împreună)
    tail_spans: Dict[str, Tuple[int, int]] = {}
    tail_end = None
    gap_f = _frame_at(options.gap_seconds, tl_fps)
    if tail:
        tail_end = tl_start + _frame_at(min(it.record_sec for it in tail), tl_fps)
        blocks: Dict[int, List[PlacedClip]] = {}
        for it in tail:
            blocks.setdefault(it.tail_block, []).append(it)
        last_kind = None
        for _number, block in sorted(blocks.items()):
            check_cancel("la plasarea fișierelor fără pereche")
            if last_kind not in (None, block[0].kind):
                tail_end += gap_f
            last_kind = block[0].kind
            start_f = block_end = tail_end
            lo = min(it.record_sec for it in block)
            for it in block:
                item = pool_items[_norm(it.media.path)]
                clip_fps = _to_float(item.GetClipProperty("FPS"), (it.media.fps if it.kind == "video" else None) or tl_fps)
                total = int(_to_float(item.GetClipProperty("Frames"), 0))
                n_src = max(1, int(round(it.length_sec * clip_fps)))
                if total and abs(n_src - total) <= 1:      # fișier întreg: până la ultimul lui cadru
                    n_src = total
                n_src = min(n_src, total) if total else n_src
                result = pool.AppendToTimeline([{
                    "mediaPoolItem": item, "startFrame": 0, "endFrame": n_src, "mediaType": 1 if it.kind == "video" else 2,   # în Resolve 21.2 limita e exclusivă
                    "trackIndex": it.track_index, "recordFrame": start_f + _frame_at(it.record_sec - lo, tl_fps)}]) or []
                if not result:
                    plan.warnings.append(f"{it.tail}: Resolve nu a plasat {it.media.filename}.")
                    continue
                placed += 1
                state["placed"] = placed
                meta.append(it)
                final_ti[id(it)] = result[0]
                try:
                    result[0].SetClipColor(it.color)
                    mapping = ti_mapping.get(_norm(it.media.path)) if it.kind == "audio" else None
                    if mapping and not result[0].SetSourceAudioChannelMapping(mapping):
                        plan.warnings.append(f"Nu am putut seta canalul audio pentru {it.media.filename}.")
                except Exception:
                    pass
                block_end = max(block_end, int(result[0].GetStart()) + int(result[0].GetDuration()))
            tail_end = block_end
            begin = tail_spans.get(block[0].tail, (start_f - tl_start, 0))[0]
            tail_spans[block[0].tail] = (begin, tail_end - tl_start - begin)
        log(f"Fișiere fără pereche: {len(tail)}, puse compact după eveniment.")

    # clipurile de dronă: alt frame rate decât timeline-ul și durata din metadate puțin mai mare decât imaginea, deci
    # lungimea pe timeline nu se poate calcula exact dinainte. Se plasează pe rând, fiecare fix unde s-a terminat precedentul.
    packed = [it for it in plan.items if it.packed and _norm(it.media.path) in pool_items]
    packed_span = None
    if packed:
        cursor_f = tl_start + _frame_at(min(it.record_sec for it in packed), tl_fps)
        if tail_end is not None:
            cursor_f = tail_end + gap_f
        first_f = next_f = cursor_f
        for it in packed:
            check_cancel("la plasarea clipurilor de dronă")
            item = pool_items[_norm(it.media.path)]
            if it.kind == "video":
                cursor_f = next_f
            clip_fps = _to_float(item.GetClipProperty("FPS"), it.media.fps or tl_fps)
            n_src = max(1, int(round(it.length_sec * clip_fps)))
            total = int(_to_float(item.GetClipProperty("Frames"), 0))
            if total:
                n_src = min(n_src, total)
            adj = 1 if abs(clip_fps / tl_fps - 1.0) < 1e-6 else 0
            result = pool.AppendToTimeline([{
                "mediaPoolItem": item, "startFrame": 0, "endFrame": n_src - adj, "mediaType": 1 if it.kind == "video" else 2,
                "trackIndex": it.track_index, "recordFrame": cursor_f}]) or []
            if not result:
                plan.warnings.append(f"Drona: Resolve nu a plasat {it.media.filename}.")
                continue
            placed += 1
            state["placed"] = placed
            meta.append(it)
            final_ti[id(it)] = result[0]
            try:
                result[0].SetClipColor(it.color)
            except Exception:
                pass
            if it.kind == "video":
                next_f = int(result[0].GetStart()) + int(result[0].GetDuration())
        packed_span = (packed[0].moment, first_f - tl_start, next_f - first_f)
        log(f"Drona: {sum(1 for it in packed if it.kind == 'video')} clipuri lipite la sfârșitul timeline-ului.")

    if mismatches:
        plan.warnings.append(
            f"{mismatches} clipuri nu au ajuns exact la poziția calculată în Resolve - verifică vizual timeline-ul.")

    # 5. Link: fiecare clip video legat de sunetul lui (și, la „Lipite”, de bucățile de sunet de sub el)
    check_cancel("înainte de legarea clipurilor")
    def _span(it):          # poziția reală din Resolve (după corecturi), în secunde
        ti = final_ti[id(it)]
        try:
            st, du = int(ti.GetStart()), int(ti.GetDuration())
            return (st - tl_start) / tl_fps, (st - tl_start + du) / tl_fps
        except Exception:
            return it.record_sec, it.record_sec + it.length_sec
    groups = link_groups([it for it in meta if id(it) in final_ti], tl_fps, _span)
    linked, link_failed = 0, 0
    for group in groups:
        tis = [final_ti[id(it)] for it in group]
        try:
            ok = bool(timeline.SetClipsLinked(tis, True))
        except Exception:
            ok = False
        if ok:
            linked += 1
        else:
            link_failed += 1
    if groups:
        log(f"Legat (Link) {linked}/{len(groups)} clipuri video cu sunetul lor.")
    if link_failed:
        plan.warnings.append(f"Resolve nu a legat {link_failed} clipuri de sunetul lor (Link).")

    # 5b. v8.1.0: Slow-Mo, clipuri dezactivate, tranziții scurte (după Link, pe clipurile finale din timeline)
    effects = apply_item_effects(timeline, [(final_ti[id(it)], it) for it in meta if id(it) in final_ti], log,
                                 check_cancel)
    for line in effects.get("warnings", []):
        plan.warnings.append(line)

    # 6. (opțional, oprit în v7) un marker pe fiecare moment, care acoperă TOT momentul (de la început până la sfârșit)
    check_cancel("înainte de markere")
    for m in (plan.moments if plan.markers else []):
        start_f = _frame_at(m.record_sec, tl_fps)
        dur_f = max(1, _frame_at(m.record_sec + m.length_sec, tl_fps) - start_f)
        if m.name in tail_spans:
            start_f, dur_f = tail_spans[m.name][0], max(1, tail_spans[m.name][1])
        if packed_span and m is plan.moments[-1]:          # „Drona”: lungimea reală, după plasare
            start_f, dur_f = packed_span[1], max(1, packed_span[2])
        attempts = [(start_f, dur_f), (start_f, dur_f - 1)]
        if start_f == 0:   # Resolve poate refuza un marker exact la cadrul 0
            attempts += [(1, dur_f - 1), (1, dur_f - 2)]
        added = False
        for f, d in attempts:
            if d < 1:
                continue
            try:
                if timeline.AddMarker(f, _marker_color(m.color), m.name, f"{m.length_sec:.1f} s", d):
                    added = True
                    break
            except Exception:
                pass
        if not added:
            plan.warnings.append(f"Nu am putut pune markerul pentru {m.name}.")

    if plan.muted_tracks:                   # la sfârșit: pe o pistă oprită nu se mai pun / corectează clipuri
        _mute_tracks(timeline, plan, log)

    return {
        "timeline": name, "clips_placed": placed, "clips_planned": len(plan.items), "fps": tl_fps,
        "video_tracks": need_v, "audio_tracks": need_a,
        "moments": len(plan.moments), "total_seconds": plan.total_seconds,
        "video_clips": sum(1 for it in meta if it.kind == "video"),
        "audio_clips": sum(1 for it in meta if it.kind == "audio"),
        "notes": plan.notes,
        "sound_notes": plan.sound_notes,
        "warnings": plan.warnings,
    }


def _add_transition(ti, kind: str, frames: int, position: str = "start", aligns=("center", "right", "left")) -> bool:
    """Tranziție la începutul clipului: centrată pe tăietură (are nevoie de cadre în plus de ambele părți), altfel
    lipită de o parte. Măsurat în 21.2.1: fără cadre în plus (sau cu gol înainte) `AddTransition` întoarce None."""
    opt = ({"type": "Cross Dissolve", "category": "simple"} if kind == "video" else
           {"type": "Cross Fade +3 dB", "category": "audio"})
    for align in aligns:
        try:
            if ti.AddTransition({**opt, "position": position, "alignment": align, "duration": int(frames)}):
                return True
        except Exception:
            pass
    return False


def _mute_tracks(timeline, plan, log: Callable[[str], None] = lambda m: None) -> None:
    """v8.6.0: Mute (`SetTrackEnable`) pe pistele audio din `plan.muted_tracks`."""
    off, failed = 0, []
    for i, k in enumerate(plan.audio_tracks, start=1):
        if k not in plan.muted_tracks:
            continue
        try:
            ok = bool(timeline.SetTrackEnable("audio", i, False))
        except Exception:
            ok = False
        if ok:
            off += 1
        else:
            failed.append(k)
    if off:
        log(f"Piste audio puse pe Mute: {off} (cu sunet rămân „Muzica” și „Vorbe”).")
    if failed:
        plan.warnings.append(f"Resolve nu a pus pe Mute pistele: {', '.join(failed)}. Apasă M pe ele.")


def _set_gain(ti, db: float) -> bool:
    """Volumul unui clip audio în dB: `SetProperty("AudioVolume", dB)` (măsurat în Resolve 21.2.2; „Volume” nu există),
    verificat prin `GetProperty`. Fals dacă Resolve nu îl acceptă."""
    try:
        if ti.SetProperty("AudioVolume", float(db)):
            got = ti.GetProperty("AudioVolume")
            return got is None or abs(float(got) - db) < 0.6
    except Exception:
        pass
    return False


def apply_item_effects(timeline, placed: List[Tuple[object, "PlacedClip"]], log: Callable[[str], None] = lambda m: None,
                       check_cancel: Callable[[str], None] = lambda where: None) -> dict:
    """v8.1.0: pe clipurile deja puse în timeline: viteza (`SetSpeed`, fără ripple: lungimea pe timeline rămâne, se
    folosește mai puțin material), clipurile dezactivate (`SetClipEnabled(False)`, pista rămâne activă), tranzițiile
    video (Cross Dissolve) și crossfade-urile audio (Cross Fade +3 dB)."""
    out = {"fades": 0, "fades_failed": 0, "gain": 0, "gain_failed": 0, "speech_gain": 0, "speech_gain_failed": 0, "speed": 0, "speed_failed": 0, "disabled": 0, "transitions": 0, "transitions_failed": 0,
           "xfades": 0, "xfades_failed": 0, "warnings": []}
    for k, (ti, it) in enumerate(placed):
        if k % 40 == 0:
            check_cancel("la Slow-Mo și tranziții")
        if it.speed and abs(it.speed - 1.0) > 1e-6:
            try:
                ok = bool(ti.SetSpeed({"Percentage": round(it.speed * 100.0, 3), "RippleTimeline": False,
                                       **({"PitchCorrection": False} if it.kind == "audio" else {})}))
            except Exception:
                ok = False
            out["speed" if ok else "speed_failed"] += 1
        if it.kind == "audio" and it.gain_db:
            ok = _set_gain(ti, it.gain_db)
            out["gain" if ok else "gain_failed"] += 1
            if it.track_key != "Muzica":
                out["speech_gain" if ok else "speech_gain_failed"] += 1
        if not it.enabled:
            try:
                if ti.SetClipEnabled(False):
                    out["disabled"] += 1
            except Exception:
                pass
    for k, (ti, it) in enumerate(placed):             # tranzițiile după viteze: au nevoie de lungimile finale
        if it.kind == "video" and it.transition_frames:
            ok = _add_transition(ti, "video", it.transition_frames)
            out["transitions" if ok else "transitions_failed"] += 1
        elif it.kind == "audio" and it.xfade_frames:
            ok = _add_transition(ti, "audio", it.xfade_frames)
            out["xfades" if ok else "xfades_failed"] += 1
        if it.kind == "audio" and it.fade_out_frames:
            ok = _add_transition(ti, "audio", it.fade_out_frames, position="end", aligns=("left", "center", "right"))
            out["fades" if ok else "fades_failed"] += 1
    if out["speed"] or out["disabled"] or out["transitions"] or out["xfades"]:
        log(f"Slow-Mo: {out['speed']} clipuri; sunete dezactivate: {out['disabled']}; tranziții video: "
            f"{out['transitions']}; crossfade-uri audio: {out['xfades']}.")
    if out["fades"]:
        log(f"Fade-out pe finalul muzicii: {out['fades']}.")
    if out["fades_failed"]:
        out["warnings"].append("Resolve nu a pus fade-out-ul de la finalul muzicii: trage mânerul de fade al clipului.")
    if out["gain"]:
        log(f"Volum setat (AudioVolume): {out['gain'] - out['speech_gain']} segmente de muzică (ducking), "
            f"{out['speech_gain']} Speech-uri (egalizare).")
    if out["speech_gain_failed"]:
        out["warnings"].append(f"Resolve nu a acceptat volumul pe {out['speech_gain_failed']} Speech-uri: egalizează-le de mână.")
    if out["gain_failed"] > out["speech_gain_failed"]:
        out["warnings"].append(f"Resolve nu a acceptat volumul pe {out['gain_failed'] - out['speech_gain_failed']} segmente de muzică: coboară-le manual "
                               f"(segmentele sunt tăiate la Speech-uri, cu Cross Fade; vezi lista din plan).")
    if out["speed_failed"]:
        out["warnings"].append(f"Resolve nu a încetinit {out['speed_failed']} clipuri (Slow-Mo).")
    if out["transitions_failed"] or out["xfades_failed"]:
        out["warnings"].append(f"Tranziții nepuse (fără cadre în plus la tăietură): {out['transitions_failed']} video, "
                               f"{out['xfades_failed']} audio.")
    return out


def link_groups(items: List[PlacedClip], fps: float,
                span: Optional[Callable[[PlacedClip], Tuple[float, float]]] = None) -> List[List[PlacedClip]]:
    """Grupurile de legat (Link) în Resolve. Fiecare clip video primește:
    - sunetul camerei lui (același fișier, aceeași poziție);
    - sunetele cu aceeași `link_key` (bucățile tăiate cât clipul, la „Lipite”);
    - orice bucată de sunet extern care stă în întregime sub el (Highlights, Best Moment, sunet „cât clipul”). Dacă
      stă sub mai multe clipuri, merge la cel care începe odată cu ea, altfel la cel de pe pista video cea mai de jos.
    Sunetele întregi, care trec peste mai multe clipuri (timeline-ul Sincron), rămân libere.
    `span(it)` = (început, sfârșit) pe timeline, în secunde; implicit poziția din plan. Un sunet intră într-un singur
    grup; grupurile fără sunet nu se întorc."""
    tol = 1.0 / (fps or 25.0)
    span = span or (lambda it: (it.record_sec, it.record_sec + it.length_sec))
    videos = [it for it in items if it.kind == "video"]
    owner: Dict[int, PlacedClip] = {}
    for a in (it for it in items if it.kind == "audio"):
        a0, a1 = span(a)
        own = [v for v in videos if v.media.path == a.media.path and abs(span(v)[0] - a0) <= tol]
        keyed = [v for v in videos if a.link_key and v.link_key == a.link_key]
        inside = [v for v in videos if a.media.file_type == "Audio" and not a.tail and not v.tail
                  and span(v)[0] - tol <= a0 and a1 <= span(v)[1] + tol]
        pick = own or keyed or sorted(inside, key=lambda v: (abs(span(v)[0] - a0) > tol, v.track_index))
        if pick:
            owner[id(a)] = pick[0]
    groups = []
    for v in videos:
        group = [v] + [a for a in items if a.kind == "audio" and owner.get(id(a)) is v]
        if len(group) > 1:
            groups.append(group)
    return groups


def save_plan_json(plan: TimelinePlan, path: str):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(plan.to_dict(), fh, ensure_ascii=False, indent=2)
