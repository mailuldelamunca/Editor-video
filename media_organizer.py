"""
Media Organizer Core Engine (Varianta 07)
- Scanare, grupare pe momente, fișierul „Momente”, Drona.
- Fișierele rămân pe loc pe disc: nu se copiază, nu se mută și nu se fac hardlink-uri. În DaVinci Resolve doar se importă.
- `media_tags`: fiecare clip și fiecare sunet primește ca Keywords numele momentului (Smart Bin în Resolve) și culoarea lui;
  clipurile WOW și sunetele lor primesc în plus „00 MOMENTE WOW” și culoarea VERDE (Green).
"""

import os
import re
import sys
import json
import shutil
import subprocess
from datetime import datetime, timedelta, date, time
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Callable
import xml.etree.ElementTree as ET

from PIL import Image

_NO_CONSOLE_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

_resource_root = getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent))
_bundled_ffprobe = os.path.join(_resource_root, "bin", "ffprobe.exe")
_winget_ffprobe = r"C:\Users\gugum\AppData\Local\Microsoft\WinGet\Links\ffprobe.exe"
if os.path.isfile(_bundled_ffprobe):
    FFPROBE_BIN = _bundled_ffprobe
elif os.path.isfile(_winget_ffprobe):
    FFPROBE_BIN = _winget_ffprobe
else:
    FFPROBE_BIN = shutil.which("ffprobe") or "ffprobe"

DAVINCI_COLORS = {
    "Orange": "#f37021",
    "Apricot": "#f9a066",
    "Yellow": "#ffc83b",
    "Lime": "#a0d334",
    "Olive": "#6b8e23",
    "Green": "#2db84d",
    "Teal": "#00a896",
    "Navy": "#1a365d",
    "Blue": "#2b82d9",
    "Purple": "#7952b3",
    "Violet": "#a855f7",
    "Pink": "#e83e8c",
    "Tan": "#d2b48c",
    "Beige": "#c8b79b",
    "Brown": "#8b5a2b",
    "Chocolate": "#5c3818",
    "Gray": "#718096"
}

# Foldere în care camerele / Resolve țin fișiere derivate (proxy, miniaturi, cache). Nu sunt material real:
# Sony pune proxy-urile (…S03.MP4) în PRIVATE/M4ROOT/SUB, Resolve în „Proxy”, „CacheClip” etc.
PROXY_DIR_NAMES = {"sub", "proxy", "proxies", "proxy media", "cacheclip", "optimized media",
                   "optimizedmedia", "render cache", "thmbnl", "blackmagic proxy"}


# Materialul de dronă e recunoscut după numele folderului sursă (literele mari/mici și „ă” nu contează), nu după numele
# fișierelor. Rămâne împreună, într-un singur folder cu același nume, și nu se împarte pe momente.
DRONE_FOLDER_NAME = "Drona"
DRONE_COLOR = "Olive"


def drone_subdir_for(file_path: Path, scan_root: Path) -> Optional[str]:
    """None dacă fișierul nu e în folderul „Drona”; altfel subfolderul lui din „Drona” ("" = direct în ea)."""
    try:
        parts = Path(file_path).relative_to(scan_root).parts[:-1]
    except ValueError:
        return None
    for i, part in enumerate(parts):
        if part.strip().lower().replace("ă", "a") == DRONE_FOLDER_NAME.lower():
            return os.path.join(*parts[i + 1:]) if parts[i + 1:] else ""
    return None


def is_proxy_filename(filename: str) -> bool:
    stem = Path(filename).stem.lower()
    return stem.endswith("_proxy") or stem.endswith("-proxy") or filename.startswith("._")


# v8.0.0: Blue, Yellow și Pink sunt rezervate pentru scenariu (Început / Cuprins / Final), nu pentru momente
DEFAULT_COLOR_SEQUENCE = [
    "Orange", "Navy", "Purple", "Apricot", "Teal", "Lime", "Violet", "Brown", "Tan", "Beige", "Chocolate"
]

# v8.0.0 · scenariul impus de utilizator peste stelele AI (tab 03 sau Clip Color în DaVinci Resolve)
ROLE_START, ROLE_BODY, ROLE_END = "inceput", "cuprins", "final"
ROLE_COLORS = {ROLE_START: "Blue", ROLE_BODY: "Yellow", ROLE_END: "Pink"}   # Resolve nu are „Red”: Pink e cel mai apropiat
ROLE_BY_COLOR = {c: r for r, c in ROLE_COLORS.items()}
ROLE_TEXT = {"": "—", ROLE_START: "🔵 Început", ROLE_BODY: "🟡 Cuprins", ROLE_END: "🔴 Final"}

def natural_sort_key(s: str):
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', s)]

def extract_datetime_from_filename(filename: str) -> Optional[datetime]:
    m = re.search(r'(\d{4})[-_]?(\d{2})[-_]?(\d{2})[-_T ]+(\d{2})[-_.]?(\d{2})[-_.]?(\d{2})', filename)
    if m:
        try:
            y, mo, d, h, mi, s = map(int, m.groups())
            if 2000 <= y <= 2050 and 1 <= mo <= 12 and 1 <= d <= 31 and 0 <= h < 24 and 0 <= mi < 60 and 0 <= s < 60:
                return datetime(y, mo, d, h, mi, s)
        except:
            pass

    m = re.search(r'(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])([01]\d|2[0-3])([0-5]\d)([0-5]\d)', filename)
    if m:
        try:
            y, mo, d, h, mi, s = map(int, m.groups())
            return datetime(y, mo, d, h, mi, s)
        except:
            pass

    return None

class OperationCancelled(Exception):
    """Ridicată când utilizatorul apasă „Anulează” în timpul unei operații."""


# ---------------------------------------------------------------------------
# Fișierul „Momente”: ora + numele momentului, scris de utilizator în folderul cu media.
#   Exemple acceptate (o linie = un moment):
#     13:13 Pregatiri                      13.13 - Pregatiri       13-13 Pregatiri
#     2026:11:27:20:11:13 - Pregatiri Mireasa      (dată:oră:min:sec - nume)
#   Liniile care nu încep cu o oră (titlul, linii de „-----”, comentarii) sunt ignorate.
# ---------------------------------------------------------------------------
_MOMENT_LINE_RE = re.compile(
    r"""^\s*
        (?:(?P<y>\d{4})\s*[:./-]\s*(?P<mo>\d{1,2})\s*[:./-]\s*(?P<d>\d{1,2})\s*[:./\s-]\s*)?
        (?P<h>\d{1,2})\s*[:.hH-]\s*(?P<m>\d{2})
        (?:\s*[:.]\s*(?P<s>\d{2}))?(?!\d)
        \s*[-–—:;|]?\s*(?P<name>\S.*?)\s*$""",
    re.VERBOSE,
)


@dataclass
class MomentEntry:
    name: str            # numele din fișier, ca text liber
    time_str: str        # "HH:MM:SS"
    date_str: str = ""   # "AAAA-LL-ZZ" dacă linia o conține

    @property
    def folder_name(self) -> str:
        return re.sub(r"[^\w\-]+", "_", self.name, flags=re.UNICODE).strip("_") or "Moment"


def parse_moments_text(text: str) -> Tuple[List[MomentEntry], List[str]]:
    """Returnează (momente sortate după oră, linii ignorate care păreau momente dar au oră invalidă)."""
    entries: List[MomentEntry] = []
    bad: List[str] = []
    for raw in text.replace("\ufeff", "").splitlines():
        line = raw.strip()
        if not line or set(line) <= set("-=_* "):
            continue
        m = _MOMENT_LINE_RE.match(line)
        if not m:
            continue
        h, mi, sec = int(m.group("h")), int(m.group("m")), int(m.group("s") or 0)
        if h > 23 or mi > 59 or sec > 59:
            bad.append(line)
            continue
        name = m.group("name").strip(" -–—:;|\t")
        if not name:
            bad.append(line)
            continue
        date_str = ""
        if m.group("y"):
            date_str = f"{int(m.group('y')):04d}-{int(m.group('mo')):02d}-{int(m.group('d')):02d}"
        entries.append(MomentEntry(name, f"{h:02d}:{mi:02d}:{sec:02d}", date_str))
    entries.sort(key=lambda e: e.time_str)
    return entries, bad


def read_moments_file(path) -> Tuple[List[MomentEntry], List[str]]:
    data = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            return parse_moments_text(data.decode(enc))
        except UnicodeDecodeError:
            continue
    return [], []


def find_moments_file(folder: str) -> Optional[Path]:
    """Caută „Momente” (orice combinație de litere mari/mici, cu sau fără .txt, chiar și .txt.txt)
    în folderul media și în subfolderele lui directe. Acceptă și nume care încep cu „momente”."""
    root = Path(folder)
    if not root.is_dir():
        return None
    exact: List[Path] = []
    loose: List[Path] = []

    def scan(d: Path):
        try:
            for e in sorted(d.iterdir(), key=lambda p: p.name.lower()):
                if not e.is_file():
                    continue
                n = e.name.lower()
                if re.fullmatch(r"momente(\.txt)*", n):
                    exact.append(e)
                elif n.startswith("momente") and n.endswith(".txt"):
                    loose.append(e)
        except OSError:
            pass

    scan(root)
    if not exact and not loose:
        try:
            for sub in sorted(root.iterdir(), key=lambda p: p.name.lower()):
                if sub.is_dir():
                    scan(sub)
        except OSError:
            pass
    return (exact or loose or [None])[0]


@dataclass
class EventSlot:
    name: str                       # ex: "01_Pregatiri"
    start_time_str: str = ""        # "13:00"
    start_video: str = ""           # ex: "C0001"
    start_lavaliere: str = ""       # ex: "LAV001" sau "CAMERA-089"
    start_dj: str = ""              # ex: "DJ001" sau "TASCAM_001"
    start_ambiental: str = ""       # ex: "H2N_001" sau "ZOOM0001"
    color: str = "Orange"           # Culoare DaVinci Resolve

    def get_time_obj(self) -> Optional[time]:
        if not self.start_time_str or ":" not in self.start_time_str:
            return None
        parts = self.start_time_str.strip().split(":")
        h = int(parts[0])
        m = int(parts[1]) if len(parts) > 1 else 0
        s = int(parts[2]) if len(parts) > 2 else 0
        return time(h, m, s)

@dataclass
class MediaFile:
    path: str
    filename: str
    file_type: str                  # "Video", "Audio", "Foto"
    audio_category: str             # "Lavaliere", "Recorder_DJ", "Recorder_Ambiental", "Sunet_General"
    device_category: str            # "Camera_Video", "Camera_Foto", "Audio_Recorder"
    device_name: str                # ex: "Sony ILCE-7M4", "Sony FX6", "Deity PR-2"
    role_label: str                 # ex: "Cam A", "Lav Client", "Mix DJ"
    duration: float                 # secunde
    start_time: Optional[datetime]  # Data și ora
    end_time: Optional[datetime]    # start_time + duration
    timecode: Optional[str]         # SMPTE TC
    time_reference: Optional[int]   # BWF time reference samples
    sample_rate: Optional[int]
    bit_depth: Optional[int]
    channels: Optional[int]
    resolution: Optional[str]
    fps: Optional[float]
    davinci_color: str = "Orange"
    is_wow_moment: bool = False     # ⭐ Marker FX6 sau marcat ca Moment WOW!
    wow_reason: str = ""            # ex: "Marker FX6 (ShotMark1)"
    sidecars: List[str] = field(default_factory=list)
    source_unit: str = ""           # intrare fizică (ex. PRO 01, Client 02), păstrată după mutare
    is_drone: bool = False          # vine din folderul „Drona”: nu intră în momente, highlight-uri sau Best Moment
    clock_offset: Optional[float] = None   # secunde de adunat la ora fișierului ca să fie ora camerei (măsurat din sunet)
    drone_subdir: str = ""          # subfolderul din „Drona” (păstrat, ca două fișiere cu același nume să nu se suprapună)
    wow_stars: int = 0              # v7.6: 0 = fără; 1 ⭐ = prioritate în Highlights/Best Moment; 2 ⭐⭐ = la început; 3 ⭐⭐⭐ = la sfârșit
    wow_at: Optional[float] = None  # v7.6: secunda din clip a cadrului marcat (bucata pentru Highlights/Best Moment se ia în jurul ei)
    scene_role: str = ""            # v8.0.0: "" / "inceput" / "cuprins" / "final" — impus de om, are prioritate peste stele
    scene_role_fixed: bool = False  # v8.0.0: ales în tab 03 → culoarea din Resolve nu-l mai schimbă la butoanele 2 / 3
    utc_time: Optional[datetime] = None     # v8.7.0: ora din containerul video (UTC), pentru clipurile fără XML
    camera_inherited: bool = False          # v8.7.0: camera și fusul orar preluate de la clipurile vecine


def source_unit_for(path: Path) -> str:
    """Keep separate recorder inputs distinct even when their model metadata is identical."""
    parent = path.parent.name.strip().replace("_", " ")
    pro = re.match(r"(?i)^pro\s*0?(\d+)$", parent)
    client = re.match(r"(?i)^client[-_ ]?0?(\d+)_", path.name)
    if pro:
        return f"PRO {int(pro.group(1)):02d}"
    if client:
        return f"Client {int(client.group(1)):02d}"
    if parent.isdigit() and path.suffix.lower() in MediaScanner.AUDIO_EXTS:     # Lavaliere\\01, Lavaliere\\02: aparate diferite
        return f"{int(parent):02d}"
    return ""

@dataclass
class MomentCluster:
    index: int
    name: str                       # ex: "01_Pregatiri", "02_Cununie"
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    color: str = "Orange"           # DaVinci Resolve Clip Color
    files: List[MediaFile] = field(default_factory=list)
    is_drone: bool = False          # grupul „Drona” (mereu ultimul)
    timeline_mode: str = ""         # timeline separat: "" (fără), "sincronizat" sau "lipite"
    keep_whole: bool = False        # v7.7 „TOT”: intră întreg (clipuri netăiate, cu tot sunetul) în Highlights și Best Moment

    @property
    def duration_minutes(self) -> float:
        if self.start_time and self.end_time:
            return round((self.end_time - self.start_time).total_seconds() / 60.0, 1)
        return 0.0

    @property
    def video_count(self) -> int:
        return sum(1 for f in self.files if f.file_type == "Video")

    @property
    def audio_count(self) -> int:
        return sum(1 for f in self.files if f.file_type == "Audio")

    @property
    def photo_count(self) -> int:
        return sum(1 for f in self.files if f.file_type == "Foto")

    @property
    def wow_count(self) -> int:
        return sum(1 for f in self.files if f.is_wow_moment)

    @property
    def lavaliere_count(self) -> int:
        return sum(1 for f in self.files if f.file_type == "Audio" and f.audio_category == "Lavaliere")

    @property
    def dj_count(self) -> int:
        return sum(1 for f in self.files if f.file_type == "Audio" and f.audio_category == "Recorder_DJ")

    @property
    def ambiental_count(self) -> int:
        return sum(1 for f in self.files if f.file_type == "Audio" and f.audio_category == "Recorder_Ambiental")

    @property
    def devices(self) -> List[str]:
        return sorted(list(set(f"{f.device_name} ({f.role_label})" if f.role_label else f.device_name for f in self.files)))


class MediaScanner:
    VIDEO_EXTS = {".mp4", ".mov", ".mxf", ".braw", ".crm", ".avi", ".mkv"}
    AUDIO_EXTS = {".wav", ".mp3", ".aac", ".aif", ".aiff", ".flac"}
    PHOTO_EXTS = {".arw", ".cr3", ".cr2", ".nef", ".dng", ".raf", ".rw2", ".jpg", ".jpeg", ".heic", ".png", ".tif", ".tiff"}
    SIDECAR_EXTS = {".xml", ".thm", ".bim", ".smi"}

    def __init__(self, ffprobe_path: str = FFPROBE_BIN):
        self.ffprobe = ffprobe_path

    def probe(self, file_path: Path) -> Optional[dict]:
        cmd = [
            self.ffprobe,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(file_path)
        ]
        try:
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="ignore",
                creationflags=_NO_CONSOLE_WINDOW,
            )
            if res.returncode == 0:
                return json.loads(res.stdout)
        except Exception:
            pass
        return None

    def check_sony_xml_and_markers(self, file_path: Path) -> Tuple[Optional[dict], bool, str]:
        stem = file_path.stem
        candidates = [
            file_path.with_name(f"{stem}M01.XML"),
            file_path.with_name(f"{stem}M01.xml"),
            file_path.with_name(f"{stem}.xml"),
            file_path.with_name(f"{stem}.XML")
        ]
        
        sony_info = None
        has_marker = False
        marker_reason = ""

        for c in candidates:
            if c.exists():
                try:
                    tree = ET.parse(c)
                    root = tree.getroot()
                    device = root.find('.//{*}Device')
                    creation_date = root.find('.//{*}CreationDate')
                    ltc_change = root.find('.//{*}LtcChange')
                    
                    dev_str = ""
                    if device is not None:
                        mfg = device.attrib.get('manufacturer', '')
                        model = device.attrib.get('modelName', '')
                        dev_str = f"{mfg} {model}".strip()

                    c_date = creation_date.attrib.get('value', '') if creation_date is not None else ""
                    raw_tc = ltc_change.attrib.get('value', '') if ltc_change is not None else ""
                    
                    sony_info = {
                        "sidecar_path": str(c),
                        "device": dev_str,
                        "creation_date": c_date,
                        "raw_tc": raw_tc
                    }

                    # Căutare Markere FX6 în XML
                    for elem in root.iter():
                        tag_lower = elem.tag.lower()
                        if any(k in tag_lower for k in ["essencemark", "shotmark", "mark", "clipflag", "flag"]):
                            attr_vals = " ".join(str(v).lower() for v in elem.attrib.values())
                            elem_text = (elem.text or "").lower()
                            combined = f"{attr_vals} {elem_text}"
                            if any(w in combined for w in ["shotmark1", "shotmark2", "shotmark", "ok", "keep"]):
                                has_marker = True
                                marker_reason = f"Marker FX6 detectat ({elem.attrib.get('markType') or elem.attrib.get('value') or 'Shot Mark'})"
                                break

                    if not has_marker:
                        xml_raw_text = c.read_text(encoding="utf-8", errors="ignore")
                        if "shotMark1" in xml_raw_text or "shotMark2" in xml_raw_text or 'ClipFlag value="OK"' in xml_raw_text:
                            has_marker = True
                            marker_reason = "Marker FX6 detectat în XML"

                    return sony_info, has_marker, marker_reason
                except:
                    pass

        return sony_info, has_marker, marker_reason

    def detect_audio_category(self, file_path: Path, encoded_by: str) -> Tuple[str, str]:
        p_name = file_path.parent.name.strip().upper()
        if p_name.isdigit():                        # „Lavaliere\\01”: tipul aparatului e în numele folderului de deasupra
            p_name = f"{file_path.parent.parent.name.upper()} {p_name}"
        f_name = file_path.stem.upper()
        enc = encoded_by.upper()

        if any(k in f_name or k in p_name for k in ["DJ", "PULT", "MIX", "LINE", "CONSOLA", "TASCAM"]):
            return "Recorder_DJ", "Mix DJ Pult"

        if any(k in f_name or k in p_name for k in ["AMB", "AMBIENT", "ROOM", "SALA", "H2N", "ZOOM"]):
            return "Recorder_Ambiental", "Sunet Ambiental"

        if any(k in f_name or k in p_name for k in ["LAV", "CLIENT", "CAMERA", "MIRE", "MIREASA", "RODE", "DEITY", "WIRELESS", "PR-2", "PR2"]):
            role = "Lavaliera"
            if "CLIENT" in f_name or "CLIENT" in p_name:
                role = "Lav Client"
            elif "CAMERA" in f_name or "CAMERA" in p_name:
                role = "Lav Camera"
            elif "MIRE" in f_name:
                role = "Lav Mire"
            elif "MIREASA" in f_name:
                role = "Lav Mireasa"
            return "Lavaliere", role

        if "DEITY" in enc or "RODE" in enc or "DJI" in enc:
            return "Lavaliere", "Lavaliera Wireless"
        if "TASCAM" in enc or "SOUND DEVICES" in enc:
            return "Recorder_DJ", "Recorder Pult"
        if "ZOOM" in enc:
            return "Recorder_Ambiental", "Recorder Ambiental"

        return "Sunet_General", "Pista Audio"

    def parse_file(self, file_path: Path) -> Optional[MediaFile]:
        ext = file_path.suffix.lower()
        if ext in self.SIDECAR_EXTS:
            return None

        # FOTO
        if ext in self.PHOTO_EXTS:
            start_time = None
            device_name = "Camera Foto"
            resolution = None
            try:
                with Image.open(file_path) as img:
                    resolution = f"{img.width}x{img.height}"
                    exif = img.getexif()
                    if exif:
                        dt_str = exif.get(0x9003) or exif.get(0x0132)
                        if dt_str:
                            try:
                                start_time = datetime.strptime(str(dt_str).strip(), "%Y:%m:%d %H:%M:%S")
                            except:
                                pass
                        make = exif.get(0x010f, "")
                        model = exif.get(0x0110, "")
                        if make or model:
                            device_name = f"{make} {model}".strip()
            except:
                pass

            if not start_time:
                start_time = extract_datetime_from_filename(file_path.name)
            if not start_time:
                try:
                    start_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                except:
                    pass

            role_label = "RAW" if ext in {".arw", ".cr3", ".cr2", ".nef", ".dng", ".raf", ".rw2"} else "JPG/HEIC"
            return MediaFile(
                path=str(file_path),
                filename=file_path.name,
                file_type="Foto",
                audio_category="",
                device_category="Camera_Foto",
                device_name=device_name.replace(" ", "_"),
                role_label=role_label,
                duration=0.0,
                start_time=start_time,
                end_time=start_time,
                timecode=None,
                time_reference=None,
                sample_rate=None,
                bit_depth=None,
                channels=None,
                resolution=resolution,
                fps=None,
                davinci_color="Orange",
                is_wow_moment=False,
                wow_reason="",
                sidecars=[],
                source_unit=source_unit_for(file_path)
            )

        # VIDEO / AUDIO
        info = self.probe(file_path)
        if not info:
            start_time = extract_datetime_from_filename(file_path.name) or datetime.fromtimestamp(os.path.getmtime(file_path))
            ftype = "Video" if ext in self.VIDEO_EXTS else "Audio"
            aud_cat, role = self.detect_audio_category(file_path, "") if ftype == "Audio" else ("", "")
            return MediaFile(
                path=str(file_path),
                filename=file_path.name,
                file_type=ftype,
                audio_category=aud_cat,
                device_category="Camera" if ftype == "Video" else "Audio_Recorder",
                device_name="Dispozitiv_Media",
                role_label=role,
                duration=0.0,
                start_time=start_time,
                end_time=start_time,
                timecode=None,
                time_reference=None,
                sample_rate=None,
                bit_depth=None,
                channels=None,
                resolution=None,
                fps=None,
                davinci_color="Orange",
                is_wow_moment=False,
                wow_reason="",
                sidecars=[],
                source_unit=source_unit_for(file_path)
            )

        fmt = info.get("format", {})
        streams = info.get("streams", [])
        tags = fmt.get("tags", {})

        v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

        if not v_stream and not a_stream:
            return None

        file_type = "Video" if v_stream else "Audio"
        duration = float(fmt.get("duration", 0.0))
        
        v_tags = v_stream.get("tags", {}) if v_stream else {}
        a_tags = a_stream.get("tags", {}) if a_stream else {}

        timecode = None
        for s in streams:
            stags = s.get("tags", {})
            if "timecode" in stags:
                timecode = stags["timecode"]
                break
        if not timecode:
            timecode = tags.get("timecode")

        device_category = "Camera" if file_type == "Video" else "Audio_Recorder"
        device_name = ""
        role_label = ""
        audio_category = ""
        is_wow = False
        wow_reason = ""
        sidecars = []

        if file_type == "Video":
            sony_info, has_marker, m_reason = self.check_sony_xml_and_markers(file_path)
            if sony_info:
                if sony_info.get("device"):
                    device_name = sony_info["device"]
                if sony_info.get("sidecar_path"):
                    sidecars.append(sony_info["sidecar_path"])
            
            if has_marker:
                is_wow = True
                wow_reason = m_reason

            if not is_wow:
                for k, v in tags.items():
                    k_low = k.lower()
                    v_low = str(v).lower()
                    if "shotmark" in k_low or "shot_mark" in k_low or "shotmark" in v_low:
                        is_wow = True
                        wow_reason = f"Marker găsit în metadate ({k})"
                        break

            if not device_name:
                device_name = tags.get("com.apple.quicktime.model", "") or tags.get("model", "")
            if not device_name:
                device_name = "Camera Video"

        if file_type == "Audio":
            encoded_by = tags.get("encoded_by", "") or a_tags.get("encoded_by", "")
            device_name = encoded_by if encoded_by else "Audio Recorder"
            audio_category, role_label = self.detect_audio_category(file_path, encoded_by)

        utc_time = None
        if file_type == "Video":
            try:
                utc_time = datetime.fromisoformat(str(tags.get("creation_time") or v_tags.get("creation_time") or "")
                                                  .replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError:
                pass

        start_time = None
        if file_type == "Video" and 'sony_info' in locals() and sony_info and sony_info.get("creation_date"):
            try:
                start_time = datetime.fromisoformat(sony_info["creation_date"]).replace(tzinfo=None)
            except:
                pass

        if not start_time:
            c_str = tags.get("creation_time") or v_tags.get("creation_time") or a_tags.get("creation_time")
            if c_str:
                try:
                    if "T" in c_str:
                        start_time = datetime.fromisoformat(c_str.replace("Z", "+00:00")).replace(tzinfo=None)
                    elif ":" in c_str:
                        d_str = tags.get("date") or "2025-01-01"
                        start_time = datetime.strptime(f"{d_str} {c_str.strip()}", "%Y-%m-%d %H:%M:%S")
                except:
                    pass

        if not start_time:
            start_time = extract_datetime_from_filename(file_path.name)
        if not start_time:
            mtime = os.path.getmtime(file_path)
            start_time = datetime.fromtimestamp(mtime)

        end_time = start_time + timedelta(seconds=duration) if start_time else None

        sample_rate = int(a_stream.get("sample_rate")) if a_stream and a_stream.get("sample_rate") else None
        channels = int(a_stream.get("channels")) if a_stream and a_stream.get("channels") else None
        bits = a_stream.get("bits_per_sample") if a_stream else (v_stream.get("bits_per_raw_sample") if v_stream else None)
        resolution = f"{v_stream.get('width')}x{v_stream.get('height')}" if v_stream and v_stream.get('width') else None
        
        fps = None
        if v_stream:
            r_fr = v_stream.get("r_frame_rate", "")
            if "/" in r_fr:
                num, den = map(float, r_fr.split("/"))
                fps = round(num / den, 2) if den != 0 else None

        t_ref = None
        raw_tref = tags.get("time_reference") or a_tags.get("time_reference")
        if raw_tref:
            try:
                t_ref = int(raw_tref)
            except:
                pass

        davinci_col = "Green" if is_wow else "Orange"

        return MediaFile(
            path=str(file_path),
            filename=file_path.name,
            file_type=file_type,
            audio_category=audio_category,
            device_category=device_category,
            device_name=device_name.replace(" ", "_"),
            role_label=role_label,
            duration=round(duration, 2),
            start_time=start_time,
            end_time=end_time,
            timecode=timecode,
            time_reference=t_ref,
            sample_rate=sample_rate,
            bit_depth=bits,
            channels=channels,
            resolution=resolution,
            fps=fps,
            davinci_color=davinci_col,
            is_wow_moment=is_wow,
            wow_reason=wow_reason,
            wow_stars=1 if is_wow else 0,
            sidecars=sidecars,
            source_unit=source_unit_for(file_path),
            utc_time=utc_time
        )

    def scan_directory(self, folder_path: str, exclude_dirs: Optional[List[str]] = None,
                       cancelled: Optional[Callable[[], bool]] = None) -> List[MediaFile]:
        """
        Scanează recursiv folderul. Sar peste:
          - folderele de proxy / cache (vezi PROXY_DIR_NAMES), ca proxy-urile camerelor să nu fie tratate ca material;
          - folderele din `exclude_dirs` (ex. destinația organizată, ca hardlink-urile să nu apară a doua oară).
        Ce a fost ignorat rămâne în `self.skipped` (listă de căi), ca aplicația să poată anunța utilizatorul.
        """
        p = Path(folder_path)
        media_files = []
        all_exts = self.VIDEO_EXTS | self.AUDIO_EXTS | self.PHOTO_EXTS
        excluded = {os.path.normcase(os.path.abspath(d)) for d in (exclude_dirs or []) if d}
        self.skipped: List[str] = []

        for root, dirs, files in os.walk(p):
            if cancelled and cancelled():
                raise OperationCancelled()
            keep = []
            for d in dirs:
                full = os.path.join(root, d)
                if d.lower() in PROXY_DIR_NAMES or "proxy" in d.lower() or os.path.normcase(os.path.abspath(full)) in excluded:
                    self.skipped.append(full)
                else:
                    keep.append(d)
            dirs[:] = keep   # os.walk nu mai intră în folderele ignorate

            for f in files:
                if cancelled and cancelled():
                    raise OperationCancelled()
                ext = Path(f).suffix.lower()
                if ext in all_exts:
                    if is_proxy_filename(f):
                        self.skipped.append(os.path.join(root, f))
                        continue
                    mf = self.parse_file(Path(root) / f)
                    if mf:
                        sub = drone_subdir_for(Path(root) / f, p)
                        if sub is not None:
                            mf.is_drone, mf.drone_subdir, mf.davinci_color = True, sub, DRONE_COLOR
                        media_files.append(mf)

        self.inherited = inherit_camera(media_files)
        media_files.sort(key=lambda x: (x.start_time or datetime.min, natural_sort_key(x.filename)))
        return media_files



CLIP_NAME_RE = re.compile(r"^([A-Za-z_]+)(\d+)$")


def inherit_camera(files: List[MediaFile]) -> int:
    """v8.7.0: un clip Sony fără `…M01.XML` ar ajunge „Camera Video” (a doua cameră, cu ora în UTC) și ar strica
    sincronizarea pe toată ziua. Preia camera și fusul orar de la cel mai apropiat clip cu XML din același folder și
    aceeași serie de nume — numai dacă în seria aceea există o singură cameră. Întoarce câte clipuri a reparat."""
    donors: Dict[Tuple[str, str], List[Tuple[int, MediaFile]]] = {}
    orphans = []
    for f in files:
        m = CLIP_NAME_RE.match(Path(f.filename).stem) if f.file_type == "Video" else None
        if not m:
            continue
        key = (os.path.normcase(os.path.dirname(f.path)), m.group(1).upper())
        if f.sidecars and f.utc_time and f.start_time and f.device_name != "Camera_Video":
            donors.setdefault(key, []).append((int(m.group(2)), f))
        elif not f.sidecars and f.utc_time and f.device_name == "Camera_Video":
            orphans.append((key, int(m.group(2)), f))
    done = 0
    for key, number, f in orphans:
        near = donors.get(key)
        if not near or len({d.device_name for _n, d in near}) != 1:
            continue
        donor = min(near, key=lambda d: abs(d[0] - number))[1]
        if abs((f.utc_time - donor.utc_time).total_seconds()) > 24 * 3600:
            continue
        zone = timedelta(minutes=15 * round((donor.start_time - donor.utc_time).total_seconds() / 900))
        f.device_name, f.camera_inherited = donor.device_name, True
        f.start_time = f.utc_time + zone
        f.end_time = f.start_time + timedelta(seconds=f.duration)
        done += 1
    return done


class ClusteringEngine:
    # Un fișier din prima zi a aparatului, cu ora sub aceasta, e de după miezul nopții (recorder pornit abia atunci sau
    # fișier fără dată). De la ora 6 în sus e dimineața evenimentului (pregătirile), nu a doua zi.
    NIGHT_END_HOUR = 6

    @staticmethod
    def _with_drone(files: List[MediaFile], cluster_fn: Callable[[List[MediaFile]], List[MomentCluster]]) -> List[MomentCluster]:
        """Grupează materialul obișnuit cu `cluster_fn`, apoi adaugă la sfârșit un singur grup „Drona”.
        Drona nu participă la grupare: ceasul ei nu e sincronizat cu al camerelor."""
        drone = [f for f in files if f.is_drone]
        if not drone:
            return cluster_fn(files)
        rest = [f for f in files if not f.is_drone]
        clusters = cluster_fn(rest) if rest else []
        drone.sort(key=lambda f: (natural_sort_key(f.drone_subdir), natural_sort_key(f.filename)))
        for f in drone:
            if not f.is_wow_moment:
                f.davinci_color = DRONE_COLOR
        clusters.append(MomentCluster(
            index=len(clusters) + 1,
            name=DRONE_FOLDER_NAME,
            start_time=min((f.start_time for f in drone if f.start_time), default=None),
            end_time=max((f.end_time for f in drone if f.end_time), default=None),
            color=DRONE_COLOR,
            files=drone,
            is_drone=True,
        ))
        return clusters

    @staticmethod
    def _normalize_working_time(files: List[MediaFile], sync_time_of_day: bool = True) -> List[Tuple[Optional[datetime], Optional[datetime], MediaFile]]:
        if not files:
            return []
        ref_date = date(2025, 1, 1)
        device_min_dates = {}
        for f in files:
            if f.start_time:
                dev_key = (f.device_name or "unknown", getattr(f, "source_unit", "") or "")
                f_date = f.start_time.date()
                if dev_key not in device_min_dates or f_date < device_min_dates[dev_key]:
                    device_min_dates[dev_key] = f_date

        has_evening = any(f.start_time and f.start_time.hour >= 14 for f in files)

        working = []
        for f in files:
            t_start = f.start_time
            t_end = f.end_time or f.start_time
            if sync_time_of_day and t_start:
                dev_key = (f.device_name or "unknown", getattr(f, "source_unit", "") or "")
                min_date = device_min_dates.get(dev_key)
                if min_date:
                    days = (t_start.date() - min_date).days
                    if days == 0 and has_evening and t_start.hour < ClusteringEngine.NIGHT_END_HOUR:
                        days = 1
                elif has_evening and t_start.hour < ClusteringEngine.NIGHT_END_HOUR:
                    days = 1
                else:
                    days = 0
                norm_start = datetime.combine(ref_date + timedelta(days=days), t_start.time())
                norm_end = norm_start + timedelta(seconds=f.duration)
            else:
                norm_start = t_start
                norm_end = t_end
            working.append((norm_start, norm_end, f))
        return working

    @staticmethod
    def cluster_by_time_gap(
        files: List[MediaFile],
        gap_threshold_minutes: float = 15.0,
        sync_time_of_day: bool = True
    ) -> List[MomentCluster]:
        if any(f.is_drone for f in files):
            return ClusteringEngine._with_drone(
                files, lambda rest: ClusteringEngine.cluster_by_time_gap(rest, gap_threshold_minutes, sync_time_of_day))
        if not files:
            return []

        working_files = ClusteringEngine._normalize_working_time(files, sync_time_of_day)
        working_files.sort(key=lambda item: (item[0] or datetime.min, natural_sort_key(item[2].filename)))

        clusters: List[MomentCluster] = []
        current_cluster_files: List[MediaFile] = [working_files[0][2]]
        c_start = working_files[0][0]
        c_end = working_files[0][1]

        for w_start, w_end, orig_f in working_files[1:]:
            if w_start and c_end:
                gap_seconds = (w_start - c_end).total_seconds()
                gap_minutes = gap_seconds / 60.0
            else:
                gap_minutes = 0.0

            if gap_minutes > gap_threshold_minutes:
                idx = len(clusters) + 1
                color = DEFAULT_COLOR_SEQUENCE[(idx - 1) % len(DEFAULT_COLOR_SEQUENCE)]
                time_str = c_start.strftime('%H-%M') if c_start else f"Grup_{idx}"
                c_name = f"{idx:02d}_Moment_{time_str}"
                clusters.append(MomentCluster(
                    index=idx,
                    name=c_name,
                    start_time=c_start,
                    end_time=c_end,
                    color=color,
                    files=current_cluster_files
                ))
                current_cluster_files = [orig_f]
                c_start = w_start
                c_end = w_end
            else:
                current_cluster_files.append(orig_f)
                if w_end and c_end and w_end > c_end:
                    c_end = w_end

        if current_cluster_files:
            idx = len(clusters) + 1
            color = DEFAULT_COLOR_SEQUENCE[(idx - 1) % len(DEFAULT_COLOR_SEQUENCE)]
            time_str = c_start.strftime('%H-%M') if c_start else f"Grup_{idx}"
            c_name = f"{idx:02d}_Moment_{time_str}"
            clusters.append(MomentCluster(
                index=idx,
                name=c_name,
                start_time=c_start,
                end_time=c_end,
                color=color,
                files=current_cluster_files
            ))

        for cl in clusters:
            for f in cl.files:
                if not f.is_wow_moment:
                    f.davinci_color = cl.color

        return clusters

    @staticmethod
    def cluster_by_schedule(
        files: List[MediaFile],
        schedule_slots: List[EventSlot],
        sync_time_of_day: bool = True
    ) -> List[MomentCluster]:
        if any(f.is_drone for f in files):
            return ClusteringEngine._with_drone(
                files, lambda rest: ClusteringEngine.cluster_by_schedule(rest, schedule_slots, sync_time_of_day))
        if not files or not schedule_slots:
            return []

        has_time_slots = any(s.get_time_obj() is not None for s in schedule_slots)

        if has_time_slots:
            ref_date = date(2025, 1, 1)
            valid_slots = [s for s in schedule_slots if s.get_time_obj() is not None]
            valid_slots.sort(key=lambda s: s.get_time_obj())

            slot_intervals = []
            for i, slot in enumerate(valid_slots):
                st_dt = datetime.combine(ref_date, slot.get_time_obj())
                if i + 1 < len(valid_slots):
                    end_dt = datetime.combine(ref_date, valid_slots[i + 1].get_time_obj())
                else:
                    end_dt = datetime.combine(ref_date, time(23, 59, 59))
                slot_intervals.append({
                    "slot": slot,
                    "start_dt": st_dt,
                    "end_dt": end_dt,
                    "files": []
                })

            working_files = ClusteringEngine._normalize_working_time(files, sync_time_of_day)
            for file_time, _, f in working_files:
                if not file_time:
                    slot_intervals[0]["files"].append(f)
                    if not f.is_wow_moment:
                        f.davinci_color = slot_intervals[0]["slot"].color
                    continue

                matched = False
                for inter in slot_intervals:
                    if inter["start_dt"] <= file_time < inter["end_dt"]:
                        inter["files"].append(f)
                        if not f.is_wow_moment:
                            f.davinci_color = inter["slot"].color
                        matched = True
                        break
                
                if not matched:
                    if file_time < slot_intervals[0]["start_dt"]:
                        slot_intervals[0]["files"].append(f)
                        if not f.is_wow_moment:
                            f.davinci_color = slot_intervals[0]["slot"].color
                    else:
                        slot_intervals[-1]["files"].append(f)
                        if not f.is_wow_moment:
                            f.davinci_color = slot_intervals[-1]["slot"].color

            clusters: List[MomentCluster] = []
            idx = 1
            for inter in slot_intervals:
                s = inter["slot"]
                flist = inter["files"]
                if not flist:
                    continue

                flist.sort(key=lambda x: (x.start_time or datetime.min, natural_sort_key(x.filename)))
                c_start = flist[0].start_time
                c_end = max((f.end_time for f in flist if f.end_time), default=flist[-1].end_time or flist[-1].start_time)

                clusters.append(MomentCluster(
                    index=idx,
                    name=s.name,
                    start_time=c_start,
                    end_time=c_end,
                    color=s.color,
                    files=flist
                ))
                idx += 1

            return clusters

        return ClusteringEngine.cluster_by_multi_source_filenames(files, schedule_slots)

    @staticmethod
    def cluster_by_multi_source_filenames(
        files: List[MediaFile],
        schedule_slots: List[EventSlot]
    ) -> List[MomentCluster]:
        slot_buckets = [{"slot": s, "files": []} for s in schedule_slots]

        video_files = [f for f in files if f.file_type in {"Video", "Foto"}]
        lav_files = [f for f in files if f.file_type == "Audio" and f.audio_category == "Lavaliere"]
        dj_files = [f for f in files if f.file_type == "Audio" and f.audio_category == "Recorder_DJ"]
        amb_files = [f for f in files if f.file_type == "Audio" and f.audio_category == "Recorder_Ambiental"]
        other_audio = [f for f in files if f.file_type == "Audio" and f not in lav_files and f not in dj_files and f not in amb_files]

        def assign_subset(subset, attr_name):
            if not subset:
                return
            sorted_sub = sorted(subset, key=lambda f: natural_sort_key(f.filename))
            active_slots = [(i, getattr(s, attr_name).strip()) for i, s in enumerate(schedule_slots) if getattr(s, attr_name).strip()]
            
            if not active_slots:
                for f in sorted_sub:
                    slot_buckets[0]["files"].append(f)
                    if not f.is_wow_moment:
                        f.davinci_color = slot_buckets[0]["slot"].color
                return

            active_slots.sort(key=lambda x: natural_sort_key(x[1]))

            for f in sorted_sub:
                target_idx = active_slots[0][0]
                for s_idx, cue in active_slots:
                    if natural_sort_key(f.filename) >= natural_sort_key(cue):
                        target_idx = s_idx
                    else:
                        break
                slot_buckets[target_idx]["files"].append(f)
                if not f.is_wow_moment:
                    f.davinci_color = slot_buckets[target_idx]["slot"].color

        assign_subset(video_files, "start_video")
        assign_subset(lav_files, "start_lavaliere")
        assign_subset(dj_files, "start_dj")
        assign_subset(amb_files, "start_ambiental")
        assign_subset(other_audio, "start_lavaliere")

        clusters: List[MomentCluster] = []
        idx = 1
        for sb in slot_buckets:
            flist = sb["files"]
            if not flist:
                continue
            clusters.append(MomentCluster(
                index=idx,
                name=sb["slot"].name,
                start_time=flist[0].start_time,
                end_time=flist[-1].end_time or flist[-1].start_time,
                color=sb["slot"].color,
                files=flist
            ))
            idx += 1

        return clusters


def stars_of(f) -> int:
    """Nivelul de stele al unui clip (fișierele vechi, fără câmp, au ⭐ dacă sunt WOW)."""
    s = getattr(f, "wow_stars", None)
    if s is None:
        return 1 if getattr(f, "is_wow_moment", False) else 0
    return int(s)


def set_wow_stars(f, stars: int, at: Optional[float] = None, reason: str = "Marcat manual de utilizator") -> None:
    """⭐/⭐⭐/⭐⭐⭐ = clip WOW (verde, „00 MOMENTE WOW”, ca Shot Mark-ul FX6); 0 = fără WOW."""
    stars = max(0, min(3, int(stars)))
    f.wow_stars = stars
    f.wow_at = at if stars else None
    f.is_wow_moment = stars > 0
    if stars:
        f.davinci_color = "Green"
        if not f.wow_reason or f.wow_reason.startswith("Marcat"):
            f.wow_reason = reason
    else:
        f.wow_reason = ""
        if f.davinci_color == "Green":
            f.davinci_color = "Orange"


STAR_TEXT = {0: "", 1: "⭐", 2: "⭐⭐", 3: "⭐⭐⭐"}

WOW_KEYWORD = "00 MOMENTE WOW"      # keyword-ul (și Smart Bin-ul) clipurilor WOW și al sunetelor înregistrate odată cu ele
TIMELINE_NONE, TIMELINE_SYNC, TIMELINE_PACKED = "", "sincronizat", "lipite"   # timeline separat pe moment


def _recorded_together(video: MediaFile, sound: MediaFile) -> bool:
    """Sunetul s-a înregistrat (măcar o parte) în timp ce se filma clipul. Cu ceasul aparatului măsurat din sunet contează
    ora corectată, nu data și ora greșite ale recorderului."""
    if not (video.start_time and video.end_time and sound.start_time and sound.end_time):
        return False
    if sound.clock_offset is not None:
        gap = (sound.start_time - video.start_time).total_seconds() + sound.clock_offset
        gap = (gap + 43200.0) % 86400.0 - 43200.0
        return gap < video.duration and gap + sound.duration > 0
    return not (sound.end_time < video.start_time or sound.start_time > video.end_time)


def wow_sound_paths(clusters: List[MomentCluster]) -> set:
    """Sunetele înregistrate în timpul unui clip WOW (aceeași regulă ca folderul 00_MOMENTE_WOW din versiunile vechi)."""
    files = [f for c in clusters for f in c.files]
    wow = [f for f in files if f.is_wow_moment and f.file_type == "Video"]
    return {a.path for a in files if a.file_type == "Audio" and any(_recorded_together(w, a) for w in wow)}


def base_color(f: "MediaFile", cluster: "MomentCluster") -> str:
    """Culoarea pe care o pune programul fără scenariu: Green la clipurile WOW, altfel culoarea momentului."""
    return "Green" if (f.is_wow_moment and f.file_type == "Video") else cluster.color


def role_color(f: "MediaFile") -> str:
    """v8.0.0: culoarea scenariului (Blue / Yellow / Pink) sau "" dacă clipul nu are rol."""
    return ROLE_COLORS.get(getattr(f, "scene_role", ""), "") if f.file_type == "Video" else ""


def set_scene_role(f: "MediaFile", role: str) -> None:
    f.scene_role = role if role in ROLE_COLORS else ""


def role_from_resolve_color(current: str, base: str, known: str = "") -> str:
    """Rolul citit din Clip Color-ul din Resolve. O culoare de scenariu contează doar dacă e alta decât cea pusă de program
    (altfel e culoarea momentului). O altă culoare = rolul a fost scos în Resolve."""
    if current in ROLE_BY_COLOR and (current != base or known == ROLE_BY_COLOR[current]):
        return ROLE_BY_COLOR[current]
    return ""


def media_tags(clusters: List[MomentCluster]) -> Dict[str, Tuple[List[str], str]]:
    """
    Ce primește fiecare fișier în Media Pool: {cale: (keywords, Clip Color)}. Keyword = numele momentului (din el Resolve face
    Smart Bin-ul momentului, cu video și sunete); clipurile WOW și sunetele înregistrate odată cu ele primesc în plus
    „00 MOMENTE WOW”, deci apar în ambele Smart Bins, fără dubluri. Culoarea = culoarea momentului (Green pentru clipurile WOW).
    Fotografiile nu se importă.
    """
    wow_sounds = wow_sound_paths(clusters)
    tags: Dict[str, Tuple[List[str], str]] = {}
    for c in clusters:
        for f in c.files:
            if f.file_type not in ("Video", "Audio"):
                continue
            words, color = tags.get(f.path, ([], role_color(f) or base_color(f, c)))
            for w in [c.name] + ([WOW_KEYWORD] if (f.is_wow_moment and f.file_type == "Video") or f.path in wow_sounds else []):
                if w not in words:
                    words.append(w)
            tags[f.path] = (words, color)
    return tags
