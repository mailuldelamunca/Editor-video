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
<h1>Organizare Media · Varianta 08 — Ghid complet</h1>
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
<b>toate camerele au fost oprite</b> mai mult de 15 minute (pragul se poate coborî până la 1 minut). Se deschide o fereastră cu fiecare moment:
ora, câte clipuri are și <b>7 cadre</b> răspândite pe tot momentul, fiecare cu <b>ora lui</b> (🕒) dedesubt. <b>Un moment n-a fost simțit</b> (nu a fost pauză între ele)? Dă click pe cadrul unde începe și alege <b>✂ Începe un moment nou de la acest clip</b>; „⟲ Anulează împărțirile mele” le scoate. Dublu-click pe un cadru îl mărește. Tu scrii numele uitându-te la cadre (îți sugerează nume tipice
când începi să scrii) sau apeși <b>🤖 Numește cu AI</b>. Rândurile vin <b>debifate</b>: bifezi „Folosește” la rândurile unde <b>începe un moment</b> (<b>☑ Selectează tot</b> le bifează pe toate). Un rând nebifat se lipește de momentul bifat dinaintea lui; primul rând e oricum începutul zilei. <b>Bifele și numele rămân</b> când schimbi pauza și apeși „Recalculează” (ex. alegi la 1 min, treci la 15 min: rândurile bifate rămân momente separate). <b>✔ Pune în tabelul de momente</b> le scrie în tab-ul 01, cu ora de început pusă cu câteva minute înaintea primului clip.</li>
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
<li>Trimite la <b>Anthropic (Claude)</b>, prin internet, câte 3 cadre mici (480 px) din fiecare moment (început, mijloc, sfârșit), plus orele. Pozele conțin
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
<li><b>TOT (v7.7)</b>: momentul intră <b>întreg</b> în Highlights și Best Moment, <b>la locul lui</b> în ordinea zilei:
toate clipurile netăiate, de la cap la coadă, cu sunetul camerei și cu lavalierele / DJ-ul / ambientalul de sub ele (legate de clipuri),
ca să-l scurtezi tu. Camerele care filmează deodată rămân sincronizate, una sub alta; pauzele în care nu filmează nicio cameră se scot.
Momentul TOT nu dă și nu primește clipuri de la alte momente. Îl bifezi aici sau în „🧭 Propune momente” (căsuța TOT de pe rând);
se vede în ambele locuri și se ține minte pe folder.</li>
</ul>
<p><b>Durata totală cu momente TOT:</b> fiecare moment TOT <b>se socotește 10 s</b> (deși intră întreg), iar restul duratei cerute se
împarte între celelalte momente. Exemplu: Highlights de 3 min cu 2 momente TOT → celelalte momente primesc 160 s; timeline-ul real iese
mai lung cu cât au în plus momentele TOT. Dacă durata cerută e <b>sub dublul</b> sumei lor (de ex. 8 momente TOT = 80 s, deci sub 160 s),
programul te anunță într-o fereastră cu <b>Continuă / Anulează</b> și scrie avertismentul și în raport.</p>
<p><b>⚠ Atenție — stele într-un moment TOT:</b> un clip cu <b>⭐⭐</b> sau <b>⭐⭐⭐</b> respectă regula stelelor și atunci când e într-un
moment TOT: <b>pleacă din moment</b> și se pune la începutul (⭐⭐) sau la sfârșitul (⭐⭐⭐) timeline-ului, ca bucată în jurul cadrului marcat.
Pune ⭐⭐ / ⭐⭐⭐ doar dacă vrei să începi / termini cu acel clip. Un clip cu <b>⭐</b> rămâne întreg, la locul lui, în momentul TOT.</p>
<h3>03 Fișiere</h3>
<p>Lista tuturor fișierelor. Alegi <b>⭐ / ⭐⭐ / ⭐⭐⭐</b> la clipurile speciale: devin verzi în Resolve și apar și în
Smart Bin-ul „00 MOMENTE WOW”, împreună cu sunetele lor. Marker-ele puse din camera FX6 sunt bifate automat (⭐).</p><p><b>Stele (v7.6)</b>, aceleași în tab-ul 03 și în „🧭 Propune momente” (☆ în colțul fiecărui cadru; click: ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆). Orice stea = <b>WOW</b> (ca Shot Mark-ul FX6). În <b>Highlights</b> și <b>Best Moment</b>:</p><ul><li><b>⭐</b> = clipul intră <b>cu prioritate</b> (când ai ales o durată totală și nu încap toate, cele cu ⭐ intră primele);</li><li><b>⭐⭐</b> = clipul intră sigur, <b>la începutul</b> timeline-ului, înainte de primul moment;</li><li><b>⭐⭐⭐</b> = clipul intră sigur, <b>la sfârșitul</b> timeline-ului, după ultimul moment.</li></ul><p>Bucata din clip se ia <b>în jurul cadrului pe care ai pus steaua</b> (în „Propune momente”). Stelele se țin minte pe folder și revin după o scanare nouă. Timeline-ul mare și cele pe moment nu se schimbă.</p>

<h3>🤖 Stele recomandate de AI local (Varianta 08)</h3>
<p>În tab-ul 03, rândul <b>🤖 AI local</b>. Un model de imagine care rulează pe <b>placa ta video</b>, prin programul gratuit
<b>Ollama</b> (<code>http://localhost:11434</code>). <b>Nicio imagine nu pleacă pe internet și nu plătești nimic.</b></p>
<ol>
<li>Pornește Ollama (iconița din bara de jos). Modelul implicit e <code>qwen2.5vl:7b</code> (mai selectiv); în lista <b>Model</b>
poți alege <code>qwen3-vl:4b-instruct</code> (mai generos cu stelele). Modelul primește instrucțiunile și categoriile în engleză;
raportul le arată în română. Un model lipsă se descarcă cu
<code>ollama pull nume-model</code>.</li>
<li>Apeși <b>„🔍 1. Scanează și Aplică”</b>, apoi <b>„🤖 Recomandă stele”</b>. Din fiecare clip video se scot 1-3 cadre
(clipurile scurte: unul, la mijloc). Modelul propune:
<b>⭐⭐</b> început (cadre spectaculoase de introducere: dronă, locație, detalii de la pregătiri),
<b>⭐⭐⭐</b> final (artificii, dans, sărut, petrecere), <b>⭐</b> WOW (emoție reală: lacrimi, zâmbete, verighete).
Clipurile din folderul <i>Drona</i> sunt analizate și ele. <b>Stelele finale le alege programul, după 5 reguli</b>:
(1) cel mult 60 de clipuri cu stele pe nuntă și 8 pe moment, cele cu scorul cel mai mare; (2) același subiect filmat în 90 s =
un singur clip cu stea, cel mai bun; (3) un cadru descris „neclar / blur / mișcat” pierde 3 puncte și nu primește stele;
(4) ⭐⭐ cel mult 6, doar detalii / locație / dronă din pregătiri sau din Drona; ⭐⭐⭐ cel mult 6, doar artificii / dans / petrecere /
sărut din a doua parte a zilei; ⭐ restul, întâi emoție / zâmbete / verighete. Raportul spune și de ce un clip n-a primit stele. Cu
<b>„Doar clipurile fără stele”</b> bifat, clipurile pe care ai pus deja stele nu se analizează. „⛔ Anulează” oprește oricând
și păstrează ce s-a analizat.</li>
<li>La final vezi <b>raportul</b> (și în <code>raport_stele.txt</code>). Stelele <b>nu se pun singure</b>: apeși
<b>„📥 Pune propunerile în tabel”</b> (stelele puse deja de tine nu se schimbă).</li>
<li>Corectezi în coloana <b>⭐ WOW</b>: pui „—” la propunerile proaste și stele pe clipurile care îți plac.</li>
<li>Apeși <b>„🧠 Învață din corecțiile mele”</b>. Programul compară ce a propus AI-ul cu stelele tale și scrie regulile tale
de stil în <code>profil_gusturi.json</code> (ce păstrezi, ce respingi, ce nivel de stele folosești pe fiecare fel de cadru,
plus câteva reguli scrise de model din exemplele tale). La nunțile următoare modelul primește automat aceste reguli.
Modelul nu se „antrenează”: primește regulile ca text, deci le urmează doar aproximativ.</li>
</ol>

<h3>🎬 Scenariul tău: Început / Cuprins / Final (Varianta 08)</h3>
<p>Tu ai ultimul cuvânt peste stelele AI. În tab-ul 03, ultima coloană <b>🎬 Scenariu (peste AI)</b>, sau direct în
DaVinci Resolve, cu <b>Clip Color</b> pe clip:</p>
<ul>
<li><b>🔵 Început</b> = <b>Blue</b> în Resolve: clipul intră sigur <b>primul</b> în Highlights și Best Moment (în ordinea zilei),
înaintea clipurilor ⭐⭐;</li>
<li><b>🟡 Cuprins</b> = <b>Yellow</b>: clipul intră sigur în corpul filmului, <b>la locul lui din zi</b> (în momentul lui), oricât de
scurtă e durata cerută;</li>
<li><b>🔴 Final</b> = <b>Pink</b> (Resolve nu are roșu): clipul intră sigur <b>ultimul</b>, după clipurile ⭐⭐⭐, și închide filmul.</li>
</ul>
<p>Dacă ai ales clipuri de Început, clipurile ⭐⭐ ale AI-ului nu mai sunt obligatorii: completează doar timpul rămas (la fel
⭐⭐⭐ față de Final). AI-ul umple restul duratei. Bucata din clip se ia ca la celelalte (cât cere „Max. segment”).</p>
<p><b>Culorile din Resolve:</b> butonul <b>„🎨 Citește culorile din Resolve”</b> citește din Media Pool culorile puse de tine
(nu schimbă nimic în Resolve; aici Resolve are ultimul cuvânt). Butoanele 2 și 3 le citesc și singure, înainte să pună
culorile momentelor, și nu le acoperă. Excepție: un clip la care ai ales în tab-ul 03 rămâne cum l-ai ales acolo.
Ca să nu se încurce, culorile automate ale momentelor nu mai folosesc Blue, Yellow și Pink; dacă tu dai unui moment una dintre
ele, primești un avertisment. Alegerile se țin minte pe folder.</p>
<p><b>Drona în Highlights / Best Moment (Varianta 08):</b> clipurile din <i>Drona</i> cu stele intră acum și aici:
⭐ / ⭐⭐ la început, ⭐⭐⭐ la final; cu 🔵 / 🟡 la început, cu 🔴 la final. Fără sunetul altor surse. Dronele fără stele rămân
doar în timeline-ul mare.</p>

<h3>🎬 Film Principal (25–30 min) din vorbire (Varianta 08)</h3>
<p>Panoul <b>05</b>. Butonul <b>„🎬 Generează Film Principal (30 min)”</b> creează un timeline NOU (implicit
<code>02_Film_Principal_30min</code>; cele existente nu se ating):</p>
<ol>
<li>Transcrie în română <b>lavalierele și DJ-ul</b> (ambientalul nu) cu <b>Whisper</b> (faster-whisper, model <code>large-v3</code>)
pe <b>placa video</b>. Rulează separat, prin <b>Python 3.13</b> instalat pe PC (nu e în EXE). Nimic nu pleacă de pe PC; transcrierea
se ține minte, deci a doua oară merge repede.</li>
<li>Păstrează <b>obligatoriu</b> momentele cheie fără vorbire, recunoscute după nume (dans, vals, tort, artificii, buchet,
jartieră) și clipurile <b>🟡 Cuprins, întregi</b>, netăiate.</li>
<li><b>Biserica</b> (momentul cu „biserică / cununie / slujbă / ceremonie” în nume) primește <b>7 minute</b> (căsuța
„Biserica”), din <b>momentele principale ale slujbei</b>, găsite în transcriere după cuvintele preotului. Alegerea
<b>„Cununie”</b>: <i>Automat</i> (ghicește din transcriere), <i>Ortodoxă / Greco-Catolică</i> (verighetele, consimțământul,
încununarea, Apostolul, Evanghelia, paharul, Dansul lui Isaia, ridicarea cununiilor, „Casă de piatră”, ieșirea) sau
<i>Catolică</i> (intenția, jurămintele, „Ce Dumnezeu a unit”, verighetele, binecuvântarea, finalul, ieșirea). Cele obligatorii
intră sigur; raportul arată fiecare moment cu ✔ găsit / ✘ negăsit. Un moment negăsit îl poți pune de mână cu 🟡 Cuprins.</li>
<li>Butonul <b>„✏ Cuvintele slujbei”</b> deschide <code>ritualuri_cununie.json</code> (în <code>%APPDATA%\\OrganizareMedia\\Varianta08</code>):
frazele după care se recunoaște fiecare moment. Adaugi fraze noi (fără diacritice) și programul le învață; căutarea iartă
greșelile mici ale lui Whisper.</li>
<li><b>Fiecare celălalt moment primește o parte</b> din restul duratei, după cât s-a filmat în el: întâi vorbirea lui
(toasturi, discursuri), apoi un <b>montaj</b> de bucăți de ~5 s, întâi din clipurile cu stele, apoi răspândite pe tot momentul.
Cel mult o treime din ce s-a filmat; dacă filmul ar ieși sub 27 de minute, până la jumătate. Niciun moment nu dispare.</li>
<li>Pune totul pe V1, cu <b>camerele alternând</b> (Cam A / Cam B…) la capăt de frază, planuri de 4–10 s; sunetul extern merge
continuu dedesubt. Cu <b>o singură cameră</b> nu are ce alterna: raportul spune asta. Folosește sincronizarea din panoul 02.</li>
</ol>
<p>La final: raportul și transcrierea în <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\planuri\\Film_Principal_transcriere.txt</code>
(doar local). Ai nevoie de Python 3.13 cu <code>faster-whisper</code>, <code>nvidia-cublas-cu12</code> și <code>nvidia-cudnn-cu12</code>.</p>

<h3>🎬 Regia Filmului Principal (v8.1.0)</h3>
<p>Dacă Python 3.13 are <b>OpenCV</b> (<code>py -3.13 -m pip install opencv-python-headless</code>; nu e în EXE), programul
analizează mișcarea din clipuri pe placa video (prima dată câteva minute, apoi din cache) și:</p>
<ul>
<li><b>Scoate dublele</b> de la Pregătiri: clipuri la rând cu aceeași compoziție → rămâne cel cu stele, apoi cel cu scorul AI
cel mai mare, apoi ultimul. Raportul le arată.</li>
<li><b>Slow-Mo</b>: clipurile filmate la <b>50p</b> (→ 50%) sau <b>100p</b> (→ 25%), fără vorbire, din momentele calme
(Pregătiri, Detalii, Props, Locație) sau cu categoria AI „detalii / locație”. Sunetul lor merge pe pista
<b>„Slow-Mo · sunet (dezactivat)”</b>, cu fiecare bucată dezactivată (pista rămâne activă): o activezi doar unde vrei.</li>
<li>Bucățile de montaj <b>încep și se termină în mișcare</b>, nu pe cadre statice; în momentele calme niciun cadru sub
<b>3,5 s</b>.</li>
<li>La <b>mai multe camere</b>, tăietura dintre camere se mută pe <b>vârful de mișcare</b> din ±1,5 s (o mână ridicată, o
întoarcere, un pas); dacă nu se mișcă nimic, rămâne la capăt de frază.</li>
<li>Dacă un clip se termină cu o <b>panoramare rapidă</b>, următorul începe de preferință cu o mișcare în <b>aceeași
direcție</b>, legate printr-un <b>Cross Dissolve de 5 cadre</b>.</li>
<li><b>Crossfade audio de 8 cadre</b> la fiecare tăietură de pe pistele de ambient / DJ.</li>
</ul>
<p>Fără OpenCV, filmul se face la fel ca înainte (bucățile din mijlocul clipurilor), dar Slow-Mo și crossfade-urile rămân.</p>

<h3>🎬 Regia vizuală (v8.2.0)</h3>
<p>În momentele fără vorbire (<b>Pregătiri</b> mireasă / mire, <b>First Look</b>, <b>ședința foto</b>, iar <b>Întâmpinarea</b> și
<b>Restaurantul</b> doar dacă nu au discursuri), AI-ul <b>local</b> (Ollama, gratuit, nimic pe internet) se uită la 2 cadre din
fiecare clip: ce se vede (rochie, machiaj, mire…), cât de larg e cadrul, cum se mișcă camera. Descrierile rămân doar pe PC.
Apoi programul montează scena ca un montator:</p>
<ul>
<li><b>Pregătirile pe grupuri</b>: 1 Locația / atmosfera → 2 Machiaj și coafură → 3 Detalii → 4 Îmbrăcatul rochiei → 5 Look-ul
final (la mire: locația → detalii → îmbrăcat → look). <b>Restaurantul</b>: locul → detaliile decorului → mirii și invitații.
First Look, ședința foto și Întâmpinarea merg <b>în ordinea filmării</b> (sunt o poveste).</li>
<li>În fiecare subiect: <b>larg → mediu → detaliu</b>.</li>
<li><b>Niciodată două cadre la rând</b> cu același subiect și aceeași mărime, sau din același unghi (fără jump cut-uri).</li>
<li><b>Detaliile statice</b> (rochie, pantofi, verighete, parfum…): cel mult <b>4 pe moment</b>, un cadru pe mărime.</li>
<li><b>Racord pe acțiune</b>: unde se poate, un cadru iese pe vârful gestului și următorul intră pe același gest.</li>
<li>Capetele în care camera pornește / se oprește sunt tăiate; un cadru ține cel mult <b>6 s</b>.</li>
<li><b>Slow-Mo</b>: cel mult <b>15</b> în tot filmul, doar clipurile 50p+ din First Look / ședința foto / dans, niciodată două
la rând și nu la începutul unei scene; viteza = 25 / fps (50p → 50%).</li>
<li>Clipurile bune care n-au intrat stau pe <b>V2 / V3 dezactivate</b>, în zona scenei: le schimbi cu un click.</li>
<li>Fără <b>Cross Dissolve</b> și fără duble șterse (din 8.2.0): doar tăieturi curate; crossfade-urile audio de 8 cadre rămân.</li>
</ul>
<p>Filmul are <b>cât material bun există</b>: dacă iese sub 25 min, raportul o spune, dar nu se lungește cu cadre repetate sau
slabe. Dacă Ollama e oprit, aceste momente se fac cu montajul de dinainte.</p>

<h3>🎞 Film Principal în stil „Long Form Film” (v8.7.0, panoul 05)</h3>
<ul>
<li><b>Profil de stil: Film Principal (învățat)</b>: ritmul din filmele tale „Long Film”. Planurile pot coborî la 1–2 s; dacă materialul nu ajunge pentru durata minimă, programul le lungește și dă mai mult din biserică.</li>
<li><b>Reacții J-Cut / L-Cut</b>: peste slujbă și discursuri imaginea trece pe miri / invitați, iar vocea continuă neîntreruptă.</li>
<li><b>Vorbirea egalizată</b>: lavalierele și DJ-ul cu vorbire sunt aduse la −20 LUFS (cel mult +20 dB).</li>
<li><b>🎵 Muzica de fundal</b>: una sau mai multe melodii; −24 dB sub vorbe, rămâne jos între vorbe aflate la sub 3 s, oprită în dans / tort / artificii.</li>
<li><b>🎶 Muzică pe momente</b> (v8.8.0): alegi folderul cu muzica ta licențiată; la Pregătiri, First Look și Ședința foto pui o melodie anume sau „Alege automat din folder, fără repetiții”. Fiecare moment are fade-in și fade-out proprii, −24 dB sub vorbe.</li>
<li><b>Rețeta de secvențe</b> (v8.8.0, debifată implicit): „Aplică rețeta de secvențe Long Film” ia din filmele de referință cât primește fiecare moment, tiparul larg / mediu / detaliu și alternanța Mireasă ↔ Mire. La Highlights, bifa similară schimbă doar cota momentelor (cu muzică). Ghidul lizibil: <code>Ghid_Filmare_Si_Regie_LongFilm.md</code>, în folderul de setări al programului.</li>
<li><b>Stil Regie Curs</b> (v8.9.0, debifat implicit): hook de 15–30 s și final în crescendo de 45–90 s; după vorbire de peste 90 s un bloc vizual (în afara bisericii); reacții pe V2 peste tăieturile din discursuri; la jurăminte amintiri din pregătiri și ședință, tot mai rare; la primul dans cadre de dimineață. Muzica: lipiturile decalate cu 16 cadre de imagine, scurtare intro + refren 1 → ultimul refren, ambianța la −17 dB, fără muzică peste hore (recunoscute după descrierea cadrului sau cuvinte; verifică petrecerea). La Highlights (cu muzică): hook, final, scurtare și anti-horă.</li>
<li><b>Ordine și reacții</b> (v8.8.0): Restaurantul și Petrecerea rămân în ordinea filmării, iar după anunțurile din transcriere (dansul nașilor / miresei, tort, buchet) nimic nu e mutat înaintea lor. La biserică, reacțiile vin din ±20 s, apoi cel mult ±60 s în aceeași parte a slujbei; altfel imaginea rămâne pe vorbitor.</li>
<li>Cel mult 3 detalii / decoruri pe moment.</li>
<li>Un clip Sony fără fișierul <code>M01.XML</code> preia camera și ora de la clipurile vecine din același folder.</li>
<li><b>Momente de dans scurte</b> (bifat implicit): cel mult 3,5 min pe moment, planuri de ~5 s peste sunetul continuu din sală / DJ, fără muzică de fundal. Imaginea dansului nu mai e sincronă la cadru cu sunetul.</li>
<li>Petrecerea (Restaurant / discursuri) primește până la 7 min, dacă s-a filmat destul; la clipuri noi se analizează doar ele.</li>
<li><b>🧠 Învață din montajul meu</b>: după ce editezi timeline-ul „02_Film_Principal…” în Resolve, deschide-l și apasă butonul. Compară cu planul generat (clipuri scoase, rezerve urcate pe V1, durate) și actualizează profilul.</li>
</ul>

<h3>🎓 Antrenare din filme de referință (v8.3.0, panoul 05 „Antrenare”)</h3>
<ul>
<li>Adaugi filmele tale <b>randate</b> ca referințe, pentru Film Principal sau pentru Highlights. Analiza și descrierea cu AI
local (Ollama) rămân pe calculator.</li>
<li>Verifici tabelul cu momentele, apoi apeși „🎓 Învață”. Profilul Highlights existent nu se șterge dacă nu ai tabele noi verificate.</li>
</ul>
<h3>🎵 Highlights pe muzică, stil învățat și Speech-uri (v8.6.0, panoul 03)</h3>
<ul>
<li><b>🎵 Muzica</b>: tăieturile cad pe beat; „Durata = melodia” face filmul cât melodia. Dacă filmul e mai scurt, muzica are fade-out de 2 s.</li>
<li><b>Până la 4 melodii</b> (v8.8.0), în ordinea din listă. Când filmul e mai scurt decât melodiile, fiecare primește o parte egală și se încheie pe început de măsură (cu outro-ul ei, dacă încape).</li>
<li><b>Toată ziua pe o melodie</b>: melodia se împarte pe toate momentele zilei (marcajul TOT nu se aplică aici).</li>
<li><b>Maxim 3 detalii/decoruri pe moment</b> (bifat implicit): un moment fără oameni nu își repetă decorurile; secundele lui trec la momentele cu acțiune. Clipurile neanalizate trec întâi prin AI-ul local (Ollama). Debifat: fără limită.</li>
<li><b>🎤 Speech-uri</b>: alegi frazele din transcrierile de lavalieră / DJ (făcute la generarea Filmului Principal). Fiecare Speech intră în momentul lui.</li>
<li><b>Lip-sync, J-Cut și L-Cut</b> (bifa „Arată imaginea”): vocea începe peste un cadru de reacție (J-Cut), urmează imaginea filmată atunci, sincron cu vocea, apoi reacția (L-Cut). Imaginea sincronă există doar dacă filma o cameră în acel moment.</li>
<li><b>Muzica sub vorbe</b>: implicit −24 dB (câmp editabil; 0 = deloc), cu Cross Fade de 20 de cadre. Între Speech-uri aflate la mai puțin de 3 s muzica rămâne jos (fără „pompaj”).</li>
<li><b>Egalizarea Speech-urilor</b>: nivelul fiecăruia se măsoară și se corectează din volumul clipului (AudioVolume), ținta −20 LUFS pe canal (circa −17 LUFS în mixul stereo), cel mult +20 dB. Un Speech foarte încet poate rămâne mai slab.</li>
<li><b>Sonor doar Muzica și Vorbe</b> (bifat implicit): sunetul camerelor și al recorderelor rămâne în timeline, pe Mute.</li>
<li><b>Stil montaj</b>: „Standard” sau „Profil antrenat” (planuri scurte învățate din referințe, cel mult 3 sub 0,8 s la rând). Se aplică și la Best Moment; Film Principal nu se schimbă.</li>
<li><b>Best Moment</b>: bifa „Cu muzica de la Highlights”; primește aceleași reguli de sunet.</li>
<li>Panoul 02 are bifa „Creează și acest timeline”: debifată, butonul 3 sare peste timeline-ul mare.</li>
</ul>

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
<tr><td>Un singur track video (03 și 04, v7.7)</td><td>Nebifat (implicit): 3 piste video, ca până acum (V1 = clipurile momentului, V2 = din momentul vecin, V3 = din momente mai depărtate). Bifat: toate bucățile stau pe <b>V1</b>, una după alta, cu sunetul camerei pe A1; sunetele externe rămân pe pistele lor. Momentele TOT filmate cu mai multe camere deodată își păstrează camerele una sub alta (V1, V2), sincronizate.</td></tr>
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
<li>Programul de momente: <code>%APPDATA%\\OrganizareMedia\\Varianta08\\program_momente.json</code></li>
<li>Cheia API (dacă ai bifat „Ține minte”), criptată: <code>%APPDATA%\\OrganizareMedia\\Varianta08\\cheie_anthropic.bin</code></li>
<li>Cadrele scoase pentru „Propune momente”: <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\cadre</code> (le poți șterge oricând)</li>
<li>Planurile timeline-urilor (pentru verificare): <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\planuri</code></li>
<li>Stelele AI: <code>recomandari_stele.json</code>, <code>raport_stele.txt</code>, <code>profil_gusturi.json</code> și
<code>setari_ai_stele.json</code>, toate în <code>%APPDATA%\\OrganizareMedia\\Varianta08</code></li>
<li>Varianta 08 nu scrie nimic în folderele <code>Varianta07</code>. „📂 Preia din 7.x (doar citire)” (tab 01) doar citește de acolo
momentele și stelele salvate pentru folderul sursă și le copiază în 08.</li>
<li>În folderul tău media se scrie doar <code>Momente.txt</code>, și numai când apeși „💾 Salvează în fișierul Momente”.</li>
</ul>
<p>Tasta <b>F1</b> deschide oricând acest ghid.</p>
"""

HELP_EN = STYLE + """
<h1>Media Organizer · Version 08 — Complete Guide</h1>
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
<b>all cameras were off</b> for more than 15 minutes (adjustable down to 1 minute). A window opens with each moment: its time, number of clips and
<b>7 frames</b> spread over the whole moment, each with <b>its time</b> (🕒) underneath. <b>A moment was missed</b> (no break between them)? Click the frame where it starts and choose <b>✂ Începe un moment nou de la acest clip (Start a new moment from this clip)</b>; “⟲ Anulează împărțirile mele” (Undo my splits) removes them. Double-click a frame to enlarge it. Type a name while looking at the frames (typical names are suggested as you type) or click
<b>🤖 Numește cu AI (Name with AI)</b>. Rows start <b>unticked</b>: tick “Folosește” (Use) on the rows where <b>a moment starts</b> (<b>☑ Selectează tot</b> (Select all) ticks them all). An unticked row joins the ticked moment before it; the first row is always the start of the day. <b>Ticks and names are kept</b> when you change the break and click “Recalculează” (Recalculate): pick at 1 min, switch to 15 min, and the ticked rows stay separate moments.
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
<li>It sends to <b>Anthropic (Claude)</b>, over the internet, 3 small frames (480 px, start · middle · end) from each moment, plus the times. The pictures show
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
<li><b>TOT (Whole, v7.7)</b>: the moment goes <b>whole</b> into Highlights and Best Moment, <b>in its place</b> in the day order:
every clip uncut, start to end, with the camera sound and the lavalier / DJ / ambient sound under it (linked to the clips), so you can
trim it yourself. Cameras recording at the same time stay synced, stacked; pauses when no camera recorded are removed. A TOT moment
neither gives nor receives clips. Tick it here or in “🧭 Propune momente” (the TOT box on the row); it shows in both places and is
remembered per folder.</li>
</ul>
<p><b>Total length with TOT moments:</b> each TOT moment <b>counts as 10 s</b> (even though it goes in whole), and the rest of the
requested length is shared by the other moments. Example: 3 min Highlights with 2 TOT moments → the other moments get 160 s; the real
timeline is longer by whatever the TOT moments add. If the requested length is <b>under twice</b> their sum (e.g. 8 TOT moments = 80 s,
so under 160 s), the program warns you in a window with <b>Continue / Cancel</b> and also writes the warning in the report.</p>
<p><b>⚠ Note — stars inside a TOT moment:</b> a <b>⭐⭐</b> or <b>⭐⭐⭐</b> clip follows the star rule even inside a TOT moment:
it <b>leaves the moment</b> and goes to the start (⭐⭐) or end (⭐⭐⭐) of the timeline, as a piece around the starred frame. Use ⭐⭐ / ⭐⭐⭐
only when you want to open / close with that clip. A <b>⭐</b> clip stays whole, in place, in the TOT moment.</p>
<h3>03 Fișiere (Files)</h3>
<p>All files. Pick <b>⭐ / ⭐⭐ / ⭐⭐⭐</b> on special clips: they turn green in Resolve and also appear in the
“00 MOMENTE WOW” Smart Bin with their sounds. FX6 camera markers are ticked automatically (⭐).</p><p><b>Stars (v7.6)</b>, the same in tab 03 and in “🧭 Propune momente” (☆ in the corner of every frame; click: ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆). Any star = <b>WOW</b> (like the FX6 Shot Mark). In <b>Highlights</b> and <b>Best Moment</b>:</p><ul><li><b>⭐</b> = the clip gets <b>priority</b> (with a total length set, starred clips go in first);</li><li><b>⭐⭐</b> = the clip is always used, <b>at the start</b> of the timeline, before the first moment;</li><li><b>⭐⭐⭐</b> = the clip is always used, <b>at the end</b> of the timeline, after the last moment.</li></ul><p>The piece is taken <b>around the frame you starred</b> (in “Propune momente”). Stars are remembered per folder and come back after a new scan. The main and per-moment timelines don't change.</p>

<h3>🤖 Stars suggested by local AI (Version 08)</h3>
<p>In tab 03, the <b>🤖 AI local</b> row. An image model that runs on <b>your graphics card</b> through the free program
<b>Ollama</b> (<code>http://localhost:11434</code>). <b>No image leaves your PC and nothing is paid.</b></p>
<ol>
<li>Start Ollama (the icon in the taskbar). The default model is <code>qwen2.5vl:7b</code> (more selective); in the <b>Model</b> list you
can pick <code>qwen3-vl:4b-instruct</code> (more generous with stars). The model gets its instructions and categories in English;
the report shows them in Romanian. A missing model is downloaded with
<code>ollama pull model-name</code>.</li>
<li>Click <b>“🔍 1. Scanează și Aplică”</b>, then <b>“🤖 Recomandă stele”</b> (Suggest stars). 1-3 frames are taken from every video clip
(short clips: one, in the middle). The model suggests: <b>⭐⭐</b> start (spectacular intro shots: drone, venue, preparation details),
<b>⭐⭐⭐</b> end (fireworks, dance, kiss, party), <b>⭐</b> WOW (real emotion: tears, smiles, rings).
Clips from the <i>Drona</i> folder are analyzed too. <b>The final stars are picked by the program, with 5 rules</b>:
(1) at most 60 starred clips per wedding and 8 per moment, the highest scores; (2) the same subject filmed within 90 s = one starred clip,
the best one; (3) a frame described as “blurry / shaky” loses 3 points and gets no stars; (4) ⭐⭐ at most 6, only details / venue / drone
from the preparations or the Drona folder; ⭐⭐⭐ at most 6, only fireworks / dance / party / kiss from the second half of the day; ⭐ the rest,
emotion / smiles / rings first. The report also says why a clip got no stars. With
<b>“Doar clipurile fără stele”</b> (only clips without stars) ticked, clips you already starred are not analyzed. “⛔ Anulează” stops
at any time and keeps what was analyzed.</li>
<li>At the end you see the <b>report</b> (also in <code>raport_stele.txt</code>). Stars are <b>not applied by themselves</b>: click
<b>“📥 Pune propunerile în tabel”</b> (put suggestions in the table); stars you set yourself are not changed.</li>
<li>Correct them in the <b>⭐ WOW</b> column: set “—” on bad suggestions and add stars to the clips you like.</li>
<li>Click <b>“🧠 Învață din corecțiile mele”</b> (learn from my corrections). The program compares the AI's suggestions with your stars and
writes your style rules to <code>profil_gusturi.json</code> (what you keep, what you reject, which star level you use for each kind of
shot, plus a few rules the model writes from your examples). At the next weddings the model gets these rules automatically.
The model is not “trained”: it gets the rules as text, so it follows them only roughly.</li>
</ol>

<h3>🎬 Your storyline: Start / Body / End (Version 08)</h3>
<p>You have the last word over the AI stars. In tab 03, the last column <b>🎬 Scenariu (peste AI)</b>, or directly in
DaVinci Resolve with the clip's <b>Clip Color</b>:</p>
<ul>
<li><b>🔵 Început</b> (Start) = <b>Blue</b> in Resolve: the clip always goes <b>first</b> in Highlights and Best Moment (in the
order of the day), before the ⭐⭐ clips;</li>
<li><b>🟡 Cuprins</b> (Body) = <b>Yellow</b>: the clip always goes into the body of the film, <b>at its place in the day</b>
(in its moment), however short the requested length;</li>
<li><b>🔴 Final</b> (End) = <b>Pink</b> (Resolve has no red): the clip always goes <b>last</b>, after the ⭐⭐⭐ clips.</li>
</ul>
<p>If you picked Start clips, the AI's ⭐⭐ clips are no longer guaranteed: they only fill the remaining time (same for ⭐⭐⭐
versus End). The AI fills the rest. The piece of the clip is taken as for the others (as long as “Max. segment” allows).</p>
<p><b>Colors from Resolve:</b> the <b>“🎨 Citește culorile din Resolve”</b> button reads the colors you set in the Media Pool
(it changes nothing in Resolve; here Resolve has the last word). Buttons 2 and 3 also read them by themselves before setting the
moment colors, and do not paint over them. Exception: a clip you set in tab 03 stays as you set it there. To avoid mix-ups the
automatic moment colors no longer use Blue, Yellow and Pink; if you give a moment one of them, you get a warning.
Choices are remembered per folder.</p>
<p><b>Drone in Highlights / Best Moment (Version 08):</b> starred clips from <i>Drona</i> now go in too: ⭐ / ⭐⭐ at the start,
⭐⭐⭐ at the end; with 🔵 / 🟡 at the start, with 🔴 at the end. Without other sources' sound. Unstarred drone clips stay only
in the main timeline.</p>

<h3>🎬 Main Film (25–30 min) from speech (Version 08)</h3>
<p>Panel <b>05</b>. The <b>“🎬 Generează Film Principal (30 min)”</b> button creates a NEW timeline (by default
<code>02_Film_Principal_30min</code>; existing ones are never touched):</p>
<ol>
<li>Transcribes the <b>lavaliers and the DJ</b> (not the ambient recorder) in Romanian with <b>Whisper</b> (faster-whisper,
<code>large-v3</code>) on the <b>graphics card</b>. It runs separately, through <b>Python 3.13</b> installed on the PC (not in the EXE).
Nothing leaves the PC; the transcript is cached, so the second run is fast.</li>
<li>Always keeps the key moments without speech, recognized by name (dance, waltz, cake, fireworks, bouquet, garter) and the
<b>🟡 Body clips, whole</b>, uncut.</li>
<li>The <b>church</b> (the moment with “biserică / cununie / slujbă / ceremonie” in its name) gets <b>7 minutes</b> (the
“Biserica” box), made of the <b>main moments of the service</b>, found in the transcript by the priest's words. The
<b>“Cununie”</b> choice: <i>Automat</i> (guessed from the transcript), <i>Orthodox / Greek-Catholic</i> (rings, consent,
crowning, Epistle, Gospel, common cup, Dance of Isaiah, removing the crowns, “Casă de piatră”, exit) or <i>Catholic</i>
(intentions, vows, “What God has joined”, rings, blessing, ending, exit). The required ones always go in; the report shows each
moment as ✔ found / ✘ not found. A moment not found can be added by hand with 🟡 Body.</li>
<li>The <b>“✏ Cuvintele slujbei”</b> button opens <code>ritualuri_cununie.json</code> (in <code>%APPDATA%\\OrganizareMedia\\Varianta08</code>):
the phrases each moment is recognized by. Add new phrases (without diacritics) and the program learns them; the search
forgives Whisper's small mistakes.</li>
<li><b>Every other moment gets a share</b> of the remaining length, by how much was filmed in it: first its speech (toasts,
speeches), then a <b>montage</b> of ~5 s pieces, starred clips first, then spread over the whole moment. At most a third of
what was filmed; up to half if the film would end up under 27 minutes. No moment is left out.</li>
<li>Everything goes on V1 with the <b>cameras alternating</b> (Cam A / Cam B…) at the end of sentences, 4–10 s shots; the external
sound runs continuously underneath. With <b>a single camera</b> there is nothing to alternate: the report says so. It uses
the sync from panel 02.</li>
</ol>
<p>At the end: the report and the transcript in <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\planuri\\Film_Principal_transcriere.txt</code>
(local only). You need Python 3.13 with <code>faster-whisper</code>, <code>nvidia-cublas-cu12</code> and <code>nvidia-cudnn-cu12</code>.</p>

<h3>🎬 Main Film directing (v8.1.0)</h3>
<p>If Python 3.13 has <b>OpenCV</b> (<code>py -3.13 -m pip install opencv-python-headless</code>; not in the EXE), the program
analyses the motion in the clips on the graphics card (a few minutes the first time, then cached) and:</p>
<ul>
<li><b>Removes repeated takes</b> at the Preparations: consecutive clips with the same framing → the starred one stays, then
the one with the best AI score, then the last one. The report lists them.</li>
<li><b>Slow motion</b>: clips shot at <b>50p</b> (→ 50%) or <b>100p</b> (→ 25%), without speech, in calm moments
(Preparations, Details, Props, Venue) or with the AI category “details / venue”. Their sound goes on the
<b>“Slow-Mo · sunet (dezactivat)”</b> track, each piece disabled (the track stays enabled): turn on only what you want.</li>
<li>Montage pieces <b>start and end in motion</b>, not on static frames; in calm moments no shot is shorter than
<b>3.5 s</b>.</li>
<li>With <b>several cameras</b>, the cut between cameras moves to the <b>motion peak</b> within ±1.5 s (a raised hand, a turn,
a step); if nothing moves, it stays at the end of the sentence.</li>
<li>If a clip ends with a <b>fast pan</b>, the next one preferably starts with a move in the <b>same direction</b>, joined by a
<b>5-frame Cross Dissolve</b>.</li>
<li><b>8-frame audio crossfades</b> on every cut of the ambient / DJ tracks.</li>
</ul>
<p>Without OpenCV the film is made as before (pieces from the middle of the clips), but slow motion and crossfades stay.</p>

<h3>🎬 Visual directing (v8.2.0)</h3>
<p>In the moments without speech (bride / groom <b>Preparations</b>, <b>First Look</b>, the <b>photo session</b>, and the
<b>Welcome</b> and <b>Restaurant</b> only if they have no speeches), the <b>local</b> AI (Ollama, free, nothing goes online) looks
at 2 frames of each clip: what is shown (dress, make-up, groom…), how wide the shot is, how the camera moves. The descriptions
stay on your PC only. Then the program edits the scene like an editor:</p>
<ul>
<li><b>Preparations in groups</b>: 1 Venue / atmosphere → 2 Make-up and hair → 3 Details → 4 Putting on the dress → 5 Final look
(groom: venue → details → getting dressed → look). <b>Restaurant</b>: the place → decor details → the couple and guests.
First Look, the photo session and the Welcome follow the <b>filming order</b> (they are a story).</li>
<li>Within each subject: <b>wide → medium → close-up</b>.</li>
<li><b>Never two shots in a row</b> with the same subject and the same size, or from the same angle (no jump cuts).</li>
<li><b>Static details</b> (dress, shoes, rings, perfume…): at most <b>4 per moment</b>, one shot per size.</li>
<li><b>Match on action</b>: where possible, a shot ends on the peak of a gesture and the next one starts on the same gesture.</li>
<li>The ends where the camera starts / stops moving are trimmed; a shot lasts at most <b>6 s</b>.</li>
<li><b>Slow motion</b>: at most <b>15</b> in the whole film, only 50p+ clips in First Look / photo session / dance, never two in
a row and not at the start of a scene; speed = 25 / fps (50p → 50%).</li>
<li>Good clips that didn't make it sit on <b>disabled V2 / V3</b>, in the scene's zone: swap them with one click.</li>
<li>No <b>Cross Dissolve</b> and no removed takes (since 8.2.0): clean cuts only; the 8-frame audio crossfades stay.</li>
</ul>
<p>The film is <b>as long as the good material allows</b>: if it is under 25 min the report says so, but it is not padded with
repeated or weak shots. If Ollama is off, these moments are edited the way they were before.</p>

<h3>🎞 Main Film in “Long Form Film” style (v8.7.0, panel 05)</h3>
<ul>
<li><b>Trained Film Principal profile</b>: the rhythm of your “Long Film” references. If the footage cannot fill the minimum length, shots are lengthened and the ceremony gets more time.</li>
<li><b>J-Cut / L-Cut reactions</b> over the ceremony and speeches: the picture moves to the couple or guests while the voice continues.</li>
<li><b>Speech levelling</b> of lavalier / DJ pieces to −20 LUFS (+20 dB at most).</li>
<li><b>Background music</b>: one or more songs; −24 dB under speech, stays low for gaps under 3 s, off during dance / cake / fireworks.</li>
<li><b>🎶 Music per moment</b> (v8.8.0): pick your licensed music folder; for Preparations, First Look and the Photo session choose a song or “automatic from the folder, no repeats”. Each moment has its own fade-in and fade-out, −24 dB under speech.</li>
<li><b>Sequence recipe</b> (v8.8.0, off by default): “Aplică rețeta de secvențe Long Film” takes each moment’s share, the wide / medium / close pattern and the bride ↔ groom alternation from your reference films. The Highlights box changes only the moment shares (with music). Readable guide: <code>Ghid_Filmare_Si_Regie_LongFilm.md</code> in the program’s settings folder.</li>
<li><b>Course directing style</b> (v8.9.0, off by default): 15–30 s hook and a 45–90 s crescendo finale; a visual block after more than 90 s of speech (not in church); reactions on V2 over speech cuts; memories over the vows, thinning towards the climax; morning shots at the first dance. Music: splices offset 16 frames from picture cuts, intro + chorus 1 → last chorus shortening, room sound at −17 dB, no music over folk circle dances (detected from the shot description or words; check the party). Highlights (with music): hook, finale, shortening and the folk-dance filter.</li>
<li><b>Order and reactions</b> (v8.8.0): Restaurant and Party stay in filming order, and nothing filmed after an announcement (godparents’ / bride’s dance, cake, bouquet) is moved before it. In church, reaction shots come from ±20 s, then at most ±60 s within the same part of the service; otherwise the picture stays on the speaker.</li>
<li>At most 3 detail / decor shots per moment.</li>
<li>A Sony clip without its <code>M01.XML</code> takes the camera and time zone from neighbouring clips in the same folder.</li>
<li><b>Short dance moments</b> (on by default): up to 3.5 min per moment, ~5 s shots over continuous room / DJ sound, no background music. Dance picture is no longer frame-synced to the sound.</li>
<li>The party (restaurant / speeches) gets up to 7 min when enough was filmed; only newly added clips are analysed.</li>
<li><b>🧠 Învață din montajul meu</b>: after editing the “02_Film_Principal…” timeline in Resolve, press the button; it compares it with the generated plan and updates the profile.</li>
</ul>

<h3>🎓 Training from reference films (v8.3.0, tab 05 “Antrenare”)</h3>
<ul>
<li>Add your <b>rendered</b> films as references, for the Main Film or for Highlights. Analysis and the local AI
(Ollama) descriptions stay on your computer.</li>
<li>Check the table of moments, then press “🎓 Învață”. An existing Highlights profile is not removed unless you have new verified tables.</li>
</ul>
<h3>🎵 Highlights on music, learned style and Speeches (v8.6.0, panel 03)</h3>
<ul>
<li><b>🎵 Music</b>: cuts fall on the beat; “Durata = melodia” makes the film as long as the song. If the film is shorter, the music fades out over 2 s.</li>
<li><b>Up to 4 songs</b> (v8.8.0), in list order. When the film is shorter than the songs, each gets an equal share and ends on the start of a bar (keeping its outro if it fits).</li>
<li><b>The whole day on one song</b>: the song is shared among all moments (the TOT mark is ignored here).</li>
<li><b>Max. 3 detail/decor shots per moment</b> (on by default): a moment without people does not repeat its decor; its seconds go to moments with action. Clips not yet analyzed go through the local AI (Ollama) first. Unchecked: no limit.</li>
<li><b>🎤 Speeches</b>: pick phrases from the lavalier / DJ transcripts (made when the Main Film is generated). Each speech is placed inside its own moment.</li>
<li><b>Lip-sync, J-Cut and L-Cut</b> (“Arată imaginea”): the voice starts over a reaction shot (J-Cut), then the picture filmed at that time follows in sync, then the reaction (L-Cut). The synced picture exists only if a camera was rolling.</li>
<li><b>Music under speech</b>: −24 dB by default (editable; 0 = not at all), with a 20-frame Cross Fade. Between speeches less than 3 s apart the music stays low (no pumping).</li>
<li><b>Speech levelling</b>: each speech is measured and corrected with the clip volume (AudioVolume), target −20 LUFS per channel (about −17 LUFS in the stereo mix), +20 dB at most. A very quiet speech may stay weaker.</li>
<li><b>Sound only on Muzica and Vorbe</b> (on by default): camera and recorder sound stays in the timeline, muted.</li>
<li><b>Edit style</b>: “Standard” or the trained profile (short shots learned from references, at most 3 under 0.8 s in a row). Also applies to Best Moment; the Main Film is unchanged.</li>
<li><b>Best Moment</b>: option to use the Highlights music; the same sound rules apply.</li>
<li>Panel 02 has “Creează și acest timeline”: unchecked, button 3 skips the big timeline.</li>
</ul>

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
<tr><td>Un singur track video (One video track; 03 and 04, v7.7)</td><td>Unticked (default): 3 video tracks as before (V1 = the moment's clips, V2 = from the neighbouring moment, V3 = from farther moments). Ticked: every piece sits on <b>V1</b>, one after another, camera sound on A1; external sounds stay on their tracks. TOT moments shot with several cameras at once keep their cameras stacked (V1, V2), synced.</td></tr>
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
<li>Moment program: <code>%APPDATA%\\OrganizareMedia\\Varianta08\\program_momente.json</code></li>
<li>API key (if “Remember” is ticked), encrypted: <code>%APPDATA%\\OrganizareMedia\\Varianta08\\cheie_anthropic.bin</code></li>
<li>Frames taken for “Suggest moments”: <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\cadre</code> (safe to delete anytime)</li>
<li>Timeline plans (for checking): <code>%LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\planuri</code></li>
<li>AI stars: <code>recomandari_stele.json</code>, <code>raport_stele.txt</code>, <code>profil_gusturi.json</code> and
<code>setari_ai_stele.json</code>, all in <code>%APPDATA%\\OrganizareMedia\\Varianta08</code></li>
<li>Version 08 writes nothing into the <code>Varianta07</code> folders. “📂 Preia din 7.x (doar citire)” (tab 01, take over from 7.x, read-only)
only reads the moments and stars saved there for the source folder and copies them into 08.</li>
<li>The only thing written to your media folder is <code>Momente.txt</code>, and only when you click “💾 Salvează în fișierul Momente”.</li>
</ul>
<p>Press <b>F1</b> anytime to open this guide.</p>
"""
