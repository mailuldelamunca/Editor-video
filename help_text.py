"""Textul ferestrei Help / Ajutor (română și engleză). HTML simplu, afișat într-un QTextBrowser."""

STYLE = """
<style>
 body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 13px; color: #18181B; }
 h1 { font-size: 20px; color: #1D4ED8; margin-bottom: 4px; }
 h2 { font-size: 16px; color: #1D4ED8; margin-top: 18px; border-bottom: 1px solid #DBEAFE; }
 h3 { font-size: 14px; margin-top: 12px; }
 code, pre { background: #F4F4F5; font-family: Consolas, monospace; }
 pre { padding: 8px; }
 .box { background: #FEF9C3; border: 1px solid #FDE68A; padding: 8px; }
 .warn { background: #FEE2E2; border: 1px solid #FCA5A5; padding: 8px; }
 td, th { padding: 4px 8px; vertical-align: top; border-bottom: 1px solid #E4E4E7; }
 th { background: #EFF6FF; text-align: left; }
</style>
"""

HELP_RO = STYLE + """
<h1>Organizare Media · Varianta 07 — Ghid complet</h1>
<p>Programul ia materialul unei nunți sau al unui botez (camere, lavaliere, recordere, dronă), îl împarte pe <b>momente</b>
și îl pregătește în <b>DaVinci Resolve Studio</b>: import, etichete pe momente, culori și timeline-uri sincronizate.
<b>Fișierele tale nu se copiază, nu se mută și nu se modifică.</b> Rămân pe disc exact unde sunt.</p>

<div class="box"><b>Pe scurt, în 6 pași:</b><br>
1. Alegi <b>Folderul sursă</b> (sus, „01 PROIECT”).<br>
2. În tab-ul <b>01 Program</b> pui momentele: numele și ora la care începe fiecare. <i>Aici corectezi momentele.</i><br>
3. Apeși <b>„🔍 1. Scanează și Aplică”</b>.<br>
4. Verifici tab-ul <b>02 Momente</b> (și 03 Fișiere pentru clipurile ⭐ WOW).<br>
5. Deschizi proiectul în DaVinci Resolve Studio.<br>
6. Apeși <b>„📥 2. Importă”</b> și/sau <b>„🎞 3. Timeline”</b>.</div>

<h2>1. Înainte să începi</h2>
<ul>
<li><b>DaVinci Resolve Studio</b> trebuie să fie pornit, cu proiectul în care vrei materialul deja deschis. Varianta gratuită nu permite controlul din alt program.</li>
<li>În Resolve: <i>Preferences › System › General › External scripting using</i> = <b>Local</b>.</li>
<li><b>Folderul sursă</b> este folderul cu tot materialul evenimentului. Exemplu bun:
<pre>D:\\Nunta Ana si Mihai\\
   C0553.MP4, C0554.MP4 ...          (camerele)
   Sunet\\Lavaliere\\01\\ ...           (lavaliera 1)
   Sunet\\Lavaliere\\02\\ ...           (lavaliera 2)
   Sunet\\ZOOM_H6essential_Recorder_Ambiental\\ ...
   Drona\\ ...                        (tot ce e în „Drona” = filmări cu drona)
   Momente.txt                       (opțional: lista momentelor)</pre></li>
<li>Folderele <i>Proxy</i>, <i>Cache</i> și alte copii mici ale camerelor sunt sărite automat.</li>
</ul>

<h2>2. Momentele — unde le pui și unde le corectezi</h2>
<p><b>Locul unic este tabelul din tab-ul „01 Program”.</b> Un rând = un moment:</p>
<table>
<tr><th>Coloană</th><th>Ce înseamnă</th></tr>
<tr><td>Nume Moment</td><td>Numele care apare în DaVinci Resolve (Smart Bin, timeline). Ex.: <code>01_Pregatiri_Mireasa</code>.</td></tr>
<tr><td>Ora Start</td><td>Ora la care <b>începe</b> momentul (ora:minut:secundă). Momentul ține până la ora rândului următor.
Ordinea rândurilor nu contează: programul le sortează după oră.</td></tr>
<tr><td>Reper Video / Lavaliere / DJ / Ambiental</td><td>Opțional. Numele unui fișier de la care începe momentul pe acel aparat,
folosit doar când fișierele nu au oră.</td></tr>
<tr><td>Culoare DaVinci</td><td>Culoarea clipurilor acestui moment în Resolve (Clip Color).</td></tr>
<tr><td>✖</td><td>Șterge rândul.</td></tr>
</table>

<h3>Cum completezi tabelul (alege una dintre metode)</h3>
<ol>
<li><b>🧭 Propune momente (recomandat)</b>: programul citește fișierele și împarte filmarea în momente acolo unde
<b>toate camerele au fost oprite</b> mai mult de 15 minute (pragul se poate schimba). Se deschide o fereastră cu fiecare moment:
ora, câte clipuri are și <b>3 cadre</b> (început, mijloc, sfârșit). Tu scrii numele uitându-te la cadre (îți sugerează nume tipice
când începi să scrii) sau apeși <b>🤖 Numește cu AI</b>. Debifezi „Folosește” la un bloc care nu e moment separat: se lipește de cel
dinainte. <b>✔ Pune în tabelul de momente</b> le scrie în tab-ul 01, cu ora de început pusă cu câteva minute înaintea primului clip.</li>
<li><b>💒 Nuntă / 👶 Botez</b>: pune o listă tipică de momente cu ore aproximative. <b>Trebuie să corectezi orele!</b>
Dacă ora e greșită, clipurile ajung în momentul greșit. Exemplu: mireasa s-a pregătit la 11:30 și mirele la 12:49,
dar lista tipică are „Mire 11:00, Mireasa 12:30”. Atunci schimbi orele sau numele între ele.</li>
<li><b>⚡ Preluare Automată din Fișiere</b>: programul caută pauzele în care toate camerele au fost oprite
(peste 15 minute) și face un moment din fiecare bucată, cu ora exactă de început. Numele sunt generice
(<code>01_Moment_11-30</code>), deci le redenumești tu.</li>
<li><b>📝 Din fișierul Momente</b>: citește fișierul text <code>Momente</code> din folderul sursă (vezi mai jos).</li>
<li><b>➕ Adaugă Rând</b> și scrii manual.</li>
</ol>

<h3>Corecturile se păstrează</h3>
<ul>
<li>Tabelul se <b>salvează singur</b>, la fiecare modificare, separat pentru fiecare folder sursă. Când redeschizi programul
sau alegi din nou același folder, tabelul revine exact cum l-ai lăsat. Sub butoane apare „✔ Salvat automat la …”.</li>
<li>Dacă schimbi <b>numele sau culoarea în tab-ul 02 Momente</b>, schimbarea se scrie și în tab-ul 01, deci nu se pierde la o nouă scanare.</li>
<li>Alegerile din tab-ul 02 (Sincronizat / Lipite, minim / maxim Best Moment) se păstrează după numele momentului.</li>
<li><b>💾 Salvează în fișierul Momente</b> scrie tabelul și în fișierul text <code>Momente.txt</code> din folderul sursă,
ca să ai lista lângă material (și pe alt calculator). Programul îți cere confirmarea înainte.</li>
<li>Dacă la scanare există un fișier <code>Momente</code>, programul te întreabă o singură dată dacă îl folosește.
„Anulează” păstrează tabelul tău. Te întreabă din nou doar dacă fișierul se schimbă.</li>
<li><b>Important:</b> după ce corectezi tabelul, apasă din nou <b>„1. Scanează și Aplică”</b>. Doar așa se reîmpart clipurile pe momente.</li>
</ul>

<h3>Fișierul text „Momente”</h3>
<p>Un fișier text numit <code>Momente</code> (sau <code>momente.txt</code>, <code>MOMENTE.TXT</code>; literele mari/mici nu contează),
pus în folderul sursă. Un moment pe linie, întâi ora, apoi numele:</p>
<pre>11:30 Pregatiri Mireasa
12:49 Pregatiri Mire
14:00 - Luatul miresei
16:10 Cununia religioasa
2026:11:27:18:15:00 - Sedinta foto     (an:lună:zi:oră:min:sec - nume)
19:30 Petrecere</pre>
<p>Liniile fără oră la început (titluri, „-----”) sunt ignorate. Numerotarea <code>01_</code>, <code>02_</code> se pune singură.</p>

<h3>🤖 Numește cu AI — ce trebuie să știi</h3>
<ul>
<li>Trimite la <b>Anthropic (Claude)</b>, prin internet, câte 2-3 cadre mici (480 px) din fiecare moment, plus orele. Pozele conțin
oamenii de la eveniment, deci folosește butonul doar dacă ești de acord cu asta (și clienții tăi). Nimic nu pleacă până nu apeși butonul.</li>
<li>Ai nevoie de o cheie API Anthropic (de pe <code>platform.claude.com</code>, cont separat de claude.ai) sau de comanda <code>ant auth login</code>
dată o dată pe calculator. Cheia se scrie în câmpul „Cheie API Anthropic”. „Ține minte cheia” o păstrează criptată, doar pentru utilizatorul
tău Windows; dacă o debifezi, cheia se șterge.</li>
<li>Costul e de câțiva cenți pe eveniment (o singură cerere cu toate cadrele).</li>
<li>AI-ul poate greși: verifică numele, mai ales Mire / Mireasă, înainte să le pui în tabel.</li>
<li>Fără cheie sau fără internet, fereastra funcționează la fel; doar scrii tu numele.</li>
</ul>

<h2>3. Scanează și Aplică (butonul 1)</h2>
<ul>
<li>Citește toate fișierele din folderul sursă: ora, durata, timecode-ul, aparatul și tipul (video, sunet, foto).</li>
<li>Împarte fișierele pe momentele din tabel, după ora la care au fost filmate.</li>
<li>Dacă există sunet extern, verifică din sunet ceasul recorderelor (poate dura un minut-două) și mută o înregistrare
în momentul ei real, chiar dacă ceasul aparatului era greșit.</li>
<li>La final se deschide tab-ul 02 Momente.</li>
</ul>

<h2>4. Verificarea: tab-urile 02 și 03</h2>
<h3>02 Momente</h3>
<ul>
<li><b>Nume</b> și <b>Culoare</b>: le poți schimba aici (dublu-click pe nume).</li>
<li><b>Interval / Surse / Dispozitive</b>: ce a intrat în fiecare moment (de la ce oră la ce oră, câte clipuri și sunete).
<b>Dacă un moment arată greșit, corectează ora lui în tab-ul 01 și scanează din nou.</b></li>
<li><b>Best Moment minim / maxim (s)</b>: cât de scurte / lungi pot fi bucățile luate din acest moment în timeline-ul Best Moment.</li>
<li><b>Timeline separat</b>: nimic bifat = momentul nu primește timeline propriu.
<b>Sincronizat</b> = clipurile la ora lor reală, camerele una peste alta, sunetele întregi.
<b>Lipite</b> = clipurile unul după altul, fără pauze, fiecare sunet tăiat cât clipul de deasupra.
Click din nou pe bifa aleasă ca s-o scoți.</li>
</ul>
<h3>03 Fișiere</h3>
<p>Lista tuturor fișierelor. Bifezi <b>⭐ WOW</b> la clipurile speciale: devin verzi în Resolve și apar și în
Smart Bin-ul „00 MOMENTE WOW”, împreună cu sunetele lor. Marker-ele puse din camera FX6 sunt bifate automat.</p>

<h2>5. Setările timeline-ului (panourile 02, 03, 04)</h2>
<table>
<tr><th>Setare</th><th>Ce face</th></tr>
<tr><td>Nume timeline</td><td>Numele timeline-ului mare. Folosește un nume nou: timeline-urile existente nu sunt atinse niciodată.</td></tr>
<tr><td>Sincronizare</td><td><b>TC + Waveform (recomandat)</b>: timecode-ul ca reper și sunetul pentru diferențele dintre aparate.
<b>Timecode</b>: doar TC (când toate aparatele au fost sincronizate). <b>Waveform</b>: doar după sunet. <b>Metadate</b>: doar după ora din fișier. Dacă la câteva clipuri ale unei camere timecode-ul sare față de restul (TC schimbat o vreme), acele clipuri se așază după ora filmării; găsești un avertisment în raport. Start TC-ul din Resolve nu se schimbă.</td></tr>
<tr><td>Sursă audio de bază</td><td>Ce sunet e folosit cu prioritate ca reper (lavaliere, DJ, ambiental).</td></tr>
<tr><td>Pauză între grupuri și Drona</td><td>Spațiul gol dintre eveniment, sunetele fără video, clipurile fără sunet și dronă.</td></tr>
<tr><td>Sunetul camerelor pe piste separate</td><td>Fiecare cameră are pista ei audio.</td></tr>
<tr><td>Canal audio cameră</td><td>Canalul din fișierul camerei pus pe stânga și dreapta.</td></tr>
<tr><td>Ignoră canalul cu timecode (LTC)</td><td>Canalul cu „țiuitul” de timecode nu ajunge în sunet.</td></tr>
<tr><td>Aliniere fină audio</td><td>Corectează deriva ceasurilor recorderelor (±0,2 s).</td></tr>
<tr><td>Clip complet / Durată maximă segment</td><td>Pune clipurile întregi sau doar câte o bucată din fiecare.</td></tr>
<tr><td>Momentul Drona la sfârșit</td><td>Clipurile din folderul „Drona” la finalul timeline-ului mare, lipite.</td></tr>
<tr><td>Sunet întreg (căsuțe pe surse)</td><td>Bifat: înregistrarea rămâne netăiată. Debifat: rămâne doar sub clipurile video.</td></tr>
<tr><td>Scoate golurile dintre filmări</td><td>Nebifat (implicit): clipurile stau la ora lor reală, cu pauzele dintre ele. Bifat: pauzele în care nu filmează nicio cameră se scot. Cu o cameră, clipurile se lipesc în ordinea filmării; cu mai multe, ce se filmează deodată rămâne sincronizat, una sub alta. Sunetele separate se taie cât clipurile, se aliniază cu ele și se leagă de ele (căsuțele „Sunet întreg” nu se mai folosesc).</td></tr>
<tr><td>03 Highlight-uri</td><td>Timeline scurt cu bucăți din fiecare moment. Alegi durata totală și lungimea maximă a unei bucăți.</td></tr>
<tr><td>04 Best Moment</td><td>Selecție mai lungă, concentrată pe momente. Limitele din tab-ul 02 se respectă.</td></tr>
</table>

<h2>6. În DaVinci Resolve (butoanele 2 și 3)</h2>
<ul>
<li><b>📥 2. Importă</b>: pune clipurile și sunetele în Media Pool, cu <i>Keywords</i> (numele momentului) și culori. Nu face timeline-uri.</li>
<li><b>🎞 3. Timeline</b>: face importul, dacă nu l-ai făcut, apoi timeline-urile: cel mare, cele pe momente (Sincronizat / Lipite), Highlights și Best Moment.</li>
<li><b>Media Pool:</b> clipurile stau în rădăcină. Singurul folder creat este <code>Timelines</code>, cu toate timeline-urile.</li>
<li><b>Momentele:</b> în Media Pool, panoul <i>Smart Bins › Keywords</i>, câte unul pe moment, plus „00 MOMENTE WOW”. Resolve le face singur.
Dacă panoul e mic, trage-i marginea de sus.</li>
<li><b>Pe timeline:</b> fiecare clip video e legat (Link) de sunetul lui. La „Lipite”, Highlights și Best Moment și bucățile de sunet extern
de sub clip sunt legate de el. Clipurile au culoarea momentului. Timeline-ul nu are markere.</li>
<li><b>⛔ Anulează</b> oprește operația în curs. Ce s-a importat rămâne. Un timeline neterminat rămâne cu numele <code>…_ANULAT</code>.</li>
</ul>

<h2>7. Probleme frecvente</h2>
<table>
<tr><th>Problema</th><th>Ce faci</th></tr>
<tr><td>Momentele nu se rețin</td><td>Din versiunea 7.0.2 se salvează singure pentru fiecare folder sursă. Verifică să fie același folder sursă
(exact aceeași cale). Pentru siguranță apasă și „💾 Salvează în fișierul Momente”.</td></tr>
<tr><td>Clipurile sunt în momentul greșit (ex. Mire / Mireasa inversate)</td><td>Orele din tab-ul 01 nu se potrivesc cu ce s-a filmat.
Folosește „🧭 Propune momente” ca să vezi orele reale și cadrele fiecărui bloc, pune numele potrivite și apasă din nou butonul 1.</td></tr>
<tr><td>„Nu mă pot conecta la DaVinci Resolve”</td><td>Pornește Resolve Studio, deschide un proiect și setează <i>External scripting</i> = Local.</td></tr>
<tr><td>Nu văd Smart Bins</td><td>Media Pool › panoul Smart Bins (stânga jos) › Keywords.</td></tr>
<tr><td>Media Offline</td><td>Nu muta și nu redenumi fișierele după import și nu schimba Start TC-ul clipurilor folosite deja în timeline-uri.</td></tr>
<tr><td>Vreau o nouă variantă de timeline</td><td>Schimbă numele timeline-ului și apasă din nou butonul 3. Cele vechi rămân neatinse.</td></tr>
</table>

<h2>8. Unde salvează programul</h2>
<ul>
<li>Programul de momente: <code>%APPDATA%\\OrganizareMedia\\Varianta07\\program_momente.json</code></li>
<li>Cheia API (dacă ai bifat „Ține minte”), criptată: <code>%APPDATA%\\OrganizareMedia\\Varianta07\\cheie_anthropic.bin</code></li>
<li>Cadrele scoase pentru „Propune momente”: <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta07\\cadre</code> (le poți șterge oricând)</li>
<li>Planurile timeline-urilor (pentru verificare): <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta07\\planuri</code></li>
<li>În folderul tău media se scrie doar <code>Momente.txt</code>, și numai când apeși „💾 Salvează în fișierul Momente”.</li>
</ul>
<p>Tasta <b>F1</b> deschide oricând acest ghid.</p>
"""

HELP_EN = STYLE + """
<h1>Media Organizer · Version 07 — Complete Guide</h1>
<p>The program takes the footage of a wedding or a christening (cameras, lavalier mics, recorders, drone), splits it into
<b>moments</b> and prepares it in <b>DaVinci Resolve Studio</b>: import, moment labels, colors and synchronized timelines.
<b>Your files are never copied, moved or changed.</b> They stay on disk exactly where they are.</p>

<div class="box"><b>In short, 6 steps:</b><br>
1. Choose the <b>Source folder</b> (top, “01 PROIECT”).<br>
2. In tab <b>01 Program</b> enter the moments: the name and the time each one starts. <i>This is where you correct moments.</i><br>
3. Click <b>“🔍 1. Scanează și Aplică”</b> (Scan and Apply).<br>
4. Check tab <b>02 Momente</b> (Moments) and tab 03 Fișiere (Files) for ⭐ WOW clips.<br>
5. Open your project in DaVinci Resolve Studio.<br>
6. Click <b>“📥 2. Importă”</b> (Import) and/or <b>“🎞 3. Timeline”</b>.</div>

<h2>1. Before you start</h2>
<ul>
<li><b>DaVinci Resolve Studio</b> must be running, with the target project already open. The free edition cannot be controlled by another program.</li>
<li>In Resolve: <i>Preferences › System › General › External scripting using</i> = <b>Local</b>.</li>
<li>The <b>Source folder</b> holds all the footage of the event. A good example:
<pre>D:\\Wedding Ana and Mihai\\
   C0553.MP4, C0554.MP4 ...          (cameras)
   Sunet\\Lavaliere\\01\\ ...           (lavalier 1)
   Sunet\\Lavaliere\\02\\ ...           (lavalier 2)
   Sunet\\ZOOM_H6essential_Recorder_Ambiental\\ ...
   Drona\\ ...                        (everything in “Drona” = drone footage)
   Momente.txt                       (optional: the list of moments)</pre></li>
<li><i>Proxy</i>, <i>Cache</i> and other small camera copies are skipped automatically.</li>
</ul>

<h2>2. Moments — where you enter and correct them</h2>
<p><b>The one place is the table in tab “01 Program”.</b> One row = one moment:</p>
<table>
<tr><th>Column</th><th>Meaning</th></tr>
<tr><td>Nume Moment (Moment name)</td><td>The name shown in DaVinci Resolve (Smart Bin, timeline). E.g. <code>01_Bride_Getting_Ready</code>.</td></tr>
<tr><td>Ora Start (Start time)</td><td>The time the moment <b>starts</b> (hour:minute:second). It lasts until the next row's time.
Row order does not matter: rows are sorted by time.</td></tr>
<tr><td>Reper Video / Lavaliere / DJ / Ambiental (Cues)</td><td>Optional. The name of a file where the moment starts on that device,
used only when the files have no time.</td></tr>
<tr><td>Culoare DaVinci (Color)</td><td>The Clip Color of this moment's clips in Resolve.</td></tr>
<tr><td>✖</td><td>Deletes the row.</td></tr>
</table>

<h3>How to fill the table (pick one method)</h3>
<ol>
<li><b>🧭 Propune momente — Suggest moments (recommended)</b>: the program reads the files and splits the footage into moments wherever
<b>all cameras were off</b> for more than 15 minutes (adjustable). A window opens with each moment: its time, number of clips and
<b>3 frames</b> (start, middle, end). Type a name while looking at the frames (typical names are suggested as you type) or click
<b>🤖 Numește cu AI (Name with AI)</b>. Untick “Folosește” (Use) on a block that is not a separate moment: it joins the one before.
<b>✔ Pune în tabelul de momente (Put in the table)</b> writes them to tab 01, with the start time a few minutes before the first clip.</li>
<li><b>💒 Nuntă (Wedding) / 👶 Botez (Christening)</b>: loads a typical list of moments with approximate times. <b>You must correct the times!</b>
A wrong time puts clips in the wrong moment. Example: the bride got ready at 11:30 and the groom at 12:49,
but the typical list says “Groom 11:00, Bride 12:30”. Then swap the times or the names.</li>
<li><b>⚡ Preluare Automată din Fișiere (Auto from files)</b>: finds the breaks when all cameras were off
(longer than 15 minutes) and makes one moment from each block, with its exact start time. Names are generic
(<code>01_Moment_11-30</code>), so rename them.</li>
<li><b>📝 Din fișierul Momente (From the Momente file)</b>: reads the text file <code>Momente</code> in the source folder (see below).</li>
<li><b>➕ Adaugă Rând (Add row)</b> and type it yourself.</li>
</ol>

<h3>Your corrections are kept</h3>
<ul>
<li>The table <b>saves itself</b> on every change, separately for each source folder. When you reopen the program
or pick the same folder again, the table comes back exactly as you left it. Below the buttons you see “✔ Salvat automat la …” (auto-saved at …).</li>
<li>If you change a <b>name or color in tab 02 Momente</b>, the change is written to tab 01 too, so a new scan does not lose it.</li>
<li>Tab 02 choices (Sincronizat / Lipite, Best Moment min / max) are kept by moment name.</li>
<li><b>💾 Salvează în fișierul Momente (Save to Momente file)</b> also writes the table to <code>Momente.txt</code> in the source folder,
so the list travels with the footage (and to another computer). The program asks you to confirm first.</li>
<li>If a <code>Momente</code> file exists when you scan, the program asks once whether to use it.
“Anulează” (Cancel) keeps your table. It asks again only if the file changes.</li>
<li><b>Important:</b> after correcting the table, click <b>“1. Scanează și Aplică”</b> again. Only then are the clips re-assigned to moments.</li>
</ul>

<h3>The “Momente” text file</h3>
<p>A text file named <code>Momente</code> (or <code>momente.txt</code>, <code>MOMENTE.TXT</code>; case does not matter)
in the source folder. One moment per line, time first, then the name:</p>
<pre>11:30 Bride getting ready
12:49 Groom getting ready
14:00 - Picking up the bride
16:10 Church ceremony
2026:11:27:18:15:00 - Photo session     (year:month:day:hour:min:sec - name)
19:30 Party</pre>
<p>Lines that do not start with a time (titles, “-----”) are ignored. The <code>01_</code>, <code>02_</code> numbering is added automatically.</p>

<h3>🤖 Name with AI — what you should know</h3>
<ul>
<li>It sends to <b>Anthropic (Claude)</b>, over the internet, 2-3 small frames (480 px) from each moment, plus the times. The pictures show
the people at the event, so use the button only if you (and your clients) agree. Nothing is sent until you click it.</li>
<li>You need an Anthropic API key (from <code>platform.claude.com</code>, an account separate from claude.ai) or the command
<code>ant auth login</code> run once on the computer. Paste the key into “Cheie API Anthropic”. “Ține minte cheia” (Remember the key)
stores it encrypted, for your Windows user only; unticking it deletes the key.</li>
<li>The cost is a few cents per event (one request with all frames).</li>
<li>AI can be wrong: check the names, especially groom / bride, before putting them in the table.</li>
<li>Without a key or internet the window works the same; you just type the names yourself.</li>
</ul>

<h2>3. Scan and Apply (button 1)</h2>
<ul>
<li>Reads every file in the source folder: time, duration, timecode, device and type (video, sound, photo).</li>
<li>Assigns files to the moments in the table, by the time they were recorded.</li>
<li>If there is external sound, it checks the recorders' clocks from the audio (may take a minute or two) and moves a recording
to its real moment even if the device clock was wrong.</li>
<li>Then tab 02 Momente opens.</li>
</ul>

<h2>4. Checking: tabs 02 and 03</h2>
<h3>02 Momente (Moments)</h3>
<ul>
<li><b>Name</b> and <b>Color</b>: you can change them here (double-click the name).</li>
<li><b>Interval / Sources / Devices</b>: what went into each moment (from when to when, how many clips and sounds).
<b>If a moment looks wrong, fix its time in tab 01 and scan again.</b></li>
<li><b>Best Moment min / max (s)</b>: how short / long the pieces taken from this moment can be in the Best Moment timeline.</li>
<li><b>Timeline separat (Separate timeline)</b>: nothing ticked = no own timeline.
<b>Sincronizat (Synced)</b> = clips at their real time, cameras stacked, whole sounds.
<b>Lipite (Butted)</b> = clips one after another, no gaps, each sound cut to the clip above it.
Click the ticked choice again to clear it.</li>
</ul>
<h3>03 Fișiere (Files)</h3>
<p>All files. Tick <b>⭐ WOW</b> on special clips: they turn green in Resolve and also appear in the
“00 MOMENTE WOW” Smart Bin with their sounds. FX6 camera markers are ticked automatically.</p>

<h2>5. Timeline settings (panels 02, 03, 04)</h2>
<table>
<tr><th>Setting</th><th>What it does</th></tr>
<tr><td>Nume timeline (Timeline name)</td><td>Name of the main timeline. Use a new name: existing timelines are never touched.</td></tr>
<tr><td>Sincronizare (Sync)</td><td><b>TC + Waveform (recommended)</b>: timecode as reference and audio for the offsets between devices.
<b>Timecode</b>: TC only (when all devices were jam-synced). <b>Waveform</b>: audio only. <b>Metadate</b>: file time only. If a few clips of one camera have a timecode that jumps away from the rest (TC changed for a while), those clips are placed by their recording time; the report shows a warning. The Start TC in Resolve is not changed.</td></tr>
<tr><td>Sursă audio de bază (Base audio)</td><td>Which sound is preferred as reference (lavalier, DJ, ambient).</td></tr>
<tr><td>Pauză între grupuri și Drona (Gap)</td><td>Empty space between the event, sounds without video, clips without sound and the drone.</td></tr>
<tr><td>Sunetul camerelor pe piste separate</td><td>Each camera gets its own audio track.</td></tr>
<tr><td>Canal audio cameră (Camera channel)</td><td>The camera file channel placed on left and right.</td></tr>
<tr><td>Ignoră canalul cu timecode (LTC)</td><td>The timecode “beep” channel is kept out of the sound.</td></tr>
<tr><td>Aliniere fină audio (Fine alignment)</td><td>Corrects recorder clock drift (±0.2 s).</td></tr>
<tr><td>Clip complet / Durată maximă segment</td><td>Whole clips, or only one piece of each.</td></tr>
<tr><td>Momentul Drona la sfârșit (Drone at end)</td><td>Clips from the “Drona” folder at the end of the main timeline, butted.</td></tr>
<tr><td>Sunet întreg (Whole sound, per source)</td><td>Ticked: the recording stays uncut. Unticked: only under the video clips.</td></tr>
<tr><td>Scoate golurile dintre filmări (Remove the gaps between recordings)</td><td>Unticked (default): clips sit at their real time, with the pauses between them. Ticked: the pauses when no camera recorded are removed. With one camera the clips are butted in recording order; with several, what was filmed at the same time stays synced, stacked. Separate sounds are cut to the clips, aligned with them and linked to them (the “Whole sound” boxes are then not used).</td></tr>
<tr><td>03 Highlight-uri</td><td>Short timeline with pieces of every moment. Choose total length and max piece length.</td></tr>
<tr><td>04 Best Moment</td><td>Longer selection, focused on moments. Tab 02 limits are respected.</td></tr>
</table>

<h2>6. In DaVinci Resolve (buttons 2 and 3)</h2>
<ul>
<li><b>📥 2. Importă (Import)</b>: puts clips and sounds in the Media Pool, with <i>Keywords</i> (the moment name) and colors. No timelines.</li>
<li><b>🎞 3. Timeline</b>: imports if not done yet, then builds the timelines: the main one, per-moment ones (Synced / Butted), Highlights and Best Moment.</li>
<li><b>Media Pool:</b> clips sit in the root. The only folder created is <code>Timelines</code>, with all timelines.</li>
<li><b>Moments:</b> in the Media Pool, the <i>Smart Bins › Keywords</i> panel, one per moment plus “00 MOMENTE WOW”. Resolve creates them itself.
If the panel is small, drag its top edge.</li>
<li><b>On the timeline:</b> every video clip is linked to its own sound. In Butted, Highlights and Best Moment the external sound pieces
under a clip are linked to it as well. Clips carry the moment color. The timeline has no markers.</li>
<li><b>⛔ Anulează (Cancel)</b> stops the running operation. What was imported stays. An unfinished timeline keeps the name <code>…_ANULAT</code>.</li>
</ul>

<h2>7. Common problems</h2>
<table>
<tr><th>Problem</th><th>What to do</th></tr>
<tr><td>Moments are not kept</td><td>Since version 7.0.2 they save themselves for each source folder. Make sure it is the same source folder
(exactly the same path). To be safe, also click “💾 Salvează în fișierul Momente”.</td></tr>
<tr><td>Clips are in the wrong moment (e.g. groom / bride swapped)</td><td>The times in tab 01 do not match what was filmed.
Use “🧭 Propune momente” to see the real times and frames of each block, set the right names, and click button 1 again.</td></tr>
<tr><td>“Cannot connect to DaVinci Resolve”</td><td>Start Resolve Studio, open a project and set <i>External scripting</i> = Local.</td></tr>
<tr><td>I can't see Smart Bins</td><td>Media Pool › Smart Bins panel (bottom left) › Keywords.</td></tr>
<tr><td>Media Offline</td><td>Do not move or rename files after import, and do not change the Start TC of clips already used in timelines.</td></tr>
<tr><td>I want a new timeline version</td><td>Change the timeline name and click button 3 again. Old ones stay untouched.</td></tr>
</table>

<h2>8. Where the program saves</h2>
<ul>
<li>Moment program: <code>%APPDATA%\\OrganizareMedia\\Varianta07\\program_momente.json</code></li>
<li>API key (if “Remember” is ticked), encrypted: <code>%APPDATA%\\OrganizareMedia\\Varianta07\\cheie_anthropic.bin</code></li>
<li>Frames taken for “Suggest moments”: <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta07\\cadre</code> (safe to delete anytime)</li>
<li>Timeline plans (for checking): <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta07\\planuri</code></li>
<li>The only thing written to your media folder is <code>Momente.txt</code>, and only when you click “💾 Salvează în fișierul Momente”.</li>
</ul>
<p>Press <b>F1</b> anytime to open this guide.</p>
"""
