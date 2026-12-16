"""
Varianta 08 (v8.1.0) — analiza de mișcare a clipurilor video cu OpenCV, pentru regia Filmului Principal.

Rulează SEPARAT de aplicație, prin Python 3.13 (ca Whisper; EXE-ul nu conține OpenCV), ca proces copil:
    python analiza_miscare.py job.json rezultat.json
Progresul iese ca JSON pe stdout, câte un rând. Totul rămâne pe PC; în cache stau doar numere (fără imagini).

Pentru fiecare clip, la `sample_fps` (5) cadre pe secundă, micșorate la 160×90, în tonuri de gri (decodate cu ffmpeg):
- `motion`: cât se schimbă imaginea față de cadrul dinainte (0–1): mișcarea din cadru (subiect + cameră);
- `dx`, `dy`: deplasarea întregului cadru (pixeli din 160, `cv2.phaseCorrelate`): mișcarea camerei (panoramare);
- `thumbs`: 3 miniaturi de 16×9 (la 25 / 50 / 75%), pentru a recunoaște dublele (aceeași compoziție).

job.json:  {"files": [...], "cache_dir": ..., "ffmpeg": ..., "sample_fps": 5}
rezultat.json: {"files": {cale: {...}}, "errors": {cale: mesaj}}
"""
import hashlib
import json
import os
import subprocess
import sys
import time

VERSION = 2            # v2 (v8.2.0): + fluxul optic (camera separată de subiect)
W, H = 160, 90
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def emit(**event) -> None:
    print(json.dumps(event, ensure_ascii=False), flush=True)


def cache_key(path: str, sample_fps: float) -> str:
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}|{sample_fps}|v{VERSION}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW)


def decode_frames(path: str, ffmpeg: str, sample_fps: float):
    """Cadrele mici în gri. Întâi pe placa video (NVDEC + scale_cuda: ~5× timp real la 4K HEVC 10-bit), altfel pe CPU."""
    import numpy as np
    tail = ["-map", "0:v:0", "-an"]
    gpu = [ffmpeg, "-v", "error", "-hwaccel", "cuda", "-hwaccel_output_format", "cuda", "-i", path] + tail + [
        "-vf", f"scale_cuda=320:180:format=yuv420p,hwdownload,format=yuv420p,fps={sample_fps},"
               f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"]
    cpu = [ffmpeg, "-v", "error", "-i", path] + tail + [
        "-vf", f"fps={sample_fps},scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"]
    r = _run(gpu)
    if r.returncode != 0 or len(r.stdout) < W * H:
        r = _run(cpu)
    n = len(r.stdout) // (W * H)
    if n == 0:
        raise RuntimeError((r.stderr or b"").decode("utf-8", "replace").strip()[-300:] or "niciun cadru decodat")
    return np.frombuffer(r.stdout[:n * W * H], dtype=np.uint8).reshape(n, H, W)


def analyze(frames, sample_fps: float) -> dict:
    import cv2
    import numpy as np
    f32 = frames.astype(np.float32)
    win = cv2.createHanningWindow((W, H), cv2.CV_32F)
    motion, dx, dy = [0.0], [0.0], [0.0]
    cam_dx, cam_dy, cam_zoom, subj = [0.0], [0.0], [0.0], [0.0]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    rx, ry = xs - (W - 1) / 2.0, ys - (H - 1) / 2.0
    rr = float(np.sum(rx * rx + ry * ry))
    for i in range(1, len(frames)):
        # fluxul optic (Farneback): mișcarea camerei = translația + zoom-ul comun întregii imagini; mișcarea subiectului
        # = ce rămâne după ce le scoatem (o mână, un pas, rochia care se mișcă)
        flow = cv2.calcOpticalFlowFarneback(frames[i - 1], frames[i], None, 0.5, 3, 9, 3, 5, 1.1, 0)
        fx, fy = flow[..., 0], flow[..., 1]
        tx, ty = float(np.median(fx)), float(np.median(fy))
        zoom = float(np.sum((fx - tx) * rx + (fy - ty) * ry) / rr)
        res = np.hypot(fx - tx - zoom * rx, fy - ty - zoom * ry)
        cam_dx.append(round(tx, 3))
        cam_dy.append(round(ty, 3))
        cam_zoom.append(round(zoom * 1000, 2))          # ‰ pe cadru de analiză: + = apropiere (push in)
        subj.append(round(float(np.mean(res)), 3))
    for i in range(1, len(f32)):
        motion.append(float(np.mean(np.abs(f32[i] - f32[i - 1])) / 255.0))
        (sx, sy), resp = cv2.phaseCorrelate(f32[i - 1], f32[i], win)
        if resp < 0.05:                       # potrivire slabă (scenă schimbată, blur): nu e o panoramare sigură
            sx = sy = 0.0
        dx.append(float(sx))
        dy.append(float(sy))
    if len(motion) > 1:
        motion[0] = motion[1]
    thumbs = []
    for q in (0.25, 0.5, 0.75):
        fr = frames[min(len(frames) - 1, int(q * len(frames)))]
        thumbs.append([int(v) for v in cv2.resize(fr, (16, 9), interpolation=cv2.INTER_AREA).flatten()])
    return {"v": VERSION, "sample_fps": sample_fps, "duration": len(frames) / sample_fps,
            "motion": [round(m, 4) for m in motion], "dx": [round(v, 2) for v in dx], "dy": [round(v, 2) for v in dy],
            "thumbs": thumbs, "cam_dx": cam_dx, "cam_dy": cam_dy, "cam_zoom": cam_zoom, "subj": subj}


def main(job_path: str, result_path: str) -> int:
    with open(job_path, encoding="utf-8") as fh:
        job = json.load(fh)
    files = job.get("files", [])
    sample_fps = float(job.get("sample_fps", 5))
    ffmpeg = job.get("ffmpeg") or "ffmpeg"
    cache_dir = job.get("cache_dir") or os.path.join(os.path.dirname(result_path), "miscare")
    os.makedirs(cache_dir, exist_ok=True)
    result = {"files": {}, "errors": {}}
    todo = []
    for path in files:
        try:
            cached = os.path.join(cache_dir, cache_key(path, sample_fps) + ".json")
        except OSError as e:
            result["errors"][path] = f"nu pot citi fișierul: {e}"
            continue
        if os.path.exists(cached):
            with open(cached, encoding="utf-8") as fh:
                result["files"][path] = json.load(fh)
        else:
            todo.append((path, cached))
    emit(event="start", files=len(todo), cached=len(result["files"]))
    t0 = time.time()

    def one(item):
        path, cached = item
        data = analyze(decode_frames(path, ffmpeg, sample_fps), sample_fps)
        tmp = cached + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, cached)                 # cache scris doar întreg
        return data

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=int(job.get("workers", 3))) as pool:
        futures = {pool.submit(one, item): item[0] for item in todo}
        for i, fut in enumerate(futures, start=1):
            path = futures[fut]
            try:
                result["files"][path] = fut.result()
            except Exception as e:
                result["errors"][path] = f"{type(e).__name__}: {e}"
                emit(event="error", name=os.path.basename(path), text=result["errors"][path])
            if i == len(todo) or i % 10 == 0:
                emit(event="progress", file=i, files=len(todo), seconds=round(time.time() - t0, 1))
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh)
    emit(event="done", files=len(result["files"]), errors=len(result["errors"]))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Folosire: python analiza_miscare.py job.json rezultat.json", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
