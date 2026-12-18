"""
Varianta 08 (v8.3.0) — Panoul „05  🎓 Antrenare”: filmele de referință, analiza (A-2 + A-3), tabelul de verificare a
planurilor și „🎓 Învață” (profilul de stil). Totul local: filmele rămân pe loc, nimic nu pleacă de pe PC.
"""
import os
import sys
from typing import Callable, Dict, List

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QInputDialog,
                             QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import antrenare_stil as st
import film_principal as film
import referinte_descriere as rd
import regie_vizuala as rv
from app_paths import local_dir

PREFERRED_MODEL = "gemma4:12b"     # fără gândire cu think=false, multilingv (română), ~3,6 s / plan pe RTX 4070 Ti SUPER


def reference_model() -> str:
    """Modelul pentru descrierea filmelor de referință: gemma4:12b dacă e instalat, altfel modelul ales pentru stele."""
    import modul_ai_stele as ai
    try:
        if PREFERRED_MODEL in ai.list_models():
            return PREFERRED_MODEL
    except Exception:
        pass
    return ai.load_settings().get("model") or ai.DEFAULT_MODEL


KIND_LABEL = {"film_principal": "Film Principal", "highlights": "Highlights"}
LABEL_KIND = {v: k for k, v in KIND_LABEL.items()}


def referinte_script() -> str:
    root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "analiza_referinte.py")


def _event_text(ev: dict):
    k = ev.get("event")
    if k == "start":
        return f"Analiza tăieturilor (OpenCV, Python 3.13): {ev.get('files')} filme ..."
    if k == "progress":
        return f"  tăieturi: {ev.get('file')}/{ev.get('files')} filme ({ev.get('seconds')} s)"
    if k == "error":
        return f"  ⚠ {ev.get('name', '')} {ev.get('text', '')}".rstrip()
    return None


class TrainThread(QThread):
    """A-2 (tăieturile, Python 3.13) apoi A-3 (descrierea cu AI-ul local) pe filmele alese. Anulează păstrează cache-ul."""
    progress = pyqtSignal(str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    cancelled = pyqtSignal(str)

    def __init__(self, jobs: Dict[str, str], ffmpeg: str, model: str, describe: bool = True):
        super().__init__()
        self.jobs, self.ffmpeg, self.model, self.describe = jobs, ffmpeg, model, describe
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        stop = lambda: self._cancel
        try:
            py = film.find_python()
            if not py:
                raise film.FilmError("Nu găsesc Python 3.13 (cu OpenCV).")
            cv = film.check_motion(py)
            if not cv:
                raise film.FilmError("OpenCV lipsește în Python 3.13: py -3.13 -m pip install opencv-python-headless")
            work = local_dir("referinte", "cache")
            job = {"files": list(self.jobs.values()), "cache_dir": work, "ffmpeg": self.ffmpeg, "fps": 25}
            data = film._run_worker(py, referinte_script(), job, work, _event_text, self.progress.emit, stop,
                                    "analizei tăieturilor", "Analiza filmelor de referință")
            result = {"analysis": {}, "descriptions": {}, "errors": data.get("errors", {})}
            by_path = {p: fid for fid, p in self.jobs.items()}
            for path, a in data.get("files", {}).items():
                result["analysis"][by_path[path]] = a
            if self.describe:
                import modul_ai_stele as ai
                ai.check_ollama(self.model)
                for fid, a in result["analysis"].items():
                    if self._cancel:
                        break
                    result["descriptions"][fid] = rd.describe_shots(self.jobs[fid], a, self.ffmpeg, self.model,
                                                                    log=self.progress.emit, cancelled=stop)
            if self._cancel:
                self.cancelled.emit("Anulat. Ce s-a analizat și descris rămâne în cache.")
                return
            self.finished.emit(result)
        except film.TimelineCancelled as e:
            self.cancelled.emit(str(e))
        except Exception as e:
            self.error.emit(f"{type(e).__name__}: {e}")


class VerifyDialog(QDialog):
    """Tabelul de verificare: un rând pe plan, cu miniatură; corectezi subiectul / mărimea / momentul / Slow-Mo."""

    def __init__(self, parent, fid: str, name: str, path: str, analysis: dict, descriptions: dict, kind: str, ffmpeg: str):
        super().__init__(parent)
        self.setWindowTitle(f"Verifică planurile — {name}")
        self.resize(1200, 700)
        self.fid, self.path, self.analysis, self.descriptions, self.kind, self.ffmpeg = fid, path, analysis, descriptions, kind, ffmpeg
        lay = QVBoxLayout(self)
        self.info = QLabel()
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        cols = ["Cadru", "Început", "Durată", "Intrare", "Subiect", "Mărime", "Moment", "Slow-Mo", "Ce se vede"]
        self.table = QTableWidget(0, len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.report_btn = QPushButton("📄 Deschide raportul HTML")
        self.report_btn.clicked.connect(self.open_report)
        self.ok_btn = QPushButton("✔ Gata, am verificat")
        self.ok_btn.clicked.connect(self.accept)
        cancel = QPushButton("Închide")
        cancel.clicked.connect(self.reject)
        row.addWidget(self.report_btn)
        row.addStretch(1)
        row.addWidget(self.ok_btn)
        row.addWidget(cancel)
        lay.addLayout(row)
        self.rows: List[dict] = []
        self.refresh()

    def refresh(self):
        self.rows = rd.build_table(self.analysis, self.descriptions, self.kind, rd.load_corrections(self.fid))
        undescribed = sum(1 for r in self.rows if not r["described"])
        self.info.setText(f"{len(self.rows)} planuri; {undescribed} fără descriere AI. Momentele sunt ghicite de AI local"
                          + (" și netezite cu ordinea zilei." if self.kind == "film_principal" else " (Highlights nu e cronologic: "
                             "nu se netezește, verifică mai atent).")
                          + " Corecturile se țin minte.")
        self.ok_btn.setEnabled(undescribed == 0)
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            img = rd.extract_frame(self.path, r["start"] + r["dur"] / 2, self.ffmpeg, self.analysis.get("letterbox"), width=160)
            lab = QLabel()
            if img:
                from PyQt6.QtGui import QPixmap
                lab.setPixmap(QPixmap(img).scaledToHeight(60))
            self.table.setCellWidget(i, 0, lab)
            for c, text in ((1, rd._t(r["start"])), (2, f"{r['dur']:.1f} s"), (3, r["transition"]), (8, r["note"])):
                it = QTableWidgetItem(text)
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(i, c, it)
            self._combo(i, 4, {k: v for k, v in rv.SUBJECTS.items()}, r["subject"], "subject")
            self._combo(i, 5, rv.SHOTS, r["shot"], "shot")
            self._combo(i, 6, rd.MOMENT_NAME, r["moment"], "moment")
            self._combo(i, 7, {"0": "", "1": "Slow-Mo"}, "1" if r["slow_motion"] else "0", "slow_motion")
        self.table.blockSignals(False)

    def _combo(self, row: int, col: int, options: Dict[str, str], current: str, field: str):
        cb = QComboBox()
        for k, label in options.items():
            cb.addItem(label, k)
        i = cb.findData(current)
        if i >= 0:
            cb.setCurrentIndex(i)
        cb.currentIndexChanged.connect(lambda _=0, r=row, f=field, c=cb: self._changed(r, f, c.currentData()))
        self.table.setCellWidget(row, col, cb)

    def _changed(self, row: int, field: str, value):
        if field == "slow_motion":
            value = value == "1"
        rd.save_correction(self.fid, self.rows[row]["start"], **{field: value})
        self.rows[row][field] = value

    def open_report(self):
        out = local_dir("referinte", f"verificare_{self.fid}.html")
        rows = rd.build_table(self.analysis, self.descriptions, self.kind, rd.load_corrections(self.fid))
        rd.html_report(os.path.basename(self.path), self.path, self.analysis, rows, out, self.ffmpeg)
        os.startfile(out)


class TrainPanel(QWidget):
    """Tab-ul 05: lista filmelor de referință + butoanele fazelor. `host` = fereastra principală (jurnal, FFmpeg, modelul)."""

    def __init__(self, host, ffmpeg: str, log: Callable[[str], None]):
        super().__init__()
        self.host, self.ffmpeg, self.log = host, ffmpeg, log
        self.store = st.load_store()
        self.descs: Dict[str, dict] = {}
        lay = QVBoxLayout(self)
        info = QLabel("<b>🎓 Antrenare din filme de referință.</b> Adaugi filme montate de tine (doar filmul randat). "
                      "Programul învață <i>deciziile de montaj</i> (ritm, ordine, tăieturi, tranziții), nu aspectul imaginii: "
                      "culoarea, balansul de alb și expunerea sunt ignorate. Totul rămâne pe PC.")
        info.setWordWrap(True)
        lay.addWidget(info)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Film", "Tip", "Planuri", "Descrise", "Verificat", "Fișier"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.kind_combo = QComboBox()
        for k, v in KIND_LABEL.items():
            self.kind_combo.addItem(v, k)
        row.addWidget(QLabel("Tip pentru filme noi:"))
        row.addWidget(self.kind_combo)
        self.buttons = {}
        for key, text, fn in (("add", "➕ Adaugă film", self.add_films), ("run", "🔍 Analizează", self.analyze),
                              ("verify", "✏ Verifică planurile", self.verify), ("learn", "🎓 Învață", self.learn),
                              ("report", "📄 Raport", self.show_report), ("remove", "🗑 Scoate", self.remove)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.buttons[key] = b
        row.addStretch(1)
        lay.addLayout(row)
        self.out = QLabel("")
        self.out.setWordWrap(True)
        self.out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.out)
        self.refresh()

    # --- stare
    def _save(self):
        st.save_store(self.store)

    def _selected(self) -> List[str]:
        ids = list(self.store["films"])
        return [ids[i.row()] for i in self.table.selectionModel().selectedRows()] if self.table.selectionModel() else []

    def _desc(self, fid: str) -> dict:
        if fid not in self.descs:
            f = self.store["films"][fid]
            self.descs[fid] = self._cached_desc(f["path"], f.get("model"))
        return self.descs[fid]

    def _cached_desc(self, path: str, model) -> dict:
        import json
        import modul_ai_stele as ai
        try:
            with open(rd._desc_path(path, model or reference_model()), encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def refresh(self):
        self.table.setRowCount(0)
        for fid, f in self.store["films"].items():
            a = f.get("analysis") or {}
            n = len(a.get("shots", []))
            d = len(self._desc(fid)) if n and os.path.exists(f["path"]) else 0
            r = self.table.rowCount()
            self.table.insertRow(r)
            for c, t in enumerate((os.path.basename(f["path"]), KIND_LABEL[f["kind"]], str(n) if n else "—",
                                   f"{d}/{n}" if n else "—", "da" if a.get("verified") else "nu", f["path"])):
                self.table.setItem(r, c, QTableWidgetItem(t))

    # --- acțiuni
    def add_films(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Filme de referință (doar filme randate)", "",
                                                "Video (*.mp4 *.mov *.mkv *.m4v);;Toate (*.*)")
        for p in paths:
            fid = rd.film_id(p)
            st.add_film(self.store, fid, self.kind_combo.currentData(), None)
            self.store["films"][fid]["path"] = p
        if paths:
            self._save()
            self.refresh()
            self.log(f"🎓 {len(paths)} filme adăugate ({self.kind_combo.currentText()}). Apasă „🔍 Analizează”.")

    def analyze(self):
        ids = self._selected() or list(self.store["films"])
        if not ids:
            QMessageBox.information(self, "Antrenare", "Adaugă întâi filme.")
            return
        attr, th = self.host._active_thread()
        if th is not None:
            QMessageBox.information(self, "Antrenare", "Așteaptă să se termine operația în curs.")
            return
        model = reference_model()
        jobs = {fid: self.store["films"][fid]["path"] for fid in ids}
        if not self.host._confirm("🎓 Analizează", f"Analizez {len(jobs)} filme: tăieturile (OpenCV, Python 3.13) și ce e în "
                                  f"fiecare plan (AI local „{model}”, Ollama). Prima dată durează (un Film Principal de 30 min "
                                  "≈ 1 h); apoi e în cache. Nimic nu pleacă de pe PC.", "Analizează"):
            return
        self.model = model
        self.host.train_thread = TrainThread(jobs, self.ffmpeg, model)
        th = self.host.train_thread
        th.progress.connect(self.log)
        th.finished.connect(self._analysis_done)
        th.error.connect(lambda m: (self.log(f"⛔ Antrenare: {m}"), self.host._set_cancel_enabled(False)))
        th.cancelled.connect(lambda m: (self.log(m), self.host._set_cancel_enabled(False), self.refresh()))
        self.host._set_cancel_enabled(True)
        th.start()

    def _analysis_done(self, res: dict):
        for fid, a in res["analysis"].items():
            f = self.store["films"][fid]
            f["analysis"] = a                       # un film reanalizat trebuie verificat din nou
            f["model"] = self.model
            self.descs[fid] = res["descriptions"].get(fid, {})
        for p, m in res.get("errors", {}).items():
            self.log(f"⚠ {os.path.basename(p)}: {m}")
        self._save()
        self.refresh()
        self.host._set_cancel_enabled(False)
        self.log("🎓 Analiza gata. Apasă „✏ Verifică planurile” pe fiecare film.")

    def verify(self):
        ids = self._selected()
        if len(ids) != 1:
            QMessageBox.information(self, "Antrenare", "Alege un singur film din listă.")
            return
        fid = ids[0]
        f = self.store["films"][fid]
        if not f.get("analysis"):
            QMessageBox.information(self, "Antrenare", "Analizează întâi filmul.")
            return
        dlg = VerifyDialog(self, fid, os.path.basename(f["path"]), f["path"], f["analysis"], self._desc(fid), f["kind"], self.ffmpeg)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            f["analysis"] = rd.apply_table(f["analysis"], dlg.rows)
            self._save()
            self.refresh()

    def learn(self):
        for kind in st.KINDS:
            before = self.store.get("profiles", {}).get(kind)
            prof = st.learn(self.store, kind, require_verified=True)
            if kind == "highlights" and before is not None and prof is before:
                self.log(f"🎓 {KIND_LABEL[kind]}: profilul existent e păstrat neschimbat (nu sunt destule tabele noi verificate).")
            else:
                self.log(f"🎓 {KIND_LABEL[kind]}: " + st.report(prof).splitlines()[0])
        self._save()
        self.show_report()

    def show_report(self):
        parts = []
        for kind in st.KINDS:
            prof = self.store.get("profiles", {}).get(kind)
            parts.append(f"— {KIND_LABEL[kind]} —\n" + (st.report(prof) if prof else "încă fără profil (verifică filmele, apoi „Învață”)."))
        self.out.setText("\n\n".join(parts))

    def remove(self):
        for fid in self._selected():
            st.remove_film(self.store, fid)
        self._save()
        self.refresh()
