"""
Varianta 08 (v8.4.0) — analiza unei melodii pentru Highlights: tempo, beat-uri, început de măsură, curba de energie și
secțiunile (intro / build-up / refren-drop / strofă-breakdown / outro). Doar numpy, doar pe CPU (placa video rămâne
liberă pentru AI-ul vizual). Melodia rămâne pe disc; în cache stau doar numere.

Metoda (fără biblioteci noi):
- decodare ffmpeg → mono 22,05 kHz;
- fluxul spectral (onset strength) pe STFT 1024 / pas 256, log-comprimat;
- tempo din autocorelația fluxului (80–180 BPM, cu preferință pentru ~120);
- beat-uri cu programare dinamică (Ellis 2007): urmărește și mici variații de tempo;
- început de măsură (4/4): faza cu cea mai multă energie grea (kick) pe primul timp;
- energie pe măsură → secțiuni.
"""
import hashlib
import json
import os
import subprocess
from typing import Dict, List, Optional

VERSION = 1
SR = 22050
N_FFT = 1024
HOP = 256
FRAME_SEC = HOP / SR
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MAX_SECONDS = 15 * 60               # peste atât nu analizăm (o melodie de Highlights are 3–6 min)


def cache_dir() -> str:
    from app_paths import local_dir
    return local_dir("muzica")


def cache_key(path: str) -> str:
    st = os.stat(path)
    raw = f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{int(st.st_mtime)}|v{VERSION}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def decode(path: str, ffmpeg: str = "ffmpeg"):
    """Mono 22,05 kHz, float32 (-1..1). Decodare pe CPU."""
    import numpy as np
    r = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-t",
                        str(MAX_SECONDS), "-f", "f32le", "-"], capture_output=True, creationflags=NO_WINDOW)
    if r.returncode != 0 or len(r.stdout) < SR:
        raise RuntimeError((r.stderr or b"").decode("utf-8", "replace").strip()[-300:] or "nu pot decoda sunetul")
    return np.frombuffer(r.stdout, dtype=np.float32)


def _spectrogram(y):
    """Magnitudinea STFT, pe bucăți (memorie mică). Întoarce (n_frames, n_bins)."""
    import numpy as np
    win = np.hanning(N_FFT).astype(np.float32)
    pad = N_FFT // 2
    y = np.pad(y, (pad, pad))
    n = 1 + (len(y) - N_FFT) // HOP
    out = np.empty((n, N_FFT // 2 + 1), np.float32)
    step = 2000
    for a in range(0, n, step):
        b = min(n, a + step)
        idx = np.arange(a, b)[:, None] * HOP + np.arange(N_FFT)[None, :]
        out[a:b] = np.abs(np.fft.rfft(y[idx] * win, axis=1))
    return out


def _flux(logs):
    import numpy as np
    flux = np.maximum(0.0, np.diff(logs, axis=0, prepend=logs[:1])).sum(axis=1)
    k = int(0.5 / FRAME_SEC)                          # scade media locală (0,5 s)
    flux = np.maximum(flux - np.convolve(flux, np.ones(k) / k, mode="same"), 0.0)
    return flux / (float(flux.std()) or 1.0)


def onset_strength(spec):
    """Fluxul spectral pozitiv pe spectrul log-comprimat: tot spectrul + banda joasă (< 300 Hz: kick / bas), ca bătăile
    grele să bată contratimpii (hi-hat). Scalat la abatere 1."""
    import numpy as np
    logs = np.log1p(30.0 * spec)
    low = logs[:, : int(300.0 / (SR / N_FFT)) + 1]
    env = _flux(logs) + _flux(low)
    return (env / (float(env.std()) or 1.0)).astype(np.float32)


def estimate_period(env, bpm_min: float = 80.0, bpm_max: float = 180.0, prior: float = 120.0) -> float:
    """Perioada beat-ului în cadre, din autocorelația fluxului (cu preferință log-gaussiană pentru ~120 BPM)."""
    import numpy as np
    n = len(env)
    x = env - env.mean()
    f = np.fft.rfft(x, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    ac = ac / (ac[0] or 1.0)
    lo = int(round(60.0 / bpm_max / FRAME_SEC))
    hi = int(round(60.0 / bpm_min / FRAME_SEC))
    lags = np.arange(lo, hi + 1)
    bpms = 60.0 / (lags * FRAME_SEC)
    weight = np.exp(-0.5 * (np.log2(bpms / prior) / 0.9) ** 2)
    # un tempo real are autocorelație mare și la dublul perioadei: le adunăm
    score = (ac[lags] + 0.5 * ac[np.minimum(lags * 2, n - 1)]) * weight
    best = int(lags[int(np.argmax(score))])
    # rafinare sub-cadru (parabolă)
    if 1 <= best < n - 1 and ac[best - 1] != ac[best + 1]:
        a, b, c = ac[best - 1], ac[best], ac[best + 1]
        den = a - 2 * b + c
        if abs(den) > 1e-9:
            return best + 0.5 * (a - c) / den
    return float(best)


def period_strength(env, period: float) -> float:
    """Autocorelația normalizată la perioada beat-ului (0–1): cât de „pulsată” e melodia."""
    import numpy as np
    n = len(env)
    x = env - env.mean()
    f = np.fft.rfft(x, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    ac = ac / (ac[0] or 1.0)
    k = int(round(period))
    return float(max(ac[max(1, k - 1): k + 2]))


def local_periods(env, global_period: float, win_sec: float = 14.0, hop_sec: float = 4.0):
    """Perioada pe fiecare cadru: estimată pe ferestre (tempo care se schimbă în melodie). Ferestrele fără puls clar
    păstrează perioada globală; rezultatul e netezit cu mediana vecinilor și rămâne în ±35% din cea globală."""
    import numpy as np
    n = len(env)
    w, h = int(win_sec / FRAME_SEC), int(hop_sec / FRAME_SEC)
    if n < 2 * w:
        return np.full(n, global_period)
    centers, vals = [], []
    for a in range(0, n - w + 1, h):
        seg = env[a:a + w]
        p = estimate_period(seg)
        ok = period_strength(seg, p) >= 0.12 and 0.65 * global_period <= p <= 1.35 * global_period
        centers.append(a + w // 2)
        vals.append(p if ok else global_period)
    vals = np.array(vals)
    sm = np.array([np.median(vals[max(0, i - 1): i + 2]) for i in range(len(vals))])
    return np.interp(np.arange(n), centers, sm)


def track_beats(env, period, tightness: float = 100.0) -> List[int]:
    """Beat-uri (indici de cadru) prin programare dinamică: scor = fluxul în punctul ales − penalizare pentru intervale
    care se abat de la perioadă. Urmărește mici derive de tempo."""
    import numpy as np
    n = len(env)
    per = np.broadcast_to(np.asarray(period, dtype=np.float64), (n,))
    score = env.astype(np.float64).copy()
    back = np.full(n, -1, dtype=np.int64)
    for t in range(n):
        period = float(per[t])
        lo, hi = int(round(period / 2)), int(round(period * 2))
        a, b = t - hi, t - lo
        if b < 0:
            continue
        a = max(a, 0)
        prev = np.arange(a, b + 1)
        pen = -tightness * np.log((t - prev) / period) ** 2
        cand = score[prev] + pen
        k = int(np.argmax(cand))
        if cand[k] > 0:
            score[t] = env[t] + cand[k]
            back[t] = prev[k]
    # ultimul beat: maximul din ultima perioadă
    tail = np.arange(max(0, n - int(per[-1])), n)
    t = int(tail[np.argmax(score[tail])])
    beats = [t]
    while back[t] >= 0:
        t = int(back[t])
        beats.append(t)
    return beats[::-1]


def pick_downbeats(beats: List[int], spec, per_bar: int = 4) -> List[int]:
    """Indicii (în lista de beat-uri) ai începuturilor de măsură: faza (0..per_bar-1) cu cea mai multă energie grea
    (< 200 Hz, kick / bas) pe primul timp."""
    import numpy as np
    if len(beats) < per_bar * 2:
        return list(range(0, len(beats), per_bar))
    low = spec[:, : int(200.0 / (SR / N_FFT)) + 1].sum(axis=1)
    vals = np.array([low[min(len(low) - 1, b)] for b in beats])
    phase = int(np.argmax([vals[p::per_bar].mean() for p in range(per_bar)]))
    return list(range(phase, len(beats), per_bar))


def energy_curve(y, hop_sec: float = 0.5):
    """RMS în dB, normalizat 0–1 (5% – 95% din interval), la `hop_sec`."""
    import numpy as np
    step = int(hop_sec * SR)
    n = len(y) // step
    if n == 0:
        return [0.0]
    rms = np.sqrt(np.mean(y[: n * step].reshape(n, step) ** 2, axis=1)) + 1e-9
    db = 20 * np.log10(rms)
    lo, hi = np.percentile(db, 5), np.percentile(db, 95)
    return [round(float(v), 3) for v in np.clip((db - lo) / ((hi - lo) or 1.0), 0, 1)]


def find_sections(bar_times: List[float], bar_energy: List[float], duration: float) -> List[dict]:
    """Secțiuni pe măsuri, după energie: intro (început liniștit), build-up (creștere spre un vârf), drop (refren: energie
    mare), breakdown (strofă / pauză între vârfuri), outro (final liniștit). Secțiunile sub 4 măsuri se lipesc."""
    import numpy as np
    n = len(bar_energy)
    if n == 0:
        return [{"start": 0.0, "end": round(duration, 2), "label": "intro", "energy": 0.0}]
    e = np.convolve(np.pad(bar_energy, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    lo_e, hi_e = float(e.min()), float(e.max())
    hi_thr = lo_e + 0.55 * (hi_e - lo_e)                # praguri pe intervalul energiei (nu pe percentile)
    lo_thr = lo_e + 0.35 * (hi_e - lo_e)
    state = ["high" if v >= hi_thr else "low" if v <= lo_thr else "mid" for v in e]
    runs, a = [], 0
    for i in range(1, n + 1):
        if i == n or state[i] != state[a]:
            runs.append([a, i, state[a]])
            a = i
    merged = []                                       # secțiuni mai scurte de 4 măsuri se lipesc de vecina mai puternică
    for r in runs:
        if merged and (r[1] - r[0] < 4 or merged[-1][1] - merged[-1][0] < 4):
            merged[-1][1] = r[1]
            if r[1] - r[0] >= merged[-1][1] - merged[-1][0] - (r[1] - r[0]):
                merged[-1][2] = r[2]
        else:
            merged.append(list(r))
    labels = []
    for k, (s, t, st) in enumerate(merged):
        if st == "high":
            lab = "drop"
        elif k == 0 and st != "high":
            lab = "intro"
        elif k == len(merged) - 1 and st != "high":
            lab = "outro"
        elif k + 1 < len(merged) and merged[k + 1][2] == "high":
            lab = "build"
        else:
            lab = "breakdown"
        labels.append(lab)
    out = []
    for (s, t, _), lab in zip(merged, labels):
        end = bar_times[t] if t < len(bar_times) else duration
        out.append({"start": round(bar_times[s], 3), "end": round(end, 3), "label": lab,
                    "energy": round(float(np.mean(bar_energy[s:t])), 3)})
    out[0]["start"] = 0.0
    out[-1]["end"] = round(duration, 3)
    joined = [out[0]]
    for sec in out[1:]:                                # aceeași etichetă la rând = o singură secțiune
        if sec["label"] == joined[-1]["label"]:
            w0, w1 = joined[-1]["end"] - joined[-1]["start"], sec["end"] - sec["start"]
            joined[-1]["energy"] = round((joined[-1]["energy"] * w0 + sec["energy"] * w1) / ((w0 + w1) or 1.0), 3)
            joined[-1]["end"] = sec["end"]
        else:
            joined.append(sec)
    return joined


# v8.8.0: până la 4 melodii, în ordinea aleasă, fiecare încheiată pe început de măsură
MAX_SONGS = 4


def _trim(a: dict, slot: float) -> List[tuple]:
    """Bucățile (din fișier: început, lungime) care încap în `slot` secunde. Tăietura e mereu pe început de măsură; dacă
    melodia are un outro care încape, el vine mai devreme (corpul până la o măsură, apoi finalul adevărat)."""
    dur = a["duration"]
    if slot >= dur - 0.05:
        return [(0.0, dur)]
    downs = [d for d in a["downbeats"] if d > 0]
    outro = next((s for s in reversed(a["sections"]) if s["label"] == "outro"), None)
    if outro:
        ob = next((d for d in downs if d >= outro["start"] - 0.05), None)
        if ob is not None:
            tail = dur - ob
            if tail <= slot * 0.5 and tail + 8.0 <= slot:
                x = max((d for d in downs if d <= slot - tail), default=None)
                if x is not None and x < ob:
                    return [(0.0, x), (ob, tail)]
    x = max((d for d in downs if d <= slot), default=None)
    return [(0.0, x if x is not None and x >= slot * 0.5 else slot)]


def surgery(a: dict, slot: float) -> List[tuple]:
    """v8.9.0 (Regie Curs): păstrează intro-ul și finalul adevărat, scoate mijlocul: de la sfârșitul primului refren
    direct la ultimul refren, pe început de măsură. Fără două refrene, sau dacă tot nu încape: tăierea obișnuită."""
    dur = a["duration"]
    drops = [s for s in a["sections"] if s["label"] == "drop"]
    downs = [d for d in a["downbeats"] if d > 0]
    if slot < dur - 0.05 and len(drops) >= 2 and downs:
        x = min(downs, key=lambda d: abs(d - drops[0]["end"]))
        y = min(downs, key=lambda d: abs(d - drops[-1]["start"]))
        if y > x + 4.0 and x + (dur - y) <= slot:
            return [(0.0, x), (y, dur - y)]
    return _trim(a, slot)


def combine(songs: List[tuple], total: Optional[float] = None, trim=None) -> dict:
    """[(cale, analiză)] → o singură analiză pe axa filmului, cu `parts` = ce bucată din ce fișier sună și unde.
    Cu `total`, fiecare melodie primește o parte egală; ce nu folosește una trece la următoarele."""
    durs = [a["duration"] for _p, a in songs]
    if total is None or total >= sum(durs):
        shares = durs
    else:
        shares, left, todo = [0.0] * len(durs), float(total), sorted(range(len(durs)), key=lambda i: durs[i])
        for n, i in enumerate(todo):
            shares[i] = min(durs[i], left / (len(todo) - n))
            left -= shares[i]
    out = {"v": VERSION, "beats": [], "downbeats": [], "sections": [], "parts": []}
    hop = songs[0][1]["energy"]["hop"]
    energy, t, goal = [], 0.0, 0.0
    for (path, a), share in zip(songs, shares):
        goal += share
        start_of_song = t
        for src, length in (trim or _trim)(a, goal - t):
            off = t - src
            length = round(length * 25.0) / 25.0              # îmbinările cad pe cadre (25p)
            out["parts"].append({"path": path, "start": round(t, 4), "src": round(src, 4),
                                 "length": round(length, 4), "file_duration": a["duration"]})
            out["beats"].append(round(t, 4))                  # la fiecare îmbinare se poate tăia
            out["downbeats"].append(round(t, 4))
            for key in ("beats", "downbeats"):
                out[key] += [round(b + off, 4) for b in a[key] if src + 0.05 < b < src + length - 0.05]
            for s in a["sections"]:
                x, y = max(s["start"], src), min(s["end"], src + length)
                if y - x > 0.05:
                    out["sections"].append({**s, "start": round(x + off, 3), "end": round(y + off, 3)})
            energy += a["energy"]["values"][int(src / hop):int((src + length) / hop)]
            t += length
    lengths = [sum(p["length"] for p in out["parts"] if p["path"] == path) for path, _a in songs]
    out.update(duration=round(t, 3), energy={"hop": hop, "values": energy},
               bpm=sorted(a["bpm"] for _p, a in songs)[len(songs) // 2],
               confidence=min(a["confidence"] for _p, a in songs), song_seconds=lengths)
    return out


def playlist(paths, total: Optional[float] = None, ffmpeg: str = "ffmpeg", course: bool = False) -> dict:
    """Analiza pentru lista de melodii (cel mult 4). O singură melodie care nu trebuie scurtată: ca până acum."""
    songs = [(p, analyze(p, ffmpeg)) for p in list(paths)[:MAX_SONGS]]
    if len(songs) == 1 and (not total or total >= songs[0][1]["duration"] - 0.2):
        return songs[0][1]
    return combine(songs, total or None, surgery if course else None)


def analyze_audio(y) -> dict:
    """Melodia (mono 22,05 kHz) → beat-uri, măsuri, energie, secțiuni."""
    import numpy as np
    duration = len(y) / SR
    spec = _spectrogram(y)
    env = onset_strength(spec)
    period = estimate_period(env)
    beats = track_beats(env, local_periods(env, period))
    bt = [round(b * FRAME_SEC, 4) for b in beats]
    if len(beats) >= 8:
        iv = np.diff(bt)
        bpm = 60.0 / float(np.median(iv))
        # încredere: fluxul pe beat-uri față de fluxul dintre ele (pulsul trebuie să iasă în evidență)
        mid = [(beats[i] + beats[i + 1]) // 2 for i in range(len(beats) - 1)]
        ratio = float(np.mean(env[beats])) / (float(np.mean(env[mid])) + 0.05)     # beat vs. între beat-uri
        strength = period_strength(env, period)
        confidence = round(max(0.0, min(1.0, strength / 0.3)) * max(0.0, min(1.0, (ratio - 0.5) / 1.5)), 2)
    else:
        bpm, confidence = 60.0 / (period * FRAME_SEC), 0.0
    down = pick_downbeats(beats, spec)
    dt = [bt[i] for i in down]
    en = energy_curve(y)
    hop = 0.5
    bar_t = dt
    bar_e = []
    for i, t in enumerate(bar_t):
        t2 = bar_t[i + 1] if i + 1 < len(bar_t) else duration
        a, b = int(t / hop), max(int(t / hop) + 1, int(t2 / hop))
        seg = en[a:b] or [en[-1]]
        bar_e.append(float(np.mean(seg)))
    return {"v": VERSION, "duration": round(duration, 3), "bpm": round(bpm, 1), "confidence": confidence,
            "beats": bt, "downbeats": dt, "energy": {"hop": hop, "values": en},
            "sections": find_sections(bar_t, bar_e, duration)}


def analyze(path: str, ffmpeg: str = "ffmpeg", cache: Optional[str] = None) -> dict:
    """Cu cache pe fișier (cale + mărime + dată)."""
    cache = cache or cache_dir()
    os.makedirs(cache, exist_ok=True)
    cp = os.path.join(cache, cache_key(path) + ".json")
    if os.path.exists(cp):
        try:
            with open(cp, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    data = analyze_audio(decode(path, ffmpeg))
    tmp = cp + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(tmp, cp)
    return data


def beat_confident(analysis: dict, minimum: float = 0.35) -> bool:
    """Melodiile fără beat clar (lente, rubato) → montajul trece pe energie / fraze, nu pe beat."""
    return analysis.get("confidence", 0.0) >= minimum and len(analysis.get("beats", [])) >= 16
