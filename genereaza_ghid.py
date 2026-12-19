# -*- coding: utf-8 -*-
"""Manualul PDF de utilizare (română), pe panourile 01-05.
Rulează: python genereaza_ghid.py  (cere PyQt6). Scrie PDF-ul în folderul proiectului și în dist\\."""
import os
import shutil
import sys

from PyQt6.QtCore import QMarginsF
from PyQt6.QtGui import QFont, QGuiApplication, QPageLayout, QPageSize, QPdfWriter, QTextDocument

VERSIUNE = "8.9.0"
NUME = f"Ghid_Utilizare_OrganizareMedia_v{VERSIUNE}.pdf"

STIL = """
h1 { font-size: 22pt; color: #1D4ED8; }
h2 { font-size: 15pt; color: #1D4ED8; margin-top: 16px; }
h3 { font-size: 12pt; color: #111827; margin-top: 10px; }
p, li, td, th { font-size: 10.5pt; }
li { margin-bottom: 3px; }
th { background-color: #DBEAFE; }
.nota { background-color: #FEF3C7; }
.nou { page-break-before: always; }
"""


def tabel(cap, randuri):
    head = "".join(f"<th align='left'>{c}</th>" for c in cap)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in randuri)
    return f"<table width='100%' border='1' cellspacing='0' cellpadding='4'><tr>{head}</tr>{body}</table>"


def nota(text):
    return f"<table width='100%' cellpadding='6'><tr><td class='nota'>{text}</td></tr></table>"


HTML = f"""
<h1>Organizare Media · Ghid de utilizare</h1>
<p>Versiunea {VERSIUNE} (Varianta 08) · pentru nunți și botezuri · DaVinci Resolve Studio</p>
<p>Programul ia materialul filmat (camere, lavaliere, recordere, dronă), îl împarte pe <b>momente</b> ale zilei și face
în DaVinci Resolve timeline-uri sincronizate, un Highlights pe muzică, un Best Moment și un Film Principal.</p>
{nota("<b>Fișierele tale nu se copiază, nu se mută și nu se modifică.</b> Timeline-urile existente din Resolve nu sunt "
      "atinse: programul face de fiecare dată unele noi.")}

<h2>Înainte de prima folosire</h2>
<ul>
<li><b>DaVinci Resolve Studio</b> pornit, cu un proiect deschis (versiunea gratuită nu permite controlul din alt program).</li>
<li>În Resolve: <i>Preferences › System › General › External scripting using = Local</i>.</li>
<li>Tot materialul evenimentului într-un singur <b>folder sursă</b> (camere, subfolderul <i>Sunet</i>, subfolderul <i>Drona</i>).</li>
<li>Pentru funcțiile cu AI local: programul gratuit <b>Ollama</b> pornit. Imaginile nu pleacă de pe calculator.</li>
<li>Pentru Film Principal și antrenare: <b>Python 3.13</b> instalat, cu faster-whisper și OpenCV.</li>
</ul>

<h2>Drumul scurt, în 6 pași</h2>
<ol>
<li>Alegi folderul sursă (panoul 01).</li>
<li>Pui momentele zilei în tab-ul <b>01 Program</b> (nume și ora de început).</li>
<li>Apeși <b>„1. Scanează și Aplică”</b>.</li>
<li>Verifici tab-urile <b>02 Momente</b> și <b>03 Fișiere</b>.</li>
<li>Bifezi în panourile 02-04 ce timeline-uri vrei.</li>
<li>Apeși <b>„3. Timeline în DaVinci Resolve”</b> (face și importul). Butonul 2 doar importă, fără timeline.</li>
</ol>
<p><b>„⛔ Anulează”</b> oprește operația în curs. Tasta <b>F1</b> deschide ajutorul din program.</p>

<h2 class="nou">Panoul 01 · Proiect și momente</h2>
<p>Cu <b>„Răsfoiește…”</b> alegi folderul sursă. Momentele se trec în tab-ul <b>01 Program</b>: un rând = un moment,
care ține până la ora rândului următor. Tabelul se salvează singur, separat pentru fiecare folder.</p>
{tabel(["Buton", "Ce face"], [
    ["🧭 Propune momente (recomandat)", "Găsește pauzele de filmare și arată cadre din fiecare bucată; tu scrii numele și bifezi unde începe un moment."],
    ["⚡ Preluare Automată din Fișiere", "Face câte un moment din fiecare bucată filmată; le redenumești."],
    ["📝 Din fișierul Momente", "Citește lista din <i>Momente.txt</i>."],
    ["💒 Nuntă / 👶 Botez", "Pune o listă tipică. <b>Corectează orele!</b>"],
    ["➕ Adaugă Rând", "Scrii manual."],
    ["💾 Salvează în fișierul Momente", "Scrie lista lângă material."],
])}
<p>După orice corectură apasă din nou <b>„1. Scanează și Aplică”</b>.</p>
<h3>Tab-urile 02 Momente și 03 Fișiere</h3>
<ul>
<li><b>02 Momente:</b> nume, culoare, timeline separat (Sincronizat sau Lipite), limitele pentru Best Moment și <b>TOT</b>
(momentul intră întreg în Highlights fără muzică și în Best Moment).</li>
<li><b>03 Fișiere:</b> stele pentru clipuri. ⭐ intră cu prioritate, ⭐⭐ la început, ⭐⭐⭐ la final.</li>
<li><b>AI local:</b> „🤖 Recomandă stele”, apoi „📥 Pune propunerile în tabel”; corectezi și poți apăsa „🧠 Învață din corecțiile mele”.</li>
<li><b>Scenariul tău:</b> 🔵 Început, 🟡 Cuprins, 🔴 Final (în Resolve: culorile Blue, Yellow, Pink). Au prioritate peste stelele AI.</li>
</ul>

<h2 class="nou">Panoul 02 · Timeline-ul mare (sincronizat)</h2>
<p>Toată ziua pe un singur timeline, cu camerele și sunetele aliniate. Debifează <b>„Creează și acest timeline”</b> dacă vrei
doar Highlights / Best Moment.</p>
{tabel(["Setare", "Explicație"], [
    ["Nume timeline", "Folosește un nume nou pentru o variantă nouă."],
    ["Sincronizare", "Recomandat: TC + Waveform (timecode, corectat după sunet)."],
    ["Sursă audio de bază", "Reperul de sunet: lavaliere, DJ sau ambiental."],
    ["Sunetul camerelor pe piste separate", "Fiecare cameră are pista ei."],
    ["Canal audio cameră / Ignoră LTC", "Ce canal se aude; canalul cu timecode („țiuit”) se scoate."],
    ["Clip complet / Durată maximă segment", "Clipurile întregi sau doar câte o bucată."],
    ["Sunet întreg", "Ce înregistrări rămân netăiate."],
    ["Scoate golurile dintre filmări", "Lipește clipurile în ordinea filmării."],
    ["Momentul Drona la sfârșit", "Filmările cu drona, la finalul timeline-ului."],
])}

<h2 class="nou">Panoul 03 · Highlights (pe muzică)</h2>
<p>Un film scurt al întregii zile. Fără melodie, se alege din fiecare moment după durata cerută. Cu melodie, tăieturile cad pe beat.</p>
<h3>Cum faci un Highlights pe muzică</h3>
<ol>
<li>Bifează „Creează și acest timeline” și dă-i un nume.</li>
<li>Apasă <b>„🎵 Muzica (max 4) …”</b> și pune melodiile în ordinea dorită. „Durata = melodia” face filmul cât ele; altfel fiecare primește o parte egală din durata cerută și se încheie pe început de măsură.</li>
<li>Opțional: <b>„Aplică rețeta de secvențe Highlights”</b> (debifată) ia cota momentelor din filmele de referință.</li>
<li>Apasă <b>„🎤 Speech-uri …”</b> și bifează frazele (discursuri, jurăminte). Frazele apar după ce ai generat o dată Filmul Principal (atunci se face transcrierea).</li>
<li>Apasă <b>„3. Timeline în DaVinci Resolve”</b>.</li>
</ol>
<h3>Imaginea</h3>
<ul>
<li>Melodia se împarte pe <b>toate momentele</b> zilei (TOT nu se aplică aici).</li>
<li><b>Maxim 3 detalii/decoruri pe moment:</b> decorurile nu se repetă ca să umple timpul; secundele rămase trec la momentele cu oameni și acțiune.</li>
<li><b>Stil montaj:</b> „Standard” sau „Profil antrenat” (ritmul învățat din filmele tale).</li>
<li><b>Lip-sync:</b> dacă în momentul discursului filma o cameră, imaginea apare sincron cu vocea.</li>
<li><b>J-Cut:</b> vocea începe înainte să apară vorbitorul, peste un cadru de reacție. <b>L-Cut:</b> vocea continuă peste un cadru de reacție.</li>
<li><b>Un singur track video:</b> toate bucățile pe V1.</li>
</ul>
<h3>Sunetul</h3>
{tabel(["Regulă", "Ce se întâmplă"], [
    ["Muzica sub vorbe", "Coboară la −24 dB (poți schimba valoarea), cu trecere lină de 20 de cadre."],
    ["Speech-uri apropiate", "Dacă între ele sunt mai puțin de 3 secunde, muzica rămâne jos: fără „pompaj”."],
    ["Egalizare Speech-uri", "Fiecare e adus la același nivel (ținta −20 LUFS pe canal, circa −17 în mixul stereo), cu cel mult +20 dB."],
    ["Sonor doar Muzica și Vorbe", "Restul pistelor (camere, recordere) rămân în timeline, dar pe Mute."],
    ["Final", "Dacă filmul e mai scurt decât melodia, muzica are fade-out de 2 secunde."],
])}
{nota("<b>De verificat după generare:</b> raportul spune pentru fiecare Speech dacă a filmat o cameră. Un Speech foarte "
      "încet poate rămâne mai slab decât celelalte: îi ridici volumul de mână. Dacă vrei sunetul unei camere, scoți Mute de pe pistă "
      "și activezi clipul.")}

<h2 class="nou">Panoul 04 · Best Moment</h2>
<p>O selecție mai lungă decât Highlights, concentrată pe momentele bune. Alegi numele, durata și lungimea maximă a unei
bucăți; limitele fiecărui moment vin din tab-ul 02. Cu <b>„🎵 Cu muzica de la Highlights”</b> se montează pe aceeași melodie,
cu aceleași reguli de sunet. Aici momentele marcate TOT intră întregi.</p>

<h2>Panoul 05 · Film Principal (25-30 de minute)</h2>
<p>Film construit din vorbire. <b>„🎬 Generează Film Principal (30 min)”</b> face un timeline nou.</p>
<ol>
<li>Transcrie în română lavalierele și DJ-ul, pe placa video. A doua oară folosește transcrierea ținută minte.</li>
<li>Biserica primește minutele alese, din momentele slujbei (ortodoxă / greco-catolică sau catolică). „✏ Cuvintele slujbei” adaugă fraze de recunoscut.</li>
<li>Celelalte momente primesc fiecare o parte: discursurile, apoi un montaj.</li>
<li>Momentele fără vorbire le montează <b>regia vizuală</b>: AI-ul local se uită la cadre și le așază larg → mediu → detaliu,
fără cadre asemănătoare la rând, cu racord pe mișcare.</li>
<li>Clipurile bune care n-au intrat stau pe V2 / V3, dezactivate: le schimbi cu un click.</li>
<li>Slow-Mo se pune doar pe clipuri filmate la 50p sau mai mult; sunetul lor stă dezactivat.</li>
</ol>
<p>Dacă materialul bun nu ajunge pentru 25 de minute, filmul iese mai scurt și raportul o spune.</p>
<h3>Ordine, reacții și muzică (8.8.0)</h3>
<ul>
<li><b>Restaurant și Petrecere</b> rămân în ordinea filmării; după un anunț din transcriere (dansul nașilor / miresei, tort,
buchet) nimic nu e mutat înaintea lui.</li>
<li><b>Biserica:</b> reacțiile vin din ±20 s, apoi cel mult ±60 s în aceeași parte a slujbei; altfel imaginea rămâne pe vorbitor.</li>
<li><b>„🎶 Muzică pe momente …”:</b> folderul cu muzica ta licențiată; la Pregătiri, First Look și Ședința foto alegi o melodie
sau „automat din folder, fără repetiții”. Pune cel puțin câte o melodie pentru fiecare moment.</li>
<li><b>„Aplică rețeta de secvențe Long Film”</b> (debifată): cât primește fiecare moment, tiparul larg / mediu / detaliu și
alternanța Mireasă ↔ Mire din filmele de referință. Lasă-o debifată dacă nunta nu e filmată în stilul lor.</li>
</ul>

<h3>Stil Regie Curs (8.9.0)</h3>
<p>Bifa <b>„Stil Regie Curs”</b> din Film Principal și Highlights este <b>debifată implicit</b>; debifată, montajul nu se schimbă.</p>
<ul>
<li><b>Început și final:</b> hook de 15–30 s din cele mai puternice cadre; la sfârșit un crescendo de 45–90 s.</li>
<li><b>Valuri:</b> după peste 90 s de vorbire urmează un bloc de imagini (nu în biserică).</li>
<li><b>B-roll pe V2:</b> reacții peste tăieturile din discursuri; la jurăminte, amintiri din pregătiri și ședința foto, tot mai rare;
la primul dans, cadre de dimineață.</li>
<li><b>Muzica:</b> lipiturile cad la 16 cadre după tăietura video; scurtare intro + refren 1 → ultimul refren; ambianța la −17 dB.</li>
<li><b>Anti-horă:</b> fără muzică din afară peste hore. Detectarea se face după descrierea cadrului și cuvinte, deci verifică petrecerea.</li>
<li><b>Highlights</b> (cu muzică): doar hook, final, scurtarea melodiei, decalajul și anti-hora.</li>
<li>După generare, dacă apare un număr mare la „Tranziții nepuse”, generează încă o dată.</li>
</ul>

<h2>Antrenarea din filme de referință (tab-ul 05 🎓 Antrenare)</h2>
<p>Programul învață ritmul, ordinea și tăieturile din filme montate de tine. Nu învață culoarea imaginii.</p>
<ol>
<li>Alegi tipul (Film Principal sau Highlights) și apeși <b>„➕ Adaugă film”</b> (filmul randat).</li>
<li><b>„🔍 Analizează”</b> (prima dată durează).</li>
<li><b>„✏ Verifică planurile”</b>: corectezi momentul, subiectul, mărimea; apoi „✔ Gata, am verificat”.</li>
<li><b>„🎓 Învață”</b> face profilul de stil, pe care îl alegi în panoul 03 (sau 05).</li>
</ol>

<h2 class="nou">Probleme frecvente</h2>
{tabel(["Problema", "Ce faci"], [
    ["Nu mă pot conecta la DaVinci Resolve", "Pornește Resolve Studio, deschide un proiect, External scripting = Local."],
    ["Clipuri în momentul greșit", "Corectează orele în tab-ul 01 și scanează din nou."],
    ["Lipsesc momentele în Resolve", "Media Pool › Smart Bins › Keywords."],
    ["Media Offline", "Nu muta și nu redenumi fișierele după import."],
    ["Nu apar Speech-uri de ales", "Generează întâi Filmul Principal (face transcrierea)."],
    ["AI-ul local nu răspunde", "Pornește Ollama și reîncearcă."],
    ["Gol sau clip mai scurt în timeline", "Citește raportul: spune ce clipuri nu au ieșit la lungime; trage capătul clipului."],
    ["Vreau altă variantă", "Schimbă numele timeline-ului și apasă din nou butonul 3."],
])}
"""


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, NUME)
    w = QPdfWriter(out)
    w.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    w.setPageMargins(QMarginsF(8, 8, 8, 8), QPageLayout.Unit.Millimeter)
    w.setTitle(f"Organizare Media {VERSIUNE} - Ghid de utilizare")
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Segoe UI", 10))
    doc.setDefaultStyleSheet(STIL)
    doc.setHtml(HTML)
    doc.print(w)
    del w
    dist = os.path.join(here, "dist")
    os.makedirs(dist, exist_ok=True)
    shutil.copy2(out, os.path.join(dist, NUME))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
