"""
Test v8.4.0 — Highlights pe muzică în planul real: melodia (wav sintetic) → tăieturile pe beat, pista „Muzica”,
durata = melodia, ducking, avertismente; fără melodie planul e EXACT cel de azi (același highlight_seed).
Resolve e simulat.  Rulare (Python 3.13):  python test_v84_plan_muzica.py
"""
import os, tempfile, wave
import numpy as np
from resolve_timeline import TimelineOptions, build_plan, build_highlight_plan, build_best_moment_plan, build_in_resolve, SYNC_METADATA
import montaj_beat as mt
import muzica_beats as mb
from test_drona_durata import check, wedding
from test_v84_muzica import song
import test_resolve_cancel as fake


def main() -> int:
    ok = True
    d = tempfile.mkdtemp()
    os.environ["LOCALAPPDATA"] = d                       # cache-ul melodiei în folderul de test
    plan_bars = [0] * 8 + [1] * 4 + [2] * 8 + [0] * 6 + [2] * 8 + [0] * 4
    y, beats_true, _, total = song(124, plan_bars)
    wav = os.path.join(d, "melodie.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(mb.SR)
        w.writeframes((np.clip(y, -1, 1) * 32000).astype("<i2").tobytes())
    cls, dr = wedding(counts=(60, 120, 10, 90, 1, 200, 63))
    base = build_plan(cls + [dr], TimelineOptions(sync_mode=SYNC_METADATA))

    plain = TimelineOptions(highlight_seed=11)
    a = build_highlight_plan(base, plain)
    b = build_highlight_plan(base, TimelineOptions(highlight_seed=11, highlight_music=()))
    key = lambda p: [(it.media.path, it.kind, round(it.record_sec, 3), round(it.length_sec, 3)) for it in p.items]
    ok &= check("fără melodie planul e EXACT cel de azi (același seed)", key(a) == key(b) and a.music_duck == [] and "Muzica" not in a.audio_tracks)

    opts = TimelineOptions(highlight_seed=11, highlight_music=(wav,), highlight_music_length=True, highlight_duck_db=-12.0)
    p = build_highlight_plan(base, opts)
    vids = sorted((it for it in p.items if it.kind == "video"), key=lambda i: i.record_sec)
    mus = [it for it in p.items if it.track_key == "Muzica"]
    print(f"  {len(vids)} planuri video, durata {p.total_seconds:.2f} s (melodia {total:.2f} s); {p.notes[-1] if p.notes else ''}")
    for w in p.warnings:
        print("   ⚠", w)
    ok &= check("durata timeline-ului = melodia", abs(p.total_seconds - mb.analyze(wav, cache=os.path.join(d, 'c'))['duration']) < 0.05)
    ok &= check("pista „Muzica” cât filmul, de la 0 (fără Speech: un singur segment)", len(mus) == 1 and mus[0].record_sec == 0 and abs(mus[0].length_sec - p.total_seconds) < 1e-6
                and "Muzica" in p.audio_tracks and mus[0].track_index == p.audio_tracks.index("Muzica") + 1 and p.audio_tracks[-1] == "Muzica")
    cam = [i for i in p.items if i.kind == "audio" and i.track_key == mt.CAMERA_OFF]
    ok &= check(f"sunetul camerei pe „{mt.CAMERA_OFF}”, dezactivat ({len(cam)} clipuri)", cam and all(not i.enabled for i in cam)
                and not any(i.track_key.startswith("Camera · ") and i.track_key != mt.CAMERA_OFF for i in p.items))
    ok &= check("clipurile video lipite, de la 0, fără goluri", abs(vids[0].record_sec) < 1e-6 and all(abs(x.record_sec + x.length_sec - y2.record_sec) < 1e-6 for x, y2 in zip(vids, vids[1:])))
    ok &= check("pe cadre la 25p", all(abs(i.record_sec * 25 - round(i.record_sec * 25)) < 1e-3 and abs(i.length_sec * 25 - round(i.length_sec * 25)) < 1e-3 for i in vids))
    bt = np.array(beats_true)
    near = [float(np.min(np.abs(bt - i.record_sec))) <= 1.5 / 25 for i in vids[1:]]
    ok &= check(f"tăieturile pe beat-urile melodiei: {np.mean(near) * 100:.0f}% (≥ 90%)", np.mean(near) >= 0.9)
    ok &= check("niciun clip nu iese din sursa lui", all(i.src_in_sec + i.length_sec <= (i.media.duration or 1e9) + 1e-6 or i.media.duration == 0 for i in vids))
    aud = [i for i in p.items if i.kind == "audio" and i.track_key != "Muzica"]
    ok &= check("pista cu sunetul camerei e prima (A1)", p.audio_tracks[0] == mt.CAMERA_OFF and all(i.track_index == 1 for i in cam))
    ok &= check("sunetul camerei retăiat cu clipul lui (aceleași începuturi)", all(any(abs(v.record_sec - a2.record_sec) < 1e-6 and abs(v.length_sec - a2.length_sec) < 1e-6 for v in vids) for a2 in aud))

    print("\nSpeech-uri + ducking în plan (segmente de muzică)")
    a_an = mb.analyze(wav, cache=os.path.join(d, 'c'))
    media = [i.media for i in build_highlight_plan(base, TimelineOptions(highlight_seed=11, highlight_total_seconds=60.0)).items if i.kind == "audio"][0]
    sp = [{"media": media, "start": 100.0, "length": 7.0}, {"media": media, "start": 300.0, "length": 6.0}]
    o2 = TimelineOptions(highlight_music=(wav,), highlight_duck_db=-10.0)
    pl = mt.apply_music_to_plan(build_highlight_plan(base, TimelineOptions(highlight_seed=11, highlight_total_seconds=60.0)), o2, a_an, speeches=sp)
    ms = sorted((i for i in pl.items if i.track_key == "Muzica"), key=lambda i: i.record_sec)
    vo = sorted((i for i in pl.items if i.track_key == "Vorbe"), key=lambda i: i.record_sec)
    print(f"  {len(vo)} Speech-uri, {len(ms)} segmente de muzică:", [(round(m.record_sec, 2), round(m.length_sec, 2), m.gain_db) for m in ms])
    ok &= check("ambele Speech-uri pe pista „Vorbe” (cu sursa și lungimea lor)", len(vo) == 2 and abs(vo[0].src_in_sec - 100.0) < 1e-6 and abs(vo[0].length_sec - 7.0) < 1e-6)
    ok &= check("muzica tăiată: normal / −10 dB / normal / −10 dB / normal", [m.gain_db for m in ms] == [0.0, -10.0, 0.0, -10.0, 0.0])
    ok &= check("segmentele lipite, de la 0 până la sfârșit, pe cadre", abs(ms[0].record_sec) < 1e-9 and abs(ms[-1].record_sec + ms[-1].length_sec - pl.total_seconds) < 1e-6
                and all(abs(x.record_sec + x.length_sec - y2.record_sec) < 1e-6 for x, y2 in zip(ms, ms[1:])) and all(abs(m.record_sec * 25 - round(m.record_sec * 25)) < 1e-3 for m in ms))
    ok &= check("sursa muzicii continuă (src_in = poziția pe timeline): fără salt de melodie", all(abs(m.src_in_sec - m.record_sec) < 1e-9 for m in ms))
    ok &= check("segment jos acoperă Speech-ul cu ~0,75 s în plus în ambele părți", all(any(m.gain_db and m.record_sec <= v.record_sec - 0.7 and m.record_sec + m.length_sec >= v.record_sec + v.length_sec + 0.7 for m in ms) for v in vo))
    ok &= check("Cross Fade de 20 cadre la fiecare schimbare de volum (nu pe primul)", ms[0].xfade_frames == 0 and all(m.xfade_frames == 20 for m in ms[1:]))
    ok &= check("pistele: Camera (dezactivat), Vorbe, Muzica — în ordinea asta, cu indici", pl.audio_tracks[-2:] == ["Vorbe", "Muzica"] and vo[0].track_index == pl.audio_tracks.index("Vorbe") + 1)
    ok &= check("plicul de ducking e în plan", pl.music_duck and "music_duck" in pl.to_dict() and any("gain_db" in it for it in pl.to_dict()["items"]))
    pl0 = mt.apply_music_to_plan(build_highlight_plan(base, TimelineOptions(highlight_seed=11, highlight_total_seconds=60.0)),
                                 TimelineOptions(highlight_music=(wav,), highlight_duck_db=0.0), a_an, speeches=sp)
    ok &= check("duck 0 dB = muzica într-un singur segment, Speech-urile rămân", len([i for i in pl0.items if i.track_key == "Muzica"]) == 1 and all(i.gain_db == 0 for i in pl0.items))
    pc = mt.apply_music_to_plan(build_highlight_plan(base, TimelineOptions(highlight_seed=11, highlight_total_seconds=60.0)),
                                TimelineOptions(highlight_music=(wav,), highlight_camera_sound_off=False), a_an)
    ok &= check("sunetul camerei rămâne pe pistele lui dacă opțiunea e oprită", any(i.track_key.startswith("Camera · ") and i.enabled for i in pc.items) and mt.CAMERA_OFF not in pc.audio_tracks)
    print("\nAplicare în Resolve (obiecte simulate)")
    import json, resolve_timeline as rt
    class TI:
        def __init__(self, fail=False): self.p, self.tr, self.fail = {}, [], fail
        def SetProperty(self, k, v):
            if self.fail: return False
            self.p[k] = v; return True
        def GetProperty(self, k): return self.p.get(k)
        def AddTransition(self, o): self.tr.append(o); return True
        def SetClipEnabled(self, v): self.p["enabled"] = v; return True
    tis = [(TI(), i) for i in ms + cam[:2]]
    eff = rt.apply_item_effects(None, tis)
    ok &= check("segmentele coborâte primesc volumul −10 dB (SetProperty „AudioVolume”), cele normale nu", all((t.p.get("AudioVolume") == -10.0) == (i.gain_db == -10.0) for t, i in tis if i.track_key == "Muzica") and eff["gain"] == 2)
    ok &= check("Cross Fade audio de 20 cadre pe fiecare segment (în afară de primul)", sum(len(t.tr) for t, i in tis if i.track_key == "Muzica") == len(ms) - 1
                and all(o["duration"] == 20 and o["category"] == "audio" for t, i in tis for o in t.tr))
    ok &= check("sunetul camerei dezactivat în Resolve (SetClipEnabled False)", all(t.p.get("enabled") is False for t, i in tis if i.track_key == mt.CAMERA_OFF) and eff["disabled"] == 2)
    bad = rt.apply_item_effects(None, [(TI(fail=True), m) for m in ms])
    ok &= check("dacă Resolve refuză volumul: avertisment cu ce de făcut de mână", bad["gain_failed"] == 2 and any("coboară-le manual" in w for w in bad["warnings"]))
    print("\nSpeech-uri din cache-ul de transcrieri")
    wav2 = os.path.join(d, "lav.wav"); open(wav2, "wb").write(b"x" * 100)
    cd = os.path.join(d, "tr"); os.makedirs(cd)
    json.dump({"segments": [[10.0, 14.0, "Te iubesc și promit."], [14.2, 18.0, "Pentru totdeauna."]]}, open(os.path.join(cd, mt._whisper_key(wav2, "large-v3", "ro") + ".json"), "w"))
    seg = mt.cached_segments([wav2, os.path.join(d, "lipsa.wav")], cd)
    ok &= check("citește din cache segmentele transcrise (fișierul lipsă se sare)", len(seg) == 2 and seg[0].source == wav2)
    ok &= check("transcrierea veche (fără cale) nu apare în lista cu fișier", mt.all_cached_segments(cd) == [] and mt.orphan_count(cd) == 1)
    ok &= check("completarea căii din fișierele candidate (1 completată)", mt.backfill_paths(cd, [wav2, os.path.join(d, "lipsa.wav")]) == 1 and mt.orphan_count(cd) == 0)
    ok &= check("acum segmentele vin cu fișierul lor real", {x.source for x in mt.all_cached_segments(cd)} == {wav2})
    cands = mt.speech_candidates(seg)
    ok &= check("devin o frază de 8 s", len(cands) == 1 and abs(cands[0].length - 8.0) < 1e-6)
    print("\nFade-out la finalul melodiei")
    pf = mt.apply_music_to_plan(build_highlight_plan(base, TimelineOptions(highlight_seed=11, highlight_total_seconds=30.0)),
                                TimelineOptions(highlight_music=(wav,), highlight_music_length=False), a_an, total=30.0)
    mf = sorted((i for i in pf.items if i.track_key == "Muzica"), key=lambda i: i.record_sec)
    ok &= check(f"film de {pf.total_seconds:.0f} s, melodie de {a_an['duration']:.0f} s: fade-out de 50 cadre doar pe ultimul segment", mf[-1].fade_out_frames == 50 and all(m.fade_out_frames == 0 for m in mf[:-1]) and abs(pf.total_seconds - 30.0) < 0.3)
    ok &= check("durata = melodia: fără fade-out", all(i.fade_out_frames == 0 for i in p.items))
    class TF(TI):
        def AddTransition(self, o): self.tr.append(o); return True
    tf = TF(); ef = rt.apply_item_effects(None, [(tf, mf[-1])])
    ok &= check("Resolve: Cross Fade pe capătul clipului (position end, 50 cadre)", ef["fades"] == 1 and tf.tr[0]["position"] == "end" and tf.tr[0]["duration"] == 50)
    print("\nBest Moment pe muzică")
    pb = build_best_moment_plan(base, TimelineOptions(highlight_seed=11, best_music=(wav,), best_music_length=True))
    ok &= check("Best Moment: pista Muzica + tăieturi pe beat", any(i.track_key == "Muzica" for i in pb.items) and abs(pb.total_seconds - a_an["duration"]) < 0.05
                and np.mean([float(np.min(np.abs(bt - i.record_sec))) <= 1.5 / 25 for i in pb.items if i.kind == "video"][1:]) >= 0.9)
    pb0 = build_best_moment_plan(base, TimelineOptions(highlight_seed=11, best_total_seconds=60.0))
    ok &= check("Best Moment fără muzică: neschimbat", "Muzica" not in pb0.audio_tracks and pb0.music_duck == [])

    print("\nclipuri puține → avertisment")
    small = build_plan(wedding(counts=(3, 3, 3, 3, 1, 3, 3))[0], TimelineOptions(sync_mode=SYNC_METADATA))
    ps = build_highlight_plan(small, opts)
    ok &= check("prea puține clipuri pentru melodie: avertisment că filmul se oprește", any("nu ajung până la sfârșitul melodiei" in w for w in ps.warnings))

    print("\nResolve simulat")
    try:
        r = fake.FakeResolve()
        rep = build_in_resolve(p, TimelineOptions(name="H"), resolve=r)
        ok &= check("build_in_resolve nu pică cu pista „Muzica” (Resolve simulat)", bool(rep))
    except Exception as e:
        ok &= check(f"build_in_resolve nu pică cu pista „Muzica” ({type(e).__name__}: {e})", False)
    print("\n" + ("TOATE TESTELE AU TRECUT" if ok else "AU PICAT TESTE"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
