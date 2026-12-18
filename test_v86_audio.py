# -*- coding: utf-8 -*-
"""v8.6.0: cele 4 reguli audio din Highlights pe muzică: −24 dB, fără „pompaj” sub 3 s, Speech-uri egalizate,
cu sonor doar „Muzica” și „Vorbe”."""
import os, sys, tempfile, wave
import numpy as np
import montaj_beat as mb
import resolve_timeline as rt

OK = True


def check(name, cond):
    global OK
    OK &= bool(cond)
    print(("  OK  " if cond else "  FAIL ") + name)


def wav(path, amp, seconds=6.0, sr=48000):
    t = np.arange(int(sr * seconds)) / sr
    y = amp * np.sin(2 * np.pi * 1000 * t)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((y * 32000).astype("<i2").tobytes())


check("implicit −24 dB", rt.TimelineOptions().highlight_duck_db == -24.0)

# pauze între Speech-uri: 2,9 s → muzica rămâne jos; 3,2 s → urcă
near = mb.duck_segments([(10.0, 5.0), (17.9, 5.0)], 60.0, -24.0)
far = mb.duck_segments([(10.0, 5.0), (18.2, 5.0)], 60.0, -24.0)
check("pauză 2,9 s: un singur segment coborât", [g for _, _, g in near] == [0.0, -24.0, 0.0])
check("pauză 3,2 s: muzica urcă între ele", [g for _, _, g in far] == [0.0, -24.0, 0.0, -24.0, 0.0])
env = mb.duck_envelope([(10.0, 5.0), (17.9, 5.0)], total=60.0)
check("plicul: −24 dB pe toată pauza de 2,9 s", all(abs(mb.gain_at(env, t) + 24) < 1e-6 for t in (15.2, 16.5, 17.8)))

d = tempfile.mkdtemp()
levels = []
for name, amp in (("tare.wav", 0.25), ("incet.wav", 0.05), ("foarte_incet.wav", 0.002)):
    p = os.path.join(d, name)
    wav(p, amp)
    got = mb.measure_speech(p, 0.5, 5.0, rt.FFMPEG_BIN)
    check(f"{name}: nivel măsurat", got is not None)
    if got:
        g = mb.speech_gain(*got)
        levels.append((got[0] + g, g, got[1] + g))
if len(levels) == 3:
    check("două niveluri diferite ajung la același −20 LUFS", abs(levels[0][0] + 20) < 0.2 and abs(levels[1][0] + 20) < 0.2)
    check("plafon +20 dB pe cel foarte încet", levels[2][1] == 20.0)
    check("vârfurile nu trec de −1 dBFS", all(pk <= -0.95 for _, _, pk in levels))
check("fișier lipsă → None", mb.measure_speech(os.path.join(d, "nu.wav"), 0, 2, rt.FFMPEG_BIN) is None)
check("vârf mare: gain limitat de plafon", mb.speech_gain(-35.0, -8.0) == 7.0)


class TL:
    def __init__(self): self.off = []
    def SetTrackEnable(self, kind, i, v): self.off.append((kind, i, v)); return True


plan = rt.TimelinePlan(audio_tracks=["Camera · sunet (dezactivat)", "Recorder", "Vorbe", "Muzica"],
                       muted_tracks=["Camera · sunet (dezactivat)", "Recorder"])
tl = TL()
rt._mute_tracks(tl, plan)
check("Mute doar pe pistele care nu sunt Muzica / Vorbe", tl.off == [("audio", 1, False), ("audio", 2, False)])
print("\nTOTUL OK" if OK else "\nEȘEC")
sys.exit(0 if OK else 1)
