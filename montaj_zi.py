"""
Varianta 08 (v8.4.1) — Highlights pe muzică, pentru toată ziua. Logică pură (fără PyQt, Resolve, OpenCV, Ollama).

- Durata melodiei se împarte pe TOATE momentele cu video (cotă după rădăcina numărului de clipuri, deci un moment cu 200
  de clipuri nu le înghite pe cele cu 7). Marcajul „TOT” nu se aplică aici.
- Detaliile și decorurile (rochie, verighete, bomboane, sală goală ...: tot ce nu are oameni): cu bifa pusă, cel mult 3 pe
  moment. Un moment rămas fără cadre cu oameni nu le repetă: secundele lui trec la celelalte momente.
- Clipurile lungi (dans, slujbă) dau mai multe bucăți diferite.
- Speech-urile intră în fereastra momentului din care provin. Cu „arată imaginea”: J-cut (vocea începe peste un cadru de
  reacție din același moment), apoi clipul filmat chiar atunci, sincron la cadru, apoi opțional încă o reacție (L-cut).
"""
import math
import random
from dataclasses import replace
from typing import Callable, Dict, List, Optional, Sequence

import montaj_beat as mb

VISION_MODELS = ("qwen2.5vl:7b", "gemma4:12b", "qwen3-vl:8b")
PROPS_PER_MOMENT = 3
PART_SECONDS = 12.0        # un clip cu oameni mai lung de două ori atât dă mai multe bucăți diferite
MAX_PARTS = 6
FEW_CLIPS = 12             # moment cu puține clipuri (ex. dans): bucăți mai scurte, ca să dea mai multe planuri
SHORT_PART_SECONDS = 5.0
MAX_STRETCH = 4.0          # un plan lungit ca să acopere un gol nu trece de atât
J_LEAD = (1.4, 2.6)        # cât se aude vocea peste cadrul de reacție, înainte de imaginea sincron
TAIL_REACTION = 1.6        # cadrul de reacție de la final (doar la Speech-uri de cel puțin 6 s)
MIN_SYNC = 1.5


def cached_visuals(paths: Sequence[str]) -> Dict[str, object]:
    """Descrierile vizuale deja făcute (Film Principal / regie), cu corecturile omului. Nu pornește niciun model."""
    import json
    import os
    import regie_vizuala as rv
    models = list(VISION_MODELS)
    try:
        import modul_ai_stele as ai
        models.insert(0, ai.DEFAULT_MODEL)
    except Exception:
        pass
    out = {}
    for p in paths:
        for model in models:
            try:
                cp = rv._cache_path(p, model, None)
                if os.path.exists(cp):
                    with open(cp, encoding="utf-8") as fh:
                        out[p] = rv.Visual.from_dict(json.load(fh))
                    break
            except Exception:
                continue
    return rv.apply_corrections(out, rv.load_corrections())


def _is_prop(v) -> bool:
    """Detaliu sau decor: obiect de la pregătiri ori orice cadru fără oameni."""
    import regie_vizuala as rv
    return v is not None and (v.subject in rv.PROP_SUBJECTS or not v.people)


def ensure_visuals(files, ffmpeg: str, log: Callable[[str], None] = lambda m: None,
                   cancelled: Callable[[], bool] = lambda: False, chat=None) -> int:
    """Analiza vizuală (AI local) pentru clipurile neanalizate încă; întoarce câte au rămas fără descriere."""
    import regie_vizuala as rv
    have = cached_visuals([f.path for f in files])
    todo = [f for f in files if f.path not in have]
    if todo:
        log(f"Detalii / decoruri: {len(todo)} clipuri nu au analiză vizuală; o fac acum (o singură dată, se păstrează în cache).")
        try:
            rv.describe_clips(todo, ffmpeg, log=log, cancelled=cancelled, chat=chat)
        except Exception as e:
            log(f"⚠ Analiza vizuală nu a pornit: {e}")
    return len(files) - len(cached_visuals([f.path for f in files]))


def split_long(clips, visuals, forced) -> list:
    """Clipurile lungi cu oameni → bucăți diferite (ca un dans filmat în 3 clipuri să nu dea doar 3 planuri)."""
    out = []
    size = SHORT_PART_SECONDS if len(clips) < FEW_CLIPS else PART_SECONDS
    for it in clips:
        n = min(MAX_PARTS, int(it.length_sec // size))
        if n < 2 or _is_prop(visuals.get(it.media.path)):
            out.append(it)
            continue
        part = it.length_sec / n
        pieces = [replace(it, record_sec=it.record_sec + k * part, src_in_sec=it.src_in_sec + k * part, length_sec=part)
                  for k in range(n)]
        if id(it) in forced:
            forced.add(id(pieces[0]))
        out += pieces
    return out


def lav_position(base, path: str, t: float) -> Optional[float]:
    """Secunda din planul de bază la care s-a auzit secunda `t` din fișierul de sunet (None = nu e în plan)."""
    for it in base.items:
        if it.kind == "audio" and it.media.path == path and it.src_in_sec - 1e-3 <= t <= it.src_in_sec + it.length_sec + 1e-3:
            return it.record_sec + (t - it.src_in_sec)
    return None


def moment_of(base, position: Optional[float]) -> str:
    """Momentul în care s-a petrecut secunda `position`: cel al clipului video care filma atunci, altfel cel mai apropiat."""
    if position is None:
        return ""
    vids = [i for i in base.items if i.kind == "video" and not i.tail]
    if not vids:
        return ""
    best = min(vids, key=lambda v: max(0.0, v.record_sec - position, position - (v.record_sec + v.length_sec)))
    return best.moment


def close_gaps(pieces, capacity, end: float) -> list:
    """Un plan rămas fără clip (nu repetăm decorurile): planul dinainte se lungește, sau cel de după începe mai devreme."""
    video = sorted((p for p in pieces if p[4] != "voce"), key=lambda p: p[0])
    voice = [p for p in pieces if p[4] == "voce"]

    def room(p) -> float:                      # cât se mai poate lungi (cadrele sincron nu se ating)
        return 0.0 if p[4].startswith("sincron") else max(0.0, min(capacity(p[2]), MAX_STRETCH) - p[1])

    cursor, out = 0.0, []
    for k, p in enumerate(video + [None]):
        start = end if p is None else p[0]
        hole = start - cursor
        if hole > 1e-3 and out:
            add = min(hole, room(out[-1]))
            last = out[-1]
            out[-1] = (last[0], last[1] + add, last[2], last[3], last[4])
            hole -= add
        if hole > 1e-3 and p is not None:
            add = min(hole, room(p))
            p = (p[0] - add, p[1] + add, p[2], p[3], p[4])
        if p is not None:
            out.append(p)
            cursor = p[0] + p[1]
    return out + voice


def moments_for_phrases(phrases, plan_json: str, clusters) -> List[str]:
    """Momentul fiecărei fraze, pentru fereastra „Speech-uri”: din planul de bază salvat (ceasurile sincronizate), altfel
    din momentul în care a fost pus fișierul de sunet la scanare."""
    import json
    import os
    from types import SimpleNamespace as NS
    base = None
    try:
        with open(plan_json, encoding="utf-8") as fh:
            items = json.load(fh)["items"]
        base = NS(items=[NS(kind=i["kind"], media=NS(path=i["file"]), record_sec=i["record_sec"], src_in_sec=i["src_in_sec"],
                            length_sec=i["length_sec"], moment=i["moment"], tail=False)
                         for i in items if not str(i["moment"]).startswith("FĂRĂ VIDEO") or i["kind"] == "audio"])
    except (OSError, ValueError, KeyError):
        pass
    by_file = {os.path.normcase(f.path): c.name for c in clusters for f in c.files}
    out = []
    for p in phrases:
        name = moment_of(base, lav_position(base, p.source, p.start)) if base else ""
        out.append(name or by_file.get(os.path.normcase(p.source), ""))
    return out


def allot(slots: int, weights: Sequence[float], caps: Sequence[int], need: Sequence[int]) -> List[int]:
    """Câte planuri primește fiecare moment: proporțional cu `weights`, cel puțin `need`, cel mult `caps`."""
    n = len(weights)
    out = [min(caps[i], max(need[i], 1)) for i in range(n)]
    while sum(out) > slots:                       # prea multe momente pentru melodie: scade de la cel mai plin
        i = max(range(n), key=lambda j: (out[j] - need[j], out[j]))
        if out[i] <= 0:
            break
        out[i] -= 1
    while sum(out) < slots:
        free = [i for i in range(n) if out[i] < caps[i]]
        if not free:
            break
        i = min(free, key=lambda j: (out[j] + 0.5) / max(weights[j], 1e-6))
        out[i] += 1
    return out


def _speech_start(analysis: dict, lo: float, hi: float, length: float) -> float:
    """Începutul unui Speech în fereastra momentului lui: la început de măsură, pe partea cât mai liniștită."""
    downs = [d for d in analysis["downbeats"] if lo - 1e-3 <= d and d + length <= hi + 1e-3]
    if not downs:
        return mb.snap(max(0.0, min(lo, hi - length)))

    def quiet(d: float) -> float:
        pts = [d + length * k / 8.0 for k in range(9)]
        return sum(mb.QUIET_SCORE.get(mb.section_at(analysis["sections"], t)["label"], 0.3) for t in pts) / len(pts)

    return mb.snap(max(downs, key=lambda d: (quiet(d), -d)))


def build_day_highlight(base, options, analysis: dict, visuals: Dict[str, object], speeches: Sequence[dict] = (),
                        extra: Sequence = (), log: Callable[[str], None] = lambda m: None, music: str = "",
                        use_length: bool = True, total: Optional[float] = None):
    """Planul Highlights pe muzică. `speeches` = [{media, start, length, show}] (din montaj_beat.load_speeches)."""
    import resolve_timeline as rt
    rng = random.Random(options.highlight_seed)
    plan = rt.TimelinePlan(markers=False)
    min_clip = options.min_segment_seconds
    zones, by_zone, ignored = rt._usable_by_zone(base, min_clip)
    rest, opening, closing, forced = rt._take_star_clips(by_zone, [it for it in extra if it.length_sec >= min_clip])
    grid = mb.build_cut_grid(analysis, [1e9] * 5000, None if use_length else total,
                             beats_by_label=options.highlight_beats, shot_range=options.highlight_style)
    slots = grid["cuts"]
    end = grid["end"]
    if not slots or not any(rest.values()) and not opening and not closing:
        plan.warnings.append("Highlight-uri: nu am găsit clipuri pentru melodie.")
        return plan

    def capacity(it) -> float:
        if id(it) in part_ids:
            return it.length_sec
        room = (it.media.duration or 0.0) - it.src_in_sec
        return max(it.length_sec, room)

    def score(it) -> float:
        v = visuals.get(it.media.path)
        s = 100.0 if id(it) in forced else 0.0
        s += 10.0 * rt.stars_of(it.media) + rng.random() * 2.0
        if v is not None:
            s += 3.0 * v.people + 2.0 * v.emotional + v.quality / 5.0 - (2.0 if _is_prop(v) else 0.0)
        return s

    # scenariul omului: toate 🔵 / 🔴; clipurile doar cu stele completează cel mult 10% din planuri la fiecare capăt
    tenth = max(1, len(slots) // 10)

    def trim(lst, role):
        own = [it for it in lst if rt._role(it) == role]
        stars = sorted((it for it in lst if rt._role(it) != role), key=score, reverse=True)
        keep = {id(it) for it in own + stars[:max(0, tenth - len(own))]}
        return [it for it in lst if id(it) in keep][:max(1, len(slots) // 4)], [it for it in lst if id(it) not in keep]

    opening, back_o = trim(opening, rt.ROLE_START)
    closing, back_c = trim(closing, rt.ROLE_END)
    for it in back_o + back_c:
        if not it.media.is_drone and it.moment in zones:
            rest[zones.index(it.moment)].append(it)

    hora: set = set()
    if options.highlight_course:                  # v8.9.0: hook + final în crescendo + anti-horă (bifă)
        import regie_curs
        hora = regie_curs.hora_clips(base, [], visuals)
        for z in list(rest):
            rest[z] = [it for it in rest[z] if regie_curs._norm(it.media.path) not in hora]
        pool = sorted((it for z in rest for it in rest[z]),
                      key=lambda it: -regie_curs.shot_score(it.media.path, visuals, rt.stars_of(it.media)))
        n_hook = sum(1 for s in slots if s["start"] < regie_curs.HOOK_SECONDS)
        n_final = min(len(slots) // 3, sum(1 for s in slots if s["start"] >= end - regie_curs.FINAL_SECONDS))
        hook = pool[:n_hook]
        taken = {id(it) for it in hook}
        fun = [it for it in pool if id(it) not in taken and regie_curs.PARTY_RE.search(regie_curs._plain(it.moment))]
        couple = [it for it in pool if regie_curs.PHOTO_RE.search(regie_curs._plain(it.moment))][:regie_curs.FINAL_COUPLE]
        final = (fun[:max(0, n_final - len(couple))] + couple)[:n_final]
        used_up = {id(it) for it in hook + final}
        for z in list(rest):
            rest[z] = [it for it in rest[z] if id(it) not in used_up]
        opening, closing = hook + opening, closing + final
        plan.notes.append(f"Regie curs: hook de {len(hook)} cadre, final în crescendo de {len(final)} cadre, "
                          f"{len(hora)} clipuri de horă lăsate pe dinafară (muzica din afară nu merge peste ele).")

    part_ids = set()
    for z in list(rest):
        before = {id(it) for it in rest[z]}
        rest[z] = split_long(rest[z], visuals, forced)
        part_ids |= {id(it) for it in rest[z] if id(it) not in before}

    limit = options.highlight_limit_details
    live = [z for z in range(len(zones)) if rest.get(z)]
    names = [zones[z] for z in live]
    body = len(slots) - len(opening) - len(closing)
    avg = end / len(slots)

    # Speech-urile: momentul fiecăruia, după ceasul din planul de bază
    talks = []
    for d in speeches:
        pos = lav_position(base, d["media"].path, d["start"])
        mom = moment_of(base, pos)
        if mom not in names:
            plan.warnings.append(f"Speech din {d['media'].filename} ({d['start']:.0f} s): nu am momentul cu video — l-am lăsat pe dinafară.")
            continue
        talks.append(dict(d, pos=pos, moment=mom))
    talks.sort(key=lambda d: d["pos"])
    need = [0] * len(live)
    for d in talks:
        need[names.index(d["moment"])] += int(math.ceil((d["length"] + 3.0) / avg))
    def usable(z) -> int:                          # detaliile statice peste 3 nu se pun, deci nu intră în cotă
        n_p = sum(1 for it in rest[z] if _is_prop(visuals.get(it.media.path))) if limit else 0
        return len(rest[z]) - n_p + min(PROPS_PER_MOMENT, n_p)

    how = [math.sqrt(usable(z)) for z in live]
    if options.highlight_recipe:                  # v8.8.0: cota momentelor din rețeta Highlights (bifă)
        import reteta
        got = reteta.weights(options.highlight_recipe, names, dict(zip(names, how)))
        how = [got[n] for n in names]
        plan.notes.append("Rețeta Highlights aplicată: cotele momentelor din filmele de referință.")
    counts = allot(body, how, [usable(z) for z in live], need)

    slots = slots[:len(opening) + sum(counts) + len(closing)]       # clipuri puține: filmul se oprește, nu lăsăm goluri
    if not slots:
        plan.warnings.append("Highlight-uri: nu am găsit clipuri pentru melodie.")
        return plan

    # ferestrele: deschidere, momentele în ordinea zilei, final
    order = ([(rt.STAR_OPEN_ZONE, None, len(opening))] if opening else []) + \
        [(zones[z], z, counts[k]) for k, z in enumerate(live)] + \
        ([(rt.STAR_CLOSE_ZONE, None, len(closing))] if closing else [])
    windows, i = [], 0
    for k, (name, z, c) in enumerate(order):
        part = slots[i:] if k == len(order) - 1 else slots[i:i + c]
        i += c
        if part:
            windows.append({"name": name, "zone": z, "slots": [dict(s) for s in part],
                            "start": part[0]["start"], "end": part[-1]["start"] + part[-1]["length"]})

    used, n_props = set(), 0
    pieces = []                                   # (start pe timeline, lungime, clip de bază, intrare în clip | None, etichetă)
    placed, last_voice = [], 0.0
    for w in windows:
        name, z = w["name"], w["zone"]
        if z is None:
            clips = opening if name == rt.STAR_OPEN_ZONE else closing
            for s, it in zip(w["slots"], clips):
                pieces.append((s["start"], min(s["length"], capacity(it)), it, None, name))
                used.add(id(it))
            continue
        pool = sorted(rest[z], key=lambda it: it.record_sec)
        props_here = 0
        free_slots = list(w["slots"])

        def allowed(it) -> bool:
            return not limit or not _is_prop(visuals.get(it.media.path)) or props_here < PROPS_PER_MOMENT

        def take(it):
            nonlocal props_here, n_props
            used.add(id(it))
            if _is_prop(visuals.get(it.media.path)):
                props_here += 1
                n_props += 1

        def reaction(near: float, length: float):
            cands = [it for it in pool if id(it) not in used and capacity(it) >= length - 1e-6
                     and not _is_prop(visuals.get(it.media.path))]
            if not cands:
                return None
            v_of = lambda it: visuals.get(it.media.path)
            best = min(cands, key=lambda it: (abs(it.record_sec - near) / 60.0
                                              - (2.0 if v_of(it) is not None and v_of(it).people else 0.0)))
            take(best)
            return best

        for d in [t for t in talks if t["moment"] == name]:
            L = mb.snap(d["length"])
            T = _speech_start(analysis, max(w["start"], last_voice), max(w["end"], w["start"] + L), L)
            T = max(T, mb.snap(last_voice))
            if T + L > end - 1.0:
                plan.warnings.append(f"Speech din {d['media'].filename} ({d['start']:.0f} s): nu mai are loc în melodie.")
                continue
            placed.append((T, L))
            last_voice = T + L + 2.0
            pieces.append((T, L, None, d, "voce"))
            if not d.get("show", True):
                continue
            beats = [b for b in analysis["beats"] if J_LEAD[0] <= b - T <= J_LEAD[1]]
            lead = mb.snap(beats[0] - T) if beats else min(1.8, L / 3.0)
            after = next((s["start"] for s in slots if s["start"] >= T + L - 1e-6), end)
            tail = TAIL_REACTION if L >= 6.0 and L - lead - TAIL_REACTION >= MIN_SYNC else 0.0
            sync_a, sync_b = T + lead, T + L - tail
            # clipul filmat chiar atunci: cea mai mare suprapunere cu partea sincron
            want_a, want_b = d["pos"] + lead, d["pos"] + L - tail
            over = [(min(want_b, v.record_sec + v.length_sec) - max(want_a, v.record_sec), v)
                    for v in base.items if v.kind == "video" and v.moment == name and not v.tail]
            over = [(o, v) for o, v in over if o >= MIN_SYNC]
            if not over:
                plan.warnings.append(f"Speech din {name} ({d['start']:.0f} s): nicio cameră nu filma atunci — doar cadre din moment.")
                continue                          # vorbele rămân peste cadrele obișnuite ale momentului
            _o, cam = max(over, key=lambda e: e[0])
            a = max(sync_a, mb.snap(T + (cam.record_sec - d["pos"])))
            b = min(sync_b, mb.snap(T + (cam.record_sec + cam.length_sec - d["pos"])))
            # planurile obișnuite din [T, after] se înlocuiesc cu: reacție → sincron → reacție
            keep, begin = [], T
            for s in free_slots:
                s0, s1 = s["start"], s["start"] + s["length"]
                if s1 <= T + 1e-6 or s0 >= after - 1e-6:
                    keep.append(s)
                    continue
                if s0 < T - 0.4:
                    keep.append(dict(s, length=T - s0))
                elif s0 < T - 1e-6:                   # rest prea scurt pentru un plan: îl preia cel dinainte
                    if keep and abs(keep[-1]["start"] + keep[-1]["length"] - s0) < 1e-3:
                        keep[-1] = dict(keep[-1], length=T - keep[-1]["start"])
                    else:
                        begin = s0                    # nu există unul dinainte: reacția începe puțin mai devreme
            free_slots = keep
            used.add(id(cam))
            before = a - begin
            if before >= 0.4:
                r = reaction(d["pos"] - 5.0, before)
                if r is not None:
                    pieces.append((begin, before, r, None, "reacție (J-cut)"))
                else:
                    a = begin
            else:
                a = begin
            pieces.append((a, b - a, cam, cam.src_in_sec + (d["pos"] + (a - T) - cam.record_sec), "sincron"))
            if after - b >= 0.4:
                r = reaction(d["pos"] + L, after - b)
                if r is not None:
                    pieces.append((b, after - b, r, None, "reacție (L-cut)"))
                else:
                    pieces.append((b, after - b, cam, cam.src_in_sec + (d["pos"] + (b - T) - cam.record_sec), "sincron"))

        # restul planurilor: împrăștiate pe tot momentul, în ordinea filmării
        n = len(free_slots)
        cursor_t = -1.0
        for k, s in enumerate(free_slots):
            cands = [it for it in pool if id(it) not in used and capacity(it) >= s["length"] - 1e-6 and allowed(it)]
            later = [it for it in cands if it.record_sec >= cursor_t]
            cands = later or cands
            if not cands:
                continue                            # golul îl acoperă planurile vecine (close_gaps)
            width = max(1, int(math.ceil(len(cands) / float(n - k))))
            pick = max(cands[:width], key=score)
            take(pick)
            cursor_t = pick.record_sec
            pieces.append((s["start"], s["length"], pick, None, name))

    pieces = close_gaps(pieces, capacity, end if len(slots) == len(grid["cuts"]) else slots[-1]["start"] + slots[-1]["length"])

    # piesele → elemente de timeline
    items, cam_off = [], options.highlight_camera_sound_off
    voices = []
    for start, length, it, info, label in sorted(pieces, key=lambda p: p[0]):
        if label == "voce":
            voices.append(rt.PlacedClip(media=info["media"], kind="audio", track_key=mb.SPEECH_TRACK, record_sec=start,
                                        src_in_sec=info["start"], length_sec=length, moment="Speech", color="Green"))
            continue
        if label.startswith("sincron"):
            src = info
        else:
            off = rt._piece_offset(it, length, rng.uniform(0.0, max(0.0, it.length_sec - length)))
            src = it.src_in_sec + off
            if it.media.duration:
                src = max(0.0, min(src, it.media.duration - length))
        items.append(replace(it, record_sec=start, src_in_sec=src, length_sec=length, track_key="Video", track_index=1,
                             sync_info=label if label.startswith(("sincron", "reacție")) else f"din {it.moment or 'Drona'}"))
        if it.media.is_drone:
            continue
        delta = it.record_sec + (src - it.src_in_sec)           # aceeași bucată în planul de bază
        for au in base.items:
            if au.kind != "audio" or au.record_sec > delta + 1e-3 or au.record_sec + au.length_sec < delta + length - 1e-3:
                continue
            if au.media.file_type == "Audio" and au.track_key.startswith("Lavaliere"):
                continue                                        # lavalierele intră doar ca Speech
            if au.media.file_type != "Audio" and au.media.path != it.media.path:
                continue
            key, on = au.track_key, True
            if au.media.file_type == "Video":
                key, on = (mb.CAMERA_OFF, False) if cam_off else ("Camera · Video", True)
            items.append(replace(au, record_sec=start, src_in_sec=au.src_in_sec + (delta - au.record_sec),
                                 length_sec=length, track_key=key, enabled=on))
    plan.video_tracks = ["Video"]
    for w in windows:
        shots = sum(1 for p in pieces if p[4] != "voce" and w["start"] - 1e-6 <= p[0] < w["end"] - 1e-6)
        color = next((m.color for m in base.moments if m.name == w["name"]), "Green")
        plan.moments.append(rt.MomentSpan(w["name"], w["start"], w["end"] - w["start"], color))
        plan.notes.append(f"{w['name']}: {shots} planuri, {w['end'] - w['start']:.0f} s")
    n_sync = sum(1 for p in pieces if p[4] == "sincron")
    plan.notes.append(f"Toată ziua: {len(live)} momente, marcajul TOT nu se aplică; {n_props} detalii / decoruri "
                      f"({'cel mult %d pe moment' % PROPS_PER_MOMENT if limit else 'fără limită'}); {len(placed)} Speech-uri, {n_sync} planuri sincron.")
    if ignored:
        plan.notes.append(f"{ignored} clipuri sub {min_clip:g} s au fost ignorate.")
    for line in plan.notes:
        log(line)
    mb.finish_music(plan, items + voices, placed, end, options, analysis, music or options.highlight_music[0])
    covered = max((i.record_sec + i.length_sec for i in plan.items if i.kind == "video"), default=0.0)
    plan.music_covered = covered
    if covered < end - 0.5:
        plan.warnings.append(f"Muzica: clipurile nu ajung până la sfârșitul melodiei (filmul se oprește la "
                             f"{covered:.0f} s din {end:.0f} s); mai adaugă clipuri.")
    on_beat = sum(1 for c in slots if c["on_beat"])
    plan.notes.append(f"Muzica: {analysis['bpm']:.0f} BPM, {len(slots)} poziții pe grilă ({on_beat} pe beat).")
    log(plan.notes[-1])
    if options.highlight_course:
        moved = regie_curs.offset_music_cuts(plan, mb.MUSIC_TRACK)
        regie_curs.duck_ambient(plan, mb.MUSIC_TRACK)
        plan.notes.append(f"Regie curs — muzică: {moved} lipituri decalate după tăietura video.")
    return plan
