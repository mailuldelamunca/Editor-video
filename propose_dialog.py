"""Fereastra „🧭 Propune momente”: blocurile găsite după pauzele de filmare, cu cadre, nume editabile și (opțional)
numele date de Claude din imagini. La „Pune în tabel” momentele ajung în tabelul din tab-ul 01."""
from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes
from typing import List, Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal, QStringListModel
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDoubleSpinBox, QComboBox, QTableWidget, QHeaderView,
    QWidget, QLineEdit, QCheckBox, QCompleter, QMessageBox, QProgressBar, QTableWidgetItem
)

import moment_detect as md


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
class ProposeDialog(QDialog):
    COLS = ["Folosește", "Cadre (început · mijloc · sfârșit)", "Ora", "Clipuri", "Nume moment (editabil)", "Ce se vede (AI)"]

    def __init__(self, parent, files, ffmpeg: str, event: str = "nunta"):
        super().__init__(parent)
        self.setWindowTitle("🧭 Propune momente")
        self.resize(1460, 860)
        self.files, self.ffmpeg = files, ffmpeg
        self.blocks: List[md.Block] = []
        self.frames_thread: Optional[FramesThread] = None
        self.naming_thread: Optional[NamingThread] = None
        self.result_rows = []                    # [(nume, ora), ...] după „Pune în tabel”

        lay = QVBoxLayout(self)
        intro = QLabel(
            "Programul împarte filmarea în momente acolo unde <b>toate camerele au fost oprite</b> mai mult decât pauza aleasă. "
            "Uită-te la cadre și scrie numele fiecărui moment (sau apasă <b>🤖 Numește cu AI</b>). Debifează blocurile care nu "
            "sunt momente separate: se lipesc de momentul dinainte. La final apasă <b>✔ Pune în tabelul de momente</b>.")
        intro.setWordWrap(True)
        intro.setStyleSheet("background-color: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 8px; padding: 8px;")
        lay.addWidget(intro)

        top = QHBoxLayout()
        top.addWidget(QLabel("Pauză minimă între momente:"))
        self.gap_spin = QDoubleSpinBox()
        self.gap_spin.setRange(3, 120)
        self.gap_spin.setValue(15)
        self.gap_spin.setSuffix(" min")
        self.gap_spin.setDecimals(0)
        self.gap_spin.setToolTip("Mai mică = mai multe momente, mai scurte. Mai mare = mai puține, mai lungi.")
        top.addWidget(self.gap_spin)
        recalc = QPushButton("↻ Recalculează")
        recalc.clicked.connect(self.recompute)
        top.addWidget(recalc)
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
        self.table.verticalHeader().setDefaultSectionSize(104)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 3 * 172 + 12)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 230)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.table, 1)

        ai_box = QHBoxLayout()
        ai_note = QLabel(
            "🤖 <b>Numește cu AI</b> trimite la Anthropic (Claude) câte 2-3 cadre mici din fiecare moment, ca să le pună nume. "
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
        if self.frames_thread and self.frames_thread.isRunning():
            self.frames_thread.cancel()
            self.frames_thread.wait(30000)

    def recompute(self):
        self._stop_frames()
        old = {b.start: (b.name, b.description) for b in self.blocks}
        self.blocks = md.detect_blocks(self.files, self.gap_spin.value())
        for b in self.blocks:
            b.name, b.description = old.get(b.start, ("", ""))
        self.count_label.setText(f"{len(self.blocks)} momente găsite")
        self.table.setRowCount(len(self.blocks))
        for row, b in enumerate(self.blocks):
            use = QCheckBox()
            use.setChecked(True)
            use.setToolTip("Debifat: blocul se lipește de momentul dinainte.")
            holder = QWidget()
            hl = QHBoxLayout(holder)
            hl.setContentsMargins(8, 0, 0, 0)
            hl.addWidget(use)
            self.table.setCellWidget(row, 0, holder)
            holder.use = use

            pics = QWidget()
            pl = QHBoxLayout(pics)
            pl.setContentsMargins(4, 2, 4, 2)
            pl.setSpacing(4)
            pics.labels = []
            for _ in range(md.FRAMES_PER_BLOCK):
                lbl = QLabel("…")
                lbl.setFixedSize(168, 95)
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lbl.setStyleSheet("background: #E4E4E7; border-radius: 4px; color: #71717A;")
                pl.addWidget(lbl)
                pics.labels.append(lbl)
            self.table.setCellWidget(row, 1, pics)

            gap = f"\npauză înainte: {b.gap_before_min:.0f} min" if b.gap_before_min else ""
            t = QTableWidgetItem(f"{b.start:%H:%M} – {b.end:%H:%M}\n({b.minutes} min){gap}")
            t.setFlags(t.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, t)
            n_v = len(b.videos)
            c = QTableWidgetItem(f"{len(b.files)} fișiere\n{n_v} video")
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

        self.progress.setRange(0, max(1, len(self.blocks)))
        self.progress.setValue(0)
        self.status.setText("Scot câte 3 cadre din fiecare moment ...")
        self.frames_thread = FramesThread(self.blocks, self.ffmpeg)
        self.frames_thread.one.connect(self._show_frames)
        self.frames_thread.done.connect(lambda: self.status.setText("Cadrele sunt gata."))
        self.frames_thread.start()

    def _show_frames(self, i: int):
        self.progress.setValue(i + 1)
        if i >= self.table.rowCount():
            return
        pics = self.table.cellWidget(i, 1)
        for lbl, path in zip(pics.labels, self.blocks[i].frames):
            pm = QPixmap(path)
            if not pm.isNull():
                lbl.setPixmap(pm.scaled(lbl.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                lbl.setToolTip(path)
        for lbl in pics.labels[len(self.blocks[i].frames):]:
            lbl.setText("fără video")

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
            if not self.table.cellWidget(row, 0).use.isChecked() and rows:
                continue                          # debifat: se lipește de momentul dinainte
            text = self.table.cellWidget(row, 4).text().strip()
            rows.append((md.clean_name(text) or md.default_name(b), b.slot_time()))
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
