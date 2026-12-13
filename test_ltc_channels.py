"""Test offline: detectia canalului cu timecode (LTC) pe camere. Rulare: python test_ltc_channels.py"""
import sys, os, subprocess, tempfile, wave, json
import numpy as np
from datetime import datetime
from media_organizer import MediaFile, MomentCluster
from resolve_timeline import *
import resolve_timeline as rt

SR = 48000
rng = np.random.default_rng(3)

def speechlike(sec):
    n = int(sec * SR)
    env = np.abs(np.convolve(rng.standard_normal(n), np.ones(9600) / 9600, mode="same")); env /= env.max()
    return (rng.standard_normal(n) * env * 0.5).astype(np.float32)

def ltc(sec, fps=25):
    bits_per_s = 80 * fps; spb = SR / bits_per_s
    nbits = int(sec * bits_per_s)
    bits = []
    while len(bits) < nbits:
        frame = list(rng.integers(0, 2, 64)) + [0,0,1,1,1,1,1,1,1,1,1,1,1,1,0,1]
        bits += frame
    bits = bits[:nbits]
    out = np.zeros(int(nbits * spb) + 1, np.float32); level = 1.0
    for i, b in enumerate(bits):
        a, m, e = int(i * spb), int((i + 0.5) * spb), int((i + 1) * spb)
        level = -level; out[a:e] = level
        if b:
            level = -level; out[m:e] = level
    out = np.convolve(out, np.ones(3) / 3, mode="same") * 0.6
    return out[: int(sec * SR)]

def write_wav(path, chans):
    n = min(len(c) for c in chans); data = np.stack([c[:n] for c in chans], 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(len(chans)); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(data, -1, 1) * 32000).astype(np.int16).tobytes())

if __name__ == "__main__":
    # 1) detector pe semnale
    sp = speechlike(8)
    print("voce  :", looks_like_ltc(sp, SR), "(expected False)")
    print("sinus :", looks_like_ltc((0.5*np.sin(2*np.pi*1000*np.arange(SR*4)/SR)).astype(np.float32), SR), "(expected False)")
    print("LTC   :", looks_like_ltc(ltc(8), SR), "(expected True)")

    # 2) fisier stereo real: L = voce, R = LTC (si invers), codat AAC
    d = tempfile.mkdtemp()
    def mkcam(name, left, right, dur=20):
        wp = os.path.join(d, name + ".wav"); write_wav(wp, [left, right])
        mp = os.path.join(d, name + ".mp4")
        subprocess.run([FFMPEG_BIN, "-v", "quiet", "-y", "-f", "lavfi", "-i", f"color=c=black:s=64x64:d={dur}:r=25",
                        "-i", wp, "-shortest", "-c:v", "libx264", "-c:a", "aac", mp], check=True)
        return mp
    voice = speechlike(20)
    a = mkcam("L_voce_R_ltc", voice, ltc(20))
    b = mkcam("L_ltc_R_voce", ltc(20), voice)
    c = mkcam("stereo_normal", voice, speechlike(20))
    for p in (a, b, c):
        i = analyze_channels(p)
        print(os.path.basename(p), "-> total", i.total, "| ltc", i.ltc, "| canal bun", i.good)

    # 3) sincronizarea nu e stricata de LTC: lav lung + camera cu LTC pe R
    SRL = 16000
    src = np.convolve(rng.standard_normal(SRL*300), np.ones(1), mode="same").astype(np.float32)
    env = np.abs(np.convolve(rng.standard_normal(SRL*300), np.ones(1600)/1600, mode="same")); env /= env.max()
    src = (src * env * 0.5).astype(np.float32)
    lavp = os.path.join(d, "LAV.wav")
    with wave.open(lavp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SRL); w.writeframes((src*32000).astype(np.int16).tobytes())
    seg = src[100*SRL:130*SRL]
    seg48 = np.repeat(seg, 3) * 0.4
    camp = mkcam("CAM_LTC", seg48[:20*SR] if False else np.repeat(seg, 3)[:30*SR]*0.4, ltc(30), dur=30)
    def mk(path, ft, dur, st, cat="", dev="d", role=""):
        m = MediaFile(path=path, filename=os.path.basename(path), file_type=ft, audio_category=cat, device_category="",
            device_name=dev, role_label=role, duration=dur, start_time=st, end_time=st, timecode=None, time_reference=None,
            sample_rate=None, bit_depth=None, channels=None, resolution=None, fps=25.0 if ft=="Video" else None)
        m.channels = 2 if ft == "Video" else 1
        return m
    t = lambda h,m,s: datetime(2026,5,1,h,m,s)
    lav = mk(lavp, "Audio", 300, t(12,0,0), "Lavaliere", "Deity")
    cam = mk(camp, "Video", 30, t(12,1,45), dev="FX6", role="Cam_A")
    cl = MomentCluster(1, "01_T", cam.start_time, cam.end_time, "Blue", [cam, lav])
    for skip in (True, False):
        plan = build_plan([cl], TimelineOptions(skip_ltc_channel=skip), log=lambda m: print("  log:", m))
        by = {(it.media.filename, it.kind): it for it in plan.items}
        print(f"skip_ltc={skip}: lav src_in = {by[('LAV.wav','audio')].src_in_sec:.2f}s (real 100.00)",
              "| camera audio channel_pick =", by[("CAM_LTC.mp4","audio")].channel_pick, "|", by[("CAM_LTC.mp4","audio")].sync_info)