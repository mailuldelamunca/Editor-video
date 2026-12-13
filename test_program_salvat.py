"""v7.0.2: tabelul de momente se salvează și revine; corecturile din tab-ul 02 ajung în tab-ul 01; Help RO/EN.
Rulează cu Python 3.14 (PyQt6): QT_QPA_PLATFORM=offscreen python test_program_salvat.py"""
import os
import sys
import tempfile
from datetime import datetime

tmp = tempfile.mkdtemp(prefix="om_v702_")
os.environ["APPDATA"] = os.path.join(tmp, "appdata")          # nu atingem salvarea reală a utilizatorului
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTime
import app_gui
from media_organizer import MomentCluster, TIMELINE_PACKED, TIMELINE_NONE, read_moments_file

app = QApplication.instance() or QApplication(sys.argv)
fails = []


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


folder_a = os.path.join(tmp, "Nunta A")
folder_b = os.path.join(tmp, "Nunta B")
os.makedirs(folder_a)
os.makedirs(folder_b)


def names(w):
    return [w.schedule_table.cellWidget(r, 0).text() for r in range(w.schedule_table.rowCount())]


# 1. prima pornire: preset Nuntă (nu exemplul de test); corectăm și se salvează
w = app_gui.MainWindow()
check(names(w)[:2] == ["01_Pregatiri_Mire", "02_Pregatiri_Mireasa"], "prima pornire: preset Nuntă")
w.src_edit.setText(folder_a)
w.on_source_changed(folder_a)
w.schedule_table.cellWidget(0, 0).setText("01_Pregatiri_Mireasa")
w.schedule_table.cellWidget(0, 1).setTime(QTime(11, 30))
w.schedule_table.cellWidget(1, 0).setText("02_Pregatiri_Mire")
w.schedule_table.cellWidget(1, 1).setTime(QTime(12, 49))
w.schedule_changed()
check(w._save_timer.isActive(), "o modificare pornește salvarea automată")
w.close()                                            # closeEvent salvează imediat
check(os.path.exists(app_gui.store_path()), "fișierul de salvare există în APPDATA")

# 2. repornire: revine folderul și tabelul corectat
w2 = app_gui.MainWindow()
check(w2.src_edit.text() == folder_a, "repornire: ultimul folder sursă revine")
check(names(w2)[:2] == ["01_Pregatiri_Mireasa", "02_Pregatiri_Mire"], "repornire: numele corectate revin")
check(w2.schedule_table.cellWidget(0, 1).time().toString("HH:mm") == "11:30", "repornire: ora corectată revine")
check("Salvat" in w2.save_status.text() or "salvat" in w2.save_status.text(), "mesaj vizibil: program salvat încărcat")

# 3. tab 02: redenumire și culoare -> tab 01; alegerea Lipite se păstrează
start = datetime(2026, 1, 1, 11, 30)
w2.clusters = [MomentCluster(index=1, name="01_Pregatiri_Mireasa", start_time=start, end_time=start, color="Orange", files=[]),
               MomentCluster(index=2, name="02_Pregatiri_Mire", start_time=start, end_time=start, color="Apricot", files=[])]
w2.populate_moments_table()
w2.moments_table.item(0, 1).setText("01_Mireasa_Acasa")
check(names(w2)[0] == "01_Mireasa_Acasa", "redenumirea din tab 02 ajunge în tab 01")
w2.moments_table.cellWidget(1, 2).setCurrentText("Blue")
check(w2.schedule_table.cellWidget(1, 6).currentText() == "Blue", "culoarea din tab 02 ajunge în tab 01")
w2.moments_table.cellWidget(0, 8).timeline_buttons[TIMELINE_PACKED].setChecked(True)
w2.moments_table.cellWidget(0, 7).setValue(6.0)
w2.close()

w3 = app_gui.MainWindow()
check(names(w3)[0] == "01_Mireasa_Acasa", "redenumirea din tab 02 rămâne după repornire")
w3.clusters = [MomentCluster(index=1, name="01_Mireasa_Acasa", start_time=start, end_time=start, color="Orange", files=[])]
check(w3.clusters[0].timeline_mode == TIMELINE_NONE, "(moment nou fără alegere)")
w3.populate_moments_table()
check(w3.clusters[0].timeline_mode == TIMELINE_PACKED, "alegerea „Lipite” revine după repornire")
check(abs(w3.moments_table.cellWidget(0, 7).value() - 6.0) < 1e-6, "Best Moment maxim revine după repornire")

# 4. alt folder: o modificare nesalvată rămâne la folderul vechi; fiecare folder are tabelul lui
w3.schedule_table.cellWidget(1, 0).setText("02_Mire_Acasa")
w3.schedule_changed()
w3.src_edit.setText(folder_b)
w3.on_source_changed(folder_b)                       # folder nou: preia tabelul de acum
w3.schedule_table.cellWidget(0, 0).setText("01_Doar_In_B")
w3.save_program()
w3.src_edit.setText(folder_a)
w3.on_source_changed(folder_a)
check(names(w3)[:2] == ["01_Mireasa_Acasa", "02_Mire_Acasa"], "înapoi la folderul A: tabelul lui A, cu modificarea nesalvată")
w3.src_edit.setText(folder_b)
w3.on_source_changed(folder_b)
check(names(w3)[0] == "01_Doar_In_B", "folderul B își păstrează tabelul lui")

# 5. Salvează în fișierul Momente: fără prefix dublu la recitire
w3._confirm = lambda *a, **k: True
app_gui.QMessageBox.information = staticmethod(lambda *a, **k: None)
w3.save_moments_file()
target = os.path.join(folder_b, "Momente.txt")
check(os.path.exists(target), "Momente.txt scris în folderul sursă")
entries, bad = read_moments_file(target)
check(not bad and entries[0].name == "Doar_In_B", "Momente.txt: numele fără „01_”, recitite corect")
n = w3.apply_moments_file(target)
check(names(w3)[0] == "01_Doar_In_B" and n == w3.schedule_table.rowCount(), "recitit: „01_Doar_In_B”, nu „01_01_…”")
asked = []
w3._confirm = lambda *a, **k: asked.append(1) or False
w3.scan_and_apply_schedule()                          # fișierul nu s-a schimbat: nu mai întreabă
check(not asked, "fișierul Momente neschimbat: nu mai întreabă la scanare")
if getattr(w3, "scanner_thread", None):
    w3.scanner_thread.wait(20000)

# 6. Help în română și engleză
w3.show_help()
dlg = w3._help_dialog
from PyQt6.QtWidgets import QTextBrowser, QPushButton
view = dlg.findChild(QTextBrowser)
check("AICI" in app_gui.HELP_RO or "Locul unic" in view.toPlainText(), "Help în română: unde se corectează momentele")
en = [b for b in dlg.findChildren(QPushButton) if "English" in b.text()][0]
en.click()
check("where you enter and correct" in view.toPlainText(), "Help în engleză")
dlg.close()
w3.close()

print("\n" + ("TOATE OK" if not fails else f"{len(fails)} EȘUATE: {fails}"))
sys.exit(1 if fails else 0)
