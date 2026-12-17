"""
Varianta 08 (v8.3.0) — analiza unui film de referință (Film Principal / Highlights), pentru „🎓 Antrenare”.

Rulează SEPARAT de aplicație, prin Python 3.13 (ca analiza_miscare.py; EXE-ul nu conține OpenCV):
    python analiza_referinte.py job.json rezultat.json
job.json:  {"files": [...], "cache_dir": ..., "ffmpeg": ..., "fps": 25}
rezultat.json: {"files": {cale: {...}}, "errors": {cale: mesaj}}

Faza A-1 (neutralizarea tehnică): filmele de referință sunt colorizate, brutul e log. Ca să învățăm DECIZII de montaj și
nu „aspectul gradat”, toate trăsăturile se calculează doar din luminanță, normalizată pe ranguri (egalizarea
histogramei): orice curbă tonală globală (log → 709, ±EV, contrast, saturație, balans de alb, LUT monoton) dă aceeași
imagine. Culoarea, expunerea și scorul `quality` nu intră niciodată în învățare.

Faza A-2: tăieturile (cut / dizolvare / fade), cu corelație de fază ca o panoramare rapidă să nu fie luată drept tăietură.
Totul rămâne pe PC; în cache stau doar numere.
"""
import hashlib
import json
import os
import subprocess
import sys
import time

VERSION = 2            # v2: tăieturile calibrate pe filme reale (cadre vecine, dizolvări)
W, H = 160, 90
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

DARK = 18               # luminanță sub care un rând / o coloană e „bandă neagră” (letterbox)
CUT_CORR = 0.55         # corelație sub care două cadre consecutive nu mai sunt „același plan”
ISOLATED_MEAN = 0.25     # căderea medie față de cadrele vecine (calibrat pe filme reale)
ISOLATED_MAX = 0.40      # și față de cel mai asemănător vecin
DISSOLVE_CONTINUITY = 0.88  # similaritatea medie a cadrelor consecutive în dizolvare (calibrat)
DISSOLVE_RAW = 15.0         # diferența medie de luminanță (0–255) între cadrele i și i+0,4 s la o dizolvare adevărată
DISSOLVE_SIM = 0.35        # similaritatea cadrelor i și i+0,4 s sub care (fără tăietură între ele) e o dizolvare
FADE_LEVEL = 14.0       # luminanța medie sub care cadrul e „negru” (fade)


def emit(**event) -> None:
    print(json.dumps(event, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------------------
# A-1: neutralizarea tehnică
# ---------------------------------------------------------------------------

def detect_letterbox(frames):
    """Banda neagră fixă de sus / jos / stânga / dreapta → (y0, y1, x0, x1). Rândurile care rămân negre în TOATE cadrele."""
    import numpy as np
    n, h, w = frames.shape
    mean = frames.mean(axis=0)
    peak = frames.max(axis=0)
    rows = np.where((mean.mean(axis=1) > DARK) | (peak.max(axis=1) > 3 * DARK))[0]
    cols = np.where((mean.mean(axis=0) > DARK) | (peak.max(axis=0) > 3 * DARK))[0]
    if len(rows) < h // 4 or len(cols) < w // 4:
        return 0, h, 0, w
    return int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1


def neutralize(gray, box=None):
    """Luminanță → imagine normalizată pe ranguri (uint8). Invariantă la orice curbă tonală monotonă (aprox. 8 biți)."""
    import cv2
    import numpy as np
    g = np.asarray(gray, dtype=np.uint8)
    if box is not None:
        y0, y1, x0, x1 = box
        g = g[y0:y1, x0:x1]
    g = cv2.GaussianBlur(g, (0, 0), 1.2)         # anulează grain-ul
    # normalizare locală (media și abaterea pe vecinătate): scoate vigneta și gradările locale (măști, cer înlocuit),
    # păstrând structura; apoi rangurile (egalizarea histogramei) scot orice curbă tonală globală
    f = g.astype(np.float32)
    mu = cv2.GaussianBlur(f, (0, 0), 8)
    sd = np.sqrt(np.maximum(cv2.GaussianBlur((f - mu) ** 2, (0, 0), 8), 1.0)) + 4.0
    z = np.clip((f - mu) / sd, -3.0, 3.0)
    return cv2.equalizeHist(np.uint8((z + 3.0) / 6.0 * 255.0))


def features(gray, box=None):
    """Trăsătura unui cadru: o miniatură neutralizată 32×18 (float, medie 0) + densitatea marginilor pe o grilă 8×4.
    Doar structura imaginii; fără culoare, fără expunere."""
    import cv2
    import numpy as np
    n = neutralize(gray, box)
    thumb = cv2.resize(n, (32, 18), interpolation=cv2.INTER_AREA).astype(np.float32)
    thumb -= thumb.mean()
    gx = cv2.Sobel(n, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(n, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.hypot(gx, gy)
    edges = (mag > np.percentile(mag, 80)).astype(np.float32)   # prag relativ: independent de contrast
    grid = cv2.resize(edges, (8, 4), interpolation=cv2.INTER_AREA).flatten()
    return thumb, grid


def _corr(a, b) -> float:
    import numpy as np
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if na < 1e-6 and nb < 1e-6:
        return 1.0
    if na < 1e-6 or nb < 1e-6:
        return 0.0
    return float(np.sum(a * b) / (na * nb))


def frame_similarity(feat_a, feat_b) -> float:
    """0–1: cât de mult seamănă două cadre structural (miniatură + margini)."""
    import numpy as np
    ta, ea = feat_a
    tb, eb = feat_b
    c_thumb = _corr(ta, tb)
    c_edges = _corr(ea - ea.mean(), eb - eb.mean())
    return float(np.clip(0.6 * c_thumb + 0.4 * c_edges, -1.0, 1.0))


def _aligned_corr(prev, cur) -> float:
    """Corelația după ce compensăm translația globală (panoramare rapidă ≠ tăietură)."""
    import cv2
    import numpy as np
    a, b = prev.astype(np.float32), cur.astype(np.float32)
    win = cv2.createHanningWindow((a.shape[1], a.shape[0]), cv2.CV_32F)
    (sx, sy), resp = cv2.phaseCorrelate(a, b, win)
    if resp < 0.1 or (abs(sx) < 0.5 and abs(sy) < 0.5):
        return -1.0
    m = np.float32([[1, 0, -sx], [0, 1, -sy]])
    back = cv2.warpAffine(b, m, (a.shape[1], a.shape[0]), borderMode=cv2.BORDER_REPLICATE)
    return _corr(a - a.mean(), back - back.mean())


def _isolated_drop(feats, i: int, sim: float) -> bool:
    """Calibrat pe filme reale (Aenaon, comparat cu `select=scene` din ffmpeg): la o tăietură adevărată cadrele vecine
    seamănă între ele (~0,99), iar la mișcare rapidă (rochie, mâini, ceasca, schimbarea de focus) toate perechile din jur
    sunt la fel de slabe. Tăietura cere o cădere clară față de vecini."""
    n = len(feats)
    sp = frame_similarity(feats[i - 2], feats[i - 1]) if i >= 2 else 1.0
    sn = frame_similarity(feats[i], feats[i + 1]) if i + 1 < n else 1.0
    return (sp + sn) / 2.0 - sim > ISOLATED_MEAN and max(sp, sn) - sim > ISOLATED_MAX


def detect_shots(frames, fps: float, box=None):
    """Planurile unui film: listă de dict {start, end, transition_in}. `frames` = (n, H, W) uint8 în gri.
    transition_in: „start” / „cut” / „dissolve” / „fade”."""
    import numpy as np
    n = len(frames)
    if n == 0:
        return []
    if box is None:
        box = detect_letterbox(frames)
    feats = [features(f, box) for f in frames]
    means = [float(np.mean(f)) for f in frames]
    cuts = []                        # (index cadru nou, tip)
    i = 1
    while i < n:
        sim = frame_similarity(feats[i - 1], feats[i])
        was_dark = means[i - 1] < FADE_LEVEL
        is_dark = means[i] < FADE_LEVEL
        if was_dark != is_dark and (min(means[i - 1], means[i]) < FADE_LEVEL):
            # trecere prin negru: fade (ieșire / intrare)
            cuts.append((i, "fade"))
            i += 1
            continue
        if was_dark and is_dark:
            i += 1
            continue
        if sim < CUT_CORR and _isolated_drop(feats, i, sim):
            prev_g = neutralize(frames[i - 1], box)
            cur_g = neutralize(frames[i], box)
            if _aligned_corr(prev_g, cur_g) > 0.8:   # panoramare rapidă, nu tăietură
                i += 1
                continue
            cuts.append((i, "cut"))
            i += 1
            continue
        i += 1
    cuts += _find_dissolves(frames, feats, means, cuts, fps, box)
    cuts.sort()
    shots, start, kind = [], 0, "start"
    for idx, t in cuts:
        if idx - start >= 1:
            shots.append({"start": start / fps, "end": idx / fps, "transition_in": kind})
            start, kind = idx, t
    shots.append({"start": start / fps, "end": n / fps, "transition_in": kind})
    # fade-urile la negru: planurile „negre” nu sunt planuri
    out = []
    for s in shots:
        a, b = int(round(s["start"] * fps)), int(round(s["end"] * fps))
        if b > a and float(np.mean(means[a:b])) < FADE_LEVEL:
            continue
        out.append(s)
    return out


def _find_dissolves(frames, feats, means, cuts, fps, box):
    """Dizolvări (cross-fade): cadrul i și cadrul i+k (k = 0,4 s) nu mai seamănă, deși nicio tăietură dură nu cade între ele
    și nici o panoramare (translație globală) nu explică diferența. Poziția = sfârșitul estimat al dizolvării."""
    import numpy as np
    n = len(feats)
    k = max(4, int(round(fps * 0.4)))
    if n <= k:
        return []
    hard = sorted(i for i, _ in cuts)
    low = []
    for i in range(0, n - k):
        if means[i] < FADE_LEVEL or means[i + k] < FADE_LEVEL:
            low.append(False)
            continue
        if any(i < c <= i + k + 1 for c in hard):
            low.append(False)
            continue
        if frame_similarity(feats[i], feats[i + k]) >= DISSOLVE_SIM:
            low.append(False)
            continue
        y0, y1, x0, x1 = box if box else (0, frames.shape[1], 0, frames.shape[2])
        raw = float(np.mean(np.abs(frames[i, y0:y1, x0:x1].astype(np.float32) - frames[i + k, y0:y1, x0:x1])))
        if raw < DISSOLVE_RAW:                           # un titlu / logo care apare sau o textură fără structură ≠ dizolvare
            low.append(False)
            continue
        low.append(_aligned_corr(neutralize(frames[i], box), neutralize(frames[i + k], box)) < 0.8)
    out, i = [], 0
    while i < len(low):
        if not low[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(low) and low[j + 1]:
            j += 1
        # într-o dizolvare cadrele consecutive rămân foarte asemănătoare (schimbarea e lină); la mișcare rapidă (rochie,
        # mâini, schimbare de focus) și perechile vecine sunt slabe (calibrat pe filme reale)
        steps = [frame_similarity(feats[x], feats[x + 1]) for x in range(i, min(n - 1, j + k))]
        if j - i >= 1 and steps and float(np.mean(steps)) >= DISSOLVE_CONTINUITY:   # cel puțin 2 poziții consecutive
            center = (i + j + k) / 2.0
            out.append((int(round(center)) + 2, "dissolve"))
        i = j + 1
    return out


def shot_motion(frames, fps: float, shot: dict, box=None) -> dict:
    """Cât se mișcă camera (panoramare) și cât se schimbă imaginea într-un plan; la capete, camera stă sau se mișcă."""
    import cv2
    import numpy as np
    a, b = int(round(shot["start"] * fps)), int(round(shot["end"] * fps))
    seg = frames[a:b]
    if len(seg) < 3:
        return {"cam": 0.0, "change": 0.0, "cam_in": 0.0, "cam_out": 0.0}
    win = cv2.createHanningWindow((seg.shape[2], seg.shape[1]), cv2.CV_32F)
    cam, change = [], []
    for k in range(1, len(seg)):
        p, c = seg[k - 1].astype(np.float32), seg[k].astype(np.float32)
        (sx, sy), resp = cv2.phaseCorrelate(p, c, win)
        cam.append(float(np.hypot(sx, sy)) if resp >= 0.05 else 0.0)
        change.append(float(np.mean(np.abs(p - c)) / 255.0))
    edge = max(1, int(fps * 0.4))
    return {"cam": float(np.mean(cam)), "change": float(np.mean(change)),
            "cam_in": float(np.mean(cam[:edge])), "cam_out": float(np.mean(cam[-edge:]))}


def analyze(frames, fps: float) -> dict:
    """Un film întreg (cadre mici în gri) → planurile lui cu mișcarea fiecăruia."""
    box = detect_letterbox(frames)
    shots = detect_shots(frames, fps, box)
    for s in shots:
        s["dur"] = round(s["end"] - s["start"], 3)
        s.update({k: round(v, 4) for k, v in shot_motion(frames, fps, s, box).items()})
        s["start"], s["end"] = round(s["start"], 3), round(s["end"], 3)
    return {"v": VERSION, "fps": fps, "duration": len(frames) / fps, "letterbox": list(box), "shots": shots}


# ---------------------------------------------------------------------------
# decodare + worker
# ---------------------------------------------------------------------------

def cache_key(path: str, fps: float) -> str:
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}|{fps}|v{VERSION}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def decode_frames(path: str, ffmpeg: str, fps: float):
    """Cadre 160×90 în gri (doar luminanța). Întâi NVDEC + scale_cuda, altfel CPU."""
    import numpy as np

    def run(cmd):
        return subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW)

    tail = ["-map", "0:v:0", "-an"]
    gpu = [ffmpeg, "-v", "error", "-hwaccel", "cuda", "-hwaccel_output_format", "cuda", "-i", path] + tail + [
        "-vf", f"scale_cuda=480:270:format=yuv420p,hwdownload,format=yuv420p,fps={fps},"
               f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"]
    cpu = [ffmpeg, "-v", "error", "-i", path] + tail + [
        "-vf", f"fps={fps},scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"]
    r = run(gpu)
    if r.returncode != 0 or len(r.stdout) < W * H:
        r = run(cpu)
    n = len(r.stdout) // (W * H)
    if n == 0:
        raise RuntimeError((r.stderr or b"").decode("utf-8", "replace").strip()[-300:] or "niciun cadru decodat")
    return np.frombuffer(r.stdout[:n * W * H], dtype=np.uint8).reshape(n, H, W)


def main(job_path: str, result_path: str) -> int:
    with open(job_path, encoding="utf-8") as fh:
        job = json.load(fh)
    fps = float(job.get("fps", 25))
    ffmpeg = job.get("ffmpeg") or "ffmpeg"
    cache_dir = job.get("cache_dir") or os.path.join(os.path.dirname(result_path), "referinte_cache")
    os.makedirs(cache_dir, exist_ok=True)
    result = {"files": {}, "errors": {}}
    emit(event="start", files=len(job.get("files", [])))
    t0 = time.time()
    for i, path in enumerate(job.get("files", []), start=1):
        try:
            cached = os.path.join(cache_dir, cache_key(path, fps) + ".json")
            if os.path.exists(cached):
                with open(cached, encoding="utf-8") as fh:
                    result["files"][path] = json.load(fh)
            else:
                data = analyze(decode_frames(path, ffmpeg, fps), fps)
                tmp = cached + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(data, fh)
                os.replace(tmp, cached)
                result["files"][path] = data
        except Exception as e:
            result["errors"][path] = f"{type(e).__name__}: {e}"
            emit(event="error", name=os.path.basename(path), text=result["errors"][path])
        emit(event="progress", file=i, files=len(job.get("files", [])), seconds=round(time.time() - t0, 1))
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh)
    emit(event="done", files=len(result["files"]), errors=len(result["errors"]))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Folosire: python analiza_referinte.py job.json rezultat.json", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
