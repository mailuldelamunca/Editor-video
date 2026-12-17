"""
Varianta 08 — transcrierea sunetului (lavaliere, DJ) cu faster-whisper, pe placa video.

Rulează SEPARAT de aplicație, prin Python 3.13 (cererea utilizatorului: EXE-ul rămâne mic), ca proces copil:
    python transcriere_whisper.py job.json rezultat.json
Aplicația scrie `job.json`, citește rândurile de progres (JSON, câte unul pe linie, pe stdout) și, la final,
`rezultat.json`. Totul rămâne pe PC: transcrierile au vorbele clienților și nu pleacă nicăieri.

job.json:
    {"files": ["C:/.../LAV001.wav", ...], "model": "large-v3", "language": "ro", "ffmpeg": ..., "ffprobe": ...,
     "cache_dir": "%LOCALAPPDATA%/OrganizareMedia/Varianta08/transcrieri", "device": "cuda"}
rezultat.json:
    {"device": "cuda/float16", "files": {cale: {"duration": s, "segments": [[start, end, text], ...]}},
     "errors": {cale: mesaj}}

Fișierul folosește doar biblioteca standard + faster-whisper (nu importă nimic din aplicație).
"""
import glob
import hashlib
import json
import os
import subprocess
import sys
import sysconfig
import time


NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def add_nvidia_dll_dirs() -> list:
    """Pe Windows, faster-whisper nu găsește singur DLL-urile CUDA din pachetele pip nvidia-* (cublas, cudnn):
    le adăugăm din site-packages\\nvidia\\*\\bin ÎNAINTE de `import faster_whisper` (vezi HANDOFF.md, 2026-12-15)."""
    dirs = []
    for root in {sysconfig.get_paths()["purelib"], sysconfig.get_paths()["platlib"]}:
        dirs += glob.glob(os.path.join(root, "nvidia", "*", "bin"))
    for d in dirs:
        try:
            os.add_dll_directory(d)
        except (OSError, AttributeError):
            pass
    if dirs:
        os.environ["PATH"] = os.pathsep.join(dirs + [os.environ.get("PATH", "")])
    return dirs


def emit(**event) -> None:
    print(json.dumps(event, ensure_ascii=False), flush=True)


def cache_key(path: str, model: str, language: str) -> str:
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}|{model}|{language}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def load_model(name: str, device: str):
    from faster_whisper import WhisperModel
    if device == "cuda":
        try:
            return WhisperModel(name, device="cuda", compute_type="float16"), "cuda/float16"
        except Exception as e:                     # placa video lipsă / DLL-uri lipsă → procesorul, mult mai încet
            emit(event="warning", text=f"CUDA indisponibil ({type(e).__name__}: {e}); continui pe procesor (mai încet).")
    return WhisperModel(name, device="cpu", compute_type="int8"), "cpu/int8"


CHUNK_SECONDS = 1200          # sunetul se decodează pe bucăți de 20 min (o lavalieră de 8 h nu încape întreagă în memorie)
SAMPLE_RATE = 16000


def probe_duration(path: str, ffprobe: str) -> float:
    try:
        r = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=120, creationflags=NO_WINDOW)
        return float(r.stdout.strip() or 0)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


def decode_chunk(path: str, start: float, seconds: float, ffmpeg: str):
    """Mono 16 kHz float32 cu ffmpeg (canalele se amestecă). Nu folosim PyAV: versiunea lui poate nu se potrivi."""
    import numpy as np
    cmd = [ffmpeg, "-nostdin", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{seconds:.3f}", "-i", path,
           "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg: {r.stderr.decode('utf-8', 'replace')[-300:]}")
    return np.frombuffer(r.stdout, dtype=np.float32)


def transcribe_file(model, path: str, language: str, index: int, total: int, ffmpeg: str = "ffmpeg",
                    ffprobe: str = "ffprobe") -> dict:
    duration = probe_duration(path, ffprobe)
    out, start = [], 0.0
    while True:
        audio = decode_chunk(path, start, CHUNK_SECONDS, ffmpeg)
        if audio.size == 0:
            break
        segments, _info = model.transcribe(audio, language=language, vad_filter=True, beam_size=5,
                                           condition_on_previous_text=False)
        for seg in segments:
            text = (seg.text or "").strip()
            if text:
                out.append([round(start + seg.start, 2), round(start + seg.end, 2), text])
        got = audio.size / SAMPLE_RATE
        start += got
        emit(event="progress", file=index, files=total, name=os.path.basename(path), sec=round(start, 1),
             duration=round(max(duration, start), 1))
        if got < CHUNK_SECONDS - 1:
            break
    return {"duration": round(max(duration, start), 2), "segments": out}


def main(job_path: str, result_path: str) -> int:
    with open(job_path, encoding="utf-8") as fh:
        job = json.load(fh)
    files = job.get("files", [])
    model_name = job.get("model", "large-v3")
    language = job.get("language", "ro")
    cache_dir = job.get("cache_dir") or os.path.join(os.path.dirname(result_path), "transcrieri")
    os.makedirs(cache_dir, exist_ok=True)
    result = {"device": "", "model": model_name, "files": {}, "errors": {}}

    todo = []
    for path in files:
        try:
            cached = os.path.join(cache_dir, cache_key(path, model_name, language) + ".json")
        except OSError as e:
            result["errors"][path] = f"nu pot citi fișierul: {e}"
            continue
        if os.path.exists(cached):
            with open(cached, encoding="utf-8") as fh:
                result["files"][path] = json.load(fh)
            emit(event="cached", name=os.path.basename(path))
        else:
            todo.append((path, cached))

    if todo:
        dirs = add_nvidia_dll_dirs()
        emit(event="start", files=len(todo), nvidia_dirs=len(dirs))
        t0 = time.time()
        model, device = load_model(model_name, job.get("device", "cuda"))
        result["device"] = device
        emit(event="model", device=device, seconds=round(time.time() - t0, 1))
        for i, (path, cached) in enumerate(todo, start=1):
            emit(event="file", file=i, files=len(todo), name=os.path.basename(path))
            try:
                data = transcribe_file(model, path, language, i, len(todo), job.get("ffmpeg") or "ffmpeg",
                                       job.get("ffprobe") or "ffprobe")
            except Exception as e:
                result["errors"][path] = f"{type(e).__name__}: {e}"
                emit(event="error", name=os.path.basename(path), text=result["errors"][path])
                continue
            data["path"] = path                  # v8.4.0: de ce fișier ține transcrierea (Speech-uri cu sunetul real)
            tmp = cached + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False)
            os.replace(tmp, cached)              # cache scris doar întreg: o anulare nu lasă fișiere stricate
            result["files"][path] = data
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)
    emit(event="done", files=len(result["files"]), errors=len(result["errors"]))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Folosire: python transcriere_whisper.py job.json rezultat.json", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
