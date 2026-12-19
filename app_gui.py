"""
Aplicație Desktop de Organizare Media pentru Videografi & Fotografi (Varianta 08, v8.9.0)
- Fișierele rămân pe loc pe disc: nu se copiază și nu se mută nimic; în DaVinci Resolve doar se importă.
- Momentele (inclusiv „00 MOMENTE WOW”) devin Smart Bins în Resolve, din Keywords puse pe fiecare clip și sunet.
- Culoarea momentului = Clip Color pe clipuri și sunete; clipurile WOW sunt VERZI (Green).
- În Media Pool există un singur folder, „Timelines”, cu toate timeline-urile create.
- Pe fiecare moment: fără timeline separat, „Sincronizat” sau „Lipite”.
"""

import os
import re
import sys
import json
from collections import Counter
from pathlib import Path
from datetime import datetime
from dataclasses import replace

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QScrollArea, QFrame, QAbstractSpinBox, QLabel, QPushButton, QLineEdit, QFileDialog, QComboBox, QSpinBox,
    QCheckBox, QProgressBar, QTextEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QGroupBox, QMessageBox, QTabWidget, QTimeEdit, QDoubleSpinBox, QRadioButton,
    QDialog, QTextBrowser, QDialogButtonBox, QListWidget
)
from PyQt6.QtCore import Qt, QEvent, QThread, pyqtSignal, QTime, QTimer
from PyQt6.QtGui import QColor, QPixmap, QIcon, QPalette, QShortcut, QKeySequence

from help_text import HELP_RO, HELP_EN
from app_paths import roaming_dir, local_dir, legacy_store_path_07
import reteta
import modul_ai_stele as ai_stele
import film_principal as film
import antrenare_stil
from antrenare_panel import TrainPanel

from media_organizer import (
    MediaScanner, ClusteringEngine, WOW_KEYWORD, TIMELINE_NONE, TIMELINE_SYNC, TIMELINE_PACKED,
    MediaFile, MomentCluster, EventSlot, DAVINCI_COLORS, DEFAULT_COLOR_SEQUENCE,
    OperationCancelled, find_moments_file, read_moments_file, stars_of, set_wow_stars, STAR_TEXT,
    ROLE_COLORS, ROLE_TEXT, set_scene_role
)
import resolve_timeline
from resolve_timeline import (
    TimelineOptions, TimelineError, TimelineCancelled, build_plan, build_in_resolve, save_plan_json, build_highlight_plan, build_best_moment_plan, whole_moment_warning,
    arrange_main, audio_sources, append_drone, correct_moments, tag_in_resolve, moment_plan, moment_timeline_name, TIMELINES_BIN,
    SYNC_WAVEFORM, SYNC_METADATA, SYNC_TIMECODE, SYNC_COMBINED, MASTER_CHOICES, FFMPEG_BIN,
    drone_star_items, read_roles_from_resolve, role_color_warnings
)

LIGHT_STYLE = """
QMainWindow, QWidget#appCanvas {
    background-color: #F4F4F5;
    color: #09090B;
    font-family: 'Segoe UI Variable', 'Segoe UI', Arial, sans-serif;
    font-size: 12px;
}
QLabel { color: #18181B; }
QLabel#brandMark {
    background-color: #3B82F6;
    border: 1px solid #2563EB;
    border-radius: 13px;
    color: #FFFFFF;
    font-size: 21px;
    font-weight: 800;
}
QLabel#appTitle { color: #09090B; font-size: 20px; font-weight: 700; }
QLabel#appSubtitle { color: #52525B; font-size: 11px; }
QLabel#versionBadge {
    background-color: #E4E4E7;
    border: 1px solid #D4D4D8;
    border-radius: 12px;
    color: #3F3F46;
    font-size: 10px;
    font-weight: 700;
    padding: 7px 12px;
}
QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #D4D4D8;
    border-radius: 12px;
    margin-top: 13px;
    padding: 18px 14px 12px 14px;
    color: #3F3F46;
    font-size: 12px;
    font-weight: 700;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
    color: #52525B;
    background-color: #FFFFFF;
}
QLineEdit, QTimeEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #D4D4D8;
    border-radius: 7px;
    padding: 7px 10px;
    min-height: 20px;
    color: #09090B;
    selection-background-color: #3B82F6;
}
QLineEdit:hover, QTimeEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: #A1A1AA; }
QLineEdit:focus, QTimeEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border: 1px solid #3B82F6; }
QComboBox::drop-down { border: 0; width: 25px; }
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #D4D4D8;
    selection-background-color: #2563EB;
    color: #09090B;
    padding: 4px;
}
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #D4D4D8;
    border-radius: 8px;
    padding: 8px 13px;
    min-height: 18px;
    color: #18181B;
    font-weight: 600;
}
QPushButton:hover { background-color: #E4E4E7; border-color: #A1A1AA; }
QPushButton:pressed { background-color: #D4D4D8; }
QPushButton:disabled { background-color: #E4E4E7; border-color: #D4D4D8; color: #71717A; }
QPushButton#primaryBtn {
    background-color: #3B82F6;
    border: 1px solid #2563EB;
    color: #FFFFFF;
    font-size: 12px;
    padding: 9px 16px;
}
QPushButton#primaryBtn:hover { background-color: #2563EB; }
QPushButton#scanBtn {
    background-color: #2563EB;
    border: 1px solid #1D4ED8;
    color: #FFFFFF;
    font-size: 12px;
    padding: 9px 15px;
}
QPushButton#scanBtn:hover { background-color: #1D4ED8; }
QPushButton#resolveBtn {
    background-color: #18181B;
    border: 1px solid #09090B;
    color: #FFFFFF;
    font-size: 12px;
    padding: 9px 15px;
}
QPushButton#resolveBtn:hover { background-color: #3F3F46; }
QPushButton#presetBtn { background-color: #FFFFFF; padding: 6px 11px; }
QCheckBox { spacing: 8px; color: #18181B; }
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F4F4F5;
    border: 1px solid #D4D4D8;
    border-radius: 9px;
    gridline-color: #E4E4E7;
    color: #18181B;
    selection-background-color: #DBEAFE;
    selection-color: #ffffff;
}
QTableWidget::item { padding: 6px; border-bottom: 1px solid #E4E4E7; }
QHeaderView::section {
    background-color: #E4E4E7;
    padding: 9px 7px;
    border: 0;
    border-bottom: 1px solid #D4D4D8;
    color: #3F3F46;
    font-size: 10px;
    font-weight: 700;
}
QTableCornerButton::section { background-color: #E4E4E7; border: 0; }
QProgressBar {
    background-color: #FFFFFF;
    border: 1px solid #D4D4D8;
    border-radius: 8px;
    text-align: center;
    color: #18181B;
    font-size: 10px;
    font-weight: 700;
    min-height: 17px;
}
QProgressBar::chunk { background-color: #3B82F6; border-radius: 7px; }
QTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #D4D4D8;
    border-radius: 8px;
    padding: 8px;
    font-family: 'Cascadia Code', 'Consolas', monospace;
    font-size: 12px;
    color: #18181B;
}
QTabWidget::pane {
    background-color: #FFFFFF;
    border: 1px solid #D4D4D8;
    border-radius: 10px;
    top: -1px;
}
QTabBar::tab {
    background-color: #E4E4E7;
    border: 1px solid #D4D4D8;
    border-bottom: 0;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    color: #52525B;
    padding: 9px 15px;
    margin-right: 4px;
    font-weight: 600;
}
QTabBar::tab:hover { background-color: #DBEAFE; color: #18181B; }
QTabBar::tab:selected { background-color: #FFFFFF; color: #1D4ED8; border-color: #D4D4D8; }
QScrollBar:vertical { background: #F4F4F5; width: 10px; margin: 3px; }
QScrollBar::handle:vertical { background: #A1A1AA; min-height: 25px; border-radius: 5px; }
QScrollBar::handle:vertical:hover { background: #71717A; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QMessageBox, QDialog { background-color: #FFFFFF; color: #09090B; }
QMessageBox QLabel, QDialog QLabel { background-color: transparent; color: #09090B; font-size: 12px; }
QMessageBox QPushButton, QDialog QPushButton { background-color: #F4F4F5; border: 1px solid #D4D4D8; color: #18181B; min-width: 82px; padding: 7px 12px; }
QMessageBox QPushButton:hover, QDialog QPushButton:hover { background-color: #DBEAFE; border-color: #3B82F6; }
"""

def apply_light_theme(app: QApplication) -> None:
    """Apply a consistent light palette to the app and native Qt dialogs."""
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#F4F4F5"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#09090B"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#F4F4F5"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#09090B"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#18181B"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#3B82F6"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#18181B"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#71717A"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#71717A"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#71717A"))
    app.setPalette(palette)
    app.setStyleSheet(LIGHT_STYLE)


def resource_path(relative_path: str) -> str:
    """Return a resource path for both source runs and PyInstaller one-file builds."""
    bundle_root = getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent))
    return str(Path(bundle_root) / relative_path)


def create_color_icon(hex_code: str, size: int = 14) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(QColor(hex_code))
    return QIcon(pix)

def show_report(parent, title: str, text: str, error: bool = False) -> None:
    """Raportul de la final într-o fereastră cu scroll, pe care o poți mări sau micșora. Textul se poate selecta și copia.
    Încape mereu pe ecran, oricât de lung ar fi raportul."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setSizeGripEnabled(True)
    dlg.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
    layout = QVBoxLayout(dlg)
    head = QLabel(("⚠ " if error else "") + text.strip().split("\n", 1)[0])
    head.setWordWrap(True)
    head.setStyleSheet("font-weight: 600; font-size: 14px; padding: 4px 2px;" + ("color: #b3261e;" if error else ""))
    layout.addWidget(head)
    body = QTextEdit()
    body.setReadOnly(True)
    body.setPlainText(text.strip())
    body.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
    layout.addWidget(body, 1)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
    copy_btn = buttons.addButton("Copiază", QDialogButtonBox.ButtonRole.ActionRole)
    copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(text.strip()))
    buttons.accepted.connect(dlg.accept)
    layout.addWidget(buttons)
    screen = (parent.screen() if parent is not None else None) or QApplication.primaryScreen()
    avail = screen.availableGeometry() if screen is not None else None
    lines = text.count("\n") + 1
    width, height = 720, min(720, 150 + 19 * lines)
    if avail is not None:
        width, height = min(width, int(avail.width() * 0.9)), min(height, int(avail.height() * 0.8))
    dlg.resize(width, max(260, height))
    buttons.button(QDialogButtonBox.StandardButton.Ok).setFocus()
    dlg.exec()


class ScannerThread(QThread):
    finished = pyqtSignal(list)
    error = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, source_path, exclude_dirs=None):
        super().__init__()
        self.source_path = source_path
        self.exclude_dirs = exclude_dirs or []
        self.skipped = []
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            scanner = MediaScanner()
            files = scanner.scan_directory(self.source_path, exclude_dirs=self.exclude_dirs,
                                           cancelled=lambda: self._cancel)
            self.skipped = list(getattr(scanner, "skipped", []))
            self.finished.emit(files)
        except OperationCancelled:
            self.cancelled.emit()
        except Exception as e:
            self.error.emit(str(e))

class ClockThread(QThread):
    """După scanare: verifică din sunet ceasul recorderelor și mută fiecare înregistrare în momentul ei real."""
    progress = pyqtSignal(str)
    finished = pyqtSignal(list, list)
    failed = pyqtSignal(str)

    def __init__(self, clusters):
        super().__init__()
        self.clusters = clusters
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            clusters, notes = correct_moments(self.clusters, log=self.progress.emit, cancelled=lambda: self._cancel)
            self.finished.emit(clusters, notes)
        except Exception as e:
            self.failed.emit("" if self._cancel else str(e))


class ImportThread(QThread):
    """Butonul 2: importă în DaVinci Resolve clipurile și sunetele momentelor, cu Keywords (Smart Bins) și culori."""
    progress = pyqtSignal(str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    cancelled = pyqtSignal(str)

    def __init__(self, clusters):
        super().__init__()
        self.clusters = clusters
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            report = tag_in_resolve(self.clusters, log=self.progress.emit, cancelled=lambda: self._cancel)
            report.pop("pool_items", None)
            report.pop("resolve", None)
            self.finished.emit(report)
        except TimelineCancelled:
            self.cancelled.emit("Import anulat. Ce s-a importat deja rămâne în Media Pool; fișierele de pe disc nu au fost atinse.")
        except TimelineError as e:
            self.error.emit(str(e))
        except Exception as e:
            self.error.emit(f"{type(e).__name__}: {e}")


def plans_dir() -> str:
    """Planurile timeline-urilor (JSON, pentru verificare) stau în profilul utilizatorului, nu lângă materialul filmat."""
    folder = local_dir("planuri")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        return ""
    return folder



def store_path() -> str:
    """Programul de momente salvat (pe folder sursă) stă în profilul utilizatorului; nu se scrie nimic lângă material."""
    return roaming_dir("program_momente.json")


def load_store() -> dict:
    try:
        with open(store_path(), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_store(data: dict) -> bool:
    path = store_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)            # scriere atomică: un program închis brusc nu strică salvarea
        return True
    except OSError:
        return False


def folder_key(folder: str) -> str:
    return os.path.normcase(os.path.normpath(folder.strip())) if folder and folder.strip() else ""


class ResolveRolesThread(QThread):
    """v8.0.0: citește din Resolve culorile de scenariu (Blue / Yellow / Pink) puse de om pe clipuri."""
    progress = pyqtSignal(str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, clusters):
        super().__init__()
        self.clusters = clusters

    def cancel(self):
        pass

    def run(self):
        try:
            self.finished.emit(read_roles_from_resolve(self.clusters, log=self.progress.emit))
        except TimelineError as e:
            self.error.emit(str(e))
        except Exception as e:
            self.error.emit(f"{type(e).__name__}: {e}")


class AiStarsThread(QThread):
    """Varianta 08: recomandările de stele cu modelul local din Ollama (modul_ai_stele)."""
    progress = pyqtSignal(str)
    step = pyqtSignal(int, int)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, files, moment_of, settings, profile, source):
        super().__init__()
        self.files, self.moment_of, self.settings = files, moment_of, settings
        self.profile, self.source = profile, source
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            model, url = self.settings["model"], self.settings["url"]
            self.progress.emit(f"🤖 Verific Ollama ({url}) și modelul {model} ...")
            ai_stele.check_ollama(model, url)

            def on_progress(i, n, text):
                self.step.emit(i, n)
                if text != "gata":
                    self.progress.emit(f"🤖 {i + 1}/{n}: {text}")

            result = ai_stele.recommend_stars(
                self.files, FFMPEG_BIN, self.moment_of, model=model, url=url,
                min_score=int(self.settings.get("min_scor", ai_stele.DEFAULT_MIN_SCORE)),
                only_unstarred=bool(self.settings.get("doar_fara_stele", True)), profile=self.profile,
                source=self.source, progress=on_progress, cancelled=lambda: self._cancel)
            self.finished.emit(result)
        except ai_stele.OllamaError as e:
            self.error.emit(str(e))
        except Exception as e:
            self.error.emit(f"{type(e).__name__}: {e}")


class AiLearnThread(QThread):
    """Varianta 08: „🧠 Învață din corecțiile mele” (comparația + regulile scrise de model, local)."""
    finished = pyqtSignal(dict, dict)
    error = pyqtSignal(str)

    def __init__(self, key, rec, final_wow, profile, settings):
        super().__init__()
        self.key, self.rec, self.final_wow, self.profile, self.settings = key, rec, final_wow, profile, settings

    def cancel(self):
        pass                                        # o singură cerere scurtă; se termină singură

    def run(self):
        try:
            summarize = lambda prof: ai_stele.summarize_rules_with_model(prof, self.settings["model"], self.settings["url"])
            profile, cmp = ai_stele.learn_from_corrections(self.key, self.rec, self.final_wow, self.profile, summarize)
            self.finished.emit(profile, cmp)
        except Exception as e:
            self.error.emit(f"{type(e).__name__}: {e}")


class FilmThread(QThread):
    """v8.0.0: „🎬 Generează Film Principal”: planul de bază, transcrierea (Python 3.13 separat), planul filmului,
    apoi timeline-ul NOU în Resolve."""
    progress = pyqtSignal(str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    cancelled = pyqtSignal(str)

    def __init__(self, clusters, options, film_options):
        super().__init__()
        self.clusters, self.options, self.film_options = clusters, options, film_options
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        stop = lambda: self._cancel
        try:
            base = build_plan(self.clusters, self.options, log=self.progress.emit, cancelled=stop)
            sources = film.speech_sources(base)
            self.progress.emit(f"🎬 Surse de vorbire (lavaliere + DJ): {len(sources)} fișiere.")
            transcripts = {}
            if sources:
                py = film.find_python()
                if not py:
                    raise film.FilmError("Nu găsesc Python 3.13 (cu faster-whisper).")
                self.progress.emit("Verific Python 3.13 + faster-whisper: " + film.check_whisper(py))
                data = film.run_whisper(sources, self.film_options, log=self.progress.emit, cancelled=stop, python_cmd=py)
                transcripts = data.get("files", {})
                for path, msg in data.get("errors", {}).items():
                    self.progress.emit(f"⚠ {os.path.basename(path)}: {msg}")
            if self._cancel:
                raise TimelineCancelled()
            motion = film.Motion()                                   # v8.1.0: regia pe mișcare (OpenCV, separat)
            py = film.find_python()
            cv = film.check_motion(py) if py else None
            if cv:
                paths = film.motion_candidates(base, self.clusters, self.film_options.short_dances)
                self.progress.emit(f"OpenCV {cv} în Python 3.13: analizez mișcarea în {len(paths)} clipuri "
                                   "(prima dată durează câteva minute; apoi e în cache).")
                mdata = film.run_motion(paths, self.film_options, log=self.progress.emit, cancelled=stop, python_cmd=py)
                motion = film.Motion(mdata.get("files", {}))
            else:
                self.progress.emit("⚠ OpenCV lipsește în Python 3.13: filmul se face fără duble scoase, tăieturi pe "
                                   "mișcare și legături de direcție. Instalează-l cu: py -3.13 -m pip install "
                                   "opencv-python-headless")
            if self._cancel:
                raise TimelineCancelled()
            # v8.2.0: regia vizuală — ce e în cadru, cu AI-ul LOCAL (Ollama), în momentele fără vorbire
            if True:                  # v8.7.0: toate clipurile (limita de detalii și cadrele de reacție au nevoie de ele)
                import regie_vizuala as rv
                import modul_ai_stele as ai
                vis_files = {v.media.path: v.media for v in base.items if v.kind == "video"}
                if vis_files:
                    import montaj_zi                        # analiza deja salvată merge și fără Ollama
                    cached = montaj_zi.cached_visuals(list(vis_files))
                    if cached:
                        self.film_options = replace(self.film_options, visuals=cached)
                    model = ai.load_settings().get("model") or ai.DEFAULT_MODEL
                    try:
                        ai.check_ollama(model)
                        visuals = rv.describe_clips(list(vis_files.values()), FFMPEG_BIN, model,
                                                    log=self.progress.emit, cancelled=stop)
                        self.film_options = replace(self.film_options, visuals=visuals)
                    except Exception as e:
                        if cached:
                            self.progress.emit(f"⚠ Ollama indisponibil ({e}): folosesc analiza vizuală deja salvată "
                                               f"({len(cached)} din {len(vis_files)} clipuri).")
                        else:
                            self.progress.emit(f"⚠ Regia vizuală sărită (AI local / Ollama: {e}); Pregătirile / First "
                                               "Look / ședința foto / Întâmpinarea / Restaurantul se fac cu montajul "
                                               "vechi.")
            if self._cancel:
                raise TimelineCancelled()
            plan = film.build_film_plan(base, self.clusters, transcripts, self.film_options, log=self.progress.emit,
                                        motion=motion)
            spans = film.spans_on_timeline(base, transcripts)
            text_path = film.write_transcript(plan.notes, spans, os.path.join(plans_dir(), "Film_Principal_transcriere.txt"))
            try:
                save_plan_json(plan, os.path.join(plans_dir(), "Timeline_Plan_FilmPrincipal.json"))
            except Exception:
                pass
            if not plan.items:
                raise film.FilmError("Planul filmului e gol: nu am găsit vorbire cu imagine și nici momente obligatorii.")
            self.progress.emit("Import în Media Pool și culori, apoi timeline-ul nou ...")
            tags = tag_in_resolve(self.clusters, log=self.progress.emit, cancelled=stop)
            pool_items, resolve = tags.pop("pool_items", None), tags.pop("resolve", None)
            report = build_in_resolve(plan, replace(self.options, name=self.film_options.name), log=self.progress.emit,
                                      cancelled=stop, pool_items=pool_items, resolve=resolve)
            try:                                    # v8.7.0: planul fiecărui timeline, pentru „Învață din montajul meu”
                save_plan_json(plan, os.path.join(plans_dir(), f"Film_{report['timeline']}.json"))
            except Exception:
                pass
            report["notes"] = plan.notes
            report["transcript"] = text_path
            report["roles_read"] = tags.get("roles_read") or {}
            report.setdefault("warnings", []).extend(plan.warnings)
            self.finished.emit(report)
        except TimelineCancelled as e:
            self.cancelled.emit(str(e) if str(e) and not str(e).startswith("Anulat de utilizator") else
                                "Anulat. Timeline-urile existente nu au fost atinse.")
        except TimelineError as e:
            if self._cancel:
                self.cancelled.emit(str(e))
            else:
                self.error.emit(str(e))
        except Exception as e:
            self.error.emit(f"{type(e).__name__}: {e}")


class TimelineThread(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    cancelled = pyqtSignal(str)

    def __init__(self, clusters, options, plan_json_dir=""):
        super().__init__()
        self.clusters = clusters
        self.options = options
        self.plan_json_dir = plan_json_dir
        self._cancel = False
        self._resolve_started = False
        self._done_timelines = []

    def cancel(self):
        self._cancel = True

    def _cancel_message(self, e) -> str:
        """Textul pentru utilizator după anularea în timpul construirii în Resolve."""
        parts = ["Anulat de utilizator."]
        if self._done_timelines:
            parts.append("Timeline-uri terminate înainte de anulare: " + ", ".join(self._done_timelines) + ".")
        if getattr(e, "timeline_name", None):
            parts.append(f"Timeline-ul neterminat a rămas în proiect ca „{e.timeline_name}” "
                         f"({e.placed} din {e.total} clipuri plasate). Îl poți șterge sau păstra.")
        elif not self._done_timelines:
            parts.append("Nu s-a creat niciun timeline în DaVinci Resolve.")
        parts.append("Timeline-urile existente nu au fost atinse; fișierele importate rămân în Media Pool.")
        return "\n".join(parts)

    def run(self):
        try:
            base_plan = build_plan(self.clusters, self.options,
                                   log=self.progress.emit, cancelled=lambda: self._cancel)
            main = self.options.make_main
            plan = arrange_main(base_plan, self.options) if main else base_plan   # sunet întreg / cât clipul; fără pereche la sfârșit
            if main:
                plan = append_drone(plan, self.clusters, self.options)     # doar în timeline-ul principal
            if main and self.plan_json_dir and os.path.isdir(self.plan_json_dir):
                try:
                    save_plan_json(plan, os.path.join(self.plan_json_dir, "Timeline_Plan.json"))
                except Exception:
                    pass
            self.progress.emit(f"Plan gata: {len(plan.items)} clipuri, "
                               f"{len(plan.video_tracks)} piste video, {len(plan.audio_tracks)} piste audio. "
                               + ("Construiesc timeline-ul în DaVinci Resolve ..." if main else
                                  "Sar peste timeline-ul mare (debifat în panoul 02) ..."))
            stop = lambda: self._cancel
            if self._cancel:
                raise TimelineError("Anulat de utilizator.")
            self._resolve_started = True
            self.progress.emit("Import în Media Pool, Keywords (Smart Bins) și culori pe momente ...")
            tags = tag_in_resolve(self.clusters, log=self.progress.emit, cancelled=stop)
            pool_items = tags.pop("pool_items", None)
            resolve = tags.pop("resolve", None)          # aceeași conexiune pentru toate timeline-urile (vezi build_in_resolve)
            report = (build_in_resolve(plan, self.options, log=self.progress.emit, cancelled=stop, pool_items=pool_items,
                                       resolve=resolve) if main else {})
            report["media"] = tags
            report.setdefault("warnings", []).extend(tags.get("warnings", []))
            if main:
                self._done_timelines.append(report.get("timeline", self.options.name))

            report["moment_timelines"] = []
            for cluster in [c for c in self.clusters if c.timeline_mode in (TIMELINE_SYNC, TIMELINE_PACKED)]:
                if self._cancel:
                    raise TimelineCancelled()
                mp = moment_plan(base_plan, cluster, cluster.timeline_mode, self.options, fps=report.get("fps"))
                if not mp.items:
                    report["warnings"].extend(mp.warnings or [f"{cluster.name}: nu am ce pune în timeline."])
                    continue
                m_name = moment_timeline_name(cluster)
                self.progress.emit(f"Construiesc timeline-ul momentului „{m_name}” ...")
                m_report = build_in_resolve(mp, replace(self.options, name=m_name), log=self.progress.emit,
                                            cancelled=stop, pool_items=pool_items, resolve=resolve)
                report["moment_timelines"].append(m_report)
                report["warnings"].extend(m_report.get("warnings", []))
                self._done_timelines.append(m_report.get("timeline", m_name))

            if self.options.make_highlights and self._cancel:
                raise TimelineCancelled()
            if self.options.make_highlights:
                if self.options.highlight_music and self.options.highlight_limit_details:
                    import montaj_zi
                    missing = montaj_zi.ensure_visuals(
                        [f for c in self.clusters if not c.is_drone for f in c.files if f.file_type == "Video"],
                        resolve_timeline.FFMPEG_BIN, log=self.progress.emit, cancelled=stop)
                    if self._cancel:
                        raise TimelineCancelled()
                    if missing:
                        report.setdefault("warnings", []).append(
                            f"Detalii / decoruri: {missing} clipuri nu au analiză vizuală (Ollama e pornit?); la ele limita nu se aplică.")
                self.progress.emit("Construiesc și timeline-ul de highlight-uri (secvențe scurte, fără gap) ...")
                hp = build_highlight_plan(base_plan, self.options, log=self.progress.emit,
                                          extra=drone_star_items(base_plan, self.clusters))   # v8.0.0: Drona cu stele
                if self.plan_json_dir and os.path.isdir(self.plan_json_dir):
                    try:
                        save_plan_json(hp, os.path.join(self.plan_json_dir, "Timeline_Plan_Highlights.json"))
                    except Exception:
                        pass
                if hp.items:
                    hl_options = replace(self.options, name=self.options.highlight_name or "Timeline_Highlights")
                    hl_report = build_in_resolve(hp, hl_options, log=self.progress.emit, cancelled=stop, pool_items=pool_items,
                                                resolve=resolve)
                    report["highlight"] = hl_report
                    self._done_timelines.append(hl_report.get("timeline", hl_options.name))
                else:
                    report.setdefault("warnings", []).extend(hp.warnings or ["Highlight-uri: nu am găsit secvențe."])
            if self.options.make_best_moment and self._cancel:
                raise TimelineCancelled()
            if self.options.make_best_moment:
                self.progress.emit("Construiesc și timeline-ul Best Moment ...")
                bp = build_best_moment_plan(base_plan, self.options, log=self.progress.emit,
                                            extra=drone_star_items(base_plan, self.clusters))
                if self.plan_json_dir and os.path.isdir(self.plan_json_dir):
                    try:
                        save_plan_json(bp, os.path.join(self.plan_json_dir, "Timeline_Plan_BestMoment.json"))
                    except Exception:
                        pass
                if bp.items:
                    bm_options = replace(self.options, name=self.options.best_name or "Best_Moment")
                    report["best_moment"] = build_in_resolve(bp, bm_options, log=self.progress.emit, cancelled=stop,
                                                             pool_items=pool_items, resolve=resolve)
                else:
                    report.setdefault("warnings", []).extend(bp.warnings or ["Best Moment: nu am găsit secvențe."])
            self.finished.emit(report)
        except TimelineCancelled as e:
            self.cancelled.emit(self._cancel_message(e))
        except TimelineError as e:
            if self._cancel or str(e).startswith("Anulat"):
                self.cancelled.emit("Anulat înainte de a crea ceva în DaVinci Resolve."
                                    if not self._resolve_started else str(e))
            else:
                self.error.emit(str(e))
        except Exception as e:
            self.error.emit(f"{type(e).__name__}: {e}")


class MomentMusicDialog(QDialog):
    """v8.8.0: folderul cu muzică și melodia fiecărui moment de atmosferă din Film Principal."""

    def __init__(self, names, folder, chosen, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Muzică pe momente (Film Principal)")
        self.setMinimumWidth(560)
        self.folder = folder
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        pick = QPushButton("📁 Folder cu muzică …")
        pick.clicked.connect(self.choose_folder)
        top.addWidget(pick)
        self.folder_label = QLabel()
        top.addWidget(self.folder_label, 1)
        layout.addLayout(top)
        grid = QGridLayout()
        self.combos = {}
        for row, name in enumerate(names):
            grid.addWidget(QLabel(name), row, 0)
            combo = QComboBox()
            grid.addWidget(combo, row, 1)
            self.combos[name] = combo
        layout.addLayout(grid)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.fill(chosen)

    def fill(self, chosen):
        songs = film.longform.folder_songs(self.folder) if self.folder else []
        self.folder_label.setText(f"{self.folder} — {len(songs)} melodii" if self.folder else "niciun folder ales")
        for name, combo in self.combos.items():
            combo.clear()
            combo.addItem("fără muzică", "")
            if songs:
                combo.addItem("Alege automat din folder, fără repetiții", film.longform.AUTO)
            for path in songs:
                combo.addItem(os.path.basename(path), path)
            combo.setCurrentIndex(max(0, combo.findData(chosen.get(name, ""))))

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Folderul cu muzică licențiată", self.folder)
        if folder:
            self.folder = folder
            self.fill({name: film.longform.AUTO for name in self.combos})

    def choices(self) -> dict:
        return {name: combo.currentData() for name, combo in self.combos.items() if combo.currentData()}


class PlaylistDialog(QDialog):
    """v8.8.0: cel mult 4 melodii pentru Highlights, în ordinea exactă din listă."""

    def __init__(self, paths, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Melodiile pentru Highlights (max 4, în ordine)")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        layout.addWidget(self.list)
        row = QHBoxLayout()
        for text, slot in (("➕ Adaugă …", self.add_songs), ("▲ Mai sus", lambda: self.move_song(-1)),
                           ("▼ Mai jos", lambda: self.move_song(1)), ("✖ Scoate", self.remove_song)):
            btn = QPushButton(text)
            btn.clicked.connect(slot)
            row.addWidget(btn)
        layout.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.fill(paths)

    def fill(self, paths, current=0):
        self._paths = list(paths)[:4]
        self.list.clear()
        self.list.addItems([f"{k}. {os.path.basename(p)}" for k, p in enumerate(self._paths, start=1)])
        self.list.setCurrentRow(min(current, len(self._paths) - 1))

    def paths(self) -> list:
        return list(self._paths)

    def add_songs(self):
        picked, _ = QFileDialog.getOpenFileNames(self, "Melodii", "",
                                                 "Audio (*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.aif *.aiff);;Toate (*.*)")
        new = [p for p in picked if p not in self._paths]
        if len(self._paths) + len(new) > 4:
            QMessageBox.information(self, "Muzica", "Cel mult 4 melodii: le-am păstrat pe primele.")
        self.fill(self._paths + new, len(self._paths))

    def move_song(self, step: int):
        i = self.list.currentRow()
        j = i + step
        if 0 <= i < len(self._paths) and 0 <= j < len(self._paths):
            paths = list(self._paths)
            paths[i], paths[j] = paths[j], paths[i]
            self.fill(paths, j)

    def remove_song(self):
        i = self.list.currentRow()
        if 0 <= i < len(self._paths):
            self.fill(self._paths[:i] + self._paths[i + 1:], i)


class SpeechDialog(QDialog):
    """v8.4.0: frazele transcrise (3–15 s) din lavaliere / DJ; le bifezi pe cele care intră în Highlights."""

    def __init__(self, cands, chosen, parent=None, moments=None):
        super().__init__(parent)
        self.setWindowTitle("Alege Speech-urile")
        self.resize(1250, 560)
        self.cands = cands
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Frazele cu scorul cel mai mare sunt sus (lungime potrivită, ritm firesc, cuvinte ca „promit”, „te iubesc”). "
                             "Ordinea de pe timeline = ordinea de aici; muzica coboară sub fiecare."))
        self.table = QTableWidget(len(cands), 7)
        self.table.setHorizontalHeaderLabels(["", "Moment", "Arată imaginea (sincron + reacție)", "Fișier", "Început", "Durată", "Text"])
        moments = moments or [""] * len(cands)
        hidden = {(c[0], round(c[1], 2)) for c in chosen if len(c) > 3 and not c[3]}
        self.table.verticalHeader().setVisible(False)
        have = {(c[0], round(c[1], 2)) for c in chosen}
        for r, p in enumerate(cands):
            it = QTableWidgetItem()
            it.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            it.setCheckState(Qt.CheckState.Checked if (p.source, round(p.start, 2)) in have else Qt.CheckState.Unchecked)
            self.table.setItem(r, 0, it)
            self.table.setItem(r, 1, QTableWidgetItem(f"[{moments[r]}]" if moments[r] else "?"))
            self.table.item(r, 1).setFlags(Qt.ItemFlag.ItemIsEnabled)
            show = QTableWidgetItem()
            show.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            show.setCheckState(Qt.CheckState.Unchecked if (p.source, round(p.start, 2)) in hidden else Qt.CheckState.Checked)
            self.table.setItem(r, 2, show)
            for c, v in enumerate((os.path.basename(p.source), f"{int(p.start // 60)}:{p.start % 60:04.1f}", f"{p.length:.1f} s", p.text), 3):
                cell = QTableWidgetItem(v)
                cell.setFlags(Qt.ItemFlag.ItemIsEnabled)
                self.table.setItem(r, c, cell)
        self.table.setColumnWidth(0, 28)
        self.table.setColumnWidth(1, 150)
        self.table.setColumnWidth(2, 230)
        self.table.setColumnWidth(3, 190)
        self.table.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.table, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def picked(self):
        return [(p.source, p.start, p.end, self.table.item(r, 2).checkState() == Qt.CheckState.Checked)
                for r, p in enumerate(self.cands)
                if self.table.item(r, 0).checkState() == Qt.CheckState.Checked]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Organizare Media — Varianta 08")
        self.setWindowIcon(QIcon(resource_path("assets/app.ico")))
        self.resize(1400, 940)
        self.setMinimumSize(1100, 720)
        self.setStyleSheet(LIGHT_STYLE)

        self.scanned_files = []
        self.clusters = []
        self._restoring = False            # cât timp refacem tabelul din salvare, nu salvăm la fiecare câmp
        self._program_key = ""             # folderul sursă căruia îi aparține tabelul de momente afișat
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(500)
        self._save_timer.timeout.connect(self.save_program)

        self.init_ui()
        QShortcut(QKeySequence("F1"), self, activated=self.show_help)
        last = load_store().get("last_source")
        if last:
            self.src_edit.setText(last)
        self._program_key = folder_key(self.src_edit.text())
        if not self.restore_program(self.src_edit.text().strip()):
            self.load_wedding_preset()

    def init_ui(self):
        main_widget = QWidget()
        main_widget.setObjectName("appCanvas")
        self.setCentralWidget(main_widget)
        outer_layout = QVBoxLayout(main_widget)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)
        canvas = QWidget()                 # pe un ecran mic conținutul se derulează; butoanele de jos rămân mereu la vedere
        canvas.setObjectName("appCanvas")
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        canvas.setMinimumWidth(1060)       # fără asta, rândul cel mai lat din tab-uri ar lăți toată pagina peste fereastră
        self.scroll.setWidget(canvas)
        outer_layout.addWidget(self.scroll, 1)
        main_layout = QVBoxLayout(canvas)
        main_layout.setContentsMargins(22, 16, 22, 8)
        main_layout.setSpacing(11)

        # Header / product identity
        header_layout = QHBoxLayout()
        brand_mark = QLabel("M")
        brand_mark.setObjectName("brandMark")
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_mark.setFixedSize(46, 46)
        header_layout.addWidget(brand_mark)
        header_layout.addSpacing(13)

        brand_copy = QVBoxLayout()
        brand_copy.setSpacing(2)
        title_label = QLabel("Organizare Media · Varianta 08")
        title_label.setObjectName("appTitle")
        subtitle_label = QLabel("Organizează, sincronizează și pregătește materialul pentru DaVinci Resolve")
        subtitle_label.setObjectName("appSubtitle")
        brand_copy.addWidget(title_label)
        brand_copy.addWidget(subtitle_label)
        header_layout.addLayout(brand_copy)
        header_layout.addStretch()
        help_btn = QPushButton("❓  Help / Ajutor")
        help_btn.setObjectName("presetBtn")
        help_btn.setToolTip("Ghid complet, pas cu pas, în română și engleză (F1).")
        help_btn.clicked.connect(self.show_help)
        header_layout.addWidget(help_btn)
        header_layout.addSpacing(10)
        version_badge = QLabel("MEDIA WORKFLOW  ·  8.9.0")
        version_badge.setObjectName("versionBadge")
        header_layout.addWidget(version_badge)
        main_layout.addLayout(header_layout)

        # Workspace paths
        path_box = QGroupBox("01   PROIECT")
        path_box.setObjectName("surfaceCard")
        path_layout = QVBoxLayout(path_box)
        path_layout.setSpacing(9)

        r1 = QHBoxLayout()
        source_label = QLabel("Folder sursă")
        source_label.setMinimumWidth(170)
        r1.addWidget(source_label)
        self.src_edit = QLineEdit(r"D:\000 test sunet 3")
        r1.addWidget(self.src_edit, 1)
        src_btn = QPushButton("Răsfoiește...")
        src_btn.clicked.connect(self.browse_source)
        self.src_edit.editingFinished.connect(lambda: self.on_source_changed(self.src_edit.text().strip()))
        r1.addWidget(src_btn)
        path_layout.addLayout(r1)

        place_note = QLabel(
            "Fișierele rămân pe disc unde sunt: nu se copiază și nu se mută nimic. În DaVinci Resolve se importă direct în Media Pool. "
            f"Fiecare moment devine un Smart Bin (din Keywords), cu clipurile video și sunetele lui; clipurile ⭐ WOW și sunetele "
            f"lor apar și în „{WOW_KEYWORD}”. Timeline-urile se pun în folderul „{TIMELINES_BIN}”.")
        place_note.setWordWrap(True)
        place_note.setStyleSheet("color: #3F3F46;")
        path_layout.addWidget(place_note)
        main_layout.addWidget(path_box)

        # 3. Tab-uri Principale
        self.tab_widget = QTabWidget()
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.setUsesScrollButtons(True)
        self.tab_widget.setElideMode(Qt.TextElideMode.ElideRight)

        # TAB 1: Program Eveniment
        tab_schedule = QWidget()
        sched_layout = QVBoxLayout(tab_schedule)

        tools_row = QHBoxLayout()
        tools_row.addWidget(QLabel("<b>Definire Repere per Sursă:</b> Dacă există ore/timecode se sincronizează <u>automat</u>. Altfel completați fișierele de reper:"))
        tools_row.addStretch()

        btn_add = QPushButton("➕ Adaugă Rând")
        btn_add.clicked.connect(self.add_schedule_row)
        tools_row.addWidget(btn_add)

        btn_propose = QPushButton("🧭 Propune momente")
        btn_propose.setObjectName("presetBtn")
        btn_propose.setToolTip("Găsește singur momentele după pauzele de filmare și îți arată câte 3 cadre din fiecare,\n"
                               "ca să le pui nume (sau le numește AI-ul). Rezultatul intră în acest tabel.")
        btn_propose.clicked.connect(self.propose_moments)
        tools_row.addWidget(btn_propose)

        btn_autofill = QPushButton("⚡ Preluare Automată din Fișiere")
        btn_autofill.setToolTip("Scanează fișierele și populează automat tabelul pe baza orelor sau a numelor de fișiere.")
        btn_autofill.clicked.connect(self.autofill_from_files)
        tools_row.addWidget(btn_autofill)

        btn_moments = QPushButton("📝 Din fișierul Momente")
        btn_moments.setToolTip("Citește fișierul „Momente” (orice litere mari/mici) din folderul media: o linie = ora + numele momentului.")
        btn_moments.clicked.connect(self.load_moments_from_file)
        tools_row.addWidget(btn_moments)

        tools_row.addWidget(QLabel("| Presets:"))
        btn_p_nunta = QPushButton("💒 Nuntă")
        btn_p_nunta.setObjectName("presetBtn")
        btn_p_nunta.clicked.connect(self.load_wedding_preset)
        tools_row.addWidget(btn_p_nunta)

        btn_p_botez = QPushButton("👶 Botez")
        btn_p_botez.setObjectName("presetBtn")
        btn_p_botez.clicked.connect(self.load_baptism_preset)
        tools_row.addWidget(btn_p_botez)

        sched_layout.addLayout(tools_row)

        how_to = QLabel(
            "<b>AICI corectezi momentele.</b> Un rând = un moment: <b>numele</b> și <b>ora la care începe</b>. "
            "Momentul ține până la ora rândului următor. Schimbi numele sau ora direct în tabel, apoi apeși "
            "<b>„1. Scanează și Aplică”</b>. Tabelul se <b>salvează singur</b> pentru folderul sursă ales și revine "
            "la următoarea pornire. Butonul „💾 Salvează în fișierul Momente” îl scrie și lângă material.")
        how_to.setWordWrap(True)
        how_to.setStyleSheet("background-color: #FEF9C3; border: 1px solid #FDE68A; border-radius: 8px; padding: 8px; color: #18181B;")
        sched_layout.addWidget(how_to)

        save_row = QHBoxLayout()
        self.save_status = QLabel("")
        self.save_status.setStyleSheet("color: #047857;")
        save_row.addWidget(self.save_status, 1)
        btn_save_file = QPushButton("💾 Salvează în fișierul Momente")
        btn_save_file.setToolTip("Scrie tabelul în fișierul text „Momente” din folderul sursă (ora + numele, câte unul pe linie),\n"
                                 "ca să-l găsești și data viitoare, pe orice calculator.")
        btn_save_file.clicked.connect(self.save_moments_file)
        save_row.addWidget(btn_save_file)
        btn_from07 = QPushButton("📂 Preia din 7.x (doar citire)")
        btn_from07.setToolTip("Citește (fără să schimbe nimic acolo) momentele și stelele salvate de Varianta 07.x\n"
                              "pentru acest folder sursă și le copiază în Varianta 08.")
        btn_from07.clicked.connect(self.import_from_07)
        save_row.addWidget(btn_from07)
        btn_help_sched = QPushButton("❓ Help / Ajutor")
        btn_help_sched.clicked.connect(self.show_help)
        save_row.addWidget(btn_help_sched)
        sched_layout.addLayout(save_row)

        self.schedule_table = QTableWidget()
        self.schedule_table.setAlternatingRowColors(True)
        self.schedule_table.setShowGrid(False)
        self.schedule_table.verticalHeader().setDefaultSectionSize(38)
        self.schedule_table.setColumnCount(8)
        self.schedule_table.setHorizontalHeaderLabels([
            "Nume Moment", "Ora Start", "Reper Video/Foto", "Reper Lavaliere", "Reper DJ Pult", "Reper Ambiental", "Culoare DaVinci", "✖"
        ])
        self.schedule_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.schedule_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.schedule_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.schedule_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.schedule_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.schedule_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.schedule_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.schedule_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)
        self.schedule_table.setColumnWidth(7, 40)
        sched_layout.addWidget(self.schedule_table)

        self.tab_widget.addTab(tab_schedule, "01  Program")
        self.tab_widget.setTabToolTip(0, "Definirea momentelor, reperelor media și preset-urilor de eveniment")

        # TAB 2: Previzualizare Momente Alocate
        tab_moments = QWidget()
        mom_layout = QVBoxLayout(tab_moments)

        self.moments_table = QTableWidget()
        self.moments_table.setAlternatingRowColors(True)
        self.moments_table.setShowGrid(False)
        self.moments_table.verticalHeader().setDefaultSectionSize(38)
        self.moments_table.setColumnCount(10)
        self.moments_table.setHorizontalHeaderLabels([
            "Index", "Nume Moment (editabil)", "Culoare DaVinci (editabilă)", "Interval / Repere",
            "Surse (Video / Lav / DJ / Amb / Foto)", "Dispozitive & ⭐ WOW",
            "Best Moment: minim (s)", "Best Moment: maxim (s)", "Timeline separat", "TOT"
        ])
        self.moments_table.horizontalHeaderItem(9).setToolTip(
            "TOT: momentul intră întreg în Highlights și Best Moment, la locul lui: toate clipurile netăiate, cu sunetul\n"
            "camerei și sunetele externe de sub ele; camerele care filmează deodată rămân una sub alta.\n"
            "La durata totală se socotește 10 s; restul duratei se împarte între celelalte momente.")
        self.moments_table.horizontalHeader().setSectionResizeMode(9, QHeaderView.ResizeMode.Fixed)
        self.moments_table.setColumnWidth(9, 80)        # „TOT” se vede întreg
        self.moments_table.horizontalHeaderItem(8).setToolTip(
            "Nimic bifat = momentul nu primește timeline separat (implicit).\n"
            "Sincronizat: fiecare clip la poziția lui reală, golurile păstrate, camerele una peste alta; sunetele întregi.\n"
            "Lipite: clipurile unul după altul, fără gap; fiecare sunet tăiat cât clipul sub care se aude.\n"
            "Click din nou pe bifa aleasă ca s-o scoți.")
        self.moments_table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
        self._populating_moments = False
        self.moments_table.itemChanged.connect(self.on_moment_item_changed)
        self.moments_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.moments_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.moments_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        mom_layout.addWidget(self.moments_table)

        self.tab_widget.addTab(tab_moments, "02  Momente")
        self.tab_widget.setTabToolTip(1, "Revizuiește momentele detectate și ajustează denumiri, culori și durate")

        # TAB 3: Toate Fișierele Sursă & Checkbox-uri WOW
        tab_files = QWidget()
        files_layout = QVBoxLayout(tab_files)

        files_top = QHBoxLayout()
        files_top.addWidget(QLabel("<b>Puteți bifa direct în tabel orice clip ca ⭐ Moment WOW (va fi colorat VERDE în DaVinci și apare și în Smart Bin-ul „00 MOMENTE WOW”, cu sunetele lui):</b>"))
        files_top.addStretch()
        files_layout.addLayout(files_top)

        ai_row = QHBoxLayout()                  # Varianta 08: stele recomandate de AI local (Ollama), învățare din corecturi
        ai_row.addWidget(QLabel("<b>🤖 AI local:</b>"))
        self.ai_model_combo = QComboBox()
        self.ai_model_combo.setEditable(True)
        self.ai_model_combo.addItems(ai_stele.MODEL_CHOICES)
        self.ai_model_combo.setCurrentText(ai_stele.load_settings()["model"])
        self.ai_model_combo.setToolTip(f"Modelul de imagine din Ollama. {ai_stele.DEFAULT_MODEL} = rapid (implicit); "
                                       f"{ai_stele.ALT_MODEL} = mai lent, înțelege mai fin profilul tău de gusturi.")
        self.ai_model_combo.currentTextChanged.connect(self._ai_save_settings)
        ai_row.addWidget(self.ai_model_combo)
        self.ai_only_unstarred = QCheckBox("Doar clipurile fără stele")
        self.ai_only_unstarred.setChecked(bool(ai_stele.load_settings()["doar_fara_stele"]))
        self.ai_only_unstarred.setToolTip("Bifat: clipurile pe care ai pus deja stele nu se mai analizează (și nu se schimbă).")
        self.ai_only_unstarred.toggled.connect(self._ai_save_settings)
        ai_row.addWidget(self.ai_only_unstarred)
        self.ai_recommend_btn = QPushButton("🤖 Recomandă stele")
        self.ai_recommend_btn.setToolTip("Modelul din Ollama se uită la 1-3 cadre din fiecare clip video și propune:\n"
                                         "⭐⭐ început (dronă, locație, detalii), ⭐⭐⭐ final (artificii, dans, sărut, petrecere),\n"
                                         "⭐ WOW (lacrimi, zâmbete, verighete). Totul rulează pe placa ta video; nimic nu pleacă pe internet.\n"
                                         "Scrie recomandari_stele.json și raport_stele.txt; stelele intră în tabel doar dacă alegi tu.")
        self.ai_recommend_btn.clicked.connect(self.ai_recommend_stars)
        ai_row.addWidget(self.ai_recommend_btn)
        self.ai_load_btn = QPushButton("📥 Pune propunerile în tabel")
        self.ai_load_btn.setToolTip("Pune stelele propuse de AI pe clipuri (doar pe cele fără stele puse de tine).\n"
                                    "Apoi le corectezi aici, în coloana ⭐ WOW, și apeși „🧠 Învață din corecțiile mele”.")
        self.ai_load_btn.clicked.connect(lambda: self.ai_load_proposals())
        ai_row.addWidget(self.ai_load_btn)
        self.ai_report_btn = QPushButton("📄 Raport")
        self.ai_report_btn.setToolTip("Arată ultimul raport de recomandări pentru acest folder.")
        self.ai_report_btn.clicked.connect(self.ai_show_report)
        ai_row.addWidget(self.ai_report_btn)
        self.ai_learn_btn = QPushButton("🧠 Învață din corecțiile mele")
        self.ai_learn_btn.setToolTip("Compară ce a propus AI-ul cu stelele tale finale din acest tabel și scrie regulile tale\n"
                                     "de stil în profil_gusturi.json. La următoarele nunți modelul le primește automat.")
        self.ai_learn_btn.clicked.connect(self.ai_learn)
        ai_row.addWidget(self.ai_learn_btn)
        ai_row.addStretch()
        files_layout.addLayout(ai_row)

        role_row = QHBoxLayout()                # v8.0.0: scenariul impus de om (are prioritate peste stelele AI)
        role_row.addWidget(QLabel(f"<b>🎬 Scenariul tău</b> (ultima coloană; are prioritate peste stelele AI): "
                                  f"🔵 Început = {ROLE_COLORS['inceput']} · 🟡 Cuprins = {ROLE_COLORS['cuprins']} · "
                                  f"🔴 Final = {ROLE_COLORS['final']} în DaVinci Resolve."))
        self.roles_read_btn = QPushButton("🎨 Citește culorile din Resolve")
        self.roles_read_btn.setToolTip("Citește din Media Pool culorile puse de tine pe clipuri: Blue = Început, Yellow = Cuprins,\n"
                                       "Pink = Final (Resolve nu are roșu). Nu schimbă nimic în Resolve. Se citesc și singure\n"
                                       "la butoanele 2 și 3, înainte ca programul să pună culorile.")
        self.roles_read_btn.clicked.connect(self.read_roles_from_resolve)
        role_row.addWidget(self.roles_read_btn)
        role_row.addStretch()
        files_layout.addLayout(role_row)

        self.files_table = QTableWidget()
        self.files_table.setAlternatingRowColors(True)
        self.files_table.setShowGrid(False)
        self.files_table.verticalHeader().setDefaultSectionSize(38)
        self.files_table.setColumnCount(10)
        self.files_table.setHorizontalHeaderLabels([
            "⭐ WOW", "Fișier", "Tip", "Categorie / Rol", "Dispozitiv", "Oră Start", "Durată", "Timecode", "Culoare DaVinci",
            "🎬 Scenariu (peste AI)"
        ])
        self.files_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.files_table.setColumnWidth(0, 65)
        self.files_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.files_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        files_layout.addWidget(self.files_table)

        self.tab_widget.addTab(tab_files, "03  Fișiere")
        self.tab_widget.setTabToolTip(2, "Revizuiește materialul scanat și marchează clipurile WOW")

        # TAB 4: Ghid DaVinci Resolve & Jurnal
        tab_log = QWidget()
        log_layout = QVBoxLayout(tab_log)

        info_box = QLabel(
            "<b>Cum arată proiectul în DaVinci Resolve:</b><br>"
            "1. <b>Media Pool:</b> clipurile și sunetele se importă direct în rădăcină, din locul lor de pe disc. Singurul folder creat este "
            f"<code>{TIMELINES_BIN}</code>, cu toate timeline-urile.<br>"
            "2. <b>Smart Bins pe momente:</b> fiecare clip și fiecare sunet are la <i>Keywords</i> numele momentului; clipurile ⭐ WOW și sunetele "
            f"înregistrate odată cu ele au în plus <code>{WOW_KEYWORD}</code>. Culoarea momentului e Clip Color (WOW = Green).<br>"
            "3. <b>Unde le găsiți:</b> în Media Pool, panoul <i>Smart Bins › Keywords</i> (DaVinci Resolve 21 le face singur, fără nicio setare). "
            "Dacă panoul e mic, trageți-i marginea de sus ca să vedeți lista.<br>"
            "4. <b>Timeline separat pe moment</b> (tab-ul 02 Momente, ultima coloană): nimic bifat = fără; <b>Sincronizat</b> = clipurile la ora lor, "
            "sunete întregi; <b>Lipite</b> = clipurile unul după altul, fiecare sunet tăiat cât clipul lui."
        )
        info_box.setStyleSheet("background-color: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 9px; padding: 12px; color: #18181B;")
        log_layout.addWidget(info_box)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        log_layout.addWidget(self.log_text)

        self.tab_widget.addTab(tab_log, "04  Ghid")
        self.tab_widget.setTabToolTip(3, "Jurnal de execuție și ghid de import în DaVinci Resolve")

        # TAB 5 (v8.3.0): Antrenare din filme de referință
        self.train_panel = TrainPanel(self, FFMPEG_BIN, self.log)
        self.tab_widget.addTab(self.train_panel, "05  🎓 Antrenare")
        self.tab_widget.setTabToolTip(4, "Învață stilul de montaj din filmele tale de referință (local, fără culoare / expunere)")

        self.tab_widget.setMinimumHeight(190)
        main_layout.addWidget(self.tab_widget, 1)

        # Timeline options are grouped into two rows so the controls remain readable.
        tl_box = QGroupBox("02   TIMELINE DAVINCI RESOLVE")
        tl_box.setObjectName("surfaceCard")
        tl_layout = QVBoxLayout(tl_box)
        tl_layout.setSpacing(8)

        timeline_row = QHBoxLayout()
        timeline_row.setSpacing(9)
        self.tl_check = QCheckBox("Creează și acest timeline")
        self.tl_check.setChecked(True)
        self.tl_check.setToolTip("Debifat: se sare peste timeline-ul mare (Timeline_Sincron); se creează doar timeline-urile "
                                 "bifate (Highlights, Best Moment, cele separate pe momente).")
        timeline_row.addWidget(self.tl_check)
        timeline_row.addWidget(QLabel("Nume timeline"))
        self.tl_name_edit = QLineEdit("Timeline_Sincron")
        self.tl_name_edit.setMinimumWidth(130)
        timeline_row.addWidget(self.tl_name_edit, 1)

        timeline_row.addWidget(QLabel("Sincronizare"))
        self.tl_sync_combo = QComboBox()
        self.tl_sync_combo.addItem("🕒 Timecode (TC)", SYNC_TIMECODE)
        self.tl_sync_combo.addItem("🔊 Waveform", SYNC_WAVEFORM)
        self.tl_sync_combo.addItem("🕒 + 🔊 TC + Waveform (recomandat)", SYNC_COMBINED)
        self.tl_sync_combo.addItem("🗓 Metadate (fallback)", SYNC_METADATA)
        self.tl_sync_combo.setCurrentIndex(2)
        self.tl_sync_combo.setToolTip(
            "TC folosește timecode-ul SMPTE și BWF time_reference când există. Waveform aliniază ceasurile "
            "dispozitivelor prin corelare audio. Modul combinat păstrează TC/BWF ca reper și folosește waveform "
            "pentru decalajele dintre dispozitive. TC-only e recomandat când toate aparatele au fost jam-sync."
        )
        timeline_row.addWidget(self.tl_sync_combo, 1)

        timeline_row.addWidget(QLabel("Sursă audio de bază"))
        self.tl_master_combo = QComboBox()
        for label, key in [("Lavaliere", "Lavaliere"), ("Recorder DJ", "Recorder_DJ"),
                           ("Recorder Ambiental", "Recorder_Ambiental"), ("Oricare", "Orice")]:
            self.tl_master_combo.addItem(label, key)
        self.tl_master_combo.setToolTip("Prioritizează categoria audio la alegerea reperelor waveform. "
                                        "Pozițiile clipurilor aceleiași camere/înregistrări rămân legate de același ceas.")
        timeline_row.addWidget(self.tl_master_combo, 1)
        tl_layout.addLayout(timeline_row)

        audio_row = QHBoxLayout()
        audio_row.setSpacing(10)
        audio_row.addWidget(QLabel("Pauză între grupuri și Drona"))
        self.tl_gap_spin = QSpinBox()
        self.tl_gap_spin.setRange(0, 120)
        self.tl_gap_spin.setValue(2)
        self.tl_gap_spin.setSuffix(" s")
        self.tl_gap_spin.setToolTip("Spațiul gol dintre eveniment, sunetele fără video, clipurile fără sunet și clipurile de dronă. "
                                    "Momentele se așază după ora la care s-a filmat, deci pauza nu le mută.")
        audio_row.addWidget(self.tl_gap_spin)

        self.tl_cam_audio_check = QCheckBox("Sunetul camerelor pe piste separate")
        self.tl_cam_audio_check.setChecked(True)
        audio_row.addWidget(self.tl_cam_audio_check)

        audio_row.addWidget(QLabel("Canal audio cameră"))
        self.tl_cam_channel_spin = QSpinBox()
        self.tl_cam_channel_spin.setRange(1, 16)
        self.tl_cam_channel_spin.setValue(1)
        self.tl_cam_channel_spin.setPrefix("CH ")
        self.tl_cam_channel_spin.setToolTip("Canalul din fișierul camerei care se pune pe stânga și dreapta (stereo), "
                                            "pe pista audio cu același număr ca pista video a camerei.")
        audio_row.addWidget(self.tl_cam_channel_spin)

        self.tl_ltc_check = QCheckBox("Ignoră canalul cu timecode (LTC)")
        self.tl_ltc_check.setChecked(True)
        self.tl_ltc_check.setToolTip("Detectează automat canalul de pe cameră care conține timecode (LTC) și "
                                     "importă sunetul stereo cu canalul normal pus și pe stânga, și pe dreapta.")
        audio_row.addWidget(self.tl_ltc_check)
        self.tl_fine_check = QCheckBox("Aliniere fină audio (±0.2 s)")
        self.tl_fine_check.setChecked(True)
        self.tl_fine_check.setToolTip("După sincronizarea pe grupuri, ajustează fiecare fișier audio extern față de sunetul camerei "
                                      "(corectează deriva ceasurilor recorderelor). Doar în modurile cu waveform.")
        audio_row.addWidget(self.tl_fine_check)
        audio_row.addStretch()
        tl_layout.addLayout(audio_row)

        main_duration_row = QHBoxLayout()
        self.tl_full_clip_check = QCheckBox("Clip complet pentru fiecare fișier")
        self.tl_full_clip_check.setChecked(True)
        self.tl_full_clip_check.setToolTip("Pune fiecare clip video complet pe timeline. Debifează pentru a limita cât se pune din fiecare clip. Sunetele separate au căsuțele lor, mai jos.")
        main_duration_row.addWidget(self.tl_full_clip_check)
        main_duration_row.addSpacing(16)
        main_duration_row.addWidget(QLabel("Durată maximă segment"))
        self.tl_clip_max_spin = QSpinBox()
        self.tl_clip_max_spin.setRange(2, 600)
        self.tl_clip_max_spin.setValue(10)
        self.tl_clip_max_spin.setSuffix(" s")
        self.tl_clip_max_spin.setToolTip("Plafonează segmentul plasat pe timeline la 2 secunde–10 minute. Fișierul original rămâne neschimbat.")
        self.tl_clip_max_spin.setEnabled(False)
        main_duration_row.addWidget(self.tl_clip_max_spin)
        main_duration_row.addSpacing(16)
        self.tl_drone_check = QCheckBox("Momentul Drona la sfârșit")
        self.tl_drone_check.setChecked(True)
        self.tl_drone_check.setToolTip("Pune clipurile din folderul „Drona” la sfârșitul acestui timeline, lipite unul de altul, "
                                       "după o mică pauză. Nu intră în Highlight-uri și nici în Best Moment.")
        main_duration_row.addWidget(self.tl_drone_check)
        main_duration_row.addStretch()
        self.tl_full_clip_check.toggled.connect(lambda checked: self.tl_clip_max_spin.setEnabled(not checked))
        tl_layout.addLayout(main_duration_row)

        sound_row = QHBoxLayout()
        sound_row.setSpacing(10)
        sound_title = QLabel("Sunet întreg")
        sound_title.setToolTip("Bifat: înregistrarea rămâne netăiată, de la cap la coadă.\nDebifat: sunetul rămâne doar sub clipurile "
                               "video, tăiat la marginile lor.\nDoar în acest timeline; locul sunetului nu se schimbă.")
        sound_row.addWidget(sound_title)
        self.sound_grid = QGridLayout()
        self.sound_grid.setHorizontalSpacing(18)
        self.sound_grid.setVerticalSpacing(6)
        self.sound_hint = QLabel("Sursele de sunet apar aici după scanare.")
        self.sound_grid.addWidget(self.sound_hint, 0, 0)
        sound_row.addLayout(self.sound_grid)
        self.sound_all_btn = QPushButton("Toate întregi")
        self.sound_none_btn = QPushButton("Toate cât clipul")
        for button, state in ((self.sound_all_btn, True), (self.sound_none_btn, False)):
            button.setEnabled(False)
            button.clicked.connect(lambda _checked=False, on=state: self.set_all_sounds(on))
            sound_row.addWidget(button)
        sound_row.addStretch()
        tl_layout.addLayout(sound_row)
        self.sound_checks = {}             # sursă de sunet -> căsuța ei
        self.tl_close_gaps_check = QCheckBox("Scoate golurile dintre filmări (clipurile lipite, în ordinea filmării)")
        self.tl_close_gaps_check.setChecked(False)
        self.tl_close_gaps_check.setToolTip(
            "Bifat: în acest timeline se scot pauzele în care nu filmează nicio cameră. Cu o singură cameră clipurile ies lipite "
            "unul după altul; cu mai multe camere, ce se filmează deodată rămâne sincronizat, una sub alta.\n"
            "Sunetele separate se taie cât clipurile de deasupra și se leagă de ele (căsuțele „Sunet întreg” nu se mai folosesc).\n"
            "Debifat: clipurile stau la ora lor reală, cu pauzele dintre ele.")
        self.tl_close_gaps_check.toggled.connect(self._close_gaps_toggled)
        tl_layout.addWidget(self.tl_close_gaps_check)
        main_layout.addWidget(tl_box)

        hl_box = QGroupBox("03   HIGHLIGHT-URI · timeline scurt, fără gap")
        hl_box.setObjectName("surfaceCard")
        hl_outer = QVBoxLayout(hl_box)
        hl_layout = QHBoxLayout()
        hl_outer.addLayout(hl_layout)
        self.hl_check = QCheckBox("Creează și acest timeline")
        self.hl_check.setChecked(True)
        hl_layout.addWidget(self.hl_check)
        hl_layout.addSpacing(10)
        hl_layout.addWidget(QLabel("Nume:"))
        self.hl_name_edit = QLineEdit("Timeline_Highlights")
        self.hl_name_edit.setMinimumWidth(150)
        hl_layout.addWidget(self.hl_name_edit)
        hl_layout.addSpacing(10)
        hl_info = QLabel("Alege clipuri din fiecare moment, bucăți de la 1,5 s până la „Max. segment”")
        hl_info.setWordWrap(True)
        hl_layout.addWidget(hl_info, 1)
        hl_layout.addWidget(QLabel("Durată timeline:"))
        self.hl_total_spin = self._total_duration_spin(3.0)
        hl_layout.addWidget(self.hl_total_spin)
        hl_layout.addSpacing(10)
        hl_layout.addWidget(QLabel("Max. segment:"))
        self.hl_clip_max_spin = QSpinBox()
        self.hl_clip_max_spin.setRange(2, 600)
        self.hl_clip_max_spin.setValue(3)
        self.hl_clip_max_spin.setSuffix(" s")
        self.hl_clip_max_spin.setToolTip("Plafon maxim pentru fiecare secvență din timeline-ul de highlight-uri.")
        hl_layout.addWidget(self.hl_clip_max_spin)
        self.hl_single_check = QCheckBox("Un singur track video")
        self.hl_single_check.setChecked(False)
        self.hl_single_check.setToolTip(
            "Bifat: toate bucățile stau pe V1, una după alta (sunetul camerei pe A1).\n"
            "Momentele TOT își păstrează camerele care filmează deodată una sub alta (V1, V2).\n"
            "Nebifat: 3 piste video, ca până acum (momentul propriu / vecin apropiat / vecin îndepărtat).")
        hl_layout.addSpacing(10)
        hl_layout.addWidget(self.hl_single_check)
        # v8.4.0: Highlights pe muzică (beat-uri + secțiuni, pe CPU)
        hl_music = QHBoxLayout()
        self.hl_music_paths = []
        self.hl_music_btn = QPushButton("🎵 Muzica (max 4) …")
        self.hl_music_btn.setToolTip("Alege melodia pentru Highlights (rămâne pe disc; în Resolve intră pe pista „Muzica”).\n"
                                     "Programul îi găsește beat-urile, măsurile și secțiunile (intro / build-up / refren / outro) "
                                     "pe procesor, apoi tăie clipurile pe beat.")
        self.hl_music_btn.clicked.connect(self.choose_music)
        hl_music.addWidget(self.hl_music_btn)
        self.hl_music_clear_btn = QPushButton("✖")
        self.hl_music_clear_btn.setMaximumWidth(34)
        self.hl_music_clear_btn.setToolTip("Fără muzică: Highlights ca până acum")
        self.hl_music_clear_btn.clicked.connect(lambda: self.set_music([]))
        hl_music.addWidget(self.hl_music_clear_btn)
        self.hl_music_label = QLabel("fără muzică (Highlights ca până acum)")
        hl_music.addWidget(self.hl_music_label, 1)
        self.hl_music_length_check = QCheckBox("Durata = melodia")
        self.hl_music_length_check.setChecked(True)
        self.hl_music_length_check.setToolTip("Bifat: timeline-ul durează cât melodia, ultimul plan se termină odată cu ea.\n"
                                              "Nebifat: durata din „Durată timeline”.")
        hl_music.addWidget(self.hl_music_length_check)
        self.hl_recipe_check = QCheckBox("Aplică rețeta de secvențe Highlights")
        self.hl_recipe_check.setChecked(False)
        self.hl_recipe_check.setToolTip("Implicit debifat. Bifat (cu muzică): cât primește fiecare moment se ia din "
                                        "filmele de referință.")
        hl_music.addWidget(self.hl_recipe_check)
        self.hl_course_check = QCheckBox("Stil Regie Curs (Valuri emoționale, Chirurgie muzică, Spirală)")
        self.hl_course_check.setChecked(False)
        self.hl_course_check.setToolTip("Implicit debifat. Bifat (cu muzică): hook, final în crescendo, chirurgia muzicii "
                                        "și fără hore peste melodie.")
        hl_music.addWidget(self.hl_course_check)
        hl_music.addWidget(QLabel("Muzica sub vorbe:"))
        self.hl_duck_spin = QSpinBox()
        self.hl_duck_spin.setRange(-30, 0)
        self.hl_duck_spin.setValue(-24)
        self.hl_duck_spin.setSuffix(" dB")
        self.hl_duck_spin.setToolTip("Cât coboară muzica sub un Speech (0 = deloc).")
        hl_music.addWidget(self.hl_duck_spin)
        self.hl_speeches = ()
        hl_music.addWidget(QLabel("Stil montaj:"))
        self.hl_style_combo = QComboBox()
        self.hl_style_combo.addItems(["Standard", "Profil antrenat (Aenaon — alert)"])
        self.hl_style_combo.setToolTip("Standard: ritmul de până acum. Profil antrenat: durate învățate din referințe (panoul 05), cu cel "
                                       "mult 3 cadre scurte la rând. Se aplică la Highlights și Best Moment; Film Principal nu se schimbă. "
                                       "Cu profilul ales, „Max. segment” din Highlights e înlocuit de planul lung învățat.")
        hl_music.addWidget(self.hl_style_combo)
        self.hl_speech_btn = QPushButton("🎤 Speech-uri …")
        self.hl_speech_btn.setToolTip("Alege discursurile / jurămintele (din transcrierile Film Principal, deja în cache) care intră "
                                      "pe pista „Vorbe”, la început de măsură; muzica coboară sub ele.")
        self.hl_speech_btn.clicked.connect(self.choose_speeches)
        hl_music.addWidget(self.hl_speech_btn)
        self.hl_cam_off_check = QCheckBox("Sonor doar Muzica și Vorbe")
        self.hl_cam_off_check.setChecked(True)
        self.hl_cam_off_check.setToolTip("Cu muzică: sunetul camerelor și al celorlalte recordere rămâne în timeline, dar pe Mute.")
        hl_music.addWidget(self.hl_cam_off_check)
        hl_outer.addLayout(hl_music)
        self.hl_details_check = QCheckBox("Maxim 3 detalii/decoruri pe moment")
        self.hl_details_check.setChecked(True)
        self.hl_details_check.setToolTip("Highlights pe muzică: cel mult 3 cadre fără oameni (bomboane, decor, verighete ...) pe moment; "
                                         "restul timpului trece la momentele cu acțiune. Clipurile neanalizate încă se analizează "
                                         "cu AI local la prima generare. Debifat: fără limită.")
        hl_outer.addWidget(self.hl_details_check)
        main_layout.addWidget(hl_box)

        bm_box = QGroupBox("04   BEST MOMENT · selecție concentrată pe zone")
        bm_box.setObjectName("surfaceCard")
        bm_layout = QHBoxLayout(bm_box)
        self.bm_check = QCheckBox("Creează și acest timeline")
        self.bm_check.setChecked(True)
        bm_layout.addWidget(self.bm_check)
        bm_layout.addSpacing(10)
        bm_layout.addWidget(QLabel("Nume:"))
        self.bm_name_edit = QLineEdit("Best_Moment")
        self.bm_name_edit.setMinimumWidth(150)
        bm_layout.addWidget(self.bm_name_edit)
        bm_layout.addSpacing(10)
        bm_info = QLabel("Alege clipuri din fiecare moment · limita mai mică din tabelul „Momente” se păstrează")
        bm_info.setWordWrap(True)
        bm_layout.addWidget(bm_info, 1)
        bm_layout.addWidget(QLabel("Durată timeline:"))
        self.bm_total_spin = self._total_duration_spin(15.0)
        bm_layout.addWidget(self.bm_total_spin)
        bm_layout.addSpacing(10)
        bm_layout.addWidget(QLabel("Max. segment:"))
        self.bm_clip_max_spin = QSpinBox()
        self.bm_clip_max_spin.setRange(2, 600)
        self.bm_clip_max_spin.setValue(4)
        self.bm_clip_max_spin.setSuffix(" s")
        self.bm_clip_max_spin.setToolTip("Plafon maxim pentru fiecare secvență Best Moment; valorile mai mici din tabelul de momente se păstrează.")
        bm_layout.addWidget(self.bm_clip_max_spin)
        self.bm_single_check = QCheckBox("Un singur track video")
        self.bm_single_check.setChecked(False)
        self.bm_single_check.setToolTip(self.hl_single_check.toolTip())
        bm_layout.addSpacing(10)
        bm_layout.addWidget(self.bm_single_check)
        self.bm_music_check = QCheckBox("🎵 Cu muzica de la Highlights")
        self.bm_music_check.setToolTip("Best Moment tăiat pe beat-urile aceleiași melodii (alege-o în caseta 03).")
        bm_layout.addSpacing(10)
        bm_layout.addWidget(self.bm_music_check)
        main_layout.addWidget(bm_box)

        film_box = QGroupBox("05   🎬 FILM PRINCIPAL · din vorbire (Whisper local, pe placa video)")
        film_box.setObjectName("surfaceCard")
        film_outer = QVBoxLayout(film_box)
        film_layout = QHBoxLayout()
        film_outer.addLayout(film_layout)
        film_layout.addWidget(QLabel("Nume:"))
        self.film_name_edit = QLineEdit(film.FilmOptions.name)
        self.film_name_edit.setMinimumWidth(190)
        film_layout.addWidget(self.film_name_edit)
        film_layout.addSpacing(10)
        film_layout.addWidget(QLabel("Durată:"))
        self.film_min_spin = QSpinBox()
        self.film_min_spin.setRange(5, 120)
        self.film_min_spin.setValue(25)
        self.film_min_spin.setSuffix(" min")
        self.film_max_spin = QSpinBox()
        self.film_max_spin.setRange(5, 120)
        self.film_max_spin.setValue(30)
        self.film_max_spin.setSuffix(" min")
        film_layout.addWidget(self.film_min_spin)
        film_layout.addWidget(QLabel("–"))
        film_layout.addWidget(self.film_max_spin)
        film_layout.addSpacing(10)
        film_layout.addWidget(QLabel("Model:"))
        self.film_model_combo = QComboBox()
        self.film_model_combo.addItems(list(film.MODELS))
        film_layout.addWidget(self.film_model_combo)
        film_layout.addSpacing(10)
        film_layout.addWidget(QLabel("Cununie:"))
        self.film_ceremony_combo = QComboBox()
        for key, label in film.CEREMONIES:
            self.film_ceremony_combo.addItem(label, key)
        self.film_ceremony_combo.setToolTip("După ce caută momentele slujbei în transcriere (verighetele, încununarea, "
                                            "Isaia / jurămintele…).\nAutomat = ghicește din cuvintele preotului.")
        film_layout.addWidget(self.film_ceremony_combo)
        film_layout.addWidget(QLabel("Profil de stil:"))
        self.film_profile_combo = QComboBox()
        self.film_profile_combo.addItem("Fără profil", None)
        self.film_profile_combo.addItem("Film Principal (învățat)", "film_principal")
        self.film_profile_combo.setToolTip("Aplică parametrii învățați din filmele tale de referință (tab 05). Fără profil = "
                                           "ca până acum. Ce schimbi tu în fereastră rămâne.")
        film_layout.addWidget(self.film_profile_combo)
        film_layout.addWidget(QLabel("Biserica:"))
        self.film_church_spin = QSpinBox()
        self.film_church_spin.setRange(1, 60)
        self.film_church_spin.setValue(7)
        self.film_church_spin.setSuffix(" min")
        self.film_church_spin.setToolTip("Cât din biserică intră în film: întâi momentele principale ale slujbei.")
        film_layout.addWidget(self.film_church_spin)
        self.film_rituals_btn = QPushButton("✏ Cuvintele slujbei")
        self.film_rituals_btn.setToolTip("Deschide ritualuri_cununie.json: frazele după care se recunoaște fiecare moment "
                                         "al slujbei.\nPoți adăuga fraze noi (fără diacritice); programul le învață.")
        self.film_rituals_btn.clicked.connect(self.open_rituals_file)
        film_layout.addWidget(self.film_rituals_btn)
        film_info = QLabel("Fiecare moment primește o parte; biserica din momentele slujbei; dansul / tortul și 🟡 Cuprins "
                           "întregi")
        film_info.setWordWrap(True)
        film_layout.addWidget(film_info, 1)
        self.film_btn = QPushButton("🎬 Generează Film Principal (30 min)")
        self.film_btn.setEnabled(False)
        self.film_btn.setToolTip("Transcrierea rulează separat, prin Python 3.13 cu faster-whisper, pe placa video; nimic nu "
                                 "pleacă de pe PC.\nCreează un timeline NOU în DaVinci Resolve; cele existente nu se ating.")
        self.film_btn.clicked.connect(self.start_film_principal)
        film_layout.addWidget(self.film_btn)
        film_row2 = QHBoxLayout()                                        # v8.7.0
        self.film_songs = []
        self.film_music_btn = QPushButton("🎵 Muzica de fundal …")
        self.film_music_btn.setToolTip("Una sau mai multe melodii, puse una după alta și reluate până la sfârșit.")
        self.film_music_btn.clicked.connect(self.choose_film_music)
        film_row2.addWidget(self.film_music_btn)
        clear_music = QPushButton("✖")
        clear_music.clicked.connect(lambda: self.set_film_music([]))
        film_row2.addWidget(clear_music)
        self.film_music_label = QLabel("fără muzică")
        film_row2.addWidget(self.film_music_label)
        self.film_music_folder, self.film_moment_music = "", {}
        self.film_moment_music_btn = QPushButton("🎶 Muzică pe momente …")
        self.film_moment_music_btn.setToolTip("Melodie separată pentru Pregătiri, First Look și Ședința foto, din "
                                              "folderul tău cu muzică licențiată.")
        self.film_moment_music_btn.clicked.connect(self.choose_moment_music)
        film_row2.addWidget(self.film_moment_music_btn)
        film_row2.addWidget(QLabel("Muzica sub vorbe:"))
        self.film_duck_spin = QSpinBox()
        self.film_duck_spin.setRange(-30, 0)
        self.film_duck_spin.setValue(-24)
        self.film_duck_spin.setSuffix(" dB")
        film_row2.addWidget(self.film_duck_spin)
        self.film_react_check = QCheckBox("Reacții J-Cut / L-Cut")
        self.film_react_check.setChecked(True)
        film_row2.addWidget(self.film_react_check)
        self.film_dance_check = QCheckBox("Momente de dans scurte (stil Long Form, max 3.5 min)")
        self.film_dance_check.setChecked(True)
        self.film_recipe_check = QCheckBox("Aplică rețeta de secvențe Long Film")
        self.film_recipe_check.setChecked(False)
        self.film_recipe_check.setToolTip("Implicit debifat. Bifat: ponderea momentelor, tiparul larg / mediu / detaliu "
                                          "și alternanța Mireasă ↔ Mire din filmele de referință.")
        film_row2.addWidget(self.film_recipe_check)
        self.film_course_check = QCheckBox("Stil Regie Curs (Valuri emoționale, Chirurgie muzică, Spirală)")
        self.film_course_check.setChecked(False)
        self.film_course_check.setToolTip("Implicit debifat. Bifat: hook la început, final în crescendo, blocuri vizuale "
                                          "după vorbire lungă, B-roll pe V2, amintiri peste jurăminte și la primul dans,\n"
                                          "muzică decalată față de imagine și fără muzică peste hore.")
        film_row2.addWidget(self.film_course_check)
        self.film_dance_check.setToolTip("Dansul nu mai intră întreg: planuri scurte peste sunetul continuu din sală / DJ, "
                                         "fără muzică de fundal.")
        film_row2.addWidget(self.film_dance_check)
        film_row2.addStretch(1)
        self.film_learn_btn = QPushButton("🧠 Învață din montajul meu")
        self.film_learn_btn.setToolTip("Citește timeline-ul „02_Film_Principal…” din proiectul deschis, după ce l-ai "
                                       "editat, îl compară cu planul generat și actualizează profilul de stil.\n"
                                       "Nu schimbă nimic în Resolve.")
        self.film_learn_btn.clicked.connect(self.learn_from_my_edit)
        film_row2.addWidget(self.film_learn_btn)
        film_outer.addLayout(film_row2)
        main_layout.addWidget(film_box)

        # 4. Bara de Jos: Butoane Acțiune & Progres
        bottom_box = QHBoxLayout()
        bottom_box.setSpacing(9)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(28)
        bottom_box.addWidget(self.progress_bar, 1)

        self.scan_apply_btn = QPushButton("🔍 1. Scanează și Aplică")
        self.scan_apply_btn.setObjectName("scanBtn")
        self.scan_apply_btn.clicked.connect(self.scan_and_apply_schedule)
        bottom_box.addWidget(self.scan_apply_btn)

        self.execute_btn = QPushButton("📥 2. Importă în DaVinci Resolve")
        self.execute_btn.setObjectName("primaryBtn")
        self.execute_btn.setEnabled(False)
        self.execute_btn.setToolTip("Importă clipurile și sunetele momentelor în proiectul deschis, cu Keywords (Smart Bins) și culori.\n"
                                    "Nu creează timeline-uri; butonul 3 face și importul, dacă nu l-ai făcut înainte.")
        self.execute_btn.clicked.connect(self.start_execution)
        bottom_box.addWidget(self.execute_btn)

        self.timeline_btn = QPushButton("🎞 3. Timeline în DaVinci Resolve")
        self.timeline_btn.setObjectName("resolveBtn")
        self.timeline_btn.setEnabled(False)
        self.timeline_btn.setToolTip("Creează în DaVinci Resolve un timeline liniar cu toate fișierele, "
                                     "sincronizat cu sunetul de lavalieră / recordere. "
                                     "Necesită DaVinci Resolve Studio pornit.")
        self.timeline_btn.clicked.connect(self.start_timeline_build)
        bottom_box.addWidget(self.timeline_btn)

        self.cancel_btn = QPushButton("⛔ Anulează")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setToolTip("Oprește operația în curs (scanare, import sau construirea timeline-ului).\n"
                                   "Ce s-a importat deja rămâne în Media Pool; nu se șterge nimic.")
        self.cancel_btn.clicked.connect(self.request_cancel)
        bottom_box.addWidget(self.cancel_btn)

        bottom_box.setContentsMargins(22, 8, 22, 16)
        outer_layout.addLayout(bottom_box)
        for field in canvas.findChildren(QAbstractSpinBox) + canvas.findChildren(QComboBox):
            field.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            field.installEventFilter(self)

        self.log("Aplicație gata. Fișierele rămân pe loc; momentele devin Smart Bins în DaVinci Resolve.")

    @staticmethod
    def _total_duration_spin(default_minutes: float) -> QDoubleSpinBox:
        """Durata întregului timeline (2,5–30 min); programul alege atâtea clipuri cât să o umple."""
        spin = QDoubleSpinBox()
        spin.setRange(2.5, 30.0)
        spin.setSingleStep(0.5)
        spin.setDecimals(1)
        spin.setValue(default_minutes)
        spin.setSuffix(" min")
        spin.setToolTip("Cât să dureze tot timeline-ul, între 2,5 și 30 de minute. Dacă materialul nu ajunge, "
                        "timeline-ul iese mai scurt și ți se spune la final.")
        return spin

    def _confirm(self, title: str, text: str, yes_text: str = "Continuă") -> bool:
        """Confirmare în care Enter / Esc / X înseamnă ANULEAZĂ; trebuie apăsat explicit pe butonul de pornire."""
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(text)
        yes_btn = box.addButton(yes_text, QMessageBox.ButtonRole.AcceptRole)
        cancel_btn = box.addButton("Anulează", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.setEscapeButton(cancel_btn)
        box.exec()
        return box.clickedButton() is yes_btn

    def _active_thread(self):
        for attr in ("scanner_thread", "clock_thread", "exec_thread", "timeline_thread", "ai_thread", "ai_learn_thread",
                     "roles_thread", "film_thread", "train_thread"):
            th = getattr(self, attr, None)
            if th is not None and th.isRunning():
                return attr, th
        return None, None

    def _set_cancel_enabled(self, on: bool):
        self.cancel_btn.setEnabled(on)
        self.cancel_btn.setText("⛔ Anulează")

    def request_cancel(self):
        attr, th = self._active_thread()
        if th is None:
            self._set_cancel_enabled(False)
            return
        th.cancel()
        self.cancel_btn.setEnabled(False)
        if attr == "timeline_thread" and getattr(th, "_resolve_started", False):
            self.cancel_btn.setText("⛔ Se anulează ...")
            self.log("⛔ Anulare cerută: construirea în DaVinci Resolve se oprește la următorul lot de clipuri; "
                     "timeline-ul neterminat rămâne cu sufixul _ANULAT, restul nu mai pornesc.")
        else:
            self.cancel_btn.setText("⛔ Se anulează ...")
            self.log("⛔ Anulare cerută ...")

    def log(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")

    def show_help(self):
        """Ghidul complet, în română sau engleză."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Help / Ajutor — Organizare Media 8.9.0")
        dlg.resize(980, 760)
        lay = QVBoxLayout(dlg)
        top = QHBoxLayout()
        ro_btn, en_btn = QPushButton("🇷🇴  Română"), QPushButton("🇬🇧  English")
        for b in (ro_btn, en_btn):
            b.setCheckable(True)
            top.addWidget(b)
        top.addStretch()
        lay.addLayout(top)
        view = QTextBrowser()
        view.setOpenExternalLinks(False)
        lay.addWidget(view, 1)

        def show(lang):
            view.setHtml(HELP_EN if lang == "en" else HELP_RO)
            ro_btn.setChecked(lang == "ro")
            en_btn.setChecked(lang == "en")
        ro_btn.clicked.connect(lambda: show("ro"))
        en_btn.clicked.connect(lambda: show("en"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)
        show("ro")
        self._help_dialog = dlg                 # pentru teste
        dlg.show()

    def closeEvent(self, event):
        self._save_timer.stop()
        self.save_program()
        super().closeEvent(event)

    def browse_source(self):
        folder = QFileDialog.getExistingDirectory(self, "Selectează Folderul Sursă", self.src_edit.text())
        if folder:
            self.src_edit.setText(folder)
            self.on_source_changed(folder)

    def create_color_combo(self, selected_color="Orange"):
        cb = QComboBox()
        for cname, hex_code in DAVINCI_COLORS.items():
            cb.addItem(create_color_icon(hex_code), cname, cname)
        idx = cb.findText(selected_color)
        if idx >= 0:
            cb.setCurrentIndex(idx)
        return cb

    def add_schedule_row(self, name="Moment Nou", start_time_str="12:00", v_cue="", lav_cue="", dj_cue="", amb_cue="", color="Orange"):
        row = self.schedule_table.rowCount()
        self.schedule_table.insertRow(row)

        name_edit = QLineEdit(name)
        self.schedule_table.setCellWidget(row, 0, name_edit)

        time_edit = QTimeEdit()
        time_edit.setDisplayFormat("HH:mm:ss")
        if start_time_str and ":" in start_time_str:
            parts = start_time_str.split(":")
            h = int(parts[0]) if len(parts) > 0 else 12
            m = int(parts[1]) if len(parts) > 1 else 0
            sec = int(parts[2]) if len(parts) > 2 else 0
            time_edit.setTime(QTime(h, m, sec))
        else:
            time_edit.setTime(QTime(0, 0))
        self.schedule_table.setCellWidget(row, 1, time_edit)

        v_edit = QLineEdit(v_cue)
        v_edit.setPlaceholderText("C0001 / DSC0001")
        self.schedule_table.setCellWidget(row, 2, v_edit)

        lav_edit = QLineEdit(lav_cue)
        lav_edit.setPlaceholderText("LAV_01 / CAM-089")
        self.schedule_table.setCellWidget(row, 3, lav_edit)

        dj_edit = QLineEdit(dj_cue)
        dj_edit.setPlaceholderText("DJ_01 / TASCAM_01")
        self.schedule_table.setCellWidget(row, 4, dj_edit)

        amb_edit = QLineEdit(amb_cue)
        amb_edit.setPlaceholderText("H2N_01 / ZOOM_01")
        self.schedule_table.setCellWidget(row, 5, amb_edit)

        color_cb = self.create_color_combo(color)
        self.schedule_table.setCellWidget(row, 6, color_cb)

        del_btn = QPushButton("✖")
        del_btn.setStyleSheet("color: #B91C1C; font-weight: bold;")
        del_btn.clicked.connect(lambda _, r=row: self.delete_schedule_row(r))
        self.schedule_table.setCellWidget(row, 7, del_btn)

        for w in (name_edit, v_edit, lav_edit, dj_edit, amb_edit):
            w.textEdited.connect(self.schedule_changed)
        time_edit.timeChanged.connect(self.schedule_changed)
        color_cb.currentIndexChanged.connect(self.schedule_changed)
        self.schedule_changed()

    def delete_schedule_row(self, row):
        sender = self.sender()
        if sender:
            for r in range(self.schedule_table.rowCount()):
                if self.schedule_table.cellWidget(r, 7) == sender:
                    self.schedule_table.removeRow(r)
                    self.schedule_changed()
                    return
        if row < self.schedule_table.rowCount():
            self.schedule_table.removeRow(row)
            self.schedule_changed()

    def clear_schedule(self):
        self.schedule_table.setRowCount(0)
        self.schedule_changed()

    # ---------- salvarea programului (tab 01) și a alegerilor din tab 02 ----------
    def schedule_changed(self, *_args):
        if not self._restoring:
            self._save_timer.start()

    def _schedule_rows(self) -> list:
        rows = []
        for s in self.get_schedule_slots_from_ui():
            rows.append({"name": s.name, "time": s.start_time_str, "video": s.start_video, "lav": s.start_lavaliere,
                         "dj": s.start_dj, "amb": s.start_ambiental, "color": s.color})
        return rows

    def _moment_choices(self) -> dict:
        """Alegerile din tab-ul 02, pe numele momentului: timeline separat și limitele Best Moment."""
        out = {}
        for row, c in enumerate(self.clusters):
            if c.is_drone:
                continue
            item = {"mode": c.timeline_mode, "whole": bool(c.keep_whole)}
            lo_w, hi_w = self.moments_table.cellWidget(row, 6), self.moments_table.cellWidget(row, 7)
            if isinstance(lo_w, QDoubleSpinBox) and isinstance(hi_w, QDoubleSpinBox):
                item["bm_min"], item["bm_max"] = lo_w.value(), hi_w.value()
            out[c.name] = item
        return out

    def save_program(self) -> bool:
        """Salvează tabelul de momente pentru folderul sursă curent (în profilul utilizatorului)."""
        if self._restoring:
            return False
        key = self._program_key or folder_key(self.src_edit.text())
        if not key:
            return False
        store = load_store()
        folders = store.setdefault("folders", {})
        entry = folders.setdefault(key, {})
        entry["rows"] = self._schedule_rows()
        if self.clusters:
            choices = entry.setdefault("moments", {})
            choices.update(self._moment_choices())
        entry["saved"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if key == folder_key(self.src_edit.text()):
            store["last_source"] = self.src_edit.text().strip()
        ok = write_store(store)
        if hasattr(self, "save_status"):
            self.save_status.setText(f"✔ Salvat automat la {datetime.now().strftime('%H:%M:%S')} pentru „{self.src_edit.text().strip()}”"
                                     if ok else "⚠ Nu am putut salva programul (vezi permisiunile folderului AppData).")
        return ok

    def restore_program(self, folder: str) -> bool:
        """Pune înapoi tabelul salvat pentru acest folder. False dacă nu există nimic salvat."""
        entry = load_store().get("folders", {}).get(folder_key(folder))
        if not entry or not entry.get("rows"):
            return False
        self._restoring = True
        try:
            self.schedule_table.setRowCount(0)
            for r in entry["rows"]:
                self.add_schedule_row(r.get("name", "Moment"), r.get("time", "12:00:00"), r.get("video", ""),
                                      r.get("lav", ""), r.get("dj", ""), r.get("amb", ""), r.get("color", "Orange"))
        finally:
            self._restoring = False
        self.save_status.setText(f"✔ Program salvat încărcat ({len(entry['rows'])} momente, salvat la {entry.get('saved', '?')}).")
        self.log(f"📂 Am încărcat programul salvat pentru „{folder}”: {len(entry['rows'])} momente.")
        return True

    def saved_choices(self) -> dict:
        return load_store().get("folders", {}).get(folder_key(self.src_edit.text()), {}).get("moments", {})

    def on_source_changed(self, folder: str):
        key = folder_key(folder)
        if not key or key == self._program_key:
            return
        if self._save_timer.isActive():         # o modificare încă nesalvată merge la folderul vechi
            self._save_timer.stop()
            self.save_program()
        self._program_key = key
        if self.restore_program(folder):
            store = load_store()
            store["last_source"] = folder
            write_store(store)
            return
        self.save_program()                     # folder nou: tabelul de acum devine al lui

    def save_moments_file(self):
        """Scrie tabelul în fișierul text „Momente” din folderul sursă (doar după confirmare)."""
        src = self.src_edit.text().strip()
        if not src or not os.path.isdir(src):
            QMessageBox.warning(self, "Atenție", "Folderul sursă nu există, deci nu am unde scrie fișierul Momente.")
            return
        slots = [s for s in self.get_schedule_slots_from_ui() if s.name.strip()]
        if not slots:
            QMessageBox.warning(self, "Atenție", "Tabelul de momente e gol.")
            return
        found = find_moments_file(src)
        target = str(found) if found is not None else os.path.join(src, "Momente.txt")
        what = "Îl înlocuiesc" if os.path.exists(target) else "Îl creez"
        if not self._confirm("Salvează în fișierul Momente",
                             f"{what}:\n{target}\n\ncu {len(slots)} momente (ora + nume, câte unul pe linie).",
                             "Salvează"):
            return
        lines = ["# Momente - scris de Organizare Media. Un moment pe linie: ORA:MIN:SEC Nume"]
        for s in sorted(slots, key=lambda s: s.start_time_str):
            name = re.sub(r"^\d{1,3}_", "", s.name.strip())       # „01_” se pune la loc la citire
            lines.append(f"{s.start_time_str} {name}")
        try:
            with open(target, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
        except OSError as e:
            QMessageBox.critical(self, "Eroare", f"Nu am putut scrie fișierul:\n{e}")
            return
        self._moments_applied_for = target
        self._remember_moments_file(target)
        self.log(f"💾 Momente scrise în {target} ({len(slots)} momente).")
        QMessageBox.information(self, "Salvat", f"Am scris {len(slots)} momente în:\n{target}")

    def _moments_file_stamp(self, path: str) -> str:
        try:
            return f"{path}|{os.path.getmtime(path):.0f}"
        except OSError:
            return path

    def _remember_moments_file(self, path: str):
        store = load_store()
        entry = store.setdefault("folders", {}).setdefault(folder_key(self.src_edit.text()), {})
        entry["momente_file"] = self._moments_file_stamp(path)
        write_store(store)

    def load_sample_schedule(self):
        self.clear_schedule()
        sample = [
            ("01_Moment_13-13", "13:00", "C0149", "CAMERA -089", "", "", "Orange"),
            ("02_Moment_13-43", "13:30", "C0151", "CAMERA -091", "", "", "Tan"),
            ("03_Moment_14-21", "14:15", "C0153", "CAMERA -092", "", "", "Green"),
            ("04_Moment_15-47", "15:30", "C0155", "CAMERA -094", "", "", "Navy"),
            ("05_Moment_16-43", "16:30", "C0157", "CAMERA -096", "", "", "Purple"),
            ("06_Moment_17-20", "17:15", "C0158", "CAMERA -097", "", "", "Chocolate"),
        ]
        for name, t_str, v_cue, lav_cue, dj_cue, amb_cue, col in sample:
            self.add_schedule_row(name, t_str, v_cue, lav_cue, dj_cue, amb_cue, col)

    def load_wedding_preset(self):
        self.clear_schedule()
        wedding_moments = [
            ("01_Pregatiri_Mire", "11:00", "", "", "", "", "Orange"),
            ("02_Pregatiri_Mireasa", "12:30", "", "", "", "", "Apricot"),
            ("03_First_Look", "14:00", "", "", "", "", "Tan"),
            ("04_Cununie_Civila", "15:00", "", "", "", "", "Green"),
            ("05_Cununie_Religioasa", "16:30", "", "", "", "", "Navy"),
            ("06_Sedinta_Foto", "18:00", "", "", "", "", "Teal"),
            ("07_Receptie_Petrecere", "19:30", "", "", "", "", "Purple"),
            ("08_Dansul_Mirilor", "20:30", "", "", "", "", "Chocolate"),
            ("09_Tort_Traditii", "23:30", "", "", "", "", "Violet")
        ]
        for name, t_str, v, l, d, a, col in wedding_moments:
            self.add_schedule_row(name, t_str, v, l, d, a, col)
        self.log("Preset Nuntă încărcat!")

    def load_baptism_preset(self):
        self.clear_schedule()
        baptism_moments = [
            ("01_Acasa_Pregatiri", "11:30", "", "", "", "", "Lime"),
            ("02_Biserica_Slujba", "13:00", "", "", "", "", "Navy"),
            ("03_Sedinta_Foto_Parc", "14:45", "", "", "", "", "Green"),
            ("04_Petrecere_Restaurant", "16:30", "", "", "", "", "Orange"),
            ("05_Tort_Botez", "20:00", "", "", "", "", "Chocolate")
        ]
        for name, t_str, v, l, d, a, col in baptism_moments:
            self.add_schedule_row(name, t_str, v, l, d, a, col)
        self.log("Preset Botez încărcat!")

    def get_schedule_slots_from_ui(self) -> list[EventSlot]:
        slots = []
        for r in range(self.schedule_table.rowCount()):
            name_widget = self.schedule_table.cellWidget(r, 0)
            time_widget = self.schedule_table.cellWidget(r, 1)
            v_widget = self.schedule_table.cellWidget(r, 2)
            lav_widget = self.schedule_table.cellWidget(r, 3)
            dj_widget = self.schedule_table.cellWidget(r, 4)
            amb_widget = self.schedule_table.cellWidget(r, 5)
            color_widget = self.schedule_table.cellWidget(r, 6)

            name = name_widget.text().strip() if name_widget else f"Moment_{r+1}"
            time_str = time_widget.time().toString("HH:mm:ss") if time_widget else ""
            v_cue = v_widget.text().strip() if v_widget else ""
            lav_cue = lav_widget.text().strip() if lav_widget else ""
            dj_cue = dj_widget.text().strip() if dj_widget else ""
            amb_cue = amb_widget.text().strip() if amb_widget else ""
            color = color_widget.currentText() if color_widget else "Orange"

            slots.append(EventSlot(
                name=name,
                start_time_str=time_str,
                start_video=v_cue,
                start_lavaliere=lav_cue,
                start_dj=dj_cue,
                start_ambiental=amb_cue,
                color=color
            ))
        return slots

    def autofill_from_files(self):
        src = self.src_edit.text().strip()
        if not src or not os.path.exists(src):
            QMessageBox.warning(self, "Atenție", "Folderul sursă specificat nu există!")
            return

        self.log("Scanare fișiere pentru auto-populare program...")
        scanner = MediaScanner()
        files = scanner.scan_directory(src)
        if not files:
            QMessageBox.information(self, "Info", "Nu s-au găsit fișiere video/audio/foto în folderul sursă.")
            return

        auto_clusters = ClusteringEngine.cluster_by_time_gap(files, gap_threshold_minutes=15.0, sync_time_of_day=True)
        auto_clusters = [cl for cl in auto_clusters if not cl.is_drone]   # drona nu e un moment cu oră în program
        if not auto_clusters:
            return

        self.clear_schedule()
        for idx, cl in enumerate(auto_clusters):
            color = DEFAULT_COLOR_SEQUENCE[idx % len(DEFAULT_COLOR_SEQUENCE)]
            t_str = cl.start_time.strftime("%H:%M") if cl.start_time else ""
            
            v_first = next((f.filename for f in cl.files if f.file_type in {"Video", "Foto"}), "")
            lav_first = next((f.filename for f in cl.files if f.file_type == "Audio" and f.audio_category == "Lavaliere"), "")
            dj_first = next((f.filename for f in cl.files if f.file_type == "Audio" and f.audio_category == "Recorder_DJ"), "")
            amb_first = next((f.filename for f in cl.files if f.file_type == "Audio" and f.audio_category == "Recorder_Ambiental"), "")

            self.add_schedule_row(cl.name, t_str, v_first, lav_first, dj_first, amb_first, color)

        self.log(f"Auto-populare completă! Au fost adăugate {len(auto_clusters)} momente detectate direct din fișiere.")
        QMessageBox.information(self, "Auto-populare Reușită", 
            f"Au fost detectate {len(auto_clusters)} momente din fișiere!\n"
            f"Am completat automat orele și reperele pentru Video, Lavaliere, DJ și Ambiental.")

    MOMENTS_HELP = (
        "Fișierul „Momente” nu a fost găsit în folderul media.\n\n"
        "Ce trebuie făcut:\n"
        "1. Creează în folderul cu materialul un fișier text numit Momente (sau momente.txt, MOMENTE.TXT – "
        "literele mari/mici nu contează).\n"
        "2. Pune câte un moment pe linie: ora, apoi numele momentului. Exemple:\n"
        "      13:13 Pregatiri Mireasa\n"
        "      14:30 - Biserica\n"
        "      2026:11:27:20:11:49 - Sedinta Foto     (an:lună:zi:oră:min:sec - nume)\n"
        "3. Liniile care nu încep cu o oră (titlu, linii „-----”) sunt ignorate.\n"
        "4. Apasă din nou „Din fișierul Momente” (sau „Scanează și Aplică”).\n\n"
        "Poți și să alegi acum fișierul manual."
    )

    # ---------- 🧭 Propune momente ----------
    def propose_moments(self):
        src = self.src_edit.text().strip()
        if not src or not os.path.isdir(src):
            QMessageBox.warning(self, "Atenție", "Folderul sursă specificat nu există!")
            return
        self.on_source_changed(src)
        if self.scanned_files and getattr(self, "_scanned_key", "") == folder_key(src):
            self._open_propose_dialog(self.scanned_files)
            return
        self.log(f"🧭 Citesc fișierele din {src} ca să găsesc momentele ...")
        self.progress_bar.setValue(10)
        self._set_cancel_enabled(True)
        self.scan_apply_btn.setEnabled(False)
        self.propose_scanner = ScannerThread(src)
        self.propose_scanner.finished.connect(self._on_propose_scanned)
        self.propose_scanner.error.connect(self.on_scan_error)
        self.propose_scanner.cancelled.connect(self.on_scan_cancelled)
        self.propose_scanner.start()

    def _on_propose_scanned(self, files):
        self._set_cancel_enabled(False)
        self.scan_apply_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.scanned_files = files
        self._scanned_key = folder_key(self.src_edit.text())
        self._apply_saved_wow(files)
        self._apply_saved_roles(files)
        self.log(f"🧭 {len(files)} fișiere citite.")
        self._open_propose_dialog(files)

    def _open_propose_dialog(self, files):
        from propose_dialog import ProposeDialog
        first = self.schedule_table.cellWidget(0, 0) if self.schedule_table.rowCount() else None
        event = "botez" if first is not None and "acasa_pregatiri" in first.text().lower() else "nunta"
        whole_names = [re.sub(r"^\d+_", "", n) for n, ch in self.saved_choices().items() if isinstance(ch, dict) and ch.get("whole")]
        dlg = ProposeDialog(self, files, FFMPEG_BIN, event, whole_names)
        self._propose_dialog = dlg                 # pentru teste
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        changes = dlg.wow_changes()
        if changes:
            self._apply_wow_changes(changes)
        if not dlg.result_rows:
            return
        if self.schedule_table.rowCount() and not self._confirm(
                "Propune momente", f"Înlocuiesc tabelul de momente cu cele {len(dlg.result_rows)} momente propuse?\n"
                "(Tabelul de acum se pierde; poți reveni la el doar scriindu-l din nou.)", "Înlocuiește"):
            return
        self.apply_proposed(dlg.result_rows)

    # ---------- ⭐ stele pe clipuri (v7.6), ținute minte pe folder ----------
    def _saved_wow(self) -> dict:
        entry = load_store().get("folders", {}).get(folder_key(self.src_edit.text()), {})
        return entry.get("wow", {}) if isinstance(entry.get("wow", {}), dict) else {}

    def _remember_wow(self, changes: dict):
        """changes = {cale: (stele, secunda cadrului)}; se scriu în program_momente.json, la folderul sursă."""
        key = folder_key(self.src_edit.text())
        if not key:
            return
        store = load_store()
        entry = store.setdefault("folders", {}).setdefault(key, {})
        saved = entry.setdefault("wow", {})
        for path, (stars, at) in changes.items():
            saved[path] = [int(stars), at]
        write_store(store)

    def _apply_saved_wow(self, files) -> int:
        """După fiecare scanare: stelele puse de utilizator (în „Propune momente” sau în tab-ul 03) revin pe clipuri."""
        saved = self._saved_wow()
        n = 0
        for f in files:
            if f.path in saved and f.file_type == "Video":
                stars, at = (list(saved[f.path]) + [None])[:2]
                set_wow_stars(f, stars, at)
                n += 1
        return n

    def _apply_wow_changes(self, changes: dict):
        by_path = {f.path: f for f in self.scanned_files}
        for path, (stars, at) in changes.items():
            if path in by_path:
                set_wow_stars(by_path[path], stars, at)
        self._remember_wow(changes)
        counts = [sum(1 for v in changes.values() if v[0] == k) for k in (1, 2, 3)]
        self.log("⭐ Stele din „Propune momente”: " + ", ".join(
            f"{STAR_TEXT[k]} {c}" for k, c in zip((1, 2, 3), counts) if c) + (f", ☆ scoase {sum(1 for v in changes.values() if not v[0])}"
                                                                           if any(not v[0] for v in changes.values()) else ""))
        if self.clusters:
            self.populate_files_table()

    def apply_proposed(self, rows):
        """rows = [(nume, „HH:MM:SS”[, TOT]), ...] în ordinea orei; devin rândurile tab-ului 01 (cu numerotare și culori).
        v7.7: „TOT” ales în fereastră se scrie la alegerile momentului (tab 02), după nume."""
        self.clear_schedule()
        whole = {}
        for idx, row in enumerate(rows):
            name, t = row[0], row[1]
            full = f"{idx + 1:02d}_{name}"
            whole[full] = bool(row[2]) if len(row) > 2 else False
            self.add_schedule_row(full, t, "", "", "", "",
                                  DEFAULT_COLOR_SEQUENCE[idx % len(DEFAULT_COLOR_SEQUENCE)])
        for c in self.clusters:
            if c.name in whole:
                c.keep_whole = whole[c.name]
        self.save_program()
        key = folder_key(self.src_edit.text())
        if key:
            store = load_store()
            choices = store.setdefault("folders", {}).setdefault(key, {}).setdefault("moments", {})
            for full, on in whole.items():
                choices.setdefault(full, {})["whole"] = on
            write_store(store)
        if any(whole.values()):
            self.log("🎬 TOT (întregi în Highlights / Best Moment): " + ", ".join(n for n, on in whole.items() if on))
        self.tab_widget.setCurrentIndex(0)
        self.log(f"🧭 Am pus {len(rows)} momente propuse în tabel. Verifică-le, apoi apasă „1. Scanează și Aplică”.")

    def _pick_moments_file(self, src: str):
        """Returnează calea fișierului Momente (găsit sau ales manual) sau None; explică utilizatorului dacă lipsește."""
        path = find_moments_file(src) if src and os.path.isdir(src) else None
        if path is not None:
            return str(path)
        box = QMessageBox(self)
        box.setWindowTitle("Fișierul Momente nu a fost găsit")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(self.MOMENTS_HELP)
        pick = box.addButton("Alege fișierul ...", QMessageBox.ButtonRole.AcceptRole)
        close = box.addButton("Continuă fără", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(close)
        box.setEscapeButton(close)
        box.exec()
        if box.clickedButton() is pick:
            f, _ = QFileDialog.getOpenFileName(self, "Alege fișierul cu momente", src or "", "Text (*.txt);;Toate (*)")
            return f or None
        return None

    def apply_moments_file(self, path: str) -> int:
        entries, bad = read_moments_file(path)
        if not entries:
            QMessageBox.warning(self, "Momente",
                                f"Nu am găsit nicio linie cu oră în:\n{path}\n\n"
                                "Format așteptat: ora apoi numele, de ex.\n13:13 Pregatiri\n"
                                "sau 2026:11:27:20:11:13 - Pregatiri Mireasa")
            return 0
        self.clear_schedule()
        seen = {}
        for idx, e in enumerate(entries):
            base = e.folder_name
            seen[base] = seen.get(base, 0) + 1
            name = f"{idx + 1:02d}_{base}" + (f"_{seen[base]}" if seen[base] > 1 else "")
            color = DEFAULT_COLOR_SEQUENCE[idx % len(DEFAULT_COLOR_SEQUENCE)]
            self.add_schedule_row(name, e.time_str, "", "", "", "", color)
        self.log(f"📝 Momente încărcate din {os.path.basename(path)}: {len(entries)} momente "
                 f"({entries[0].time_str} – {entries[-1].time_str}).")
        for b in bad:
            self.log(f"⚠ Linie ignorată (oră invalidă): {b}")
        return len(entries)

    def load_moments_from_file(self):
        path = self._pick_moments_file(self.src_edit.text().strip())
        if path:
            n = self.apply_moments_file(path)
            if n:
                self._remember_moments_file(path)
                self.tab_widget.setCurrentIndex(0)

    def scan_and_apply_schedule(self):
        src = self.src_edit.text().strip()
        if not src or not os.path.exists(src):
            QMessageBox.warning(self, "Atenție", "Folderul sursă specificat nu există!")
            return
        self.on_source_changed(src)

        found = find_moments_file(src)
        known = load_store().get("folders", {}).get(folder_key(src), {}).get("momente_file")
        if found is not None and known != self._moments_file_stamp(str(found)):
            entries, _bad = read_moments_file(found)
            if entries and self._confirm(
                "Fișier Momente găsit",
                f"Am găsit „{found.name}” cu {len(entries)} momente.\n"
                f"Îl folosesc în locul programului din tabel?\n\n"
                f"„Anulează” păstrează tabelul tău (nu te mai întreb până nu se schimbă fișierul).",
                "Folosește Momente",
            ):
                self.apply_moments_file(str(found))
            self._moments_applied_for = str(found)
            self._remember_moments_file(str(found))
        self.save_program()

        schedule = self.get_schedule_slots_from_ui()
        if not schedule:
            QMessageBox.warning(self, "Atenție", "Trebuie să adăugați cel puțin un moment în program!")
            return

        self.scan_apply_btn.setEnabled(False)
        self.execute_btn.setEnabled(False)
        self._set_cancel_enabled(True)
        self.progress_bar.setValue(10)
        self.log(f"Scanare fișiere din: {src} ...")

        self.scanner_thread = ScannerThread(src)
        self.scanner_thread.finished.connect(lambda files: self.on_scan_apply_finished(files, schedule))
        self.scanner_thread.error.connect(self.on_scan_error)
        self.scanner_thread.cancelled.connect(self.on_scan_cancelled)
        self.scanner_thread.start()

    def on_scan_cancelled(self):
        self._set_cancel_enabled(False)
        self.scan_apply_btn.setEnabled(True)
        self.execute_btn.setEnabled(len(self.clusters) > 0)
        self.progress_bar.setValue(0)
        self.log("⛔ Scanare anulată. Nu s-a modificat nimic.")

    def on_scan_error(self, err_msg):
        self._set_cancel_enabled(False)
        self.scan_apply_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.log(f"EROARE la scanare: {err_msg}")
        QMessageBox.critical(self, "Eroare", f"Eroare:\n{err_msg}")

    def on_scan_apply_finished(self, files, schedule):
        self._set_cancel_enabled(False)
        self.scanned_files = files
        self._scanned_key = folder_key(self.src_edit.text())
        self.progress_bar.setValue(40)
        
        skipped = getattr(self.scanner_thread, "skipped", [])
        if skipped:
            self.log(f"Ignorate (proxy / cache): {len(skipped)} elemente, ex. {skipped[0]}")
        wow_detected = sum(1 for f in files if f.is_wow_moment)
        restored = self._apply_saved_wow(files)
        self._apply_saved_roles(files)
        inherited = sum(1 for f in files if f.camera_inherited)
        if inherited:
            self.log(f"⚠ {inherited} clipuri n-au fișierul M01.XML: camera și ora au fost preluate de la clipurile vecine "
                     "(markerele ShotMark din ele nu se pot citi).")
        self.log(f"Scanare gata: {len(files)} fișiere găsite. (⭐ Markere FX6 găsite: {wow_detected})"
                 + (f" · stele puse de tine: {restored}" if restored else ""))

        self.clusters = ClusteringEngine.cluster_by_schedule(files, schedule, sync_time_of_day=True)
        for line in role_color_warnings(self.clusters):
            self.log("⚠ " + line)
        self.log(f"Grupare realizată cu succes: {len(self.clusters)} momente conțin fișiere!")
        n_drone = sum(1 for f in files if f.is_drone)
        if n_drone:
            self.log(f"🚁 Folderul Drona: {n_drone} fișiere, păstrate împreună în momentul „Drona”.")

        regular = [f for c in self.clusters if not c.is_drone for f in c.files]
        if any(f.file_type == "Audio" for f in regular) and any(f.file_type == "Video" for f in regular):
            self.log("Verific din sunet ceasul recorderelor (până la un minut-două). „Anulează” sare peste verificare.")
            self.progress_bar.setValue(60)
            self._set_cancel_enabled(True)
            self.timeline_btn.setEnabled(False)
            self.clock_thread = ClockThread(self.clusters)
            self.clock_thread.progress.connect(self.log)
            self.clock_thread.finished.connect(self.on_clocks_checked)
            self.clock_thread.failed.connect(self.on_clocks_failed)
            self.clock_thread.start()
        else:
            self.show_moments()

    def on_clocks_checked(self, clusters, notes):
        self.clusters = clusters
        for line in notes:
            self.log(f"🕒 {line}")
        self.show_moments()

    def on_clocks_failed(self, err_msg):
        self.log(f"⚠ Nu am putut verifica ceasul recorderelor: {err_msg}" if err_msg else
                 "Verificarea ceasurilor a fost sărită: înregistrările rămân în momentul dat de ora aparatului lor.")
        self.show_moments()

    def eventFilter(self, obj, event):
        # rotița derulează fereastra; nu schimbă pe nesimțite o valoare peste care trece mouse-ul
        if event.type() == QEvent.Type.Wheel and isinstance(obj, (QAbstractSpinBox, QComboBox)) and not obj.hasFocus():
            event.ignore()
            return True
        return super().eventFilter(obj, event)

    def _close_gaps_toggled(self, on: bool):
        """Cu golurile scoase, sunetele se taie oricum cât clipurile: căsuțele „Sunet întreg” nu mai contează."""
        for box in self.sound_checks.values():
            box.setEnabled(not on)
        self.sound_all_btn.setEnabled(bool(self.sound_checks) and not on)
        self.sound_none_btn.setEnabled(bool(self.sound_checks) and not on)

    def set_all_sounds(self, whole: bool):
        for box in self.sound_checks.values():
            box.setChecked(whole)

    def populate_sounds(self):
        """Câte o căsuță pentru fiecare sursă de sunet găsită; la o nouă scanare se păstrează alegerile făcute."""
        chosen = {key: box.isChecked() for key, box in self.sound_checks.items()}
        for box in self.sound_checks.values():
            self.sound_grid.removeWidget(box)
            box.deleteLater()
        self.sound_checks = {}
        keys = audio_sources(self.clusters)
        short = {k: k.partition(" · ")[2].replace("_", " ").replace("Audio Recorder ", "").replace(" Sunet Ambiental", "").strip()
                 for k in keys}
        for i, key in enumerate(keys):
            unique = short[key] and list(short.values()).count(short[key]) == 1
            box = QCheckBox(short[key] if unique else key.replace("_", " "))
            box.setChecked(chosen.get(key, True))
            box.setToolTip(key.replace("_", " ") + "\nBifat: înregistrarea rămâne întreagă. Debifat: rămâne doar cât clipurile video.")
            self.sound_grid.addWidget(box, i // 4, i % 4)
            self.sound_checks[key] = box
        self.sound_hint.setText("Nu am găsit înregistrări de sunet separate.")
        self.sound_hint.setVisible(not self.sound_checks)
        self._close_gaps_toggled(self.tl_close_gaps_check.isChecked())

    def show_moments(self):
        """Scanarea s-a încheiat: arată momentele și activează pașii următori."""
        self._set_cancel_enabled(False)
        self.scan_apply_btn.setEnabled(True)
        self.populate_moments_table()
        self.populate_files_table()
        self.populate_sounds()

        self.progress_bar.setValue(100)
        self.execute_btn.setEnabled(len(self.clusters) > 0)
        self.timeline_btn.setEnabled(len(self.clusters) > 0)
        self.film_btn.setEnabled(len(self.clusters) > 0)
        self.tab_widget.setCurrentIndex(1)

    def on_moment_item_changed(self, item):
        """Numele unui moment, editat în tabel, devine numele din timeline-uri și Keyword-ul (Smart Bin-ul) lui în Resolve."""
        if self._populating_moments or item.column() != 1:
            return
        row = item.row()
        if 0 <= row < len(self.clusters):
            new_name = item.text().strip()
            if new_name:
                old = self.clusters[row].name
                self.clusters[row].name = new_name
                self._sync_schedule_row(old, name=new_name)
            else:
                item.setText(self.clusters[row].name)

    def on_moment_color_changed(self, row, color):
        if 0 <= row < len(self.clusters) and color:
            self.clusters[row].color = color
            self._sync_schedule_row(self.clusters[row].name, color=color)

    def _sync_schedule_row(self, old_name: str, name: str = None, color: str = None):
        """O corectură din tab-ul 02 se scrie și în rândul lui din tab-ul 01, ca să nu se piardă la o nouă scanare."""
        for r in range(self.schedule_table.rowCount()):
            w = self.schedule_table.cellWidget(r, 0)
            if w is not None and w.text().strip() == old_name:
                if name is not None:
                    w.setText(name)
                if color is not None:
                    cb = self.schedule_table.cellWidget(r, 6)
                    idx = cb.findText(color) if cb is not None else -1
                    if idx >= 0:
                        cb.setCurrentIndex(idx)
                break
        self.schedule_changed()

    def best_moment_ranges(self):
        """Minimul și maximul (secunde) alese pe fiecare zonă: {nume moment: (min, max)}."""
        ranges = {}
        for row, c in enumerate(self.clusters):
            lo_w, hi_w = self.moments_table.cellWidget(row, 6), self.moments_table.cellWidget(row, 7)
            if lo_w is not None and hi_w is not None:
                ranges[c.name] = (float(lo_w.value()), float(hi_w.value()))
        return ranges

    def populate_moments_table(self):
        self._populating_moments = True
        saved = self.saved_choices()
        for c in self.clusters:
            ch = saved.get(c.name)
            if ch and not c.is_drone and ch.get("mode") in (TIMELINE_NONE, TIMELINE_SYNC, TIMELINE_PACKED):
                c.timeline_mode = ch["mode"]
            if ch and not c.is_drone and "whole" in ch:
                c.keep_whole = bool(ch["whole"])
        self.moments_table.setRowCount(len(self.clusters))
        for row, c in enumerate(self.clusters):
            idx_item = QTableWidgetItem(f"{c.index:02d}")
            idx_item.setFlags(idx_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.moments_table.setItem(row, 0, idx_item)

            name_item = QTableWidgetItem(c.name)            # editabil (mai puțin „Drona”)
            if c.is_drone:
                name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.moments_table.setItem(row, 1, name_item)

            color_cb = self.create_color_combo(c.color)     # editabil
            color_cb.currentIndexChanged.connect(
                lambda _i, r=row, cb=color_cb: self.on_moment_color_changed(r, cb.currentData() or cb.currentText()))
            self.moments_table.setCellWidget(row, 2, color_cb)

            for col, default in ((6, 1.5), (7, 4.0)):
                if c.is_drone:                              # drona nu intră în Best Moment
                    self.moments_table.removeCellWidget(row, col)
                    continue
                sp = QDoubleSpinBox()
                sp.setRange(0.5, 60.0)
                sp.setSingleStep(0.5)
                sp.setDecimals(1)
                ch = saved.get(c.name, {})
                sp.setValue(float(ch.get("bm_min" if col == 6 else "bm_max", default)))
                sp.setSuffix(" s")
                sp.valueChanged.connect(self.schedule_changed)
                self.moments_table.setCellWidget(row, col, sp)

            if c.start_time and c.end_time:
                time_str = f"{c.start_time.strftime('%H:%M:%S')} - {c.end_time.strftime('%H:%M:%S')}"
            elif c.files:
                time_str = f"De la: {c.files[0].filename} până la: {c.files[-1].filename}"
            else:
                time_str = "-"
            t_item = QTableWidgetItem(time_str)
            t_item.setFlags(t_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.moments_table.setItem(row, 3, t_item)

            stats_str = f"🎥 {c.video_count}  |  🎙 Lav: {c.lavaliere_count}  |  🎛 DJ: {c.dj_count}  |  🌲 Amb: {c.ambiental_count}  |  📷 {c.photo_count}"
            st_item = QTableWidgetItem(stats_str)
            st_item.setFlags(st_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.moments_table.setItem(row, 4, st_item)

            self.moments_table.setCellWidget(row, 8, self._timeline_choice(c))
            if c.is_drone:
                self.moments_table.removeCellWidget(row, 9)
            else:
                self.moments_table.setCellWidget(row, 9, self._whole_choice(c))

            wow_badge = f" [⭐ {c.wow_count} WOW]" if c.wow_count > 0 else ""
            dev_str = ", ".join(c.devices) + wow_badge
            dev_item = QTableWidgetItem(dev_str)
            dev_item.setFlags(dev_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if c.wow_count > 0:
                dev_item.setForeground(QColor("#047857"))
            self.moments_table.setItem(row, 5, dev_item)
        self._populating_moments = False

    def _whole_choice(self, cluster):
        """v7.7: căsuța „TOT” a momentului (se ține minte pe folder, ca restul alegerilor din tab-ul 02)."""
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(10, 0, 6, 0)
        cb = QCheckBox("TOT")
        cb.setChecked(bool(cluster.keep_whole))
        cb.setToolTip("Momentul intră întreg în Highlights și Best Moment (clipuri netăiate, cu tot sunetul, la locul lui).")

        def on_toggle(on):
            cluster.keep_whole = bool(on)
            self.schedule_changed()
        cb.toggled.connect(on_toggle)
        lay.addWidget(cb)
        box.whole_check = cb
        return box

    def _timeline_choice(self, cluster):
        """Două butoane radio care se pot debifa: „Sincronizat” și „Lipite”; niciunul bifat = fără timeline separat."""
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(6, 0, 6, 0)
        lay.setSpacing(12)
        buttons = {}
        for mode, text in ((TIMELINE_SYNC, "Sincronizat"), (TIMELINE_PACKED, "Lipite")):
            rb = QRadioButton(text)
            rb.setAutoExclusive(False)          # un click pe bifa aleasă o scoate
            rb.setChecked(cluster.timeline_mode == mode)
            lay.addWidget(rb)
            buttons[mode] = rb

        def on_toggle(mode, checked):
            if checked:
                for other, rb in buttons.items():
                    if other != mode and rb.isChecked():
                        rb.setChecked(False)
                cluster.timeline_mode = mode
            elif cluster.timeline_mode == mode:
                cluster.timeline_mode = TIMELINE_NONE
            self.schedule_changed()

        for mode, rb in buttons.items():
            rb.toggled.connect(lambda checked, m=mode: on_toggle(m, checked))
        box.timeline_buttons = buttons
        return box

    # ---------- Varianta 08: preluarea opțională din 7.x (doar citire) ----------
    def import_from_07(self):
        """Copiază în salvarea lui 08 momentele și stelele salvate de 07.x pentru folderul sursă. Fișierul lui 07 doar se citește."""
        src = self.src_edit.text().strip()
        key = folder_key(src)
        if not key:
            QMessageBox.warning(self, "Preia din 7.x", "Alege întâi folderul sursă.")
            return
        try:
            with open(legacy_store_path_07(), encoding="utf-8") as fh:      # deschis doar pentru citire
                old = json.load(fh)
        except (OSError, ValueError):
            QMessageBox.information(self, "Preia din 7.x", f"Nu am găsit salvarea Variantei 07.x:\n{legacy_store_path_07()}")
            return
        entry = (old.get("folders") or {}).get(key) if isinstance(old, dict) else None
        if not isinstance(entry, dict) or not entry.get("rows"):
            QMessageBox.information(self, "Preia din 7.x", f"Varianta 07.x nu are momente salvate pentru:\n{src}")
            return
        n_wow = sum(1 for v in (entry.get("wow") or {}).values() if v and v[0])
        if not self._confirm("Preia din 7.x", f"Copiez în Varianta 08 cele {len(entry['rows'])} momente și {n_wow} clipuri cu stele "
                             "salvate de 7.x pentru acest folder?\nTabelul de momente al lui 08 pentru acest folder se înlocuiește. "
                             "Stelele puse deja în 08 rămân. Salvarea lui 7.x rămâne neschimbată.", "Preia"):
            return
        store = load_store()
        mine = store.setdefault("folders", {}).get(key) or {}
        new = {**mine, **json.loads(json.dumps(entry))}
        new["wow"] = {**(entry.get("wow") or {}), **(mine.get("wow") or {})}   # stelele puse deja în 08 rămân
        store["folders"][key] = new
        store["last_source"] = src
        write_store(store)
        self._program_key = key
        self.restore_program(src)
        if self.scanned_files:
            self._apply_saved_wow(self.scanned_files)
            self._apply_saved_roles(self.scanned_files)
            if self.clusters:
                self.populate_files_table()
        self.log(f"📂 Preluat din 7.x (doar citire): {len(entry['rows'])} momente, {n_wow} clipuri cu stele.")

    # ---------- Varianta 08: stele recomandate de AI local (Ollama) + învățarea din corecturi ----------
    def _ai_settings(self) -> dict:
        s = ai_stele.load_settings()
        s["model"] = self.ai_model_combo.currentText().strip() or ai_stele.DEFAULT_MODEL
        s["doar_fara_stele"] = self.ai_only_unstarred.isChecked()
        return s

    def _ai_save_settings(self, *_args):
        ai_stele.save_settings(self._ai_settings())

    def _ai_ready(self, title: str, check_busy: bool = True) -> bool:
        if not self.scanned_files or getattr(self, "_scanned_key", "") != folder_key(self.src_edit.text()):
            QMessageBox.information(self, title, "Apasă întâi „🔍 1. Scanează și Aplică” pentru acest folder sursă.")
            return False
        attr, th = self._active_thread()
        if check_busy and th is not None:
            QMessageBox.information(self, title, "Așteaptă să se termine operația în curs (sau apasă Anulează).")
            return False
        return True

    def ai_recommend_stars(self):
        title = "Recomandă stele (AI local)"
        if not self._ai_ready(title):
            return
        settings = self._ai_settings()
        clips, n_drone, n_starred = ai_stele.candidate_clips(self.scanned_files, settings["doar_fara_stele"])
        if not clips:
            QMessageBox.information(self, title, "Nu am clipuri video de analizat"
                                    + (" (toate au deja stele)." if n_starred else "."))
            return
        profile = ai_stele.load_profile()
        learned = len(profile.get("evenimente") or {})
        if not self._confirm(title, f"Analizez {len(clips)} clipuri video cu modelul „{settings['model']}”, pe placa ta video "
                             "(local, prin Ollama: nicio imagine nu pleacă pe internet).\n"
                             f"Durează cam {max(1, round(len(clips) * 3 / 60))} min sau mai mult; „Anulează” oprește oricând "
                             "și păstrează ce s-a analizat.\n"
                             + (f"Folosesc profilul tău de gusturi ({learned} nunți învățate).\n" if learned else "")
                             + (f"Sar {n_drone} clipuri din Drona (nu intră în Highlights / Best Moment).\n" if n_drone else "")
                             + "Stelele NU se pun singure: la final vezi raportul și alegi tu.", "Pornește"):
            return
        moment_of = {f.path: c.name for c in self.clusters for f in c.files}
        self.ai_thread = AiStarsThread(list(self.scanned_files), moment_of, settings, profile, self.src_edit.text().strip())
        self.ai_thread.progress.connect(self.log)
        self.ai_thread.step.connect(lambda i, n: self.progress_bar.setValue(int(100 * i / max(1, n))))
        self.ai_thread.finished.connect(self.on_ai_stars_finished)
        self.ai_thread.error.connect(self.on_ai_stars_error)
        self._ai_buttons(False)
        self._set_cancel_enabled(True)
        self.tab_widget.setCurrentIndex(3)
        self.ai_thread.start()

    def _ai_buttons(self, on: bool):
        for b in (self.ai_recommend_btn, self.ai_load_btn, self.ai_learn_btn, self.scan_apply_btn):
            b.setEnabled(on)

    def on_ai_stars_error(self, msg: str):
        self._ai_buttons(True)
        self._set_cancel_enabled(False)
        self.progress_bar.setValue(0)
        self.log(f"🤖 Eroare: {msg}")
        show_report(self, "Recomandă stele (AI local)", "Nu am putut face recomandările.\n\n" + msg, error=True)

    def on_ai_stars_finished(self, result: dict):
        self._ai_buttons(True)
        self._set_cancel_enabled(False)
        self.progress_bar.setValue(100 if not result.get("anulat") else 0)
        key = folder_key(self.src_edit.text())
        ai_stele.save_recommendations(key, result)
        text = ai_stele.write_report(result)
        n = sum(1 for c in result["clipuri"].values() if c.get("stele"))
        self.log(f"🤖 Gata: {n} stele propuse din {result['analizate']} clipuri. Raport: {ai_stele.report_path()}")
        show_report(self, "Recomandă stele (AI local)", text + f"\n\nFișiere: {ai_stele.recommendations_path()}\n{ai_stele.report_path()}")
        if n:
            self.ai_load_proposals(ask=True, check_busy=False)

    def ai_load_proposals(self, ask: bool = True, check_busy: bool = True):
        title = "Pune propunerile în tabel"
        if not self._ai_ready(title, check_busy):
            return
        key = folder_key(self.src_edit.text())
        rec = ai_stele.load_recommendations(key)
        if not rec.get("clipuri"):
            QMessageBox.information(self, title, "Nu am recomandări pentru acest folder. Apasă întâi „🤖 Recomandă stele”.")
            return
        changes = ai_stele.proposals(rec, self.scanned_files)
        if not changes:
            QMessageBox.information(self, title, "Nu am stele noi de pus (clipurile propuse au deja stele puse de tine).")
            return
        counts = Counter(v[0] for v in changes.values())
        if ask and not self._confirm(title, f"Pun pe clipuri stelele propuse de AI: "
                                     + ", ".join(f"{STAR_TEXT[k]} {counts[k]}" for k in (2, 3, 1) if counts[k])
                                     + ".\nStelele puse deja de tine nu se schimbă. Le poți corecta apoi în coloana ⭐ WOW.",
                                     "Pune în tabel"):
            return
        by_path = {f.path: f for f in self.scanned_files}
        for path, (stars, at) in changes.items():
            c = rec["clipuri"][path]
            set_wow_stars(by_path[path], stars, at, reason=f"Propus de AI local: {c.get('motiv', '')}")
        self._remember_wow(changes)
        rec["incarcate"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        rec["in_tabel"] = [f.path for f in self.scanned_files if f.file_type == "Video"]   # pentru „🧠 Învață”
        ai_stele.save_recommendations(key, rec)
        if self.clusters:
            self.populate_files_table()
        self.log(f"📥 Stele propuse de AI puse în tabel: {len(changes)}. Corectează-le în coloana ⭐ WOW, "
                 "apoi apasă „🧠 Învață din corecțiile mele”.")

    def ai_show_report(self):
        rec = ai_stele.load_recommendations(folder_key(self.src_edit.text()))
        if not rec:
            QMessageBox.information(self, "Raport", "Nu am recomandări pentru acest folder.")
            return
        show_report(self, "Raport recomandări stele", ai_stele.report_text(rec))

    def ai_learn(self):
        title = "Învață din corecțiile mele"
        key = folder_key(self.src_edit.text())
        rec = ai_stele.load_recommendations(key)
        if not rec.get("clipuri"):
            QMessageBox.information(self, title, "Nu am recomandări AI pentru acest folder: apasă întâi „🤖 Recomandă stele”.")
            return
        if not rec.get("incarcate"):
            QMessageBox.information(self, title, "Pune întâi propunerile în tabel („📥 Pune propunerile în tabel”) și corectează-le "
                                    "în coloana ⭐ WOW. Altfel nu știu ce ai respins.")
            return
        attr, th = self._active_thread()
        if th is not None:
            QMessageBox.information(self, title, "Așteaptă să se termine operația în curs.")
            return
        settings = self._ai_settings()
        self.ai_learn_thread = AiLearnThread(key, rec, self._saved_wow(), ai_stele.load_profile(), settings)
        self.ai_learn_thread.finished.connect(self.on_ai_learned)
        self.ai_learn_thread.error.connect(lambda m: (self._ai_buttons(True), show_report(self, title, m, error=True)))
        self._ai_buttons(False)
        self.log("🧠 Compar propunerile AI cu stelele tale și scriu regulile de stil (modelul local le rezumă) ...")
        self.ai_learn_thread.start()

    def on_ai_learned(self, profile: dict, cmp: dict):
        self._ai_buttons(True)
        if not ai_stele.save_profile(profile):
            show_report(self, "Învață din corecțiile mele", f"Nu am putut scrie {ai_stele.profile_path()}.", error=True)
            return
        text = ai_stele.learn_summary_text(profile, cmp)
        self.log("🧠 " + text.split("\n", 1)[0])
        show_report(self, "Învață din corecțiile mele", text)

    def populate_files_table(self):
        self.files_table.setRowCount(len(self.scanned_files))
        for row, f in enumerate(self.scanned_files):
            wow_cb = QComboBox()                  # v7.6: nivelul de stele (0 / ⭐ / ⭐⭐ / ⭐⭐⭐)
            for k in range(4):
                wow_cb.addItem(STAR_TEXT[k] or "—", k)
            wow_cb.setCurrentIndex(stars_of(f))
            wow_cb.setToolTip("⭐ = WOW (verde, „00 MOMENTE WOW”) și prioritate în Highlights / Best Moment; "
                              "⭐⭐ = la începutul lor; ⭐⭐⭐ = la sfârșitul lor." + (f"\n{f.wow_reason}" if f.wow_reason else ""))
            wow_cb.currentIndexChanged.connect(lambda level, idx=row: self.toggle_file_wow(idx, level))
            
            cb_container = QWidget()
            cb_layout = QHBoxLayout(cb_container)
            cb_layout.addWidget(wow_cb)
            cb_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cb_layout.setContentsMargins(0, 0, 0, 0)
            self.files_table.setCellWidget(row, 0, cb_container)

            self.files_table.setItem(row, 1, QTableWidgetItem(f.filename))
            
            type_str = f"🎥 Video" if f.file_type == "Video" else ("🎙 Audio" if f.file_type == "Audio" else "📷 Foto")
            self.files_table.setItem(row, 2, QTableWidgetItem(type_str))
            
            cat_str = f"{f.audio_category} ({f.role_label})" if f.file_type == "Audio" else f.role_label
            self.files_table.setItem(row, 3, QTableWidgetItem(cat_str))
            
            self.files_table.setItem(row, 4, QTableWidgetItem(f.device_name))
            
            t_str = f.start_time.strftime('%Y-%m-%d %H:%M:%S') if f.start_time else "-"
            self.files_table.setItem(row, 5, QTableWidgetItem(t_str))
            
            dur_res = f"{f.duration} s" if f.duration > 0 else (f.resolution or "Foto")
            self.files_table.setItem(row, 6, QTableWidgetItem(dur_res))
            
            self.files_table.setItem(row, 7, QTableWidgetItem(f.timecode or "-"))
            
            c_name = "Green" if f.is_wow_moment else f.davinci_color
            hex_code = DAVINCI_COLORS.get(c_name, "#ffffff")
            col_item = QTableWidgetItem(create_color_icon(hex_code), c_name)
            if f.is_wow_moment:
                col_item.setForeground(QColor("#047857"))
            self.files_table.setItem(row, 8, col_item)

            if f.file_type == "Video":           # v8.0.0: scenariul (Început / Cuprins / Final)
                role_cb = QComboBox()
                for r in ("", "inceput", "cuprins", "final"):
                    role_cb.addItem(ROLE_TEXT[r], r)
                role_cb.setCurrentIndex(max(0, role_cb.findData(getattr(f, "scene_role", ""))))
                role_cb.setToolTip("🔵 Început: intră sigur primul în Highlights / Best Moment (în ordinea filmării).\n"
                                   "🟡 Cuprins: intră sigur, la locul lui din zi, fără să fie scos de limita de durată.\n"
                                   "🔴 Final: intră sigur ultimul. Are prioritate 100% peste stelele AI.")
                role_cb.currentIndexChanged.connect(
                    lambda _i, idx=row, cb=role_cb: self.set_file_role(idx, cb.currentData()))
                role_cb.installEventFilter(self)
                role_cb.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                self.files_table.setCellWidget(row, 9, role_cb)

    # ---------- v8.0.0: scenariul impus de om (Început / Cuprins / Final) ----------
    def _saved_roles(self) -> dict:
        entry = load_store().get("folders", {}).get(folder_key(self.src_edit.text()), {})
        return entry.get("rol", {}) if isinstance(entry.get("rol", {}), dict) else {}

    def _remember_roles(self, changes: dict, fixed: bool = False):
        """Ține minte rolurile în program_momente.json → folders[...]["rol"] = {cale: rol}. `fixed` = ales în tab 03
        (atunci și „fără rol” se ține minte, ca „-”, ca o culoare veche din Resolve să nu-l pună la loc)."""
        key = folder_key(self.src_edit.text())
        if not key or not changes:
            return
        store = load_store()
        saved = store.setdefault("folders", {}).setdefault(key, {}).setdefault("rol", {})
        for path, role in changes.items():
            if role or fixed:
                saved[path] = role or "-"
            else:
                saved.pop(path, None)
        write_store(store)

    def _apply_saved_roles(self, files) -> int:
        saved, n = self._saved_roles(), 0
        for f in files:
            if f.file_type == "Video" and f.path in saved:
                set_scene_role(f, "" if saved[f.path] == "-" else saved[f.path])
                f.scene_role_fixed = True
                n += bool(f.scene_role)
        return n

    def set_file_role(self, file_idx: int, role: str):
        if 0 <= file_idx < len(self.scanned_files):
            f = self.scanned_files[file_idx]
            set_scene_role(f, role or "")
            f.scene_role_fixed = True
            self._remember_roles({f.path: f.scene_role}, fixed=True)
            self.log(f"🎬 {f.filename}: {ROLE_TEXT[f.scene_role] if f.scene_role else 'fără scenariu'}")

    def read_roles_from_resolve(self):
        if not self.clusters:
            QMessageBox.information(self, "Citește culorile din Resolve", "Apasă întâi „🔍 1. Scanează și Aplică”.")
            return
        attr, th = self._active_thread()
        if th is not None:
            QMessageBox.information(self, "Citește culorile din Resolve", "Așteaptă să se termine operația în curs.")
            return
        self.roles_thread = ResolveRolesThread(self.clusters)
        self.roles_thread.progress.connect(self.log)
        self.roles_thread.finished.connect(self.on_roles_read)
        self.roles_thread.error.connect(lambda m: (self.roles_read_btn.setEnabled(True),
                                                   show_report(self, "Citește culorile din Resolve", m, error=True)))
        self.roles_read_btn.setEnabled(False)
        self.roles_thread.start()

    def on_roles_read(self, result: dict):
        self.roles_read_btn.setEnabled(True)
        roles = result.get("roles", {})
        key = folder_key(self.src_edit.text())       # Resolve are ultimul cuvânt: alegerile din tab 03 se înlocuiesc
        if key:
            store = load_store()
            store.setdefault("folders", {}).setdefault(key, {})["rol"] = {
                f.path: f.scene_role for f in self.scanned_files if getattr(f, "scene_role", "")}
            write_store(store)
        self.populate_files_table()
        counts = Counter(f.scene_role for f in self.scanned_files if getattr(f, "scene_role", ""))
        lines = [f"Am citit culorile din proiectul „{result.get('project', '')}”: {result.get('found', 0)} clipuri găsite, "
                 f"{len(roles)} schimbate.",
                 "Scenariul de acum: " + (", ".join(f"{ROLE_TEXT[r]} {counts[r]}" for r in ("inceput", "cuprins", "final")
                                                    if counts[r]) or "niciun clip marcat") + "."]
        lines += [""] + result.get("warnings", []) if result.get("warnings") else []
        show_report(self, "Citește culorile din Resolve", "\n".join(lines))

    def toggle_file_wow(self, file_idx: int, level):
        """Tab 03: 0 = fără; 1-3 stele (True/False = 1/0, ca înainte)."""
        if 0 <= file_idx < len(self.scanned_files):
            f = self.scanned_files[file_idx]
            level = int(level)
            set_wow_stars(f, level, getattr(f, "wow_at", None) if level else None)
            self._remember_wow({f.path: (level, f.wow_at)})
            c_name = "Green" if level else f.davinci_color
            hex_code = DAVINCI_COLORS.get(c_name, "#ffffff")
            col_item = QTableWidgetItem(create_color_icon(hex_code), c_name)
            if level:
                col_item.setForeground(QColor("#047857"))
            self.files_table.setItem(file_idx, 8, col_item)
            self.log(f"{STAR_TEXT[level] + ' WOW' if level else 'Eliminat din WOW'}: {f.filename} (Culoare DaVinci: {c_name})")

    def start_execution(self):
        if not self.clusters:
            QMessageBox.warning(self, "Atenție", "Scanează mai întâi fișierele (butonul 1).")
            return
        n_files = sum(1 for c in self.clusters for f in c.files if f.file_type in ("Video", "Audio"))
        wow_count = sum(1 for f in self.scanned_files if f.is_wow_moment and f.file_type == "Video")
        if not self._confirm(
            "Import în DaVinci Resolve",
            f"Import în proiectul deschis în DaVinci Resolve {n_files} clipuri video și sunete din {len(self.clusters)} momente.\n\n"
            "• Fișierele rămân pe disc unde sunt; nu se copiază și nu se mută nimic.\n"
            "• Ce e deja în Media Pool nu se importă din nou și nu se mută din binul lui.\n"
            "• Keywords = numele momentului (Smart Bin), Clip Color = culoarea momentului.\n"
            f"• ⭐ WOW: {wow_count} clipuri, verzi, cu sunetele lor și în „{WOW_KEYWORD}”.\n"
            "• Fotografiile nu se importă.\n\n"
            "DaVinci Resolve Studio trebuie să fie pornit, cu proiectul deschis.",
            "Importă"
        ):
            self.log("Import anulat înainte de pornire.")
            return

        self.execute_btn.setEnabled(False)
        self.timeline_btn.setEnabled(False)
        self.scan_apply_btn.setEnabled(False)
        self._set_cancel_enabled(True)
        self.progress_bar.setRange(0, 0)
        self.tab_widget.setCurrentIndex(3)
        self.log("📥 Import în DaVinci Resolve ...")
        self.exec_thread = ImportThread(self.clusters)
        self.exec_thread.progress.connect(self.log)
        self.exec_thread.finished.connect(self.on_exec_finished)
        self.exec_thread.error.connect(self.on_exec_error)
        self.exec_thread.cancelled.connect(self.on_exec_cancelled)
        self.exec_thread.start()

    def _exec_done_ui(self):
        self._set_cancel_enabled(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.execute_btn.setEnabled(len(self.clusters) > 0)
        self.timeline_btn.setEnabled(len(self.clusters) > 0)
        self.film_btn.setEnabled(len(self.clusters) > 0)
        self.scan_apply_btn.setEnabled(True)

    def on_exec_cancelled(self, msg):
        self._exec_done_ui()
        self.log(f"⛔ {msg}")
        show_report(self, "Import anulat", msg)

    def on_exec_error(self, err_msg):
        self._exec_done_ui()
        self.log(f"EROARE la import: {err_msg}")
        show_report(self, "Eroare import DaVinci Resolve", err_msg, error=True)

    SMART_BINS_HELP = (
        "Smart Bins pe momente: în DaVinci Resolve, Media Pool › Smart Bins › Keywords "
        "(câte unul pe moment, plus „00 MOMENTE WOW”; Resolve le creează singur)."
    )

    def on_exec_finished(self, report):
        self._exec_done_ui()
        self._remember_roles(report.get("roles_read") or {})
        self.progress_bar.setValue(100)
        warnings = report.get("warnings", [])
        for w in warnings:
            self.log(f"⚠ {w}")
        msg = (
            f"Import gata în proiectul „{report.get('project', '')}”.\n\n"
            f"• Fișiere: {report.get('files', 0)} ({report.get('imported', 0)} importate acum, {report.get('already', 0)} erau deja)\n"
            f"• Cu Keywords: {report.get('tagged', 0)}\n"
            f"• Smart Bins: {len(report.get('keywords', []))} (câte unul pe moment"
            + (f", plus „{WOW_KEYWORD}” cu {report.get('wow_files', 0)} fișiere" if report.get("wow_files") else "") + ")\n"
            f"• Folderul „{TIMELINES_BIN}” e pregătit pentru timeline-uri.\n\n" + self.SMART_BINS_HELP
        )
        if warnings:
            msg += f"\n\n⚠ {len(warnings)} avertismente (vezi Jurnal)."
        self.log(f"✅ Import gata: {report.get('files', 0)} fișiere, {len(report.get('keywords', []))} Smart Bins.")
        self.log(self.SMART_BINS_HELP)
        show_report(self, "Import DaVinci Resolve", msg)

    def _timeline_options(self) -> TimelineOptions:
        """Setările din panourile 02-04 (folosite de butonul 3 și de Film Principal)."""
        return TimelineOptions(
            name=self.tl_name_edit.text().strip() or "Timeline_Sincron",
            sync_mode=self.tl_sync_combo.currentData(),
            master_category=self.tl_master_combo.currentData(),
            gap_seconds=float(self.tl_gap_spin.value()),
            include_drone=self.tl_drone_check.isChecked(),
            include_camera_audio=self.tl_cam_audio_check.isChecked(),
            skip_ltc_channel=self.tl_ltc_check.isChecked(),
            fine_align_audio=self.tl_fine_check.isChecked(),
            camera_channel=self.tl_cam_channel_spin.value(),
            timeline_clip_max_seconds=(None if self.tl_full_clip_check.isChecked()
                                       else float(self.tl_clip_max_spin.value())),
            cut_audio_sources=tuple(key for key, box in self.sound_checks.items() if not box.isChecked()),
            close_gaps=self.tl_close_gaps_check.isChecked(),
            make_best_moment=self.bm_check.isChecked(),
            make_main=self.tl_check.isChecked(),
            best_name=self.bm_name_edit.text().strip() or "Best_Moment",
            best_zone_ranges=self.best_moment_ranges(),
            make_highlights=self.hl_check.isChecked(),
            highlight_name=self.hl_name_edit.text().strip() or "Timeline_Highlights",
            highlight_total_seconds=self.hl_total_spin.value() * 60.0,
            best_total_seconds=self.bm_total_spin.value() * 60.0,
            highlight_short_seconds=1.5,
            highlight_long_seconds=float(self.hl_clip_max_spin.value()),
            best_default_min_seconds=1.5,
            best_default_max_seconds=float(self.bm_clip_max_spin.value()),
            best_clip_max_seconds=float(self.bm_clip_max_spin.value()),
            whole_moments=tuple(c.name for c in self.clusters if c.keep_whole and not c.is_drone),
            highlight_single_track=self.hl_single_check.isChecked(),
            highlight_music=tuple(self.hl_music_paths),
            highlight_course=self.hl_course_check.isChecked(),
            highlight_recipe=self._recipe("highlights") if self.hl_recipe_check.isChecked() else None,
            highlight_music_length=self.hl_music_length_check.isChecked(),
            highlight_duck_db=float(self.hl_duck_spin.value()),
            highlight_limit_details=self.hl_details_check.isChecked(),
            highlight_speeches=tuple(self.hl_speeches),
            highlight_style=antrenare_stil.highlight_style() if self.hl_style_combo.currentIndex() == 1 else None,
            highlight_camera_sound_off=self.hl_cam_off_check.isChecked(),
            best_music=tuple(self.hl_music_paths) if self.bm_music_check.isChecked() else (),
            best_music_length=self.hl_music_length_check.isChecked(),
            best_single_track=self.bm_single_check.isChecked(),
        )

    def start_timeline_build(self):
        if not self.clusters:
            QMessageBox.warning(self, "Atenție", "Scanează mai întâi fișierele (butonul 1).")
            return

        options = self._timeline_options()
        if self.hl_style_combo.currentIndex() == 1 and not options.highlight_style:
            self.log("⚠ Stil montaj: nu există încă profil Highlights (panoul 05) — folosesc ritmul Standard.")
        used = [c for c in self.clusters if options.include_drone or not c.is_drone]
        n_files = sum(len(c.files) for c in used)
        n_drone = sum(c.video_count for c in used if c.is_drone)
        separate = [c for c in self.clusters if c.timeline_mode in (TIMELINE_SYNC, TIMELINE_PACKED)]
        if not (options.make_main or options.make_highlights or options.make_best_moment or separate):
            QMessageBox.information(self, "Nimic de creat", "Nu e bifat niciun timeline (panourile 02, 03, 04 sau tabelul „Momente”).")
            return
        lines = [
            (f"Creez timeline-ul '{options.name}' din {len(used)} momente ({n_files} fișiere)." if options.make_main else
             f"NU creez '{options.name}' (debifat în panoul 02); doar timeline-urile bifate, din {len(used)} momente ({n_files} fișiere)."),
            "",
            "• DaVinci Resolve Studio trebuie să fie pornit, cu un proiect deschis.",
            "• Fișierele se importă în Media Pool, în rădăcină, cu Keywords pe momente (Smart Bins) și culori; nimic nu se copiază sau mută pe disc.",
            f"• Toate timeline-urile se pun în folderul „{TIMELINES_BIN}”.",
            "• Fotografiile nu intră în timeline.",
        ]
        if options.make_main:
            lines.append("• 02: fiecare fișier complet, în ordine pe timeline." if options.timeline_clip_max_seconds is None
                         else f"• 02: maximum {options.timeline_clip_max_seconds:g} s din fiecare clip video pe timeline.")
        if options.make_main and options.close_gaps:
            lines.append("• 02: golurile dintre filmări se scot; clipurile se lipesc în ordinea filmării"
                         + (", sunetele separate tăiate cât clipurile și legate de ele." if self.sound_checks else "."))
        elif options.make_main and self.sound_checks:
            n_cut = len(options.cut_audio_sources)
            lines.append(f"• Sunet: {len(self.sound_checks) - n_cut} surse întregi, {n_cut} tăiate cât clipurile video.")
        if options.make_main:
            lines.append("• Sunetele fără niciun clip și clipurile fără sunet și fără timecode se pun compact după eveniment.")
        if options.make_main and n_drone:
            lines.append(f"• Drona: {n_drone} clipuri la sfârșit, după o pauză de {options.gap_seconds:g} s, lipite între ele.")
        if separate:
            lines.append(f"• Timeline separat pentru {len(separate)} momente: " + ", ".join(moment_timeline_name(c) for c in separate) + ".")
        else:
            lines.append("• Niciun moment nu are bifat „Sincronizat” sau „Lipite”: fără timeline-uri separate pe momente.")
        if options.make_highlights:
            lines.append(f"• Se creează și timeline-ul '{options.highlight_name}' ({self.hl_total_spin.value():g} min, fără gap, maximum "
                         f"{options.highlight_long_seconds:g} s pe segment).")
        if options.make_best_moment:
            lines.append(f"• Se creează și timeline-ul '{options.best_name}' ({self.bm_total_spin.value():g} min, maximum "
                         f"{options.best_clip_max_seconds:g} s pe segment, fără a depăși limitele mai mici din tabel).")
        if options.sync_mode == SYNC_TIMECODE:
            lines.append("• Modul TC folosește timecode SMPTE/BWF; sincronizarea între aparate cere ceasuri jam-sync comune.")
        elif options.sync_mode == SYNC_WAVEFORM:
            lines.append("• Modul Waveform caută repere audio între fișiere și poate dura câteva minute.")
        elif options.sync_mode == SYNC_COMBINED:
            lines.append("• Modul combinat păstrează ordinea TC/BWF și aliniază ceasurile aparatelor cu waveform; poate dura câteva minute.")
        day = options.make_highlights and bool(options.highlight_music)     # v8.4.1: pe muzică, TOT nu se aplică
        if day:
            lines.append("• Highlights pe muzică: melodia se împarte pe toate momentele zilei (marcajul TOT nu se aplică aici); "
                         + ("cel mult 3 detalii/decoruri pe moment (clipurile neanalizate se analizează acum, poate dura)."
                            if options.highlight_limit_details else "detalii/decoruri fără limită."))
        if options.whole_moments and ((options.make_highlights and not day) or options.make_best_moment):
            lines.append(f"• TOT (întregi în Highlights / Best Moment, socotite câte {options.whole_count_seconds:g} s): "
                         + ", ".join(options.whole_moments) + ".")
        singles = [n for n, on in (("Highlights", options.make_highlights and options.highlight_single_track),
                                   ("Best Moment", options.make_best_moment and options.best_single_track)) if on]
        if singles:
            lines.append("• Un singur track video: " + ", ".join(singles) + ".")
        lines += ["", "Continui?"]
        warns = [w for w in (
            whole_moment_warning(options.highlight_total_seconds if options.make_highlights and not day else None,
                                 len(options.whole_moments), "Highlights", options.whole_count_seconds),
            whole_moment_warning(options.best_total_seconds if options.make_best_moment else None,
                                 len(options.whole_moments), "Best Moment", options.whole_count_seconds)) if w]
        if warns:
            for w in warns:
                self.log(w)
            if not self._confirm("Momente TOT și durata cerută", "\n\n".join(warns) +
                                 "\n\nContinui așa (momentele TOT intră întregi) sau anulezi ca să schimbi durata?", "Continuă"):
                self.log("Timeline anulat: durata cerută e prea mică pentru momentele TOT.")
                return
        if not self._confirm("Confirmare Timeline DaVinci Resolve", "\n".join(lines), "Creează timeline"):
            self.log("Timeline anulat înainte de pornire.")
            return

        self._set_cancel_enabled(True)
        self.timeline_btn.setEnabled(False)
        self.execute_btn.setEnabled(False)
        self.scan_apply_btn.setEnabled(False)
        self.progress_bar.setRange(0, 0)  # indicator „ocupat”
        self.tab_widget.setCurrentIndex(3)
        self.log(f"🎞 Pornesc crearea timeline-ului '{options.name}' (sincronizare: {self.tl_sync_combo.currentText()}) ...")

        self.timeline_thread = TimelineThread(self.clusters, options, plan_json_dir=plans_dir())
        self.timeline_thread.progress.connect(self.log)
        self.timeline_thread.finished.connect(self.on_timeline_finished)
        self.timeline_thread.error.connect(self.on_timeline_error)
        self.timeline_thread.cancelled.connect(self.on_timeline_cancelled)
        self.timeline_thread.start()

    # ---------- v8.0.0: Film Principal ----------
    def _ai_film_hints(self) -> dict:
        """v8.1.0: scorul și categoria AI pe clip (din recomandările salvate), pentru dublele păstrate și Slow-Mo."""
        rec = ai_stele.load_recommendations(folder_key(self.src_edit.text()))
        scores, cats = {}, {}
        for path, c in (rec.get("clipuri") or {}).items():
            key = os.path.normcase(path)
            scores[key] = int(c.get("scor") or 0)
            cats[key] = ai_stele.norm_category(c.get("categorie"))
        return {"ai_scores": scores, "ai_categories": cats}

    def set_film_music(self, paths):
        self.film_songs = list(paths)
        self.film_music_label.setText(", ".join(os.path.basename(p) for p in self.film_songs) or "fără muzică")

    def choose_film_music(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Muzica de fundal pentru Film Principal", "",
                                                "Audio (*.mp3 *.wav *.m4a *.aac *.flac *.ogg);;Toate (*.*)")
        if paths:
            self.set_film_music(paths)

    def _recipe(self, kind: str):
        """Rețeta de secvențe; dacă nu e încă extrasă, o extrag acum din ce e în cache (fără AI)."""
        return reteta.load(kind) or reteta.extract(kind, log=self.log)

    def choose_moment_music(self):
        names = [c.name for c in self.clusters if not c.is_drone and film.ATMOSPHERE_RE.search(c.name)]
        if not names:
            QMessageBox.information(self, "Muzică pe momente", "Scanează întâi fișierele. Muzica pe momente se pune la "
                                    "Pregătiri, First Look și Ședința foto.")
            return
        dlg = MomentMusicDialog(names, self.film_music_folder, self.film_moment_music, self)
        if dlg.exec():
            self.film_music_folder, self.film_moment_music = dlg.folder, dlg.choices()
            self.film_moment_music_btn.setText(f"🎶 Muzică pe momente ({len(self.film_moment_music)}) …"
                                               if self.film_moment_music else "🎶 Muzică pe momente …")

    @staticmethod
    def _my_edit_clips():
        import antrenare_stil
        edit = antrenare_stil.load_store().get("my_edit") or {}
        return {"avoid": tuple(edit.get("removed", [])), "prefer": tuple(edit.get("promoted", []))}

    def learn_from_my_edit(self):
        import montaj_meu
        from resolve_timeline import connect_resolve
        try:
            text = montaj_meu.run(connect_resolve(), plans_dir())
        except Exception as e:
            QMessageBox.warning(self, "Învață din montajul meu", str(e))
            return
        self.log(text)
        QMessageBox.information(self, "Învață din montajul meu", text)

    def open_rituals_file(self):
        """Creează (dacă lipsește) și deschide lista cu frazele slujbei, în folderul de date al Variantei 08."""
        film.load_rituals(log=self.log)
        path = roaming_dir(film.RITUAL_FILE)
        self.log(f"Cuvintele slujbei: {path}")
        try:
            os.startfile(path)
        except (OSError, AttributeError) as e:
            QMessageBox.information(self, "Cuvintele slujbei", f"Fișierul este aici:\n{path}\n\n({e})")

    def choose_music(self):
        dlg = PlaylistDialog(self.hl_music_paths, self)
        if dlg.exec():
            self.set_music(dlg.paths())

    def choose_speeches(self):
        import montaj_beat
        paths = [f.path for c in self.clusters for f in c.files
                 if f.file_type == "Audio" and f.audio_category in film.SPEECH_CATEGORIES]
        cache = local_dir("transcrieri")
        extra = set(paths)
        for c in self.clusters:                       # fișierele audio din folderele proiectului (lângă cele scanate)
            for f in c.files:
                d = os.path.dirname(f.path)
                if d and os.path.isdir(d):
                    extra.update(os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith((".wav", ".mp3", ".m4a", ".flac", ".aif", ".aiff")))
        try:                                          # Media Pool din Resolve, dacă e pornit (doar citire)
            import resolve_timeline as _rt
            pool = _rt.connect_resolve().GetProjectManager().GetCurrentProject().GetMediaPool()
            stack = [pool.GetRootFolder()]
            while stack:
                fold = stack.pop()
                stack.extend(fold.GetSubFolderList() or [])
                extra.update(cl.GetClipProperty("File Path") for cl in (fold.GetClipList() or []) if cl.GetClipProperty("File Path"))
        except Exception:
            pass
        if montaj_beat.orphan_count(cache):
            n = montaj_beat.backfill_paths(cache, sorted(p for p in extra if p and os.path.isfile(p)))
            if n:
                self.log(f"🎤 {n} transcrieri vechi au primit calea fișierului audio.")
        segs = montaj_beat.all_cached_segments(cache) or montaj_beat.cached_segments(sorted(set(paths)), cache)
        cands = montaj_beat.speech_candidates(segs)
        if not cands:
            QMessageBox.information(self, "Speech-uri", "Nu am găsit fraze transcrise (3–15 s). Rulează întâi „Film Principal” "
                                    "(transcrierea rămâne în cache), apoi alege Speech-urile.")
            return
        import montaj_zi
        moments = montaj_zi.moments_for_phrases(cands, os.path.join(local_dir("planuri"), "Timeline_Plan.json"), self.clusters)
        dlg = SpeechDialog(cands, self.hl_speeches, self, moments)
        if dlg.exec():
            self.hl_speeches = tuple(dlg.picked())
            self.hl_speech_btn.setText(f"🎤 Speech-uri ({len(self.hl_speeches)}) …" if self.hl_speeches else "🎤 Speech-uri …")

    def set_music(self, paths):
        """Melodiile, în ordine (cel mult 4); analiza (beat-uri, măsuri, secțiuni) rulează pe procesor, cu cache."""
        self.hl_music_paths = []
        if not paths:
            self.hl_music_label.setText("fără muzică (Highlights ca până acum)")
            return
        import muzica_beats
        lines = []
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            for k, path in enumerate(list(paths)[:muzica_beats.MAX_SONGS], start=1):
                a = muzica_beats.analyze(path, FFMPEG_BIN)
                clear = muzica_beats.beat_confident(a)
                lines.append(f"{k}. {os.path.basename(path)} — {int(a['duration'] // 60)}:{int(a['duration'] % 60):02d}, "
                             f"{a['bpm']:.0f} BPM, " + ("beat clar" if clear else "⚠ fără beat clar"))
                self.hl_music_paths.append(path)
                self.log(f"🎵 Melodia {k}: {a['bpm']:.0f} BPM, încredere {a['confidence']:.2f}, {len(a['beats'])} beat-uri, "
                         f"{len(a['downbeats'])} măsuri, {len(a['sections'])} secțiuni.")
        except Exception as e:
            lines.append(f"⚠ nu pot analiza melodia: {e}")
        finally:
            QApplication.restoreOverrideCursor()
        self.hl_music_label.setText("\n".join(lines))

    def start_film_principal(self):
        if not self.clusters:
            QMessageBox.warning(self, "Atenție", "Scanează mai întâi fișierele (butonul 1).")
            return
        attr, th = self._active_thread()
        if th is not None:
            QMessageBox.information(self, "Film Principal", "Așteaptă să se termine operația în curs.")
            return
        lo, hi = sorted((self.film_min_spin.value(), self.film_max_spin.value()))
        film_options = film.FilmOptions(name=self.film_name_edit.text().strip() or film.FilmOptions.name,
                                        target_seconds=hi * 60.0, min_seconds=lo * 60.0,
                                        model=self.film_model_combo.currentText(),
                                        church_seconds=self.film_church_spin.value() * 60.0,
                                        ceremony=self.film_ceremony_combo.currentData() or "auto",
                                        music=tuple(self.film_songs), duck_db=float(self.film_duck_spin.value()),
                                        reactions=self.film_react_check.isChecked(), **self._my_edit_clips(),
                                        short_dances=self.film_dance_check.isChecked(),
                                        course=self.film_course_check.isChecked(),
                                        recipe=self._recipe("long") if self.film_recipe_check.isChecked() else None,
                                        music_folder=self.film_music_folder,
                                        moment_music=tuple(self.film_moment_music.items()),
                                        **self._ai_film_hints())
        profile_key = self.film_profile_combo.currentData()
        if profile_key:
            profile = self.train_panel.store.get("profiles", {}).get(profile_key)
            if not profile:
                QMessageBox.warning(self, "Profil de stil", "Nu există încă un profil învățat. În tab-ul 05: analizează, "
                                    "verifică și apasă „🎓 Învață”, sau alege „Fără profil”.")
                return
            film_options = antrenare_stil.apply_profile(film_options, profile)
            film_options = replace(film_options, name=film_options.name + "_profil")
            self.log("🎓 Profil de stil aplicat: " + ", ".join(f"{k}={v}" for k, v in profile["params"].items()))
        options = self._timeline_options()
        n_lav = sum(c.lavaliere_count for c in self.clusters)
        n_dj = sum(c.dj_count for c in self.clusters)
        key = [c.name for c in self.clusters if not c.is_drone and film.KEY_MOMENT_RE.search(c.name)]
        n_yellow = sum(1 for f in self.scanned_files if getattr(f, "scene_role", "") == "cuprins")
        lines = [f"Creez timeline-ul NOU „{film_options.name}” ({lo}–{hi} min).", "",
                 f"• Transcriu în română {n_lav} fișiere de lavalieră și {n_dj} de DJ (ambientalul nu), cu Whisper "
                 f"„{film_options.model}” pe placa video, prin Python 3.13. Prima dată poate dura mult; apoi e în cache.",
                 "• Nimic nu pleacă de pe PC; transcrierea rămâne doar local.",
                 f"• Biserica: {self.film_church_spin.value()} min din momentele principale ale slujbei "
                 f"({self.film_ceremony_combo.currentText()}).",
                 "• Fiecare moment primește o parte, după cât s-a filmat: vorbirea lui, apoi montaj din cadrele cu stele "
                 "și din tot momentul. Pauzele și timpii morți se scot; camerele (dacă sunt mai multe) alternează.",
                 "• Regie (OpenCV în Python 3.13): dublele de la Pregătiri scoase, Slow-Mo la 50p / 100p fără vorbire în "
                 "momentele calme (sunetul lor dezactivat, pe pista lui), bucăți care încep și se termină în mișcare "
                 "(minim 3,5 s în momentele calme), tranziții scurte unde se leagă mișcările camerei, crossfade-uri "
                 "pe ambient.",
                 "• Momente cheie păstrate obligatoriu: " + (", ".join(key) if key else "niciunul recunoscut după nume") + ".",
                 f"• 🟡 Cuprins: {n_yellow} clipuri, întregi.",
                 f"• Sincronizarea din panoul 02 ({self.tl_sync_combo.currentText()}). Timeline-urile existente nu se ating.",
                 "", "Continui?"]
        if not self._confirm("🎬 Film Principal", "\n".join(lines), "Generează"):
            self.log("Film Principal anulat înainte de pornire.")
            return
        self._set_cancel_enabled(True)
        for b in (self.film_btn, self.timeline_btn, self.execute_btn, self.scan_apply_btn):
            b.setEnabled(False)
        self.progress_bar.setRange(0, 0)
        self.tab_widget.setCurrentIndex(3)
        self.log(f"🎬 Pornesc Film Principal „{film_options.name}” ...")
        self.film_thread = FilmThread(self.clusters, options, film_options)
        self.film_thread.progress.connect(self.log)
        self.film_thread.finished.connect(self.on_film_finished)
        self.film_thread.error.connect(self.on_film_error)
        self.film_thread.cancelled.connect(self.on_timeline_cancelled)
        self.film_thread.start()

    def on_film_error(self, msg):
        self._timeline_done_ui()
        self.log(f"EROARE Film Principal: {msg}")
        show_report(self, "Eroare Film Principal", msg, error=True)

    def on_film_finished(self, report):
        self._timeline_done_ui()
        self._remember_roles(report.get("roles_read") or {})
        self.progress_bar.setValue(100)
        m, s = int(report.get("total_seconds", 0) // 60), int(report.get("total_seconds", 0) % 60)
        msg = (f"Timeline creat în DaVinci Resolve: {report.get('timeline')}\n\n"
               f"• Clipuri: {report.get('video_clips')} video + {report.get('audio_clips')} audio\n"
               f"• Durată: {m} min {s} s\n\n" + "\n".join(report.get("notes", [])) +
               f"\n\nTranscrierea (doar local): {report.get('transcript')}")
        if report.get("warnings"):
            msg += "\n\nAtenție:\n" + "\n".join("  • " + w for w in report["warnings"])
        self.log(f"✅ Film Principal gata: {report.get('timeline')} ({m} min {s} s).")
        show_report(self, "🎬 Film Principal", msg)

    def on_timeline_cancelled(self, msg):
        self._timeline_done_ui()
        self.log(f"⛔ {msg}")
        show_report(self, "Timeline anulat", msg)

    def _timeline_done_ui(self):
        self._set_cancel_enabled(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.timeline_btn.setEnabled(len(self.clusters) > 0)
        self.execute_btn.setEnabled(len(self.clusters) > 0)
        self.film_btn.setEnabled(len(self.clusters) > 0)
        self.scan_apply_btn.setEnabled(True)

    def on_timeline_error(self, err_msg):
        self._timeline_done_ui()
        self.log(f"EROARE la timeline: {err_msg}")
        show_report(self, "Eroare Timeline DaVinci Resolve", err_msg, error=True)

    def on_timeline_finished(self, report):
        self._timeline_done_ui()
        self._remember_roles((report.get("media") or {}).get("roles_read") or {})
        self.progress_bar.setValue(100)
        mins = int(report.get("total_seconds", 0) // 60)
        secs = int(report.get("total_seconds", 0) % 60)
        warnings = report.get("warnings", [])
        has_main = bool(report.get("timeline"))
        msg = (
            f"Timeline creat în DaVinci Resolve: {report.get('timeline')}\n\n"
            f"• Momente: {report.get('moments')}\n"
            f"• Clipuri plasate: {report.get('video_clips')} video + {report.get('audio_clips')} audio "
            f"({report.get('clips_placed')} din {report.get('clips_planned')} planificate)\n"
            f"• Piste: {report.get('video_tracks')} video, {report.get('audio_tracks')} audio\n"
            f"• Durată: {mins} min {secs} s"
        ) if has_main else "Timeline-ul mare a fost sărit (debifat în panoul 02)."
        if report.get("notes"):
            msg += "\n\nCeasuri corectate după sunet:\n" + "\n".join("  " + n for n in report["notes"])
            for line in report["notes"]:
                self.log(line)
        if report.get("sound_notes"):
            msg += "\n\nSunetul în timeline-ul mare:\n" + "\n".join("  " + n for n in report["sound_notes"])
            for line in report["sound_notes"]:
                self.log(f"🔊 {line}")
        media = report.get("media") or {}
        if media:
            msg += (f"\n\nMedia Pool: {media.get('files', 0)} fișiere ({media.get('imported', 0)} importate acum), "
                    f"{len(media.get('keywords', []))} Smart Bins din Keywords.")
        for sub in report.get("moment_timelines", []):
            msg += (f"\n\nTimeline moment: {sub.get('timeline')}\n"
                    f"• Clipuri: {sub.get('video_clips')} video + {sub.get('audio_clips')} audio, "
                    f"{sub.get('audio_tracks')} piste audio")
            self.log(f"✅ Timeline '{sub.get('timeline')}' gata: {sub.get('video_clips')} video + {sub.get('audio_clips')} audio.")
        extras = [(report.get("highlight"), "Timeline highlight-uri", "highlights"),
                  (report.get("best_moment"), "Timeline Best Moment", "best moment")]
        for sub, title, tag in extras:
            if not sub:
                continue
            hm, hs = int(sub.get("total_seconds", 0) // 60), int(sub.get("total_seconds", 0) % 60)
            msg += (f"\n\n{title}: {sub.get('timeline')}\n"
                    f"• Clipuri: {sub.get('video_clips')} video + {sub.get('audio_clips')} audio\n"
                    f"• Piste: {sub.get('video_tracks')} video, {sub.get('audio_tracks')} audio\n"
                    f"• Durată: {hm} min {hs} s")
            for line in sub.get("notes", []):
                self.log(f"[{tag}] {line}")
            if sub.get("notes"):
                msg += "\n\nCompoziția zonelor (real):\n" + "\n".join("  " + n for n in sub["notes"])
            warnings = list(warnings) + list(sub.get("warnings", []))
        if warnings:
            msg += f"\n\n⚠ {len(warnings)} avertismente (vezi Jurnal)."
            for w in warnings:
                self.log(f"⚠ {w}")
        msg += "\n\n" + self.SMART_BINS_HELP
        if has_main:
            self.log(f"✅ Timeline '{report.get('timeline')}' gata: {report.get('video_clips')} video + {report.get('audio_clips')} audio.")
        for sub, _title, _tag in extras:
            if sub:
                self.log(f"✅ Timeline '{sub.get('timeline')}' gata: {sub.get('video_clips')} video + {sub.get('audio_clips')} audio.")
        show_report(self, "Timeline creat", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Organizare Media Varianta 08")
    app.setApplicationVersion("8.9.0")
    app.setOrganizationName("Organizare Media Varianta 08")
    apply_light_theme(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
