"""v8.0.0 (Varianta 08): datele separate (Varianta08), stelele recomandate de AI local (Ollama SIMULAT) și învățarea.
Python 3.13: partea fără fereastră. Python 3.14 (PyQt6): și butoanele din fereastră.
Nu folosește Ollama-ul real: un server mic, local, răspunde în locul lui; Ollama „oprit” = un port pe care nu ascultă nimeni.
Verifică la final că în folderele Varianta07 nu s-a scris și nu s-a schimbat nimic."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

tmp = tempfile.mkdtemp(prefix="om_v800_")
os.environ["APPDATA"] = os.path.join(tmp, "appdata")            # nu atingem salvările reale ale utilizatorului
os.environ["LOCALAPPDATA"] = os.path.join(tmp, "localappdata")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app_paths
import moment_detect as md
import modul_ai_stele as ai
from media_organizer import MediaFile, MomentCluster, set_wow_stars
from resolve_timeline import FFMPEG_BIN

fails = []


def check(cond, what):
    print(("OK   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


# --- salvarea „Variantei 07” existentă: nu are voie să se schimbe ------------------------------------------------
store07 = app_paths.legacy_store_path_07()
os.makedirs(os.path.dirname(store07), exist_ok=True)
src_folder = os.path.join(tmp, "Nunta Test")
os.makedirs(src_folder)
key = os.path.normcase(os.path.normpath(src_folder))
with open(store07, "w", encoding="utf-8") as fh:
    json.dump({"folders": {key: {"rows": [{"name": "01_Pregatiri", "time": "10:00:00", "color": "Orange"},
                                          {"name": "02_Cununie", "time": "13:00:00", "color": "Blue"}],
                                 "wow": {os.path.join(src_folder, "A0.mp4"): [3, 5.0]}}}}, fh)
before07 = open(store07, "rb").read()


def files_under(path):
    return sorted(os.path.join(r, f) for r, _d, fs in os.walk(path) for f in fs) if os.path.isdir(path) else []


before07_files = files_under(os.path.join(tmp, "appdata", "OrganizareMedia", "Varianta07")) + \
    files_under(os.path.join(tmp, "localappdata", "OrganizareMedia", "Varianta07"))

# 1. căile lui 08
check(app_paths.roaming_dir("x").endswith(os.path.join("OrganizareMedia", "Varianta08", "x")), "APPDATA → Varianta08")
check(md.frames_dir().endswith(os.path.join("OrganizareMedia", "Varianta08", "cadre")), "cadrele → LOCALAPPDATA\\Varianta08\\cadre")
for p in (ai.recommendations_path(), ai.report_path(), ai.profile_path(), ai.settings_path()):
    check(os.sep + "Varianta08" + os.sep in p, f"fișier AI în Varianta08: {os.path.basename(p)}")
check("Varianta08" in open("propose_dialog.py", encoding="utf-8").read() or
      "roaming_dir(\"cheie_anthropic.bin\")" in open("propose_dialog.py", encoding="utf-8").read(),
      "cheia AI (Propune momente) → Varianta08")
check(ai.load_settings()["model"] == "qwen2.5vl:7b", "modelul implicit = qwen2.5vl:7b")
check("qwen3-vl:4b-instruct" in ai.MODEL_CHOICES, "se poate alege și qwen3-vl:4b-instruct")
ai.save_settings({**ai.load_settings(), "model": "qwen3-vl:4b-instruct"})
check(ai.load_settings()["model"] == "qwen3-vl:4b-instruct", "alegerea modelului se ține minte")
ai.save_settings({**ai.load_settings(), "model": ai.DEFAULT_MODEL})

# 2. cadrele: secundele și un cadru real scos cu ffmpeg
check(ai.frame_seconds(4) == [2.0], "clip scurt: 1 cadru, la mijloc")
check(ai.frame_seconds(100) == [15.0, 50.0, 85.0], "clip lung: 3 cadre (15% · 50% · 85%)")
clip = os.path.join(src_folder, "A0.mp4")
subprocess.run([FFMPEG_BIN, "-v", "quiet", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:d=12:r=10", "-pix_fmt", "yuv420p", clip],
               check=False)
fr = md.cached_frame(clip, 6.0, FFMPEG_BIN)
check(bool(fr) and os.path.getsize(fr) > 0 and os.sep + "Varianta08" + os.sep in fr, "cadru real în cache-ul lui 08")
check(md.cached_frame(clip, 6.0, FFMPEG_BIN) == fr, "același clip + secundă = același cadru (cache)")


# 3. Ollama oprit → mesaj clar
def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


off_url = f"http://127.0.0.1:{free_port()}"
try:
    ai.check_ollama(ai.DEFAULT_MODEL, off_url)
    check(False, "Ollama oprit → eroare")
except ai.OllamaError as e:
    check("Pornește aplicația Ollama" in str(e), "Ollama oprit → „Pornește aplicația Ollama”")

# 4. Ollama simulat (server local) ----------------------------------------------------------------------------------
seen = []
ANSWERS = {   # după numele clipului din mesaj (chei în engleză; A1 cu cheile vechi în română, care se acceptă și ele)
    "A0.mp4": {"category": "details", "stars": 2, "frame": 2, "score": 9, "reason": "Bride's shoes on the windowsill, warm light"},
    "A1.mp4": {"categorie": "emotie", "stele": 1, "cadru": 1, "scor": 8, "motiv": "Mama miresei plânge"},
    "A2.mp4": {"category": "dance", "stars": 3, "frame": 3, "score": 7, "reason": "First dance, smoke and lights"},
    "A3.mp4": {"category": "guests", "stars": 1, "frame": 1, "score": 3, "reason": "Guests at the table, blurry"},
    "A4.mp4": {"category": "fireworks", "stars": 3, "frame": 9, "score": 10, "reason": "Fireworks above the couple"},
    "A5.mp4": "nu e json",
    "A7.mp4": {"category": "dance", "stars": 3, "frame": 1, "score": 6, "reason": "Couple dancing, wide shot"},
    "A8.mp4": {"category": "dance", "stars": 3, "frame": 1, "score": 8, "reason": "Couple dancing in smoke, close-up"},
    "A9.mp4": {"category": "emotion", "stars": 1, "frame": 1, "score": 9, "reason": "Bride crying, slightly blurry"},
    "D0.mp4": {"category": "drone", "stars": 2, "frame": 1, "score": 9, "reason": "Aerial view of the venue at sunset"},
}


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/tags":
            self._send(200, {"models": [{"name": "qwen3-vl:4b-instruct"}, {"name": "qwen2.5vl:7b"}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        seen.append(req)
        if req.get("model") not in ("qwen3-vl:4b-instruct", "qwen2.5vl:7b"):
            return self._send(404, {"error": f"model '{req.get('model')}' not found"})
        user = req["messages"][-1]["content"]
        if "PĂSTRATE:" in user:                                   # rezumatul regulilor (doar text)
            content = json.dumps({"reguli": ["Dă stele detaliilor cu lumină caldă", "Nu da stele invitaților la masă"]})
        else:
            name = user.split("\n", 1)[0].replace("Clip: ", "")
            ans = ANSWERS.get(name, {"categorie": "altele", "stele": 0, "cadru": 1, "scor": 2, "motiv": "cadru obișnuit"})
            content = ans if isinstance(ans, str) else "```json\n" + json.dumps(ans, ensure_ascii=False) + "\n```"
        self._send(200, {"message": {"role": "assistant", "content": content}})


server = HTTPServer(("127.0.0.1", 0), FakeOllama)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_address[1]}"

check("qwen2.5vl:7b" in ai.check_ollama(ai.DEFAULT_MODEL, url), "Ollama simulat: modelele găsite")
try:
    ai.check_ollama("llava:13b", url)
    check(False, "model lipsă → eroare")
except ai.OllamaError as e:
    check("ollama pull llava:13b" in str(e), "model lipsă → „ollama pull …”")


TIMES = {"A0": (11, 0, 0), "A1": (14, 0, 0), "A2": (20, 0, 0), "A3": (15, 0, 0), "A4": (21, 0, 0), "A5": (16, 0, 0),
         "A6": (17, 0, 0), "A7": (20, 0, 30), "A8": (20, 1, 0), "A9": (13, 0, 0), "D0": (10, 0, 0)}


def vid(name, minute=0, dur=30.0, drone=False):
    h, m, sec = TIMES.get(name.split(".")[0], (18, minute, 0))
    start = datetime(2026, 10, 3, h, m, sec)
    return MediaFile(path=os.path.join(src_folder, name), filename=name, file_type="Video", audio_category="",
                     device_category="Camera_Video", device_name="Sony_FX3", role_label="", duration=dur,
                     start_time=start, end_time=start + timedelta(seconds=dur), timecode=None, time_reference=None,
                     sample_rate=48000, bit_depth=None, channels=2, resolution="1920x1080", fps=25.0, is_drone=drone)


files = [vid(f"A{i}.mp4") for i in range(10)] + [vid("D0.mp4", drone=True)]
MOMENTS = {"A0": "01_Pregatiri", "A9": "03_Cununie", "A1": "03_Cununie", "A3": "04_Masa", "A5": "04_Masa", "A6": "04_Masa",
           "A2": "05_Petrecere", "A7": "05_Petrecere", "A8": "05_Petrecere", "A4": "05_Petrecere"}
moment_of = {f.path: MOMENTS[f.filename[:2]] for f in files if f.filename[:2] in MOMENTS}
files.append(MediaFile(path=os.path.join(src_folder, "lav.wav"), filename="lav.wav", file_type="Audio", audio_category="Lavaliere",
                       device_category="Audio_Recorder", device_name="Deity", role_label="Lav", duration=600.0,
                       start_time=datetime(2026, 10, 3, 18, 0), end_time=None, timecode=None, time_reference=None,
                       sample_rate=48000, bit_depth=24, channels=1, resolution=None, fps=None))
set_wow_stars(files[6], 1, 4.0)                                   # A6: steaua pusă deja de om → sărită
fake_frames = os.path.join(tmp, "fake_frames")
os.makedirs(fake_frames)


def fake_frame(path, sec):
    p = os.path.join(fake_frames, f"{os.path.basename(path)}_{sec:.0f}.jpg")
    with open(p, "wb") as fh:
        fh.write(b"\xff\xd8fakejpg")
    return p


steps = []
res = ai.recommend_stars(files, FFMPEG_BIN, moment_of, model=ai.DEFAULT_MODEL, url=url,
                         min_score=6, source=src_folder, progress=lambda i, n, t: steps.append((i, n)),
                         frame_maker=fake_frame)
clips = res["clipuri"]
check(res["analizate"] == 9 and len(clips) == 9, f"9 clipuri analizate (A0-A9 + D0, fără A5 stricat și A6 cu stea): {res['analizate']}")
check(res["sarite_cu_stele"] == 1 and files[10].path in clips, "clipul cu stele puse de om e sărit; Drona e analizată")
stars = {c["fisier"][:2]: c["stele"] for c in clips.values()}
check(stars == {"A0": 2, "D0": 2, "A1": 1, "A2": 0, "A3": 0, "A4": 3, "A7": 0, "A8": 3, "A9": 0},
      f"stelele alese după reguli: {stars}")
check(clips[files[1].path]["categorie"] == "emotion", "cheile vechi în română se acceptă (emotie → emotion)")
check(clips[files[2].path]["de_ce"].startswith("repetat") and clips[files[7].path]["de_ce"].startswith("repetat"),
      "regula 2: din dansul 20:00-20:01 rămâne doar cel mai bun (A8)")
check(clips[files[9].path]["de_ce"] == "neclar / mișcat" and clips[files[9].path]["scor_ajustat"] == 6,
      "regula 3: „blurry” → scor 9-3 și fără stele")
check(clips[files[10].path]["moment"] == "Drona", "Drona: momentul „Drona”, ⭐⭐ (cadru aerian)")
check(any("JSON" in e for e in res["erori"]), "răspunsul stricat → eroare în raport, analiza continuă")
check(clips[files[0].path]["stele"] == 2 and clips[files[0].path]["secunda"] == 15.0, "A0: ⭐⭐, cadrul 2 = secunda 15")
check(clips[files[3].path]["stele"] == 0, "A3: invitați, scor mic → fără stele")
check(clips[files[4].path]["cadru"] == 3, "A4: cadrul 9 (inexistent) → ultimul cadru")
first = seen[0]
check(len(first["messages"][-1]["images"]) == 3 and first["format"]["properties"]["stars"]["maximum"] == 3,
      "cererea către Ollama: 3 imagini + schema JSON (în engleză)")
check("Moment in the day's schedule: 01_Pregatiri" in first["messages"][-1]["content"], "momentul clipului e în mesaj")
check("OPENING" in first["messages"][0]["content"], "instrucțiunile modelului sunt în engleză")
check("GUSTURILE" not in first["messages"][0]["content"], "fără profil încă → fără reguli în instrucțiuni")
check(steps and steps[-1] == (10, 10), "progresul ajunge la capăt")

props = ai.proposals(res, files)
check(set(props) == {files[0].path, files[1].path, files[4].path, files[8].path, files[10].path},
      "propunerile: A0, A1, A4, A8, D0")
check(files[6].path not in props, "steaua omului nu se înlocuiește")

text = ai.write_report(res)
check(os.path.exists(ai.report_path()) and "⭐⭐ ÎNCEPUT (introducere): 2" in text and "⭐⭐⭐ FINAL: 2" in text
      and "cadru aerian / dronă" in text and "repetat: 2" in text,
      "raport_stele.txt: secțiunile Început / Final / WOW")
check("nicio imagine nu a plecat pe internet" in text, "raportul spune că totul a rulat local")
ai.save_recommendations(key, res)
check(ai.load_recommendations(key)["analizate"] == 9, "recomandari_stele.json se citește înapoi")

# regula 1 și 4 pe o nuntă mare (simulată): limite pe nuntă, pe moment, ⭐⭐ și ⭐⭐⭐
big = {"clipuri": {}}
cats = ["details", "emotion", "dance", "fireworks", "venue", "smiles", "ceremony", "kiss"]
for i in range(400):
    hh, mm = 10 + i // 30, (i % 30) * 2
    moment = ("01_Pregatiri" if hh < 13 else "02_Biserica" if hh < 16 else "03_Petrecere") + f"_{hh}"
    big["clipuri"][f"c{i}"] = {"fisier": f"c{i}.mp4", "moment": moment, "ora": f"2026-10-03 {hh:02d}:{mm:02d}:00",
                               "categorie": cats[i % len(cats)], "scor": 6 + i % 5, "stele_model": 1, "motiv": "ok"}
ai.select_stars(big)
st = [c["stele"] for c in big["clipuri"].values()]
from collections import Counter as _C
per_m = _C(c["moment"] for c in big["clipuri"].values() if c["stele"])
check(sum(1 for x in st if x) == 60, f"regula 1: 60 de clipuri cu stele din 400 ({sum(1 for x in st if x)})")
check(max(per_m.values()) <= 8, f"regula 1: cel mult 8 pe moment ({max(per_m.values())})")
check(st.count(2) == 6 and st.count(3) == 6, f"regula 4: ⭐⭐ = 6, ⭐⭐⭐ = 6 ({st.count(2)}, {st.count(3)})")
check(all(c["moment"].startswith("01_Pregatiri") for c in big["clipuri"].values() if c["stele"] == 2),
      "regula 4: ⭐⭐ doar din pregătiri")
check(all(c["ora"][11:13] >= "17" for c in big["clipuri"].values() if c["stele"] == 3), "regula 4: ⭐⭐⭐ doar din a doua parte a zilei")

# anularea păstrează ce s-a analizat
calls = []
res_c = ai.recommend_stars(files, FFMPEG_BIN, model=ai.DEFAULT_MODEL, url=url, frame_maker=fake_frame,
                           cancelled=lambda: len(calls) >= 2, progress=lambda i, n, t: calls.append(i))
check(res_c["anulat"] and res_c["analizate"] == 2, "Anulează: rămân cele 2 clipuri analizate")

# Ollama căzut în timpul analizei → se oprește după 5 erori la rând
res_off = ai.recommend_stars(files, FFMPEG_BIN, model=ai.DEFAULT_MODEL, url=off_url, frame_maker=fake_frame)
check(res_off["oprit"].startswith("Oprit după 5 erori"), "Ollama căzut: oprit după 5 erori la rând")

# 5. învățarea ---------------------------------------------------------------------------------------------------
# omul: păstrează A0 (⭐⭐), schimbă A2 în ⭐ , respinge A1 și A4, adaugă ⭐⭐ pe A3 (invitați) și ⭐⭐ pe A5 (neanalizat)
final = {files[0].path: [2, 15.0], files[1].path: [0, None], files[2].path: [1, 25.0], files[4].path: [0, None],
         files[3].path: [2, 15.0], files[5].path: [2, 3.0]}
prof, cmp = ai.learn_from_corrections(key, res, final, {}, summarize=None)
t = cmp["totaluri"]
check((t["pastrate"], t["respinse"], t["adaugate"]) == (1, 4, 2), f"comparația: 1 păstrată, 4 respinse, 2 adăugate ({t})")
check(len(prof["evenimente"]) == 1 and prof["exemple_respinse"], "profilul are nunta și exemplele respinse")
prof2, _ = ai.learn_from_corrections(key, res, final, prof, summarize=None)
check(len(prof2["evenimente"]) == 1, "aceeași nuntă învățată de două ori nu se adună de două ori")

# reguli din 2 nunți: artificiile respinse de 2 ori → regulă „Respinge”
res_b = json.loads(json.dumps(res))
prof3, _ = ai.learn_from_corrections("alt folder", res_b, final, prof2, summarize=None)
rules = prof3["reguli"]
check(any(r.startswith("Respinge de obicei cadrele cu artificii") for r in rules), "regulă: respinge artificiile (0 din 2)")
check(any("invitați" in r and "propune-le mai des" in r for r in rules), "regulă: îi plac invitații (adăugați de 2 ori)")
check(any(r.startswith("Pentru dans") and "⭐ WOW" in r for r in rules), "regulă: dansul primește ⭐, nu ⭐⭐⭐")
check(any("invitați" in r for r in ai.compute_rules({"evenimente": {"x": {"categorii": {"invitati": {
    "analizate": 3, "propuse": 0, "pastrate": 0, "respinse": 0, "adaugate": 3, "nivel": {"1": 3}}}}}})),
      "profilurile vechi (categorii în română) se citesc și ele")

# modelul scrie regulile (simulat) și, când e oprit, rămân cele calculate
prof4, cmp4 = ai.learn_from_corrections(key, res, final, prof3,
                                        summarize=lambda p: ai.summarize_rules_with_model(p, ai.DEFAULT_MODEL, url))
check(prof4["reguli_ai"] == ["Dă stele detaliilor cu lumină caldă", "Nu da stele invitaților la masă"], "regulile scrise de model")
prof5, cmp5 = ai.learn_from_corrections(key, res, final, prof4,
                                        summarize=lambda p: ai.summarize_rules_with_model(p, ai.DEFAULT_MODEL, off_url))
check(cmp5["reguli_ai_eroare"] and prof5["reguli"] and prof5["reguli_ai"] == prof4["reguli_ai"],
      "Ollama oprit la învățare: regulile calculate (și cele vechi ale modelului) rămân")
check(ai.save_profile(prof5) and os.path.exists(ai.profile_path()), "profil_gusturi.json scris în Varianta08")
summary = ai.learn_summary_text(prof5, cmp5)
check("1 propuneri păstrate" in summary and "Reguli calculate" in summary, "rezumatul învățării")

# profilul intră automat în instrucțiunile modelului
seen.clear()
ai.recommend_stars(files[:1], FFMPEG_BIN, model=ai.DEFAULT_MODEL, url=url, frame_maker=fake_frame, profile=ai.load_profile())
sys_text = seen[0]["messages"][0]["content"]
check("GUSTURILE VIDEOGRAFULUI" in sys_text and "Respinge de obicei cadrele cu artificii" in sys_text
      and "warm light" in sys_text, "profilul de gusturi e în instrucțiunile modelului")


# 6. fereastra (doar cu PyQt6) -------------------------------------------------------------------------------------
try:
    from PyQt6.QtWidgets import QApplication
    have_qt = True
except ImportError:
    have_qt = False
    print("SKIP fereastra (PyQt6 lipsește în acest Python; rulează și cu Python 3.14)")

if have_qt:
    import app_gui
    app = QApplication.instance() or QApplication(sys.argv)
    check(app_gui.store_path().endswith(os.path.join("Varianta08", "program_momente.json")), "program_momente.json → Varianta08")
    check(os.sep + "Varianta08" + os.sep in app_gui.plans_dir() + os.sep, "planurile → Varianta08")
    w = app_gui.MainWindow()
    w._confirm = lambda *a, **k: True
    for name in ("ai_recommend_btn", "ai_load_btn", "ai_report_btn", "ai_learn_btn", "ai_model_combo"):
        check(hasattr(w, name), f"fereastra are {name}")
    check(w.ai_model_combo.currentText() == ai.DEFAULT_MODEL, "combo: modelul implicit")
    w.src_edit.setText(src_folder)
    w.on_source_changed(src_folder)
    w.import_from_07()
    rows = [w.schedule_table.cellWidget(r, 0).text() for r in range(w.schedule_table.rowCount())]
    check(rows == ["01_Pregatiri", "02_Cununie"], f"Preia din 7.x: momentele lui 07 în tabel ({rows})")
    check(json.load(open(app_gui.store_path(), encoding="utf-8"))["folders"][key]["rows"][0]["name"] == "01_Pregatiri",
          "Preia din 7.x: copiate în salvarea lui 08")

    # scanare simulată + propunerile în tabel + învățarea (cu Ollama oprit → regulile calculate)
    gui_files = [vid(f"A{i}.mp4") for i in range(6)]
    w.scanned_files = gui_files
    w._scanned_key = key
    w.clusters = [MomentCluster(1, "05_Petrecere", gui_files[0].start_time, gui_files[-1].start_time, "Orange", gui_files)]
    w.populate_files_table()
    w.ai_load_proposals()
    from media_organizer import stars_of
    check([stars_of(f) for f in gui_files] == [2, 1, 0, 0, 3, 0], "propunerile AI puse pe clipuri (A0 ⭐⭐, A1 ⭐, A4 ⭐⭐⭐)")
    check(ai.load_recommendations(key).get("incarcate"), "recomandările știu că au fost puse în tabel")
    w.toggle_file_wow(1, 0)                                 # omul respinge A1 în tab-ul 03
    w.toggle_file_wow(3, 2)                                 # și pune ⭐⭐ pe A3
    ai.save_settings({**ai.load_settings(), "url": off_url})
    shown = []
    app_gui.show_report = lambda parent, title, text, error=False: shown.append((title, text, error))
    w.ai_learn()
    w.ai_learn_thread.wait(20000)
    app.processEvents()
    check(shown and not shown[-1][2] and "1 respinse" in shown[-1][1], "🧠 Învață: rezumatul (Ollama oprit, reguli calculate)")
    p = ai.load_profile()
    check(any(ev.get("totaluri", {}).get("respinse") == 1 for ev in p["evenimente"].values()), "profilul are corectura din fereastră")

    # v8.0.0: coloana „🎬 Scenariu (peste AI)” + ținerea minte pe folder
    check(w.files_table.columnCount() == 10 and hasattr(w, "roles_read_btn"), "tab 03: coloana Scenariu + butonul 🎨")
    check(hasattr(w, "film_btn") and w.film_name_edit.text() == "02_Film_Principal_30min"
          and (w.film_min_spin.value(), w.film_max_spin.value()) == (25, 30), "panoul 05 Film Principal (25–30 min)")
    check(w.film_church_spin.value() == 7 and w.film_ceremony_combo.currentData() == "auto"
          and w.film_ceremony_combo.count() == 3, "panoul 05: biserica 7 min, cununie Automat / Ortodoxă / Catolică")
    check(w._timeline_options().name, "setările timeline-ului se citesc pentru Film Principal")
    cb = w.files_table.cellWidget(2, 9)
    cb.setCurrentIndex(cb.findData("final"))
    cb5 = w.files_table.cellWidget(5, 9)
    cb5.setCurrentIndex(cb5.findData("inceput"))
    cb5.setCurrentIndex(cb5.findData(""))
    check(gui_files[2].scene_role == "final" and gui_files[2].scene_role_fixed, "Scenariu: 🔴 Final pus pe clip")
    saved = json.load(open(app_gui.store_path(), encoding="utf-8"))["folders"][key]["rol"]
    check(saved.get(gui_files[2].path) == "final" and saved.get(gui_files[5].path) == "-", "Scenariu: ținut minte (și „scos de om”)")
    fresh = [vid(f"A{i}.mp4") for i in range(6)]
    w._apply_saved_roles(fresh)
    check(fresh[2].scene_role == "final" and fresh[5].scene_role == "" and fresh[5].scene_role_fixed,
          "Scenariu: revine după o scanare nouă")
    w.close()

# 7. Varianta 07 a rămas neatinsă ----------------------------------------------------------------------------------
after07_files = files_under(os.path.join(tmp, "appdata", "OrganizareMedia", "Varianta07")) + \
    files_under(os.path.join(tmp, "localappdata", "OrganizareMedia", "Varianta07"))
check(open(store07, "rb").read() == before07, "program_momente.json al lui 07: neschimbat")
check(after07_files == before07_files, "în folderele Varianta07 nu a apărut niciun fișier nou")

server.shutdown()
print()
print("TOATE TESTELE AU TRECUT" if not fails else f"{len(fails)} TESTE AU EȘUAT")
sys.exit(1 if fails else 0)
