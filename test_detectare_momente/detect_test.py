"""Test DOAR DE CITIRE: ce momente ar găsi programul singur pe nunta din D:.
Nu scrie nimic în folderul media; rezultatul merge în scratchpad."""
import sys, os, json, pickle, subprocess
from datetime import timedelta
sys.path.insert(0, r"C:\Users\gugum\Desktop\Organizare_Media-11\Varianta 07")
from media_organizer import MediaScanner, ClusteringEngine

SRC = r"D:\0000 Proiect In Lucru"
OUT = os.path.dirname(os.path.abspath(__file__))
cache = os.path.join(OUT, "scan_cache.pkl")
if os.path.exists(cache):
    files = pickle.load(open(cache, "rb"))
else:
    files = MediaScanner().scan_directory(SRC)
    pickle.dump(files, open(cache, "wb"))
print("fișiere:", len(files))

work = [w for w in ClusteringEngine._normalize_working_time([f for f in files if not f.is_drone], True) if w[0]]
vids = sorted([w for w in work if w[2].file_type in ("Video", "Foto")], key=lambda w: w[0])
auds = sorted([w for w in work if w[2].file_type == "Audio"], key=lambda w: w[0])
print("video:", len(vids), "audio:", len(auds))
for dev in sorted({(w[2].device_name, w[2].role_label) for w in work}):
    print("  aparat:", dev)

# 1) pauze în filmare (toate camerele oprite)
segs, cur = [], None
for s, e, f in vids:
    e = e or s
    if cur and (s - cur["end"]).total_seconds() <= 0:
        cur["end"] = max(cur["end"], e); cur["files"].append(f); continue
    if cur:
        segs.append(cur)
    cur = {"start": s, "end": e, "files": [f]}
if cur:
    segs.append(cur)
gaps = []
for a, b in zip(segs, segs[1:]):
    g = (b["start"] - a["end"]).total_seconds() / 60
    gaps.append((g, a, b))

def hm(t):
    return t.strftime("%H:%M")

for thr in (5, 10, 15, 20):
    n = sum(1 for g, _, _ in gaps if g >= thr)
    print(f"pauze >= {thr} min: {n}  -> {n + 1} momente")

THR = 10
blocks, start_i = [], 0
for i, (g, a, b) in enumerate(gaps):
    if g >= THR:
        blocks.append((start_i, i)); start_i = i + 1
blocks.append((start_i, len(segs) - 1))
result = []
for k, (i0, i1) in enumerate(blocks, 1):
    fs = [f for s in segs[i0:i1 + 1] for f in s["files"]]
    st, en = segs[i0]["start"], segs[i1]["end"]
    # sunetul în bloc: ce recordere înregistrează
    aud_in = sorted({(f.role_label or f.audio_category) for s, e, f in auds if s < en and (e or s) > st})
    gap_before = gaps[i0 - 1][0] if i0 > 0 else None
    result.append({"nr": k, "start": hm(st), "end": hm(en), "min": round((en - st).total_seconds() / 60),
                   "clips": len(fs), "first": fs[0].filename, "last": fs[-1].filename,
                   "mid": fs[len(fs) // 2].path, "first_path": fs[0].path,
                   "pauza_inainte_min": round(gap_before) if gap_before else None, "sunet": aud_in})
    print(f"#{k:02d} {hm(st)}-{hm(en)} ({result[-1]['min']} min, {len(fs)} clipuri, pauză înainte "
          f"{result[-1]['pauza_inainte_min']} min) {fs[0].filename}..{fs[-1].filename} sunet={aud_in}")

# 2) cadre pentru recunoaștere vizuală: primul, mijlocul și ultimul clip din fiecare bloc
FF = r"C:\Users\gugum\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
fdir = os.path.join(OUT, "frames"); os.makedirs(fdir, exist_ok=True)
for r in result:
    i0, i1 = blocks[r["nr"] - 1]
    fs = [f for s in segs[i0:i1 + 1] for f in s["files"] if f.file_type == "Video"]
    picks = [fs[0], fs[len(fs) // 2], fs[-1]] if fs else []
    for j, f in enumerate(picks):
        dst = os.path.join(fdir, f"m{r['nr']:02d}_{j}.jpg")
        if not os.path.exists(dst):
            subprocess.run([FF, "-v", "error", "-ss", str(min(3, max(0, f.duration / 2))), "-i", f.path,
                            "-frames:v", "1", "-vf", "scale=480:-2", "-y", dst], timeout=60)
    # o imagine cu cele 3 cadre alăturate
    tiles = [os.path.join(fdir, f"m{r['nr']:02d}_{j}.jpg") for j in range(len(picks))]
    tiles = [t for t in tiles if os.path.exists(t)]
    if tiles:
        args = [FF, "-v", "error"] + sum([["-i", t] for t in tiles], []) + \
               ["-filter_complex", f"hstack=inputs={len(tiles)}" if len(tiles) > 1 else "null",
                "-y", os.path.join(fdir, f"strip_{r['nr']:02d}.jpg")]
        subprocess.run(args, timeout=60)
json.dump(result, open(os.path.join(OUT, "detect_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("gata")
