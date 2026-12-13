"""
Test offline pentru butonul „Anulează” în timpul construirii timeline-ului în DaVinci Resolve.
Folosește un Resolve SIMULAT (obiecte false cu aceleași metode din API), deci nu are nevoie de Resolve pornit.
Rulare:  python test_resolve_cancel.py
"""
import os, tempfile
from datetime import datetime, timedelta
from media_organizer import MomentCluster
from resolve_timeline import TimelineOptions, build_plan, build_in_resolve, TimelineCancelled, SYNC_METADATA
from test_timeline_plan import mk


# ---------------------------------------------------------------- Resolve simulat
class FakeClip:                      # element din Media Pool
    def __init__(self, path, fps):
        self.path, self.fps = path, fps
    def GetClipProperty(self, key):
        return {"File Path": self.path, "FPS": str(self.fps), "Frames": "100000"}.get(key, "")
    def SetAudioMapping(self, m):
        return True
    def GetAudioMapping(self):
        return "{}"
    def SetMetadata(self, key, value):
        self.__dict__.setdefault("meta", {})[key] = value
        return True
    def GetMetadata(self, key=None):
        meta = self.__dict__.get("meta", {})
        return meta.get(key, "") if key else dict(meta)
    def SetClipColor(self, c):
        self.color = c
        return True


class FakeTimelineItem:
    def __init__(self, info):
        self.info = info
    def GetStart(self):
        return self.info["recordFrame"]
    def GetDuration(self):
        return self.info["endFrame"] - self.info["startFrame"] + 1
    def SetClipColor(self, c):
        return True
    def SetSourceAudioChannelMapping(self, m):
        return True


class FakeTimeline:
    def __init__(self, project, name):
        self.project, self.name, self.items, self.markers, self.links = project, name, [], 0, []
        self.tracks = {"video": 1, "audio": 1}
    def GetName(self):
        return self.name
    def SetName(self, new):
        if any(t.name == new for t in self.project.timelines):
            return False             # Resolve refuză un nume care există deja
        self.name = new
        return True
    def GetTrackCount(self, kind):
        return self.tracks[kind]
    def AddTrack(self, kind, *a):
        self.tracks[kind] += 1
        return True
    def SetTrackName(self, *a):
        return True
    def GetStartFrame(self):
        return 0
    def DeleteClips(self, items, ripple):
        for i in items:
            if i in self.items:
                self.items.remove(i)
        return True
    def AddMarker(self, *a):
        self.markers += 1
        return True
    def SetClipsLinked(self, items, linked):
        self.links.append((list(items), linked))
        return True


class FakeFolder:
    def __init__(self, name):
        self.name, self.clips, self.subs = name, [], []
    def GetName(self):
        return self.name
    def GetClipList(self):
        return list(self.clips)
    def GetSubFolderList(self):
        return list(self.subs)


class FakePool:
    def __init__(self, project):
        self.project, self.root = project, FakeFolder("Master")
        self.current = self.root
        self.append_calls = 0
        self.on_append = lambda n: None      # apelat după fiecare lot plasat (aici „apasă” testul Anulează)
    def GetRootFolder(self):
        return self.root
    def GetCurrentFolder(self):
        return self.current
    def SetCurrentFolder(self, f):
        self.current = f
        return True
    def AddSubFolder(self, parent, name):
        f = FakeFolder(name); parent.subs.append(f); return f
    def MoveClips(self, clips, folder):
        return True
    def ImportMedia(self, paths):
        out = []
        for p in paths:
            p = p["FilePath"] if isinstance(p, dict) else p
            c = FakeClip(p, 25.0)
            self.current.clips.append(c); out.append(c)
        return out
    def CreateEmptyTimeline(self, name):
        if any(t.name == name for t in self.project.timelines):
            return None
        t = FakeTimeline(self.project, name)
        t.folder = self.current            # Resolve pune timeline-ul nou în binul curent
        self.project.timelines.append(t)
        return t
    def AppendToTimeline(self, infos):
        tl = self.project.current_tl
        res = [FakeTimelineItem(dict(i)) for i in infos]
        tl.items.extend(res)
        self.append_calls += 1
        self.on_append(self.append_calls)
        return res


class FakeProject:
    def __init__(self):
        self.timelines = []
        self.current_tl = None
        self.pool = FakePool(self)
    def GetMediaPool(self):
        return self.pool
    def GetSetting(self, k):
        return "25"
    def GetName(self):
        return "Proiect test"
    def SetCurrentTimeline(self, t):
        self.current_tl = t
        return True


class FakeResolve:
    def __init__(self):
        self.project = FakeProject()
    def GetProjectManager(self):
        res = self
        class PM:
            def GetCurrentProject(self_inner):
                return res.project
        return PM()


# ---------------------------------------------------------------- plan sintetic: 100 clipuri video + 1 lavalieră
def make_plan():
    d = tempfile.mkdtemp()
    def touch(n):
        p = os.path.join(d, n); open(p, "wb").write(b"x"); return p
    t0 = datetime(2026, 5, 1, 12, 0, 0)
    vids = [mk(touch(f"C{k:04d}.mp4"), "Video", 10, t0 + timedelta(seconds=12 * k), dev="Sony_FX6", role="Cam_A")
            for k in range(100)]
    lav = mk(touch("LAV.wav"), "Audio", 1300, t0, "Lavaliere", "Deity")
    cl = MomentCluster(index=1, name="01_Test", start_time=vids[0].start_time, end_time=vids[-1].end_time,
                       color="Blue", files=vids + [lav])
    return build_plan([cl], TimelineOptions(sync_mode=SYNC_METADATA))


def run_case(plan, cancel_after_batches, existing=("SyncronV19",), name="SyncronV20"):
    r = FakeResolve()
    for n in existing:                        # timeline-uri existente, care NU trebuie atinse
        r.project.timelines.append(FakeTimeline(r.project, n))
    before = [(t.name, len(t.items)) for t in r.project.timelines]
    flag = {"stop": cancel_after_batches == 0}
    if cancel_after_batches:
        r.project.pool.on_append = lambda n: flag.__setitem__("stop", flag["stop"] or n >= cancel_after_batches)
    logs = []
    try:
        rep = build_in_resolve(plan, TimelineOptions(name=name), log=logs.append, resolve=r,
                               cancelled=lambda: flag["stop"])
        return r, before, rep, None, logs
    except TimelineCancelled as e:
        return r, before, None, e, logs


def main():
    plan = make_plan()
    n_items = len(plan.items)
    ok = True

    # 1. anulat înainte de orice: nu se creează nimic în Resolve
    r, before, rep, e, _ = run_case(plan, 0)
    ok &= e is not None and e.timeline_name is None and e.placed == 0
    ok &= [(t.name, len(t.items)) for t in r.project.timelines] == before and r.project.pool.append_calls == 0
    print("1. anulare inainte de start:", "OK" if ok else "ESUAT")

    # 2. anulat după 2 loturi: plasarea se oprește, timeline-ul nou rămâne ca _ANULAT, cel vechi neatins
    r, before, rep, e, logs = run_case(plan, 2)
    names = [t.name for t in r.project.timelines]
    c2 = (e is not None and e.timeline_name == "SyncronV20_ANULAT" and e.placed == 80 and e.total == n_items
          and r.project.pool.append_calls == 2 and names == ["SyncronV19", "SyncronV20_ANULAT"]
          and len(r.project.timelines[0].items) == 0 and r.project.timelines[1].markers == 0
          and any("SyncronV20_ANULAT" in m for m in logs))
    ok &= c2
    print(f"2. anulare dupa 2 loturi ({e.placed if e else '?'} din {n_items} clipuri):", "OK" if c2 else "ESUAT", names)

    # 3. numele _ANULAT există deja (o anulare mai veche): se adaugă ora, nu se suprascrie nimic
    r, before, rep, e, _ = run_case(plan, 1, existing=("SyncronV19", "SyncronV20_ANULAT"))
    names = [t.name for t in r.project.timelines]
    c3 = (e is not None and e.timeline_name.startswith("SyncronV20_ANULAT_") and names[:2] == ["SyncronV19", "SyncronV20_ANULAT"]
          and len(names) == 3)
    ok &= c3
    print("3. nume _ANULAT deja folosit:", "OK" if c3 else "ESUAT", names)

    # 4. fără anulare: timeline complet, cu numele cerut
    r, before, rep, e, _ = run_case(plan, None)
    c4 = (e is None and rep["clips_placed"] == n_items and rep["timeline"] == "SyncronV20"
          and [t.name for t in r.project.timelines] == ["SyncronV19", "SyncronV20"] and r.project.timelines[1].markers == 0)   # v7: fără markere pe timeline
    ok &= c4
    print("4. fara anulare:", "OK" if c4 else "ESUAT", f"{rep['clips_placed'] if rep else '?'} / {n_items}")

    # 5. GUI (doar dacă PyQt6 e disponibil): TimelineThread se oprește și nu mai pornește highlights / best moment
    try:
        import app_gui
    except ImportError:
        print("5. GUI: sarit (PyQt6 nu e instalat in acest Python)")
    else:
        calls = []
        def fake_build(p, o, log=lambda m: None, resolve=None, cancelled=lambda: False, pool_items=None):
            calls.append(o.name)
            if o.name == "SyncronV20":
                th.cancel()                   # utilizatorul apasă Anulează în timpul primului timeline
                raise TimelineCancelled(timeline_name="SyncronV20_ANULAT", placed=80, total=n_items)
            return {"timeline": o.name}
        app_gui.build_in_resolve = fake_build
        app_gui.tag_in_resolve = lambda *a, **k: {"pool_items": {}, "warnings": []}
        th = app_gui.TimelineThread([], TimelineOptions(name="SyncronV20", make_highlights=True, make_best_moment=True))
        app_gui.build_plan = lambda *a, **k: plan
        got = {}
        th.cancelled.connect(lambda m: got.__setitem__("cancel", m))
        th.finished.connect(lambda r: got.__setitem__("done", r))
        th.run()                               # rulat direct, în același fir
        c5 = calls == ["SyncronV20"] and "done" not in got and "SyncronV20_ANULAT" in got.get("cancel", "")
        ok &= c5
        print("5. GUI TimelineThread:", "OK" if c5 else "ESUAT", calls, "|", got.get("cancel", "").replace("\n", " / "))

    print("TEST ANULARE RESOLVE:", "OK" if ok else "ESUAT")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
