"""Scrie HELP.md (română + engleză) din help_text.py, ca ghidul din aplicație să existe și pe GitHub.
Rulează: python export_help.py  (după orice schimbare în help_text.py)."""
import html
import os
import re

from help_text import HELP_RO, HELP_EN


def to_markdown(src: str) -> str:
    s = re.sub(r"<style>.*?</style>", "", src, flags=re.S)
    pres = []

    def keep_pre(m):
        pres.append(html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip("\n"))
        return f"\n\n@@PRE{len(pres) - 1}@@\n\n"
    s = re.sub(r"<pre>(.*?)</pre>", keep_pre, s, flags=re.S)
    s = re.sub(r"\s*\n\s*", " ", s)                       # HTML: rândurile noi nu contează

    def table(m):
        rows = re.findall(r"<tr>(.*?)</tr>", m.group(1), flags=re.S)
        out = []
        for i, r in enumerate(rows):
            cells = [c.strip() for c in re.findall(r"<t[hd]>(.*?)</t[hd]>", r, flags=re.S)]
            out.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
            if i == 0:
                out.append("|" + "---|" * len(cells))
        return "\n\n" + "\n".join(out) + "\n\n"
    s = re.sub(r"<table>(.*?)</table>", table, s, flags=re.S)
    s = re.sub(r"<h1>(.*?)</h1>", r"\n\n# \1\n\n", s)
    s = re.sub(r"<h2>(.*?)</h2>", r"\n\n## \1\n\n", s)
    s = re.sub(r"<h3>(.*?)</h3>", r"\n\n### \1\n\n", s)
    s = re.sub(r'<div class="(?:box|warn)">(.*?)</div>', lambda m: "\n\n> " + m.group(1).replace("<br>", "\n> ") + "\n\n", s, flags=re.S)

    def ol(m):
        items = re.findall(r"<li>(.*?)</li>", m.group(1), flags=re.S)
        return "\n\n" + "\n".join(f"{i + 1}. {t.strip()}" for i, t in enumerate(items)) + "\n\n"
    s = re.sub(r"<ol>(.*?)</ol>", ol, s, flags=re.S)
    s = re.sub(r"<ul>(.*?)</ul>", lambda m: "\n\n" + "\n".join(
        "- " + t.strip() for t in re.findall(r"<li>(.*?)</li>", m.group(1), flags=re.S)) + "\n\n", s, flags=re.S)
    s = re.sub(r"<p>(.*?)</p>", r"\n\n\1\n\n", s, flags=re.S)
    s = s.replace("<br>", "  \n")
    s = re.sub(r"</?b>", "**", s)
    s = re.sub(r"</?i>", "*", s)
    s = re.sub(r"</?code>", "`", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    for i, p in enumerate(pres):
        s = s.replace(f"@@PRE{i}@@", "\n\n```\n" + p + "\n```\n\n")
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip() + "\n"


def main():
    text = ("<!-- Generat din help_text.py cu export_help.py; nu edita de mână. -->\n\n"
            "[Română](#organizare-media--varianta-07--ghid-complet) · [English](#media-organizer--version-07--complete-guide)\n\n"
            + to_markdown(HELP_RO) + "\n---\n\n" + to_markdown(HELP_EN))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "HELP.md")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("scris", out)


if __name__ == "__main__":
    main()
