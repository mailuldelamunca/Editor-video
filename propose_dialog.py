"""Fereastra „🧭 Propune momente”: blocurile găsite după pauzele de filmare, cu cadre, nume editabile și (opțional)
numele date de Claude din imagini. La „Pune în tabel” momentele ajung în tabelul din tab-ul 01."""
from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes
from typing import List, Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal, QStringListModel
from PyQt6.QtGui import QPixmap, QCursor
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDoubleSpinBox, QComboBox, QTableWidget, QHeaderView,
    QWidget, QLineEdit, QCheckBox, QCompleter, QMessageBox, QProgressBar, QTableWidgetItem, QMenu, QScrollArea, QToolButton
)

import moment_detect as md
from media_organizer import stars_of, STAR_TEXT

STAR_HELP = ("Click pe stea: ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆. Orice stea = WOW (ca Shot Mark-ul FX6: verde în Resolve, în "
             "„00 MOMENTE WOW”, cu sunetele lui). În Highlights și Best Moment: ⭐ = intră cu prioritate, ⭐⭐ = la începutul "
             "timeline-ului, ⭐⭐⭐ = la sfârșitul lui. Bucata se ia în jurul cadrului pe care ai pus steaua.")


# ---------------------------------------------------------------- cheia API, criptată pentru utilizatorul Windows (DPAPI)
class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, protect: bool) -> Optional[bytes]:
    try:
        crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    except AttributeError:                       # nu e Windows
        return None
    buf = ctypes.create_string_buffer(data, len(data))
    src, dst = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), _Blob()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(dst)):
        return None
    try:
        return ctypes.string_at(dst.pbData, dst.cbData)
    finally:
        kernel32.LocalFree(dst.pbData)


def key_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "OrganizareMedia", "Varianta07", "cheie_anthropic.bin")


def load_key() -> str:
    try:
        with open(key_path(), "rb") as fh:
            raw = _dpapi(base64.b64decode(fh.read()), protect=False)
        return raw.decode("utf-8") if raw else ""
    except (OSError, ValueError):
        return ""


def save_key(key: str) -> bool:
    enc = _dpapi(key.encode("utf-8"), protect=True)
    if not enc:
        return False
    try:
        os.makedirs(os.path.dirname(key_path()), exist_ok=True)
        with open(key_path(), "wb") as fh:
            fh.write(base64.b64encode(enc))
        return True
    except OSError:
        return False


def forget_key():
    try:
        os.remove(key_path())
    except OSError:
        pass


# ---------------------------------------------------------------- thread-uri
class FramesThread(QThread):
    one = pyqtSignal(int)            # indexul blocului gata
    done = pyqtSignal()

    def __init__(self, blocks, ffmpeg):
        super().__init__()
        self.blocks, self.ffmpeg, self._stop = blocks, ffmpeg, False

    def cancel(self):
        self._stop = True

    def run(self):
        for i, b in enumerate(self.blocks):
            if self._stop:
                break
            md.extract_frames(b, self.ffmpeg, cancelled=lambda: self._stop)
            self.one.emit(i)
        self.done.emit()


class NamingThread(QThread):
    finished_ok = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, blocks, event, api_key):
        super().__init__()
        self.blocks, self.event, self.api_key = blocks, event, api_key

    def run(self):
        try:
            md.name_blocks_with_claude(self.blocks, self.event, api_key=self.api_key or None)
            self.finished_ok.emit()
        except md.NamingError as e:
            self.failed.emit(str(e))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")


# ---------------------------------------------------------------- fereastra
THUMB_W, THUMB_H = 136, 77


class FrameThumb(QWidget):
    """Un cadru cu ora lui dedesubt. Click: meniu (moment nou de la acest clip / mărește). Dublu-click: mărește."""
    split_requested = pyqtSignal(str)          # calea clipului de la care începe momentul nou
    zoom_requested = pyqtSignal(object)        # md.Frame
    wow_toggled = pyqtSignal(object)           # v7.6: cadrul (md.Frame) pe care s-a dat click pe stea

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        self.img = QLabel("…")
        self.img.setFixedSize(THUMB_W, THUMB_H)
        self.img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img.setStyleSheet("background: #E4E4E7; border-radius: 4px; color: #71717A;")
        self.clock = QLabel("")
        self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock.setStyleSheet("color: #27272A; font-size: 11px; font-weight: 600;")
        lay.addWidget(self.img)
        lay.addWidget(self.clock)
        self.star = QToolButton(self.img)          # ☆/⭐/⭐⭐/⭐⭐⭐, în colțul din dreapta-sus al cadrului
        self.star.setCursor(Qt.CursorShape.PointingHandCursor)
        self.star.clicked.connect(lambda: self.frame and self.wow_toggled.emit(self.frame))
        self.star.setVisible(False)
        self.frame = None
        self.first_clip = False
        self.set_wow(0)

    def set_wow(self, stars: int, here: bool = False):
        """`here` = steaua a fost pusă chiar pe acest cadru (bucata pentru Highlights se ia de aici)."""
        self.wow = stars
        self.star.setText(STAR_TEXT[stars] or "☆")
        w = 26 if stars <= 1 else 14 + 16 * stars
        self.star.setFixedSize(w, 24)
        self.star.move(THUMB_W - w - 2, 2)
        self.star.setStyleSheet(
            "QToolButton { border: none; border-radius: 4px; font-size: 13px; "
            + ("background: rgba(250, 204, 21, 0.92); color: #713F12; }" if stars
               else "background: rgba(0, 0, 0, 0.45); color: white; }"))
        self.star.setToolTip(STAR_HELP)
        border = (" border: 3px solid #FACC15;" if here else " border: 2px dashed #FACC15;") if stars else ""
        self.img.setStyleSheet("background: #E4E4E7; border-radius: 4px; color: #71717A;" + border)

    def set_frame(self, fr, first_clip: bool, wow: int = 0, here: bool = False):
        self.frame, self.first_clip = fr, first_clip
        self.star.setVisible(True)
        self.set_wow(wow, here)
        pm = QPixmap(fr.path)
        if not pm.isNull():
            self.img.setPixmap(pm.scaled(self.img.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                         Qt.TransformationMode.SmoothTransformation))
        self.clock.setText(f"🕒 {fr.time:%H:%M:%S}")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{fr.file.filename}\nclipul începe la {fr.clip_start:%H:%M:%S}\n"
                        "Click: moment nou de aici / mărește")

    def mousePressEvent(self, ev):
        if not self.frame or ev.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            return
        menu = QMenu(self)
        split = menu.addAction(f"✂ Începe un moment nou de la acest clip ({self.frame.clip_start:%H:%M:%S})")
        split.setEnabled(not self.first_clip)
        if self.first_clip:
            split.setText("✂ Momentul începe deja cu acest clip")
        zoom = menu.addAction("🔍 Mărește cadrul")
        chosen = menu.exec(QCursor.pos())
        if chosen is split and not self.first_clip:
            self.split_requested.emit(self.frame.file.path)
        elif chosen is zoom:
            self.zoom_requested.emit(self.frame)

    def mouseDoubleClickEvent(self, ev):
        if self.frame:
            self.zoom_requested.emit(self.frame)


class ProposeDialog(QDialog):
    COLS = ["Folosește\n/ TOT", "Cadre (7, cu ora) — click pe un cadru: moment nou de aici", "Ora", "Clipuri",
            "Nume moment (editabil)", "Ce se vede (AI)"]

    def __init__(self, parent, files, ffmpeg: str, event: str = "nunta", whole_names=()):
        super().__init__(parent)
        self.setWindowTitle("🧭 Propune momente")
        self.resize(1640, 900)
        self.split_paths = set()                 # clipuri de la care utilizatorul a început un moment nou (✂)
        self.chosen = set()                      # v7.52: primul clip al rândurilor bifate (rămân la Recalculează)
        self.memo = {}                           # primul clip → (nume, descriere AI), păstrate la Recalculează
        self.whole = set()                       # v7.7: primul clip al rândurilor „TOT” (rămân la Recalculează)
        self.whole_names = {md.clean_name(n) for n in whole_names if n}   # momentele TOT deja alese (tab 02), după nume
        # v7.6: stele pe clip: cale → (stele 0-3, secunda cadrului marcat). Shot Mark FX6 = ⭐ de la început.
        self.wow = {f.path: (stars_of(f), getattr(f, "wow_at", None)) for f in files}
        self.wow_start = dict(self.wow)
        self.files, self.ffmpeg = files, ffmpeg
        self.blocks: List[md.Block] = []
        self.frames_thread: Optional[FramesThread] = None
        self.naming_thread: Optional[NamingThread] = None
        self.result_rows = []                    # [(nume, ora, TOT), ...] după „Pune în tabel”

        lay = QVBoxLayout(self)
        intro = QLabel(
            "Programul împarte filmarea în momente acolo unde <b>toate camerele au fost oprite</b> mai mult decât pauza aleasă. "
            "<b>Bifează rândurile unde începe un moment</b> (toate vin debifate; „☑ Selectează tot” le bifează pe toate). "
            "Un rând nebifat se lipește de momentul bifat dinaintea lui; primul rând e oricum începutul zilei. "
            "Bifele și numele rămân când schimbi pauza și apeși „Recalculează”. "
            "<b>TOT</b> = momentul intră întreg (toate clipurile netăiate, cu tot sunetul) în Highlights și Best Moment. "
            "Scrie numele uitându-te la cadre (sau apasă <b>🤖 Numește cu AI</b>). <b>☆ pe un cadru</b>: click → ⭐ (WOW, prioritate în Highlights / "
            "Best Moment) → ⭐⭐ (la începutul lor) → ⭐⭐⭐ (la sfârșit) → ☆. <b>Un moment nu a fost simțit?</b> Fiecare moment are 7 cadre cu "
            "ora lor: dă click pe cadrul unde începe momentul nou și alege <b>✂ Începe un moment nou</b>. "
            "La final apasă <b>✔ Pune în tabelul de momente</b>.")
        intro.setWordWrap(True)
        intro.setStyleSheet("background-color: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 8px; padding: 8px;")
        lay.addWidget(intro)

        top = QHBoxLayout()
        top.addWidget(QLabel("Pauză minimă între momente:"))
        self.gap_spin = QDoubleSpinBox()
        self.gap_spin.setRange(1, 120)
        self.gap_spin.setValue(15)
        self.gap_spin.setSuffix(" min")
        self.gap_spin.setDecimals(0)
        self.gap_spin.setToolTip("Mai mică = mai multe momente, mai scurte (minim 1 min). Mai mare = mai puține, mai lungi.")
        top.addWidget(self.gap_spin)
        recalc = QPushButton("↻ Recalculează")
        recalc.clicked.connect(self.recompute)
        top.addWidget(recalc)
        self.all_btn = QPushButton("☑ Selectează tot")
        self.all_btn.setToolTip("Bifează (sau debifează) toate rândurile.")
        self.all_btn.clicked.connect(self.toggle_all)
        top.addWidget(self.all_btn)
        self.unsplit_btn = QPushButton("⟲ Anulează împărțirile mele")
        self.unsplit_btn.setToolTip("Șterge momentele începute de tine prin click pe cadre.")
        self.unsplit_btn.clicked.connect(self.clear_splits)
        self.unsplit_btn.setVisible(False)
        top.addWidget(self.unsplit_btn)
        top.addSpacing(20)
        top.addWidget(QLabel("Eveniment:"))
        self.event_combo = QComboBox()
        self.event_combo.addItem("💒 Nuntă", "nunta")
        self.event_combo.addItem("👶 Botez", "botez")
        self.event_combo.setCurrentIndex(1 if event == "botez" else 0)
        self.event_combo.currentIndexChanged.connect(self._update_completer)
        top.addWidget(self.event_combo)
        top.addStretch()
        self.count_label = QLabel("")
        top.addWidget(self.count_label)
        lay.addLayout(top)

        self.progress = QProgressBar()
        self.progress.setFixedHeight(14)
        self.progress.setTextVisible(False)
        lay.addWidget(self.progress)

        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.verticalHeader().setDefaultSectionSize(THUMB_H + 30)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 118)                # bifa „Folosește” + căsuța „TOT” încap întregi
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, md.FRAMES_PER_BLOCK * (THUMB_W + 4) + 12)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 220)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.table, 1)

        ai_box = QHBoxLayout()
        ai_note = QLabel(
            "🤖 <b>Numește cu AI</b> trimite la Anthropic (Claude) câte 3 cadre mici din fiecare moment (început, mijloc, sfârșit), ca să le pună nume. "
            "Pozele conțin oamenii de la eveniment. Costul e de câțiva cenți pe eveniment. Nimic nu pleacă fără să apeși butonul.")
        ai_note.setWordWrap(True)
        ai_note.setStyleSheet("color: #3F3F46;")
        ai_box.addWidget(ai_note, 1)
        lay.addLayout(ai_box)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Cheie API Anthropic:"))
        self.key_edit = QLineEdit(load_key())
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("sk-ant-...  (gol = folosește ANTHROPIC_API_KEY sau „ant auth login”)")
        key_row.addWidget(self.key_edit, 1)
        self.remember_key = QCheckBox("Ține minte cheia (criptată, doar pentru utilizatorul Windows)")
        self.remember_key.setChecked(bool(self.key_edit.text()))
        key_row.addWidget(self.remember_key)
        self.ai_btn = QPushButton("🤖 Numește cu AI")
        self.ai_btn.clicked.connect(self.name_with_ai)
        key_row.addWidget(self.ai_btn)
        lay.addLayout(key_row)

        bottom = QHBoxLayout()
        self.status = QLabel("")
        bottom.addWidget(self.status, 1)
        ok = QPushButton("✔ Pune în tabelul de momente")
        ok.setObjectName("primaryBtn")
        ok.clicked.connect(self.apply)
        cancel = QPushButton("Anulează")
        cancel.clicked.connect(self.reject)
        bottom.addWidget(ok)
        bottom.addWidget(cancel)
        lay.addLayout(bottom)

        self.completer_model = QStringListModel()
        self._update_completer()
        self.recompute()

    # ------------------------------------------------------------------
    def event_kind(self) -> str:
        return self.event_combo.currentData() or "nunta"

    def _update_completer(self):
        self.completer_model.setStringList(md.TYPICAL_NAMES.get(self.event_kind(), []))

    def _stop_frames(self):
        if self.frames_thread:
            try:                                  # semnalele rămase de la rularea veche nu mai ajung la tabelul nou
                self.frames_thread.one.disconnect()
                self.frames_thread.done.disconnect()
            except TypeError:
                pass
            if self.frames_thread.isRunning():
                self.frames_thread.cancel()
                self.frames_thread.wait(30000)

    def recompute(self):
        self._stop_frames()
        self._remember()
        # rândurile bifate rămân începuturi de moment și la o pauză mai mare
        self.blocks = md.detect_blocks(self.files, self.gap_spin.value(), self.split_paths | self.chosen)
        self.unsplit_btn.setVisible(bool(self.split_paths))
        for b in self.blocks:
            b.name, b.description = self.memo.get(self.block_key(b), ("", ""))
            if self.whole_names and md.clean_name(b.name or md.default_name(b)) in self.whole_names:
                self.whole.add(self.block_key(b))
        self.count_label.setText(f"{len(self.blocks)} momente găsite")
        self.table.clearContents()                # rândurile vechi (cu cadrele lor) se șterg de tot
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.blocks))
        for row, b in enumerate(self.blocks):
            use = QCheckBox()
            use.setChecked(self.block_key(b) in self.chosen)
            use.setToolTip("Bifat: aici începe un moment. Debifat: blocul se lipește de momentul bifat dinainte.")
            use.toggled.connect(lambda on, key=self.block_key(b): self._set_chosen(key, on))
            holder = QWidget()
            hl = QHBoxLayout(holder)
            hl.setContentsMargins(8, 0, 0, 0)
            hl.addWidget(use)
            tot = QCheckBox("TOT")
            tot.setChecked(self.block_key(b) in self.whole)
            tot.setToolTip("TOT: momentul intră întreg în Highlights și Best Moment (toate clipurile netăiate, cu tot "
                           "sunetul, la locul lui). La durata totală se socotește 10 s.")
            tot.toggled.connect(lambda on, key=self.block_key(b): self._set_whole(key, on))
            hl.addWidget(tot)
            self.table.setCellWidget(row, 0, holder)
            holder.use = use
            holder.tot = tot

            pics = QWidget()
            pl = QHBoxLayout(pics)
            pl.setContentsMargins(4, 2, 4, 2)
            pl.setSpacing(4)
            pics.thumbs = []
            for _ in range(md.FRAMES_PER_BLOCK):
                th = FrameThumb()
                th.split_requested.connect(self.split_at)
                th.zoom_requested.connect(self.zoom)
                th.wow_toggled.connect(self.toggle_wow)
                pl.addWidget(th)
                pics.thumbs.append(th)
            pics.labels = [th.img for th in pics.thumbs]
            pl.addStretch()
            self.table.setCellWidget(row, 1, pics)

            if b.split_by_user:
                gap = "\n✂ început ales de tine"
            else:
                gap = f"\npauză înainte: {b.gap_before_min:.0f} min" if b.gap_before_min else ""
            t = QTableWidgetItem(f"{b.start:%H:%M} – {b.end:%H:%M}\n({b.minutes} min){gap}")
            t.setFlags(t.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, t)
            n_v = len(b.videos)
            c = QTableWidgetItem(self._count_text(b))
            c.setFlags(c.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 3, c)

            name = QLineEdit(b.name)
            name.setPlaceholderText(md.default_name(b))
            comp = QCompleter(self.completer_model, name)
            comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            comp.setFilterMode(Qt.MatchFlag.MatchContains)
            name.setCompleter(comp)
            name.textEdited.connect(lambda text, bb=b: setattr(bb, "name", md.clean_name(text) if text.strip() else ""))
            self.table.setCellWidget(row, 4, name)
            d = QTableWidgetItem(b.description)
            d.setFlags(d.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 5, d)

        self._update_all_btn()
        self.progress.setRange(0, max(1, len(self.blocks)))
        self.progress.setValue(0)
        self.status.setText(f"Scot câte {md.FRAMES_PER_BLOCK} cadre din fiecare moment ...")
        self.frames_thread = FramesThread(self.blocks, self.ffmpeg)
        self.frames_thread.one.connect(self._show_frames)
        self.frames_thread.done.connect(lambda: self.status.setText("Cadrele sunt gata."))
        self.frames_thread.start()

    def _show_frames(self, i: int):
        if self.sender() is not None and self.sender() is not self.frames_thread:
            return                                # cadre de la o rulare oprită (înainte de Recalculează)
        self.progress.setValue(i + 1)
        if i >= self.table.rowCount():
            return
        pics = self.table.cellWidget(i, 1)
        b = self.blocks[i]
        first = b.spans[0][2].path if b.spans else None
        for th, fr in zip(pics.thumbs, b.frame_info):
            th.set_frame(fr, fr.file.path == first, *self._wow_for(fr))
        if not b.frame_info:
            pics.thumbs[0].img.setText("fără video")
        for th in pics.thumbs[max(1, len(b.frame_info)):]:
            th.setVisible(False)

    # ------------------------------------------------------------------
    @staticmethod
    def block_key(b) -> str:
        """Un rând se recunoaște după primul lui clip (același la orice pauză aleasă)."""
        return b.spans[0][2].path if b.spans else (b.files[0].path if b.files else str(b.start))

    def _remember(self):
        """Numele scrise și descrierile AI, după primul clip al rândului."""
        for row, b in enumerate(self.blocks):
            w = self.table.cellWidget(row, 4)
            if w is not None:
                b.name = md.clean_name(w.text()) if w.text().strip() else ""
            self.memo[self.block_key(b)] = (b.name, b.description)

    def _set_chosen(self, key: str, on: bool):
        if on:
            self.chosen.add(key)
        else:
            self.chosen.discard(key)
        self._update_all_btn()

    def _set_whole(self, key: str, on: bool):
        if on:
            self.whole.add(key)
        else:
            self.whole.discard(key)

    def _checks(self):
        return [self.table.cellWidget(r, 0).use for r in range(self.table.rowCount()) if self.table.cellWidget(r, 0)]

    def _update_all_btn(self):
        checks = self._checks()
        self.all_btn.setText("☐ Deselectează tot" if checks and all(c.isChecked() for c in checks) else "☑ Selectează tot")

    def toggle_all(self):
        checks = self._checks()
        on = not (checks and all(c.isChecked() for c in checks))
        for c in checks:
            c.setChecked(on)
        self._update_all_btn()

    def split_at(self, path: str):
        """Momentul nou începe cu clipul ales (și e bifat); numele scrise deja rămân."""
        self.split_paths.add(path)
        self.chosen.add(path)
        self.recompute()
        self.status.setText("✂ Moment nou adăugat și bifat. Dă-i un nume. (⟲ Anulează împărțirile mele îl scoate.)")

    def clear_splits(self):
        self.chosen -= self.split_paths
        self.split_paths.clear()
        self.recompute()

    @staticmethod
    def _frame_offset(fr) -> float:
        return round(max(0.0, (fr.time - fr.clip_start).total_seconds()), 2)

    def _wow_for(self, fr):
        stars, at = self.wow.get(fr.file.path, (0, None))
        return stars, bool(stars) and at is not None and abs(at - self._frame_offset(fr)) < 0.5

    def _count_text(self, b) -> str:
        levels = [self.wow.get(f.path, (0, None))[0] for f in b.videos]
        parts = [f"{STAR_TEXT[k]} {levels.count(k)}" for k in (1, 2, 3) if levels.count(k)]
        return f"{len(b.files)} fișiere\n{len(b.videos)} video" + ("\n" + " · ".join(parts) if parts else "")

    def toggle_wow(self, fr):
        """Click pe stea: ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆ pentru clipul cadrului; bucata se ia în jurul acestui cadru."""
        path = fr.file.path
        stars, at = self.wow.get(path, (0, None))
        here = self._frame_offset(fr)
        if stars and at is not None and abs(at - here) >= 0.5:
            stars -= 1                            # steaua era pe alt cadru al clipului: o mută aici, la același nivel
        stars = (stars + 1) % 4
        self.wow[path] = (stars, here if stars else None)
        self._refresh_wow(path)
        name = os.path.basename(path)
        self.status.setText(f"{STAR_TEXT[stars]} {name} (cadrul de la {fr.time:%H:%M:%S})" if stars
                            else f"☆ {name}: fără stea")
        return stars

    def _refresh_wow(self, path: str):
        for row in range(self.table.rowCount()):
            pics = self.table.cellWidget(row, 1)
            for th in getattr(pics, "thumbs", []):
                if th.frame is not None and th.frame.file.path == path:
                    th.set_wow(*self._wow_for(th.frame))
            if row < len(self.blocks) and self.table.item(row, 3) is not None:
                self.table.item(row, 3).setText(self._count_text(self.blocks[row]))

    def wow_changes(self) -> dict:
        """Doar clipurile schimbate în fereastră: {cale: (stele, secunda cadrului)}."""
        return {p: v for p, v in self.wow.items() if v != self.wow_start.get(p, (0, None))}

    def zoom(self, fr):
        dlg = QDialog(self)
        dlg.setWindowTitle(f"{fr.file.filename} · {fr.time:%H:%M:%S}")
        lay = QVBoxLayout(dlg)
        lbl = QLabel()
        pm = QPixmap(fr.path)
        if not pm.isNull():
            lbl.setPixmap(pm.scaledToWidth(min(960, max(480, pm.width() * 2)), Qt.TransformationMode.SmoothTransformation))
        lay.addWidget(lbl)
        cap = QLabel(f"🕒 {fr.time:%H:%M:%S} · clipul {fr.file.filename} începe la {fr.clip_start:%H:%M:%S}")
        lay.addWidget(cap)
        row = QHBoxLayout()
        star = QPushButton()

        def show_star():
            n = self.wow.get(fr.file.path, (0, None))[0]
            star.setText((STAR_TEXT[n] + "  (click: următorul nivel)") if n else "☆ Marchează WOW (click)")
        star.setToolTip(STAR_HELP)
        star.clicked.connect(lambda: (self.toggle_wow(fr), show_star()))
        show_star()
        row.addWidget(star)
        row.addStretch()
        ok = QPushButton("Închide")
        ok.clicked.connect(dlg.accept)
        row.addWidget(ok)
        lay.addLayout(row)
        dlg.exec()

    # ------------------------------------------------------------------
    def name_with_ai(self):
        if self.frames_thread and self.frames_thread.isRunning():
            self.frames_thread.wait(120000)
        key = self.key_edit.text().strip()
        if self.remember_key.isChecked() and key:
            save_key(key)
        elif not self.remember_key.isChecked():
            forget_key()
        self.ai_btn.setEnabled(False)
        self.status.setText("🤖 Claude se uită la cadre (de obicei sub un minut) ...")
        self.progress.setRange(0, 0)
        self.naming_thread = NamingThread(self.blocks, self.event_kind(), key)
        self.naming_thread.finished_ok.connect(self._ai_done)
        self.naming_thread.failed.connect(self._ai_failed)
        self.naming_thread.start()

    def _ai_done(self):
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.ai_btn.setEnabled(True)
        for row, b in enumerate(self.blocks):
            self.table.cellWidget(row, 4).setText(b.name)
            self.table.item(row, 5).setText(b.description)
        self.status.setText("✔ Nume puse de AI. Verifică-le și corectează ce nu se potrivește.")

    def _ai_failed(self, msg: str):
        self.progress.setRange(0, 1)
        self.ai_btn.setEnabled(True)
        self.status.setText("⚠ " + msg)
        QMessageBox.warning(self, "Numește cu AI", msg + "\n\nPoți scrie numele și singur, uitându-te la cadre.")

    def apply(self):
        rows = []
        for row, b in enumerate(self.blocks):
            tot = self.table.cellWidget(row, 0).tot.isChecked()
            if not self.table.cellWidget(row, 0).use.isChecked() and rows:
                if tot:                           # debifat: se lipește de momentul dinainte, care devine TOT
                    rows[-1] = rows[-1][:2] + (True,)
                continue
            text = self.table.cellWidget(row, 4).text().strip()
            rows.append((md.clean_name(text) or md.default_name(b), b.slot_time(), tot))
        if not rows:
            QMessageBox.warning(self, "Propune momente", "Nu am găsit niciun moment.")
            return
        self.result_rows = rows
        self.accept()

    def done(self, r):
        self._stop_frames()
        if self.naming_thread and self.naming_thread.isRunning():
            self.naming_thread.wait(120000)
        super().done(r)
