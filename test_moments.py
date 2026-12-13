"""Teste pentru fișierul „Momente” (parser + căutare) și pentru anulare."""
import os, tempfile
from media_organizer import (parse_moments_text, find_moments_file, OperationCancelled,
                             MediaScanner)

SAMPLE = """Nunta - Catalin & Adriana - 2026:11:27
--------------------------------
2026:11:27:20:11:13 - Pregatiri Mireasa
2026:11:27:20:11:27 - Pregatiri Mire
2026:11:27:20:11:34 - Sedinta Foto
2026:11:27:20:11:49 - Biserica
2026:11:27:20:11:53 - Parc
2026:11:27:20:11:56 - Restaurant
2026:11:27:20:12:00 - Restaurant Tort
"""

def test_parse():
    e, b = parse_moments_text(SAMPLE)
    assert len(e) == 7 and not b
    assert (e[0].name, e[0].time_str, e[0].date_str) == ("Pregatiri Mireasa", "20:11:13", "2026-11-27")
    assert e[-1].time_str == "20:12:00" and e[-1].folder_name == "Restaurant_Tort"
    e2, b2 = parse_moments_text("13:13 Pregatiri\n13.45 - Biserica\n14-30 Tort\nMomente\n----\n25:00 Gresit\n09:05:07 Dans mirilor\n")
    assert [x.name for x in e2] == ["Dans mirilor", "Pregatiri", "Biserica", "Tort"] and b2 == ["25:00 Gresit"]
    print("parse OK")

def test_find():
    d = tempfile.mkdtemp()
    assert find_moments_file(d) is None
    for name in ("mOMENTE.TXT.txt", "MOMENTE", "momente.txt", "Momente_nunta.txt"):
        for n in os.listdir(d):
            os.remove(os.path.join(d, n))
        open(os.path.join(d, name), "w").write("x")
        assert find_moments_file(d).name == name, name
    print("find OK")

def test_cancel_scan():
    d = tempfile.mkdtemp()
    open(os.path.join(d, "a.wav"), "wb").write(b"x")
    try:
        MediaScanner().scan_directory(d, cancelled=lambda: True)
        raise AssertionError("trebuia să se anuleze")
    except OperationCancelled:
        print("cancel scan OK")

def test_cancel_exec():
    # v7: butonul 2 importă în Resolve; anulat înainte de conectare nu atinge nimic (nici nu caută Resolve)
    from resolve_timeline import tag_in_resolve, TimelineCancelled
    try:
        tag_in_resolve([], cancelled=lambda: True, resolve=object())
        raise AssertionError("trebuia să se anuleze")
    except TimelineCancelled:
        print("cancel import OK")

if __name__ == "__main__":
    test_parse(); test_find(); test_cancel_scan(); test_cancel_exec()
    print("ALL OK")
