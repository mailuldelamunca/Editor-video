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
    subprocess.run([FFMPEG_BIN, "-v", "quiet", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=320x180:d=4:r=25",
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
check([len(b.frames) for b in blocks] == [3, 2, 2], "cadre: 3 / 2 (un clip fără fișier) / 2 (clipuri repetate o dată)")
check(all(p.startswith(os.environ["LOCALAPPDATA"]) for b in blocks for p in b.frames), "cadrele stau în LOCALAPPDATA, nu lângă material")
content = md.build_request_content(blocks, "nunta")
check(sum(1 for c in content if c["type"] == "image") == 7, "cererea are toate cele 7 cadre")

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
    dlg.table.cellWidget(2, 0).use.setChecked(False)     # al treilea se lipește de al doilea
    dlg.apply()
    check(dlg.result_rows == [("Pregatiri_Mireasa", "11:30:00"), ("Pregatiri_Mire", "12:44:00")],
          "„Pune în tabel”: nume + ore; blocul debifat se lipește de cel dinainte")
    dlg.gap_spin.setValue(5)
    dlg2 = pd.ProposeDialog(w, files, FFMPEG_BIN)
    dlg2.gap_spin.setValue(5)
    dlg2.recompute()
    dlg2.frames_thread.wait(60000)
    check(dlg2.table.rowCount() == 4, "„Recalculează” cu pauză 5 min: 4 momente")
    dlg2.reject()

    w.apply_proposed(dlg.result_rows)
    names = [w.schedule_table.cellWidget(r, 0).text() for r in range(w.schedule_table.rowCount())]
    times = [w.schedule_table.cellWidget(r, 1).time().toString("HH:mm:ss") for r in range(w.schedule_table.rowCount())]
    check(names == ["01_Pregatiri_Mireasa", "02_Pregatiri_Mire"] and times == ["11:30:00", "12:44:00"],
          "momentele propuse ajung în tab-ul 01")
    check(app_gui.load_store()["folders"][app_gui.folder_key(tmp)]["rows"][0]["name"] == "01_Pregatiri_Mireasa",
          "și se salvează imediat")
    w.close()

print("\n" + ("TEST PROPUNE MOMENTE: OK" if not fails else f"{len(fails)} EȘUATE: {fails}"))
sys.exit(1 if fails else 0)
