"""v7.1.0: „🧭 Propune momente” — blocuri după pauze, cadre, nume de la Claude (simulat), fereastra și tabelul.
Python 3.13: partea fără fereastră. Python 3.14 (PyQt6): și fereastra. Nu apelează API-ul real și nu atinge Resolve."""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from types import SimpleNamespace

tmp = tempfile.mkdtemp(prefix="om_v710_")
os.environ["APPDATA"] = os.path.join(tmp, "appdata")
os.environ["LOCALAPPDATA"] = os.path.join(tmp, "localappdata")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import moment_detect as md
from media_organizer import MediaFile
from resolve_timeline import FFMPEG_BIN

fails = []


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


def vid(name, start, dur=60.0, path=None):
    return MediaFile(path=path or os.path.join(tmp, name), filename=name, file_type="Video", audio_category="",
                     device_category="Camera_Video", device_name="Sony_FX3", role_label="", duration=dur,
                     start_time=start, end_time=start + timedelta(seconds=dur), timecode=None, time_reference=None,
                     sample_rate=48000, bit_depth=None, channels=2, resolution="1920x1080", fps=25.0)


# clipuri video reale mici (ca ffmpeg să aibă din ce scoate cadre)
def make_clip(name, color):
    p = os.path.join(tmp, name)
    subprocess.run([FFMPEG_BIN, "-v", "quiet", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=160x90:d=60:r=5",
                    "-pix_fmt", "yuv420p", p], check=False)
    return p


day = datetime(2026, 10, 3)
files = []
for i in range(4):                                       # 11:30 - 11:34 (bloc 1)
    files.append(vid(f"A{i}.mp4", day.replace(hour=11, minute=30) + timedelta(minutes=i), path=make_clip(f"A{i}.mp4", "red")))
for i in range(3):                                       # 12:49 (pauză 75 min) bloc 2
    files.append(vid(f"B{i}.mp4", day.replace(hour=12, minute=49) + timedelta(minutes=i), path=make_clip(f"B{i}.mp4", "blue")))
files.append(vid("C0.mp4", day.replace(hour=12, minute=59)))     # pauză 8 min: rămâne în blocul 2 la prag 15
for i in range(2):                                       # 16:10 bloc 3
    files.append(vid(f"D{i}.mp4", day.replace(hour=16, minute=10) + timedelta(minutes=i), path=make_clip(f"D{i}.mp4", "green")))
drone = vid("DJI_0001.mp4", day.replace(hour=14))
drone.is_drone = True
files.append(drone)

# 1. blocuri
blocks = md.detect_blocks(files, 15)
check([len(b.files) for b in blocks] == [4, 4, 2], "3 blocuri după pauze ≥15 min; drona nu intră")
check([b.start.strftime("%H:%M") for b in blocks] == ["11:30", "12:49", "16:10"], "orele de început ale blocurilor")
check(len(md.detect_blocks(files, 5)) == 4, "pragul de 5 min separă și pauza de 8 min")
check(blocks[0].slot_time() == "11:30:00", "primul moment începe la primul clip")
check(blocks[1].slot_time() == "12:44:00", "momentul următor începe cu 5 min înaintea primului clip (sunete pornite mai devreme)")

# 2. cadre (ffmpeg real, în LOCALAPPDATA)
for b in blocks:
    md.extract_frames(b, FFMPEG_BIN)
check(len(blocks[0].frames) == 7 and len(blocks[2].frames) == 7, "v7.51: câte 7 cadre pe moment")
check(4 <= len(blocks[1].frames) <= 7, "momentul cu un clip fără fișier are mai puține cadre, fără erori")
check(all([f.time for f in b.frame_info] == sorted(f.time for f in b.frame_info) for b in blocks), "cadrele sunt în ordinea orei")
check(all(f.clip_start <= f.time <= f.clip_start + timedelta(seconds=f.file.duration) for b in blocks for f in b.frame_info),
      "ora fiecărui cadru cade în clipul lui")
check(len({(f.file.path, f.time) for f in blocks[0].frame_info}) == 7, "cadre diferite (fără repetări)")
check(blocks[0].frame_info[0].time.strftime("%H:%M") == "11:30" and blocks[0].frame_info[-1].time.strftime("%H:%M") == "11:33",
      "cadrele acoperă tot momentul, de la început la sfârșit")
check(all(p.startswith(os.environ["LOCALAPPDATA"]) for b in blocks for p in b.frames), "cadrele stau în LOCALAPPDATA, nu lângă material")
content = md.build_request_content(blocks, "nunta")
check(sum(1 for c in content if c["type"] == "image") == 9, "la AI pleacă doar 3 cadre pe moment (început · mijloc · sfârșit)")

# 2b. v7.51: moment nou de la un clip ales; pauză minimă 1 min
a2 = files[2].path
sp = md.detect_blocks(files, 15, {a2})
check([b.start.strftime("%H:%M") for b in sp] == ["11:30", "11:32", "12:49", "16:10"], "✂ moment nou de la clipul A2 (fără pauză)")
check(sp[1].split_by_user and not sp[2].split_by_user, "momentul împărțit de utilizator e marcat")
check(sp[1].slot_time() == "11:32:00" and sp[0].slot_time() == "11:30:00", "ora momentului nou = începutul clipului ales")
check(len(md.detect_blocks(files, 15, {files[0].path})) == 3, "click pe primul clip al unui moment nu schimbă nimic")
check(len(md.detect_blocks(files, 1)) == 4, "pauza minimă de 1 min funcționează")

# 3. nume de la Claude (client simulat)
sent = {}


class FakeMessages:
    def create(self, **kw):
        sent.update(kw)
        out = {"moments": [{"block": 1, "name": "01_Pregătiri Mireasă", "description": "rochie, machiaj"},
                           {"block": 2, "name": "Pregatiri_Mire", "description": "costum, papion"},
                           {"block": 3, "name": "Cununia religioasă", "description": "biserica"}]}
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(out))])


fake = SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages()))
md.name_blocks_with_claude(blocks, "nunta", client=fake)
check([b.name for b in blocks] == ["Pregatiri_Mireasa", "Pregatiri_Mire", "Cununia_religioasa"],
      "numele AI curățate (fără diacritice, fără „01_”, cu _)")
check(blocks[1].description == "costum, papion", "descrierea AI ajunge pe bloc")
check(sent["model"] == "claude-opus-5-5" and sent["output_config"]["format"]["type"] == "json_schema", "cerere: model și răspuns JSON")
check(sent.get("fallbacks") == "default" and "server-side-fallback-2026-07-01" in sent.get("betas", []), "cerere: fallback la refuz")


class Refuse:
    def create(self, **kw):
        return SimpleNamespace(stop_reason="refusal", content=[])


try:
    md.name_blocks_with_claude(blocks, client=SimpleNamespace(beta=SimpleNamespace(messages=Refuse())))
    check(False, "refuzul AI dă eroare clară")
except md.NamingError as e:
    check("refuzat" in str(e), "refuzul AI dă eroare clară")

# 4. fereastra (doar cu PyQt6)
try:
    from PyQt6.QtWidgets import QApplication, QDialog
except ImportError:
    print("(fereastra sărită: fără PyQt6)")
else:
    app = QApplication.instance() or QApplication(sys.argv)
    import app_gui
    import propose_dialog as pd

    check(pd.save_key("sk-ant-test-123") and pd.load_key() == "sk-ant-test-123", "cheia API: salvată criptat și citită înapoi")
    check(b"sk-ant" not in open(pd.key_path(), "rb").read(), "cheia nu e în clar pe disc")
    pd.forget_key()
    check(pd.load_key() == "", "„Ține minte” debifat: cheia se șterge")

    w = app_gui.MainWindow()
    w.src_edit.setText(tmp)
    w.on_source_changed(tmp)
    dlg = pd.ProposeDialog(w, files, FFMPEG_BIN, "nunta")
    dlg.frames_thread.wait(60000)
    app.processEvents()
    check(dlg.table.rowCount() == 3 and dlg.count_label.text().startswith("3"), "fereastra arată 3 momente")
    check(dlg.table.cellWidget(0, 1).labels[0].pixmap() is not None and not dlg.table.cellWidget(0, 1).labels[0].pixmap().isNull(),
          "fereastra arată cadrele")
    dlg.table.cellWidget(0, 4).setText("Pregatiri Mireasa")
    dlg.table.cellWidget(1, 4).setText("Pregatiri_Mire")
    check(not any(dlg.table.cellWidget(r, 0).use.isChecked() for r in range(3)), "v7.52: rândurile vin debifate")
    dlg.table.cellWidget(1, 0).use.setChecked(True)      # al treilea rămâne debifat: se lipește de al doilea
    check(all(dlg.table.cellWidget(r, 0).tot is not None and not dlg.table.cellWidget(r, 0).tot.isChecked() for r in range(3)),
          "v7.7: fiecare rând are căsuța TOT, nebifată")
    dlg.table.cellWidget(2, 0).tot.setChecked(True)      # TOT pe rândul lipit → momentul al doilea devine TOT
    dlg.apply()
    check(dlg.result_rows == [("Pregatiri_Mireasa", "11:30:00", False), ("Pregatiri_Mire", "12:44:00", True)],
          "„Pune în tabel”: nume + ore + TOT; blocul debifat (cu TOT) se lipește de cel dinainte")
    dlg.gap_spin.setValue(5)
    dlg2 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    dlg2.gap_spin.setValue(5)
    dlg2.recompute()
    dlg2.frames_thread.wait(60000)
    check(dlg2.table.rowCount() == 4, "„Recalculează” cu pauză 5 min: 4 momente")
    dlg2.reject()
    dlg3 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    dlg3.gap_spin.setValue(1)
    check(dlg3.gap_spin.value() == 1, "pauza minimă se poate coborî la 1 min")
    dlg3.gap_spin.setValue(15)
    dlg3.recompute()
    dlg3.frames_thread.wait(60000)
    app.processEvents()
    th = dlg3.table.cellWidget(0, 1).thumbs
    check(sum(t.frame is not None for t in th) == 7 and th[3].clock.text().startswith("🕒 11:3"), "7 cadre cu ora sub fiecare")
    dlg3.table.cellWidget(0, 4).setText("Pregatiri_Mireasa")
    dlg3.split_at(a2)
    dlg3.frames_thread.wait(60000)
    app.processEvents()
    check(dlg3.table.rowCount() == 4 and "ales de tine" in dlg3.table.item(1, 2).text(), "✂ în fereastră: apare momentul nou")
    check(dlg3.table.cellWidget(0, 4).text() == "Pregatiri_Mireasa", "numele scrise rămân după împărțire")
    dlg3.table.cellWidget(1, 4).setText("Machiaj")
    dlg3.apply()
    check([r[:2] for r in dlg3.result_rows[:2]] == [("Pregatiri_Mireasa", "11:30:00"), ("Machiaj", "11:32:00")],
          "momentul nou ajunge în tabel cu ora lui")
    dlg4 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    dlg4.split_at(a2)
    dlg4.clear_splits()
    dlg4.frames_thread.wait(60000)
    check(dlg4.table.rowCount() == 3 and not dlg4.unsplit_btn.isVisibleTo(dlg4), "⟲ Anulează împărțirile")
    dlg4.reject()

    # v7.52: „Selectează tot” și bifele/numele păstrate la Recalculează
    d5 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    d5.gap_spin.setValue(5)
    d5.recompute()
    check(d5.table.rowCount() == 4 and d5.all_btn.text().startswith("☑"), "4 rânduri la 5 min, butonul „Selectează tot”")
    d5.toggle_all()
    check(all(c.isChecked() for c in d5._checks()) and d5.all_btn.text().startswith("☐"), "„Selectează tot” bifează tot")
    d5.toggle_all()
    check(not any(c.isChecked() for c in d5._checks()), "„Deselectează tot” debifează tot")
    d5.table.cellWidget(2, 0).use.setChecked(True)       # C0 (pauză de 8 min) = început de moment
    d5.table.cellWidget(2, 4).setText("Tort")
    d5.table.cellWidget(3, 4).setText("Restaurant")      # nebifat, dar cu nume
    d5.gap_spin.setValue(15)
    d5.recompute()
    check(d5.table.rowCount() == 4, "la 15 min rândul bifat rămâne moment separat")
    check(d5.table.cellWidget(2, 0).use.isChecked() and d5.table.cellWidget(2, 4).text() == "Tort",
          "bifa și numele rămân după Recalculează (5 → 15 min)")
    check("ales de tine" in d5.table.item(2, 2).text(), "rândul păstrat apare ca „început ales de tine”")
    check(d5.table.cellWidget(3, 4).text() == "Restaurant", "numele unui rând nebifat rămâne și el")
    d5.gap_spin.setValue(1)
    d5.recompute()
    check(d5.table.rowCount() == 4 and d5.table.cellWidget(2, 0).use.isChecked(), "înapoi la 1 min: bifa e tot acolo")
    d5.table.cellWidget(2, 0).use.setChecked(False)
    d5.gap_spin.setValue(15)
    d5.recompute()
    check(d5.table.rowCount() == 3, "debifat apoi Recalculează la 15 min: se lipește la loc")
    d5.frames_thread.wait(60000)
    d5.reject()

    # v7.6: stele pe cadre (☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆), aplicate pe clipuri și ținute minte pe folder
    d6 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    d6.frames_thread.wait(60000)
    app.processEvents()
    th0 = d6.table.cellWidget(0, 1).thumbs[1]
    fr = th0.frame
    levels = [d6.toggle_wow(fr) for _ in range(4)]
    check(levels == [1, 2, 3, 0], "steaua trece ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆")
    d6.toggle_wow(fr); d6.toggle_wow(fr)
    check(th0.wow == 2 and th0.star.text() == "⭐⭐", "cadrul arată ⭐⭐")
    check("⭐⭐ 1" in d6.table.item(0, 3).text(), "coloana Clipuri numără stelele")
    same = [t for t in d6.table.cellWidget(0, 1).thumbs if t.frame is not None and t.frame.file.path == fr.file.path]
    check(all(t.wow == 2 for t in same), "toate cadrele aceluiași clip arată aceeași stea")
    d6.gap_spin.setValue(5); d6.recompute(); d6.frames_thread.wait(60000); app.processEvents()
    check(d6.wow[fr.file.path][0] == 2, "steaua rămâne la „Recalculează”")
    ch = d6.wow_changes()
    check(list(ch) == [fr.file.path] and ch[fr.file.path][0] == 2 and abs(ch[fr.file.path][1] - (fr.time - fr.clip_start).total_seconds()) < 0.1,
          "se ține minte și secunda cadrului marcat")
    w.scanned_files = files
    w._apply_wow_changes(ch)
    starred = next(f for f in files if f.path == fr.file.path)
    check(starred.wow_stars == 2 and starred.is_wow_moment, "clipul primește ⭐⭐ și devine WOW")
    starred.wow_stars, starred.is_wow_moment, starred.wow_at = 0, False, None     # ca după o scanare nouă
    check(w._apply_saved_wow(files) == 1 and starred.wow_stars == 2, "după o scanare nouă steaua revine (salvată pe folder)")
    d6.reject()
    d7 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    check(d7.wow[fr.file.path][0] == 2, "fereastra deschisă din nou arată steaua")
    d7.reject()
    from PyQt6.QtWidgets import QComboBox
    w.populate_files_table()
    r = next(i for i, f in enumerate(w.scanned_files) if f.path == files[1].path)
    combo = w.files_table.cellWidget(r, 0).findChild(QComboBox)
    check(combo is not None and combo.count() == 4, "tab 03: alegerea — / ⭐ / ⭐⭐ / ⭐⭐⭐ pe fiecare clip")
    combo.setCurrentIndex(3)
    check(files[1].wow_stars == 3 and files[1].is_wow_moment and w.files_table.item(r, 8).text() == "Green",
          "tab 03: ⭐⭐⭐ face clipul WOW, verde")
    check(app_gui.load_store()["folders"][app_gui.folder_key(tmp)]["wow"][files[1].path][0] == 3, "tab 03: steaua se ține minte pe folder")
    d8 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    check(d8.wow[files[1].path][0] == 3, "steaua din tab 03 se vede și în „Propune momente”")
    d8.reject()
    combo.setCurrentIndex(0)
    check(files[1].wow_stars == 0 and not files[1].is_wow_moment, "tab 03: — scoate steaua")
    w.apply_proposed(dlg.result_rows)
    names = [w.schedule_table.cellWidget(r, 0).text() for r in range(w.schedule_table.rowCount())]
    times = [w.schedule_table.cellWidget(r, 1).time().toString("HH:mm:ss") for r in range(w.schedule_table.rowCount())]
    check(names == ["01_Pregatiri_Mireasa", "02_Pregatiri_Mire"] and times == ["11:30:00", "12:44:00"],
          "momentele propuse ajung în tab-ul 01")
    check(app_gui.load_store()["folders"][app_gui.folder_key(tmp)]["rows"][0]["name"] == "01_Pregatiri_Mireasa",
          "și se salvează imediat")
    moments = app_gui.load_store()["folders"][app_gui.folder_key(tmp)]["moments"]
    check(moments["02_Pregatiri_Mire"]["whole"] is True and moments["01_Pregatiri_Mireasa"]["whole"] is False,
          "v7.7: TOT din „Propune momente” se ține minte la momentul lui")
    d9 = pd.ProposeDialog(w, files, FFMPEG_BIN, "nunta", ["Pregatiri_Mire"])
    d9.frames_thread.wait(60000)
    d9.table.cellWidget(1, 4).setText("Pregatiri_Mire")
    check(not d9.table.cellWidget(0, 0).tot.isChecked(), "v7.7: rândul fără TOT rămâne nebifat la redeschidere")
    d9.reject()
    from media_organizer import MomentCluster
    w.clusters = [MomentCluster(1, "01_Pregatiri_Mireasa", None, None, "Blue", []),
                  MomentCluster(2, "02_Pregatiri_Mire", None, None, "Orange", [])]
    w.populate_moments_table()
    tot0, tot1 = w.moments_table.cellWidget(0, 9).whole_check, w.moments_table.cellWidget(1, 9).whole_check
    check(not tot0.isChecked() and tot1.isChecked() and w.clusters[1].keep_whole,
          "v7.7: tab 02 arată TOT ales în „Propune momente”")
    tot0.setChecked(True)
    tot1.setChecked(False)
    w.save_program()
    moments = app_gui.load_store()["folders"][app_gui.folder_key(tmp)]["moments"]
    check(moments["01_Pregatiri_Mireasa"]["whole"] is True and moments["02_Pregatiri_Mire"]["whole"] is False,
          "v7.7: TOT schimbat în tab 02 se ține minte")
    w.populate_moments_table()
    check(w.moments_table.cellWidget(0, 9).whole_check.isChecked() and not w.moments_table.cellWidget(1, 9).whole_check.isChecked(),
          "v7.7: TOT revine în tab 02")
    check(not w.hl_single_check.isChecked() and not w.bm_single_check.isChecked(),
          "v7.7: „Un singur track video” vine nebifat în 03 și 04")
    w.clusters = []
    w.close()

print("\n" + ("TEST PROPUNE MOMENTE: OK" if not fails else f"{len(fails)} EȘUATE: {fails}"))
sys.exit(1 if fails else 0)
