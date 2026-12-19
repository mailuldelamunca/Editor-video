<!-- Generat din help_text.py cu export_help.py; nu edita de mână. -->

[Română](#organizare-media--varianta-07--ghid-complet) · [English](#media-organizer--version-07--complete-guide)

# Organizare Media · Varianta 08 — Ghid complet

Programul ia materialul unei nunți sau al unui botez (camere, lavaliere, recordere, dronă), îl împarte pe **momente** și îl pregătește în **DaVinci Resolve Studio**: import, etichete pe momente, culori și timeline-uri sincronizate. **Fișierele tale nu se copiază, nu se mută și nu se modifică.** Rămân pe disc exact unde sunt.

> **Pe scurt, în 6 pași:**
>  1. Alegi **Folderul sursă** (sus, „01 PROIECT”).
>  2. În tab-ul **01 Program** pui momentele: numele și ora la care începe fiecare. *Aici corectezi momentele.*
>  3. Apeși **„🔍 1. Scanează și Aplică”**.
>  4. Verifici tab-ul **02 Momente** (și 03 Fișiere pentru clipurile ⭐ WOW).
>  5. Deschizi proiectul în DaVinci Resolve Studio.
>  6. Apeși **„📥 2. Importă”** și/sau **„🎞 3. Timeline”**.

## 1. Înainte să începi

- **DaVinci Resolve Studio** trebuie să fie pornit, cu proiectul în care vrei materialul deja deschis. Varianta gratuită nu permite controlul din alt program.
- În Resolve: *Preferences › System › General › External scripting using* = **Local**.
- **Folderul sursă** este folderul cu tot materialul evenimentului. Exemplu bun:

```
D:\Nunta Ana si Mihai\
   C0553.MP4, C0554.MP4 ...          (camerele)
   Sunet\Lavaliere\01\ ...           (lavaliera 1)
   Sunet\Lavaliere\02\ ...           (lavaliera 2)
   Sunet\ZOOM_H6essential_Recorder_Ambiental\ ...
   Drona\ ...                        (tot ce e în „Drona” = filmări cu drona)
   Momente.txt                       (opțional: lista momentelor)
```

- Folderele *Proxy*, *Cache* și alte copii mici ale camerelor sunt sărite automat.

## 2. Momentele — unde le pui și unde le corectezi

**Locul unic este tabelul din tab-ul „01 Program”.** Un rând = un moment:

| Coloană | Ce înseamnă |
|---|---|
| Nume Moment | Numele care apare în DaVinci Resolve (Smart Bin, timeline). Ex.: `01_Pregatiri_Mireasa`. |
| Ora Start | Ora la care **începe** momentul (ora:minut:secundă). Momentul ține până la ora rândului următor. Ordinea rândurilor nu contează: programul le sortează după oră. |
| Reper Video / Lavaliere / DJ / Ambiental | Opțional. Numele unui fișier de la care începe momentul pe acel aparat, folosit doar când fișierele nu au oră. |
| Culoare DaVinci | Culoarea clipurilor acestui moment în Resolve (Clip Color). |
| ✖ | Șterge rândul. |

### Cum completezi tabelul (alege una dintre metode)

1. **🧭 Propune momente (recomandat)**: programul citește fișierele și împarte filmarea în momente acolo unde **toate camerele au fost oprite** mai mult de 15 minute (pragul se poate coborî până la 1 minut). Se deschide o fereastră cu fiecare moment: ora, câte clipuri are și **7 cadre** răspândite pe tot momentul, fiecare cu **ora lui** (🕒) dedesubt. **Un moment n-a fost simțit** (nu a fost pauză între ele)? Dă click pe cadrul unde începe și alege **✂ Începe un moment nou de la acest clip**; „⟲ Anulează împărțirile mele” le scoate. Dublu-click pe un cadru îl mărește. Tu scrii numele uitându-te la cadre (îți sugerează nume tipice când începi să scrii) sau apeși **🤖 Numește cu AI**. Rândurile vin **debifate**: bifezi „Folosește” la rândurile unde **începe un moment** (**☑ Selectează tot** le bifează pe toate). Un rând nebifat se lipește de momentul bifat dinaintea lui; primul rând e oricum începutul zilei. **Bifele și numele rămân** când schimbi pauza și apeși „Recalculează” (ex. alegi la 1 min, treci la 15 min: rândurile bifate rămân momente separate). **✔ Pune în tabelul de momente** le scrie în tab-ul 01, cu ora de început pusă cu câteva minute înaintea primului clip.
2. **💒 Nuntă / 👶 Botez**: pune o listă tipică de momente cu ore aproximative. **Trebuie să corectezi orele!** Dacă ora e greșită, clipurile ajung în momentul greșit. Exemplu: mireasa s-a pregătit la 11:30 și mirele la 12:49, dar lista tipică are „Mire 11:00, Mireasa 12:30”. Atunci schimbi orele sau numele între ele.
3. **⚡ Preluare Automată din Fișiere**: programul caută pauzele în care toate camerele au fost oprite (peste 15 minute) și face un moment din fiecare bucată, cu ora exactă de început. Numele sunt generice (`01_Moment_11-30`), deci le redenumești tu.
4. **📝 Din fișierul Momente**: citește fișierul text `Momente` din folderul sursă (vezi mai jos).
5. **➕ Adaugă Rând** și scrii manual.

### Corecturile se păstrează

- Tabelul se **salvează singur**, la fiecare modificare, separat pentru fiecare folder sursă. Când redeschizi programul sau alegi din nou același folder, tabelul revine exact cum l-ai lăsat. Sub butoane apare „✔ Salvat automat la …”.
- Dacă schimbi **numele sau culoarea în tab-ul 02 Momente**, schimbarea se scrie și în tab-ul 01, deci nu se pierde la o nouă scanare.
- Alegerile din tab-ul 02 (Sincronizat / Lipite, minim / maxim Best Moment) se păstrează după numele momentului.
- **💾 Salvează în fișierul Momente** scrie tabelul și în fișierul text `Momente.txt` din folderul sursă, ca să ai lista lângă material (și pe alt calculator). Programul îți cere confirmarea înainte.
- Dacă la scanare există un fișier `Momente`, programul te întreabă o singură dată dacă îl folosește. „Anulează” păstrează tabelul tău. Te întreabă din nou doar dacă fișierul se schimbă.
- **Important:** după ce corectezi tabelul, apasă din nou **„1. Scanează și Aplică”**. Doar așa se reîmpart clipurile pe momente.

### Fișierul text „Momente”

Un fișier text numit `Momente` (sau `momente.txt`, `MOMENTE.TXT`; literele mari/mici nu contează), pus în folderul sursă. Un moment pe linie, întâi ora, apoi numele:

```
11:30 Pregatiri Mireasa
12:49 Pregatiri Mire
14:00 - Luatul miresei
16:10 Cununia religioasa
2026:11:27:18:15:00 - Sedinta foto     (an:lună:zi:oră:min:sec - nume)
19:30 Petrecere
```

Liniile fără oră la început (titluri, „-----”) sunt ignorate. Numerotarea `01_`, `02_` se pune singură.

### 🤖 Numește cu AI — ce trebuie să știi

- Trimite la **Anthropic (Claude)**, prin internet, câte 3 cadre mici (480 px) din fiecare moment (început, mijloc, sfârșit), plus orele. Pozele conțin oamenii de la eveniment, deci folosește butonul doar dacă ești de acord cu asta (și clienții tăi). Nimic nu pleacă până nu apeși butonul.
- Ai nevoie de o cheie API Anthropic (de pe `platform.claude.com`, cont separat de claude.ai) sau de comanda `ant auth login` dată o dată pe calculator. Cheia se scrie în câmpul „Cheie API Anthropic”. „Ține minte cheia” o păstrează criptată, doar pentru utilizatorul tău Windows; dacă o debifezi, cheia se șterge.
- Costul e de câțiva cenți pe eveniment (o singură cerere cu toate cadrele).
- AI-ul poate greși: verifică numele, mai ales Mire / Mireasă, înainte să le pui în tabel.
- Fără cheie sau fără internet, fereastra funcționează la fel; doar scrii tu numele.

## 3. Scanează și Aplică (butonul 1)

- Citește toate fișierele din folderul sursă: ora, durata, timecode-ul, aparatul și tipul (video, sunet, foto).
- Împarte fișierele pe momentele din tabel, după ora la care au fost filmate.
- Dacă există sunet extern, verifică din sunet ceasul recorderelor (poate dura un minut-două) și mută o înregistrare în momentul ei real, chiar dacă ceasul aparatului era greșit.
- La final se deschide tab-ul 02 Momente.

## 4. Verificarea: tab-urile 02 și 03

### 02 Momente

- **Nume** și **Culoare**: le poți schimba aici (dublu-click pe nume).
- **Interval / Surse / Dispozitive**: ce a intrat în fiecare moment (de la ce oră la ce oră, câte clipuri și sunete). **Dacă un moment arată greșit, corectează ora lui în tab-ul 01 și scanează din nou.**
- **Best Moment minim / maxim (s)**: cât de scurte / lungi pot fi bucățile luate din acest moment în timeline-ul Best Moment.
- **Timeline separat**: nimic bifat = momentul nu primește timeline propriu. **Sincronizat** = clipurile la ora lor reală, camerele una peste alta, sunetele întregi. **Lipite** = clipurile unul după altul, fără pauze, fiecare sunet tăiat cât clipul de deasupra. Click din nou pe bifa aleasă ca s-o scoți.
- **TOT (v7.7)**: momentul intră **întreg** în Highlights și Best Moment, **la locul lui** în ordinea zilei: toate clipurile netăiate, de la cap la coadă, cu sunetul camerei și cu lavalierele / DJ-ul / ambientalul de sub ele (legate de clipuri), ca să-l scurtezi tu. Camerele care filmează deodată rămân sincronizate, una sub alta; pauzele în care nu filmează nicio cameră se scot. Momentul TOT nu dă și nu primește clipuri de la alte momente. Îl bifezi aici sau în „🧭 Propune momente” (căsuța TOT de pe rând); se vede în ambele locuri și se ține minte pe folder.

**Durata totală cu momente TOT:** fiecare moment TOT **se socotește 10 s** (deși intră întreg), iar restul duratei cerute se împarte între celelalte momente. Exemplu: Highlights de 3 min cu 2 momente TOT → celelalte momente primesc 160 s; timeline-ul real iese mai lung cu cât au în plus momentele TOT. Dacă durata cerută e **sub dublul** sumei lor (de ex. 8 momente TOT = 80 s, deci sub 160 s), programul te anunță într-o fereastră cu **Continuă / Anulează** și scrie avertismentul și în raport.

**⚠ Atenție — stele într-un moment TOT:** un clip cu **⭐⭐** sau **⭐⭐⭐** respectă regula stelelor și atunci când e într-un moment TOT: **pleacă din moment** și se pune la începutul (⭐⭐) sau la sfârșitul (⭐⭐⭐) timeline-ului, ca bucată în jurul cadrului marcat. Pune ⭐⭐ / ⭐⭐⭐ doar dacă vrei să începi / termini cu acel clip. Un clip cu **⭐** rămâne întreg, la locul lui, în momentul TOT.

### 03 Fișiere

Lista tuturor fișierelor. Alegi **⭐ / ⭐⭐ / ⭐⭐⭐** la clipurile speciale: devin verzi în Resolve și apar și în Smart Bin-ul „00 MOMENTE WOW”, împreună cu sunetele lor. Marker-ele puse din camera FX6 sunt bifate automat (⭐).

**Stele (v7.6)**, aceleași în tab-ul 03 și în „🧭 Propune momente” (☆ în colțul fiecărui cadru; click: ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆). Orice stea = **WOW** (ca Shot Mark-ul FX6). În **Highlights** și **Best Moment**:

- **⭐** = clipul intră **cu prioritate** (când ai ales o durată totală și nu încap toate, cele cu ⭐ intră primele);
- **⭐⭐** = clipul intră sigur, **la începutul** timeline-ului, înainte de primul moment;
- **⭐⭐⭐** = clipul intră sigur, **la sfârșitul** timeline-ului, după ultimul moment.

Bucata din clip se ia **în jurul cadrului pe care ai pus steaua** (în „Propune momente”). Stelele se țin minte pe folder și revin după o scanare nouă. Timeline-ul mare și cele pe moment nu se schimbă.

### 🤖 Stele recomandate de AI local (Varianta 08)

În tab-ul 03, rândul **🤖 AI local**. Un model de imagine care rulează pe **placa ta video**, prin programul gratuit **Ollama** (`http://localhost:11434`). **Nicio imagine nu pleacă pe internet și nu plătești nimic.**

1. Pornește Ollama (iconița din bara de jos). Modelul implicit e `qwen2.5vl:7b` (mai selectiv); în lista **Model** poți alege `qwen3-vl:4b-instruct` (mai generos cu stelele). Modelul primește instrucțiunile și categoriile în engleză; raportul le arată în română. Un model lipsă se descarcă cu `ollama pull nume-model`.
2. Apeși **„🔍 1. Scanează și Aplică”**, apoi **„🤖 Recomandă stele”**. Din fiecare clip video se scot 1-3 cadre (clipurile scurte: unul, la mijloc). Modelul propune: **⭐⭐** început (cadre spectaculoase de introducere: dronă, locație, detalii de la pregătiri), **⭐⭐⭐** final (artificii, dans, sărut, petrecere), **⭐** WOW (emoție reală: lacrimi, zâmbete, verighete). Clipurile din folderul *Drona* sunt analizate și ele. **Stelele finale le alege programul, după 5 reguli**: (1) cel mult 60 de clipuri cu stele pe nuntă și 8 pe moment, cele cu scorul cel mai mare; (2) același subiect filmat în 90 s = un singur clip cu stea, cel mai bun; (3) un cadru descris „neclar / blur / mișcat” pierde 3 puncte și nu primește stele; (4) ⭐⭐ cel mult 6, doar detalii / locație / dronă din pregătiri sau din Drona; ⭐⭐⭐ cel mult 6, doar artificii / dans / petrecere / sărut din a doua parte a zilei; ⭐ restul, întâi emoție / zâmbete / verighete. Raportul spune și de ce un clip n-a primit stele. Cu **„Doar clipurile fără stele”** bifat, clipurile pe care ai pus deja stele nu se analizează. „⛔ Anulează” oprește oricând și păstrează ce s-a analizat.
3. La final vezi **raportul** (și în `raport_stele.txt`). Stelele **nu se pun singure**: apeși **„📥 Pune propunerile în tabel”** (stelele puse deja de tine nu se schimbă).
4. Corectezi în coloana **⭐ WOW**: pui „—” la propunerile proaste și stele pe clipurile care îți plac.
5. Apeși **„🧠 Învață din corecțiile mele”**. Programul compară ce a propus AI-ul cu stelele tale și scrie regulile tale de stil în `profil_gusturi.json` (ce păstrezi, ce respingi, ce nivel de stele folosești pe fiecare fel de cadru, plus câteva reguli scrise de model din exemplele tale). La nunțile următoare modelul primește automat aceste reguli. Modelul nu se „antrenează”: primește regulile ca text, deci le urmează doar aproximativ.

### 🎬 Scenariul tău: Început / Cuprins / Final (Varianta 08)

Tu ai ultimul cuvânt peste stelele AI. În tab-ul 03, ultima coloană **🎬 Scenariu (peste AI)**, sau direct în DaVinci Resolve, cu **Clip Color** pe clip:

- **🔵 Început** = **Blue** în Resolve: clipul intră sigur **primul** în Highlights și Best Moment (în ordinea zilei), înaintea clipurilor ⭐⭐;
- **🟡 Cuprins** = **Yellow**: clipul intră sigur în corpul filmului, **la locul lui din zi** (în momentul lui), oricât de scurtă e durata cerută;
- **🔴 Final** = **Pink** (Resolve nu are roșu): clipul intră sigur **ultimul**, după clipurile ⭐⭐⭐, și închide filmul.

Dacă ai ales clipuri de Început, clipurile ⭐⭐ ale AI-ului nu mai sunt obligatorii: completează doar timpul rămas (la fel ⭐⭐⭐ față de Final). AI-ul umple restul duratei. Bucata din clip se ia ca la celelalte (cât cere „Max. segment”).

**Culorile din Resolve:** butonul **„🎨 Citește culorile din Resolve”** citește din Media Pool culorile puse de tine (nu schimbă nimic în Resolve; aici Resolve are ultimul cuvânt). Butoanele 2 și 3 le citesc și singure, înainte să pună culorile momentelor, și nu le acoperă. Excepție: un clip la care ai ales în tab-ul 03 rămâne cum l-ai ales acolo. Ca să nu se încurce, culorile automate ale momentelor nu mai folosesc Blue, Yellow și Pink; dacă tu dai unui moment una dintre ele, primești un avertisment. Alegerile se țin minte pe folder.

**Drona în Highlights / Best Moment (Varianta 08):** clipurile din *Drona* cu stele intră acum și aici: ⭐ / ⭐⭐ la început, ⭐⭐⭐ la final; cu 🔵 / 🟡 la început, cu 🔴 la final. Fără sunetul altor surse. Dronele fără stele rămân doar în timeline-ul mare.

### 🎬 Film Principal (25–30 min) din vorbire (Varianta 08)

Panoul **05**. Butonul **„🎬 Generează Film Principal (30 min)”** creează un timeline NOU (implicit `02_Film_Principal_30min`; cele existente nu se ating):

1. Transcrie în română **lavalierele și DJ-ul** (ambientalul nu) cu **Whisper** (faster-whisper, model `large-v3`) pe **placa video**. Rulează separat, prin **Python 3.13** instalat pe PC (nu e în EXE). Nimic nu pleacă de pe PC; transcrierea se ține minte, deci a doua oară merge repede.
2. Păstrează **obligatoriu** momentele cheie fără vorbire, recunoscute după nume (dans, vals, tort, artificii, buchet, jartieră) și clipurile **🟡 Cuprins, întregi**, netăiate.
3. **Biserica** (momentul cu „biserică / cununie / slujbă / ceremonie” în nume) primește **7 minute** (căsuța „Biserica”), din **momentele principale ale slujbei**, găsite în transcriere după cuvintele preotului. Alegerea **„Cununie”**: *Automat* (ghicește din transcriere), *Ortodoxă / Greco-Catolică* (verighetele, consimțământul, încununarea, Apostolul, Evanghelia, paharul, Dansul lui Isaia, ridicarea cununiilor, „Casă de piatră”, ieșirea) sau *Catolică* (intenția, jurămintele, „Ce Dumnezeu a unit”, verighetele, binecuvântarea, finalul, ieșirea). Cele obligatorii intră sigur; raportul arată fiecare moment cu ✔ găsit / ✘ negăsit. Un moment negăsit îl poți pune de mână cu 🟡 Cuprins.
4. Butonul **„✏ Cuvintele slujbei”** deschide `ritualuri_cununie.json` (în `%APPDATA%\OrganizareMedia\Varianta08`): frazele după care se recunoaște fiecare moment. Adaugi fraze noi (fără diacritice) și programul le învață; căutarea iartă greșelile mici ale lui Whisper.
5. **Fiecare celălalt moment primește o parte** din restul duratei, după cât s-a filmat în el: întâi vorbirea lui (toasturi, discursuri), apoi un **montaj** de bucăți de ~5 s, întâi din clipurile cu stele, apoi răspândite pe tot momentul. Cel mult o treime din ce s-a filmat; dacă filmul ar ieși sub 27 de minute, până la jumătate. Niciun moment nu dispare.
6. Pune totul pe V1, cu **camerele alternând** (Cam A / Cam B…) la capăt de frază, planuri de 4–10 s; sunetul extern merge continuu dedesubt. Cu **o singură cameră** nu are ce alterna: raportul spune asta. Folosește sincronizarea din panoul 02.

La final: raportul și transcrierea în `%LOCALAPPDATA%\OrganizareMedia\Varianta08\planuri\Film_Principal_transcriere.txt` (doar local). Ai nevoie de Python 3.13 cu `faster-whisper`, `nvidia-cublas-cu12` și `nvidia-cudnn-cu12`.

### 🎬 Regia Filmului Principal (v8.1.0)

Dacă Python 3.13 are **OpenCV** (`py -3.13 -m pip install opencv-python-headless`; nu e în EXE), programul analizează mișcarea din clipuri pe placa video (prima dată câteva minute, apoi din cache) și:

- **Scoate dublele** de la Pregătiri: clipuri la rând cu aceeași compoziție → rămâne cel cu stele, apoi cel cu scorul AI cel mai mare, apoi ultimul. Raportul le arată.
- **Slow-Mo**: clipurile filmate la **50p** (→ 50%) sau **100p** (→ 25%), fără vorbire, din momentele calme (Pregătiri, Detalii, Props, Locație) sau cu categoria AI „detalii / locație”. Sunetul lor merge pe pista **„Slow-Mo · sunet (dezactivat)”**, cu fiecare bucată dezactivată (pista rămâne activă): o activezi doar unde vrei.
- Bucățile de montaj **încep și se termină în mișcare**, nu pe cadre statice; în momentele calme niciun cadru sub **3,5 s**.
- La **mai multe camere**, tăietura dintre camere se mută pe **vârful de mișcare** din ±1,5 s (o mână ridicată, o întoarcere, un pas); dacă nu se mișcă nimic, rămâne la capăt de frază.
- Dacă un clip se termină cu o **panoramare rapidă**, următorul începe de preferință cu o mișcare în **aceeași direcție**, legate printr-un **Cross Dissolve de 5 cadre**.
- **Crossfade audio de 8 cadre** la fiecare tăietură de pe pistele de ambient / DJ.

Fără OpenCV, filmul se face la fel ca înainte (bucățile din mijlocul clipurilor), dar Slow-Mo și crossfade-urile rămân.

### 🎬 Regia vizuală (v8.2.0)

În momentele fără vorbire (**Pregătiri** mireasă / mire, **First Look**, **ședința foto**, iar **Întâmpinarea** și **Restaurantul** doar dacă nu au discursuri), AI-ul **local** (Ollama, gratuit, nimic pe internet) se uită la 2 cadre din fiecare clip: ce se vede (rochie, machiaj, mire…), cât de larg e cadrul, cum se mișcă camera. Descrierile rămân doar pe PC. Apoi programul montează scena ca un montator:

- **Pregătirile pe grupuri**: 1 Locația / atmosfera → 2 Machiaj și coafură → 3 Detalii → 4 Îmbrăcatul rochiei → 5 Look-ul final (la mire: locația → detalii → îmbrăcat → look). **Restaurantul**: locul → detaliile decorului → mirii și invitații. First Look, ședința foto și Întâmpinarea merg **în ordinea filmării** (sunt o poveste).
- În fiecare subiect: **larg → mediu → detaliu**.
- **Niciodată două cadre la rând** cu același subiect și aceeași mărime, sau din același unghi (fără jump cut-uri).
- **Detaliile statice** (rochie, pantofi, verighete, parfum…): cel mult **4 pe moment**, un cadru pe mărime.
- **Racord pe acțiune**: unde se poate, un cadru iese pe vârful gestului și următorul intră pe același gest.
- Capetele în care camera pornește / se oprește sunt tăiate; un cadru ține cel mult **6 s**.
- **Slow-Mo**: cel mult **15** în tot filmul, doar clipurile 50p+ din First Look / ședința foto / dans, niciodată două la rând și nu la începutul unei scene; viteza = 25 / fps (50p → 50%).
- Clipurile bune care n-au intrat stau pe **V2 / V3 dezactivate**, în zona scenei: le schimbi cu un click.
- Fără **Cross Dissolve** și fără duble șterse (din 8.2.0): doar tăieturi curate; crossfade-urile audio de 8 cadre rămân.

Filmul are **cât material bun există**: dacă iese sub 25 min, raportul o spune, dar nu se lungește cu cadre repetate sau slabe. Dacă Ollama e oprit, aceste momente se fac cu montajul de dinainte.

### 🎞 Film Principal în stil „Long Form Film” (v8.7.0, panoul 05)

- **Profil de stil: Film Principal (învățat)**: ritmul din filmele tale „Long Film”. Planurile pot coborî la 1–2 s; dacă materialul nu ajunge pentru durata minimă, programul le lungește și dă mai mult din biserică.
- **Reacții J-Cut / L-Cut**: peste slujbă și discursuri imaginea trece pe miri / invitați, iar vocea continuă neîntreruptă.
- **Vorbirea egalizată**: lavalierele și DJ-ul cu vorbire sunt aduse la −20 LUFS (cel mult +20 dB).
- **🎵 Muzica de fundal**: una sau mai multe melodii; −24 dB sub vorbe, rămâne jos între vorbe aflate la sub 3 s, oprită în dans / tort / artificii.
- **🎶 Muzică pe momente** (v8.8.0): alegi folderul cu muzica ta licențiată; la Pregătiri, First Look și Ședința foto pui o melodie anume sau „Alege automat din folder, fără repetiții”. Fiecare moment are fade-in și fade-out proprii, −24 dB sub vorbe.
- **Rețeta de secvențe** (v8.8.0, debifată implicit): „Aplică rețeta de secvențe Long Film” ia din filmele de referință cât primește fiecare moment, tiparul larg / mediu / detaliu și alternanța Mireasă ↔ Mire. La Highlights, bifa similară schimbă doar cota momentelor (cu muzică). Ghidul lizibil: `Ghid_Filmare_Si_Regie_LongFilm.md`, în folderul de setări al programului.
- **Stil Regie Curs** (v8.9.0, debifat implicit): hook de 15–30 s și final în crescendo de 45–90 s; după vorbire de peste 90 s un bloc vizual (în afara bisericii); reacții pe V2 peste tăieturile din discursuri; la jurăminte amintiri din pregătiri și ședință, tot mai rare; la primul dans cadre de dimineață. Muzica: lipiturile decalate cu 16 cadre de imagine, scurtare intro + refren 1 → ultimul refren, ambianța la −17 dB, fără muzică peste hore (recunoscute după descrierea cadrului sau cuvinte; verifică petrecerea). La Highlights (cu muzică): hook, final, scurtare și anti-horă.
- **Ordine și reacții** (v8.8.0): Restaurantul și Petrecerea rămân în ordinea filmării, iar după anunțurile din transcriere (dansul nașilor / miresei, tort, buchet) nimic nu e mutat înaintea lor. La biserică, reacțiile vin din ±20 s, apoi cel mult ±60 s în aceeași parte a slujbei; altfel imaginea rămâne pe vorbitor.
- Cel mult 3 detalii / decoruri pe moment.
- Un clip Sony fără fișierul `M01.XML` preia camera și ora de la clipurile vecine din același folder.
- **Momente de dans scurte** (bifat implicit): cel mult 3,5 min pe moment, planuri de ~5 s peste sunetul continuu din sală / DJ, fără muzică de fundal. Imaginea dansului nu mai e sincronă la cadru cu sunetul.
- Petrecerea (Restaurant / discursuri) primește până la 7 min, dacă s-a filmat destul; la clipuri noi se analizează doar ele.
- **🧠 Învață din montajul meu**: după ce editezi timeline-ul „02_Film_Principal…” în Resolve, deschide-l și apasă butonul. Compară cu planul generat (clipuri scoase, rezerve urcate pe V1, durate) și actualizează profilul.

### 🎓 Antrenare din filme de referință (v8.3.0, panoul 05 „Antrenare”)

- Adaugi filmele tale **randate** ca referințe, pentru Film Principal sau pentru Highlights. Analiza și descrierea cu AI local (Ollama) rămân pe calculator.
- Verifici tabelul cu momentele, apoi apeși „🎓 Învață”. Profilul Highlights existent nu se șterge dacă nu ai tabele noi verificate.

### 🎵 Highlights pe muzică, stil învățat și Speech-uri (v8.6.0, panoul 03)

- **🎵 Muzica**: tăieturile cad pe beat; „Durata = melodia” face filmul cât melodia. Dacă filmul e mai scurt, muzica are fade-out de 2 s.
- **Până la 4 melodii** (v8.8.0), în ordinea din listă. Când filmul e mai scurt decât melodiile, fiecare primește o parte egală și se încheie pe început de măsură (cu outro-ul ei, dacă încape).
- **Toată ziua pe o melodie**: melodia se împarte pe toate momentele zilei (marcajul TOT nu se aplică aici).
- **Maxim 3 detalii/decoruri pe moment** (bifat implicit): un moment fără oameni nu își repetă decorurile; secundele lui trec la momentele cu acțiune. Clipurile neanalizate trec întâi prin AI-ul local (Ollama). Debifat: fără limită.
- **🎤 Speech-uri**: alegi frazele din transcrierile de lavalieră / DJ (făcute la generarea Filmului Principal). Fiecare Speech intră în momentul lui.
- **Lip-sync, J-Cut și L-Cut** (bifa „Arată imaginea”): vocea începe peste un cadru de reacție (J-Cut), urmează imaginea filmată atunci, sincron cu vocea, apoi reacția (L-Cut). Imaginea sincronă există doar dacă filma o cameră în acel moment.
- **Muzica sub vorbe**: implicit −24 dB (câmp editabil; 0 = deloc), cu Cross Fade de 20 de cadre. Între Speech-uri aflate la mai puțin de 3 s muzica rămâne jos (fără „pompaj”).
- **Egalizarea Speech-urilor**: nivelul fiecăruia se măsoară și se corectează din volumul clipului (AudioVolume), ținta −20 LUFS pe canal (circa −17 LUFS în mixul stereo), cel mult +20 dB. Un Speech foarte încet poate rămâne mai slab.
- **Sonor doar Muzica și Vorbe** (bifat implicit): sunetul camerelor și al recorderelor rămâne în timeline, pe Mute.
- **Stil montaj**: „Standard” sau „Profil antrenat” (planuri scurte învățate din referințe, cel mult 3 sub 0,8 s la rând). Se aplică și la Best Moment; Film Principal nu se schimbă.
- **Best Moment**: bifa „Cu muzica de la Highlights”; primește aceleași reguli de sunet.
- Panoul 02 are bifa „Creează și acest timeline”: debifată, butonul 3 sare peste timeline-ul mare.

## 5. Setările timeline-ului (panourile 02, 03, 04)

| Setare | Ce face |
|---|---|
| Nume timeline | Numele timeline-ului mare. Folosește un nume nou: timeline-urile existente nu sunt atinse niciodată. |
| Sincronizare | **TC + Waveform (recomandat)**: timecode-ul ca reper și sunetul pentru diferențele dintre aparate. **Timecode**: doar TC (când toate aparatele au fost sincronizate). **Waveform**: doar după sunet. **Metadate**: doar după ora din fișier. Dacă la câteva clipuri ale unei camere timecode-ul sare față de restul (TC schimbat o vreme), acele clipuri se așază după ora filmării; găsești un avertisment în raport. Start TC-ul din Resolve nu se schimbă. |
| Sursă audio de bază | Ce sunet e folosit cu prioritate ca reper (lavaliere, DJ, ambiental). |
| Pauză între grupuri și Drona | Spațiul gol dintre eveniment, sunetele fără video, clipurile fără sunet și dronă. |
| Sunetul camerelor pe piste separate | Fiecare cameră are pista ei audio. |
| Canal audio cameră | Canalul din fișierul camerei pus pe stânga și dreapta. |
| Ignoră canalul cu timecode (LTC) | Canalul cu „țiuitul” de timecode nu ajunge în sunet. |
| Aliniere fină audio | Corectează deriva ceasurilor recorderelor (±0,2 s). |
| Clip complet / Durată maximă segment | Pune clipurile întregi sau doar câte o bucată din fiecare. |
| Momentul Drona la sfârșit | Clipurile din folderul „Drona” la finalul timeline-ului mare, lipite. |
| Sunet întreg (căsuțe pe surse) | Bifat: înregistrarea rămâne netăiată. Debifat: rămâne doar sub clipurile video. |
| Scoate golurile dintre filmări | Nebifat (implicit): clipurile stau la ora lor reală, cu pauzele dintre ele. Bifat: pauzele în care nu filmează nicio cameră se scot. Cu o cameră, clipurile se lipesc în ordinea filmării; cu mai multe, ce se filmează deodată rămâne sincronizat, una sub alta. Sunetele separate se taie cât clipurile, se aliniază cu ele și se leagă de ele (căsuțele „Sunet întreg” nu se mai folosesc). |
| 03 Highlight-uri | Timeline scurt cu bucăți din fiecare moment. Alegi durata totală și lungimea maximă a unei bucăți. |
| 04 Best Moment | Selecție mai lungă, concentrată pe momente. Limitele din tab-ul 02 se respectă. |
| Un singur track video (03 și 04, v7.7) | Nebifat (implicit): 3 piste video, ca până acum (V1 = clipurile momentului, V2 = din momentul vecin, V3 = din momente mai depărtate). Bifat: toate bucățile stau pe **V1**, una după alta, cu sunetul camerei pe A1; sunetele externe rămân pe pistele lor. Momentele TOT filmate cu mai multe camere deodată își păstrează camerele una sub alta (V1, V2), sincronizate. |

## 6. În DaVinci Resolve (butoanele 2 și 3)

- **📥 2. Importă**: pune clipurile și sunetele în Media Pool, cu *Keywords* (numele momentului) și culori. Nu face timeline-uri.
- **🎞 3. Timeline**: face importul, dacă nu l-ai făcut, apoi timeline-urile: cel mare, cele pe momente (Sincronizat / Lipite), Highlights și Best Moment.
- **Media Pool:** clipurile stau în rădăcină. Singurul folder creat este `Timelines`, cu toate timeline-urile.
- **Momentele:** în Media Pool, panoul *Smart Bins › Keywords*, câte unul pe moment, plus „00 MOMENTE WOW”. Resolve le face singur. Dacă panoul e mic, trage-i marginea de sus.
- **Pe timeline:** fiecare clip video e legat (Link) de sunetul lui. La „Lipite”, Highlights și Best Moment și bucățile de sunet extern de sub clip sunt legate de el. Clipurile au culoarea momentului. Timeline-ul nu are markere.
- **⛔ Anulează** oprește operația în curs. Ce s-a importat rămâne. Un timeline neterminat rămâne cu numele `…_ANULAT`.

## 7. Probleme frecvente

| Problema | Ce faci |
|---|---|
| Momentele nu se rețin | Din versiunea 7.0.2 se salvează singure pentru fiecare folder sursă. Verifică să fie același folder sursă (exact aceeași cale). Pentru siguranță apasă și „💾 Salvează în fișierul Momente”. |
| Clipurile sunt în momentul greșit (ex. Mire / Mireasa inversate) | Orele din tab-ul 01 nu se potrivesc cu ce s-a filmat. Folosește „🧭 Propune momente” ca să vezi orele reale și cadrele fiecărui bloc, pune numele potrivite și apasă din nou butonul 1. |
| „Nu mă pot conecta la DaVinci Resolve” | Pornește Resolve Studio, deschide un proiect și setează *External scripting* = Local. |
| Nu văd Smart Bins | Media Pool › panoul Smart Bins (stânga jos) › Keywords. |
| Media Offline | Nu muta și nu redenumi fișierele după import și nu schimba Start TC-ul clipurilor folosite deja în timeline-uri. |
| Vreau o nouă variantă de timeline | Schimbă numele timeline-ului și apasă din nou butonul 3. Cele vechi rămân neatinse. |

## 8. Unde salvează programul

- Programul de momente: `%APPDATA%\OrganizareMedia\Varianta08\program_momente.json`
- Cheia API (dacă ai bifat „Ține minte”), criptată: `%APPDATA%\OrganizareMedia\Varianta08\cheie_anthropic.bin`
- Cadrele scoase pentru „Propune momente”: `%LOCALAPPDATA%\OrganizareMedia\Varianta08\cadre` (le poți șterge oricând)
- Planurile timeline-urilor (pentru verificare): `%LOCALAPPDATA%\OrganizareMedia\Varianta08\planuri`
- Stelele AI: `recomandari_stele.json`, `raport_stele.txt`, `profil_gusturi.json` și `setari_ai_stele.json`, toate în `%APPDATA%\OrganizareMedia\Varianta08`
- Varianta 08 nu scrie nimic în folderele `Varianta07`. „📂 Preia din 7.x (doar citire)” (tab 01) doar citește de acolo momentele și stelele salvate pentru folderul sursă și le copiază în 08.
- În folderul tău media se scrie doar `Momente.txt`, și numai când apeși „💾 Salvează în fișierul Momente”.

Tasta **F1** deschide oricând acest ghid.

---

# Media Organizer · Version 08 — Complete Guide

The program takes the footage of a wedding or a christening (cameras, lavalier mics, recorders, drone), splits it into **moments** and prepares it in **DaVinci Resolve Studio**: import, moment labels, colors and synchronized timelines. **Your files are never copied, moved or changed.** They stay on disk exactly where they are.

> **In short, 6 steps:**
>  1. Choose the **Source folder** (top, “01 PROIECT”).
>  2. In tab **01 Program** enter the moments: the name and the time each one starts. *This is where you correct moments.*
>  3. Click **“🔍 1. Scanează și Aplică”** (Scan and Apply).
>  4. Check tab **02 Momente** (Moments) and tab 03 Fișiere (Files) for ⭐ WOW clips.
>  5. Open your project in DaVinci Resolve Studio.
>  6. Click **“📥 2. Importă”** (Import) and/or **“🎞 3. Timeline”**.

## 1. Before you start

- **DaVinci Resolve Studio** must be running, with the target project already open. The free edition cannot be controlled by another program.
- In Resolve: *Preferences › System › General › External scripting using* = **Local**.
- The **Source folder** holds all the footage of the event. A good example:

```
D:\Wedding Ana and Mihai\
   C0553.MP4, C0554.MP4 ...          (cameras)
   Sunet\Lavaliere\01\ ...           (lavalier 1)
   Sunet\Lavaliere\02\ ...           (lavalier 2)
   Sunet\ZOOM_H6essential_Recorder_Ambiental\ ...
   Drona\ ...                        (everything in “Drona” = drone footage)
   Momente.txt                       (optional: the list of moments)
```

- *Proxy*, *Cache* and other small camera copies are skipped automatically.

## 2. Moments — where you enter and correct them

**The one place is the table in tab “01 Program”.** One row = one moment:

| Column | Meaning |
|---|---|
| Nume Moment (Moment name) | The name shown in DaVinci Resolve (Smart Bin, timeline). E.g. `01_Bride_Getting_Ready`. |
| Ora Start (Start time) | The time the moment **starts** (hour:minute:second). It lasts until the next row's time. Row order does not matter: rows are sorted by time. |
| Reper Video / Lavaliere / DJ / Ambiental (Cues) | Optional. The name of a file where the moment starts on that device, used only when the files have no time. |
| Culoare DaVinci (Color) | The Clip Color of this moment's clips in Resolve. |
| ✖ | Deletes the row. |

### How to fill the table (pick one method)

1. **🧭 Propune momente — Suggest moments (recommended)**: the program reads the files and splits the footage into moments wherever **all cameras were off** for more than 15 minutes (adjustable down to 1 minute). A window opens with each moment: its time, number of clips and **7 frames** spread over the whole moment, each with **its time** (🕒) underneath. **A moment was missed** (no break between them)? Click the frame where it starts and choose **✂ Începe un moment nou de la acest clip (Start a new moment from this clip)**; “⟲ Anulează împărțirile mele” (Undo my splits) removes them. Double-click a frame to enlarge it. Type a name while looking at the frames (typical names are suggested as you type) or click **🤖 Numește cu AI (Name with AI)**. Rows start **unticked**: tick “Folosește” (Use) on the rows where **a moment starts** (**☑ Selectează tot** (Select all) ticks them all). An unticked row joins the ticked moment before it; the first row is always the start of the day. **Ticks and names are kept** when you change the break and click “Recalculează” (Recalculate): pick at 1 min, switch to 15 min, and the ticked rows stay separate moments. **✔ Pune în tabelul de momente (Put in the table)** writes them to tab 01, with the start time a few minutes before the first clip.
2. **💒 Nuntă (Wedding) / 👶 Botez (Christening)**: loads a typical list of moments with approximate times. **You must correct the times!** A wrong time puts clips in the wrong moment. Example: the bride got ready at 11:30 and the groom at 12:49, but the typical list says “Groom 11:00, Bride 12:30”. Then swap the times or the names.
3. **⚡ Preluare Automată din Fișiere (Auto from files)**: finds the breaks when all cameras were off (longer than 15 minutes) and makes one moment from each block, with its exact start time. Names are generic (`01_Moment_11-30`), so rename them.
4. **📝 Din fișierul Momente (From the Momente file)**: reads the text file `Momente` in the source folder (see below).
5. **➕ Adaugă Rând (Add row)** and type it yourself.

### Your corrections are kept

- The table **saves itself** on every change, separately for each source folder. When you reopen the program or pick the same folder again, the table comes back exactly as you left it. Below the buttons you see “✔ Salvat automat la …” (auto-saved at …).
- If you change a **name or color in tab 02 Momente**, the change is written to tab 01 too, so a new scan does not lose it.
- Tab 02 choices (Sincronizat / Lipite, Best Moment min / max) are kept by moment name.
- **💾 Salvează în fișierul Momente (Save to Momente file)** also writes the table to `Momente.txt` in the source folder, so the list travels with the footage (and to another computer). The program asks you to confirm first.
- If a `Momente` file exists when you scan, the program asks once whether to use it. “Anulează” (Cancel) keeps your table. It asks again only if the file changes.
- **Important:** after correcting the table, click **“1. Scanează și Aplică”** again. Only then are the clips re-assigned to moments.

### The “Momente” text file

A text file named `Momente` (or `momente.txt`, `MOMENTE.TXT`; case does not matter) in the source folder. One moment per line, time first, then the name:

```
11:30 Bride getting ready
12:49 Groom getting ready
14:00 - Picking up the bride
16:10 Church ceremony
2026:11:27:18:15:00 - Photo session     (year:month:day:hour:min:sec - name)
19:30 Party
```

Lines that do not start with a time (titles, “-----”) are ignored. The `01_`, `02_` numbering is added automatically.

### 🤖 Name with AI — what you should know

- It sends to **Anthropic (Claude)**, over the internet, 3 small frames (480 px, start · middle · end) from each moment, plus the times. The pictures show the people at the event, so use the button only if you (and your clients) agree. Nothing is sent until you click it.
- You need an Anthropic API key (from `platform.claude.com`, an account separate from claude.ai) or the command `ant auth login` run once on the computer. Paste the key into “Cheie API Anthropic”. “Ține minte cheia” (Remember the key) stores it encrypted, for your Windows user only; unticking it deletes the key.
- The cost is a few cents per event (one request with all frames).
- AI can be wrong: check the names, especially groom / bride, before putting them in the table.
- Without a key or internet the window works the same; you just type the names yourself.

## 3. Scan and Apply (button 1)

- Reads every file in the source folder: time, duration, timecode, device and type (video, sound, photo).
- Assigns files to the moments in the table, by the time they were recorded.
- If there is external sound, it checks the recorders' clocks from the audio (may take a minute or two) and moves a recording to its real moment even if the device clock was wrong.
- Then tab 02 Momente opens.

## 4. Checking: tabs 02 and 03

### 02 Momente (Moments)

- **Name** and **Color**: you can change them here (double-click the name).
- **Interval / Sources / Devices**: what went into each moment (from when to when, how many clips and sounds). **If a moment looks wrong, fix its time in tab 01 and scan again.**
- **Best Moment min / max (s)**: how short / long the pieces taken from this moment can be in the Best Moment timeline.
- **Timeline separat (Separate timeline)**: nothing ticked = no own timeline. **Sincronizat (Synced)** = clips at their real time, cameras stacked, whole sounds. **Lipite (Butted)** = clips one after another, no gaps, each sound cut to the clip above it. Click the ticked choice again to clear it.
- **TOT (Whole, v7.7)**: the moment goes **whole** into Highlights and Best Moment, **in its place** in the day order: every clip uncut, start to end, with the camera sound and the lavalier / DJ / ambient sound under it (linked to the clips), so you can trim it yourself. Cameras recording at the same time stay synced, stacked; pauses when no camera recorded are removed. A TOT moment neither gives nor receives clips. Tick it here or in “🧭 Propune momente” (the TOT box on the row); it shows in both places and is remembered per folder.

**Total length with TOT moments:** each TOT moment **counts as 10 s** (even though it goes in whole), and the rest of the requested length is shared by the other moments. Example: 3 min Highlights with 2 TOT moments → the other moments get 160 s; the real timeline is longer by whatever the TOT moments add. If the requested length is **under twice** their sum (e.g. 8 TOT moments = 80 s, so under 160 s), the program warns you in a window with **Continue / Cancel** and also writes the warning in the report.

**⚠ Note — stars inside a TOT moment:** a **⭐⭐** or **⭐⭐⭐** clip follows the star rule even inside a TOT moment: it **leaves the moment** and goes to the start (⭐⭐) or end (⭐⭐⭐) of the timeline, as a piece around the starred frame. Use ⭐⭐ / ⭐⭐⭐ only when you want to open / close with that clip. A **⭐** clip stays whole, in place, in the TOT moment.

### 03 Fișiere (Files)

All files. Pick **⭐ / ⭐⭐ / ⭐⭐⭐** on special clips: they turn green in Resolve and also appear in the “00 MOMENTE WOW” Smart Bin with their sounds. FX6 camera markers are ticked automatically (⭐).

**Stars (v7.6)**, the same in tab 03 and in “🧭 Propune momente” (☆ in the corner of every frame; click: ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆). Any star = **WOW** (like the FX6 Shot Mark). In **Highlights** and **Best Moment**:

- **⭐** = the clip gets **priority** (with a total length set, starred clips go in first);
- **⭐⭐** = the clip is always used, **at the start** of the timeline, before the first moment;
- **⭐⭐⭐** = the clip is always used, **at the end** of the timeline, after the last moment.

The piece is taken **around the frame you starred** (in “Propune momente”). Stars are remembered per folder and come back after a new scan. The main and per-moment timelines don't change.

### 🤖 Stars suggested by local AI (Version 08)

In tab 03, the **🤖 AI local** row. An image model that runs on **your graphics card** through the free program **Ollama** (`http://localhost:11434`). **No image leaves your PC and nothing is paid.**

1. Start Ollama (the icon in the taskbar). The default model is `qwen2.5vl:7b` (more selective); in the **Model** list you can pick `qwen3-vl:4b-instruct` (more generous with stars). The model gets its instructions and categories in English; the report shows them in Romanian. A missing model is downloaded with `ollama pull model-name`.
2. Click **“🔍 1. Scanează și Aplică”**, then **“🤖 Recomandă stele”** (Suggest stars). 1-3 frames are taken from every video clip (short clips: one, in the middle). The model suggests: **⭐⭐** start (spectacular intro shots: drone, venue, preparation details), **⭐⭐⭐** end (fireworks, dance, kiss, party), **⭐** WOW (real emotion: tears, smiles, rings). Clips from the *Drona* folder are analyzed too. **The final stars are picked by the program, with 5 rules**: (1) at most 60 starred clips per wedding and 8 per moment, the highest scores; (2) the same subject filmed within 90 s = one starred clip, the best one; (3) a frame described as “blurry / shaky” loses 3 points and gets no stars; (4) ⭐⭐ at most 6, only details / venue / drone from the preparations or the Drona folder; ⭐⭐⭐ at most 6, only fireworks / dance / party / kiss from the second half of the day; ⭐ the rest, emotion / smiles / rings first. The report also says why a clip got no stars. With **“Doar clipurile fără stele”** (only clips without stars) ticked, clips you already starred are not analyzed. “⛔ Anulează” stops at any time and keeps what was analyzed.
3. At the end you see the **report** (also in `raport_stele.txt`). Stars are **not applied by themselves**: click **“📥 Pune propunerile în tabel”** (put suggestions in the table); stars you set yourself are not changed.
4. Correct them in the **⭐ WOW** column: set “—” on bad suggestions and add stars to the clips you like.
5. Click **“🧠 Învață din corecțiile mele”** (learn from my corrections). The program compares the AI's suggestions with your stars and writes your style rules to `profil_gusturi.json` (what you keep, what you reject, which star level you use for each kind of shot, plus a few rules the model writes from your examples). At the next weddings the model gets these rules automatically. The model is not “trained”: it gets the rules as text, so it follows them only roughly.

### 🎬 Your storyline: Start / Body / End (Version 08)

You have the last word over the AI stars. In tab 03, the last column **🎬 Scenariu (peste AI)**, or directly in DaVinci Resolve with the clip's **Clip Color**:

- **🔵 Început** (Start) = **Blue** in Resolve: the clip always goes **first** in Highlights and Best Moment (in the order of the day), before the ⭐⭐ clips;
- **🟡 Cuprins** (Body) = **Yellow**: the clip always goes into the body of the film, **at its place in the day** (in its moment), however short the requested length;
- **🔴 Final** (End) = **Pink** (Resolve has no red): the clip always goes **last**, after the ⭐⭐⭐ clips.

If you picked Start clips, the AI's ⭐⭐ clips are no longer guaranteed: they only fill the remaining time (same for ⭐⭐⭐ versus End). The AI fills the rest. The piece of the clip is taken as for the others (as long as “Max. segment” allows).

**Colors from Resolve:** the **“🎨 Citește culorile din Resolve”** button reads the colors you set in the Media Pool (it changes nothing in Resolve; here Resolve has the last word). Buttons 2 and 3 also read them by themselves before setting the moment colors, and do not paint over them. Exception: a clip you set in tab 03 stays as you set it there. To avoid mix-ups the automatic moment colors no longer use Blue, Yellow and Pink; if you give a moment one of them, you get a warning. Choices are remembered per folder.

**Drone in Highlights / Best Moment (Version 08):** starred clips from *Drona* now go in too: ⭐ / ⭐⭐ at the start, ⭐⭐⭐ at the end; with 🔵 / 🟡 at the start, with 🔴 at the end. Without other sources' sound. Unstarred drone clips stay only in the main timeline.

### 🎬 Main Film (25–30 min) from speech (Version 08)

Panel **05**. The **“🎬 Generează Film Principal (30 min)”** button creates a NEW timeline (by default `02_Film_Principal_30min`; existing ones are never touched):

1. Transcribes the **lavaliers and the DJ** (not the ambient recorder) in Romanian with **Whisper** (faster-whisper, `large-v3`) on the **graphics card**. It runs separately, through **Python 3.13** installed on the PC (not in the EXE). Nothing leaves the PC; the transcript is cached, so the second run is fast.
2. Always keeps the key moments without speech, recognized by name (dance, waltz, cake, fireworks, bouquet, garter) and the **🟡 Body clips, whole**, uncut.
3. The **church** (the moment with “biserică / cununie / slujbă / ceremonie” in its name) gets **7 minutes** (the “Biserica” box), made of the **main moments of the service**, found in the transcript by the priest's words. The **“Cununie”** choice: *Automat* (guessed from the transcript), *Orthodox / Greek-Catholic* (rings, consent, crowning, Epistle, Gospel, common cup, Dance of Isaiah, removing the crowns, “Casă de piatră”, exit) or *Catholic* (intentions, vows, “What God has joined”, rings, blessing, ending, exit). The required ones always go in; the report shows each moment as ✔ found / ✘ not found. A moment not found can be added by hand with 🟡 Body.
4. The **“✏ Cuvintele slujbei”** button opens `ritualuri_cununie.json` (in `%APPDATA%\OrganizareMedia\Varianta08`): the phrases each moment is recognized by. Add new phrases (without diacritics) and the program learns them; the search forgives Whisper's small mistakes.
5. **Every other moment gets a share** of the remaining length, by how much was filmed in it: first its speech (toasts, speeches), then a **montage** of ~5 s pieces, starred clips first, then spread over the whole moment. At most a third of what was filmed; up to half if the film would end up under 27 minutes. No moment is left out.
6. Everything goes on V1 with the **cameras alternating** (Cam A / Cam B…) at the end of sentences, 4–10 s shots; the external sound runs continuously underneath. With **a single camera** there is nothing to alternate: the report says so. It uses the sync from panel 02.

At the end: the report and the transcript in `%LOCALAPPDATA%\OrganizareMedia\Varianta08\planuri\Film_Principal_transcriere.txt` (local only). You need Python 3.13 with `faster-whisper`, `nvidia-cublas-cu12` and `nvidia-cudnn-cu12`.

### 🎬 Main Film directing (v8.1.0)

If Python 3.13 has **OpenCV** (`py -3.13 -m pip install opencv-python-headless`; not in the EXE), the program analyses the motion in the clips on the graphics card (a few minutes the first time, then cached) and:

- **Removes repeated takes** at the Preparations: consecutive clips with the same framing → the starred one stays, then the one with the best AI score, then the last one. The report lists them.
- **Slow motion**: clips shot at **50p** (→ 50%) or **100p** (→ 25%), without speech, in calm moments (Preparations, Details, Props, Venue) or with the AI category “details / venue”. Their sound goes on the **“Slow-Mo · sunet (dezactivat)”** track, each piece disabled (the track stays enabled): turn on only what you want.
- Montage pieces **start and end in motion**, not on static frames; in calm moments no shot is shorter than **3.5 s**.
- With **several cameras**, the cut between cameras moves to the **motion peak** within ±1.5 s (a raised hand, a turn, a step); if nothing moves, it stays at the end of the sentence.
- If a clip ends with a **fast pan**, the next one preferably starts with a move in the **same direction**, joined by a **5-frame Cross Dissolve**.
- **8-frame audio crossfades** on every cut of the ambient / DJ tracks.

Without OpenCV the film is made as before (pieces from the middle of the clips), but slow motion and crossfades stay.

### 🎬 Visual directing (v8.2.0)

In the moments without speech (bride / groom **Preparations**, **First Look**, the **photo session**, and the **Welcome** and **Restaurant** only if they have no speeches), the **local** AI (Ollama, free, nothing goes online) looks at 2 frames of each clip: what is shown (dress, make-up, groom…), how wide the shot is, how the camera moves. The descriptions stay on your PC only. Then the program edits the scene like an editor:

- **Preparations in groups**: 1 Venue / atmosphere → 2 Make-up and hair → 3 Details → 4 Putting on the dress → 5 Final look (groom: venue → details → getting dressed → look). **Restaurant**: the place → decor details → the couple and guests. First Look, the photo session and the Welcome follow the **filming order** (they are a story).
- Within each subject: **wide → medium → close-up**.
- **Never two shots in a row** with the same subject and the same size, or from the same angle (no jump cuts).
- **Static details** (dress, shoes, rings, perfume…): at most **4 per moment**, one shot per size.
- **Match on action**: where possible, a shot ends on the peak of a gesture and the next one starts on the same gesture.
- The ends where the camera starts / stops moving are trimmed; a shot lasts at most **6 s**.
- **Slow motion**: at most **15** in the whole film, only 50p+ clips in First Look / photo session / dance, never two in a row and not at the start of a scene; speed = 25 / fps (50p → 50%).
- Good clips that didn't make it sit on **disabled V2 / V3**, in the scene's zone: swap them with one click.
- No **Cross Dissolve** and no removed takes (since 8.2.0): clean cuts only; the 8-frame audio crossfades stay.

The film is **as long as the good material allows**: if it is under 25 min the report says so, but it is not padded with repeated or weak shots. If Ollama is off, these moments are edited the way they were before.

### 🎞 Main Film in “Long Form Film” style (v8.7.0, panel 05)

- **Trained Film Principal profile**: the rhythm of your “Long Film” references. If the footage cannot fill the minimum length, shots are lengthened and the ceremony gets more time.
- **J-Cut / L-Cut reactions** over the ceremony and speeches: the picture moves to the couple or guests while the voice continues.
- **Speech levelling** of lavalier / DJ pieces to −20 LUFS (+20 dB at most).
- **Background music**: one or more songs; −24 dB under speech, stays low for gaps under 3 s, off during dance / cake / fireworks.
- **🎶 Music per moment** (v8.8.0): pick your licensed music folder; for Preparations, First Look and the Photo session choose a song or “automatic from the folder, no repeats”. Each moment has its own fade-in and fade-out, −24 dB under speech.
- **Sequence recipe** (v8.8.0, off by default): “Aplică rețeta de secvențe Long Film” takes each moment’s share, the wide / medium / close pattern and the bride ↔ groom alternation from your reference films. The Highlights box changes only the moment shares (with music). Readable guide: `Ghid_Filmare_Si_Regie_LongFilm.md` in the program’s settings folder.
- **Course directing style** (v8.9.0, off by default): 15–30 s hook and a 45–90 s crescendo finale; a visual block after more than 90 s of speech (not in church); reactions on V2 over speech cuts; memories over the vows, thinning towards the climax; morning shots at the first dance. Music: splices offset 16 frames from picture cuts, intro + chorus 1 → last chorus shortening, room sound at −17 dB, no music over folk circle dances (detected from the shot description or words; check the party). Highlights (with music): hook, finale, shortening and the folk-dance filter.
- **Order and reactions** (v8.8.0): Restaurant and Party stay in filming order, and nothing filmed after an announcement (godparents’ / bride’s dance, cake, bouquet) is moved before it. In church, reaction shots come from ±20 s, then at most ±60 s within the same part of the service; otherwise the picture stays on the speaker.
- At most 3 detail / decor shots per moment.
- A Sony clip without its `M01.XML` takes the camera and time zone from neighbouring clips in the same folder.
- **Short dance moments** (on by default): up to 3.5 min per moment, ~5 s shots over continuous room / DJ sound, no background music. Dance picture is no longer frame-synced to the sound.
- The party (restaurant / speeches) gets up to 7 min when enough was filmed; only newly added clips are analysed.
- **🧠 Învață din montajul meu**: after editing the “02_Film_Principal…” timeline in Resolve, press the button; it compares it with the generated plan and updates the profile.

### 🎓 Training from reference films (v8.3.0, tab 05 “Antrenare”)

- Add your **rendered** films as references, for the Main Film or for Highlights. Analysis and the local AI (Ollama) descriptions stay on your computer.
- Check the table of moments, then press “🎓 Învață”. An existing Highlights profile is not removed unless you have new verified tables.

### 🎵 Highlights on music, learned style and Speeches (v8.6.0, panel 03)

- **🎵 Music**: cuts fall on the beat; “Durata = melodia” makes the film as long as the song. If the film is shorter, the music fades out over 2 s.
- **Up to 4 songs** (v8.8.0), in list order. When the film is shorter than the songs, each gets an equal share and ends on the start of a bar (keeping its outro if it fits).
- **The whole day on one song**: the song is shared among all moments (the TOT mark is ignored here).
- **Max. 3 detail/decor shots per moment** (on by default): a moment without people does not repeat its decor; its seconds go to moments with action. Clips not yet analyzed go through the local AI (Ollama) first. Unchecked: no limit.
- **🎤 Speeches**: pick phrases from the lavalier / DJ transcripts (made when the Main Film is generated). Each speech is placed inside its own moment.
- **Lip-sync, J-Cut and L-Cut** (“Arată imaginea”): the voice starts over a reaction shot (J-Cut), then the picture filmed at that time follows in sync, then the reaction (L-Cut). The synced picture exists only if a camera was rolling.
- **Music under speech**: −24 dB by default (editable; 0 = not at all), with a 20-frame Cross Fade. Between speeches less than 3 s apart the music stays low (no pumping).
- **Speech levelling**: each speech is measured and corrected with the clip volume (AudioVolume), target −20 LUFS per channel (about −17 LUFS in the stereo mix), +20 dB at most. A very quiet speech may stay weaker.
- **Sound only on Muzica and Vorbe** (on by default): camera and recorder sound stays in the timeline, muted.
- **Edit style**: “Standard” or the trained profile (short shots learned from references, at most 3 under 0.8 s in a row). Also applies to Best Moment; the Main Film is unchanged.
- **Best Moment**: option to use the Highlights music; the same sound rules apply.
- Panel 02 has “Creează și acest timeline”: unchecked, button 3 skips the big timeline.

## 5. Timeline settings (panels 02, 03, 04)

| Setting | What it does |
|---|---|
| Nume timeline (Timeline name) | Name of the main timeline. Use a new name: existing timelines are never touched. |
| Sincronizare (Sync) | **TC + Waveform (recommended)**: timecode as reference and audio for the offsets between devices. **Timecode**: TC only (when all devices were jam-synced). **Waveform**: audio only. **Metadate**: file time only. If a few clips of one camera have a timecode that jumps away from the rest (TC changed for a while), those clips are placed by their recording time; the report shows a warning. The Start TC in Resolve is not changed. |
| Sursă audio de bază (Base audio) | Which sound is preferred as reference (lavalier, DJ, ambient). |
| Pauză între grupuri și Drona (Gap) | Empty space between the event, sounds without video, clips without sound and the drone. |
| Sunetul camerelor pe piste separate | Each camera gets its own audio track. |
| Canal audio cameră (Camera channel) | The camera file channel placed on left and right. |
| Ignoră canalul cu timecode (LTC) | The timecode “beep” channel is kept out of the sound. |
| Aliniere fină audio (Fine alignment) | Corrects recorder clock drift (±0.2 s). |
| Clip complet / Durată maximă segment | Whole clips, or only one piece of each. |
| Momentul Drona la sfârșit (Drone at end) | Clips from the “Drona” folder at the end of the main timeline, butted. |
| Sunet întreg (Whole sound, per source) | Ticked: the recording stays uncut. Unticked: only under the video clips. |
| Scoate golurile dintre filmări (Remove the gaps between recordings) | Unticked (default): clips sit at their real time, with the pauses between them. Ticked: the pauses when no camera recorded are removed. With one camera the clips are butted in recording order; with several, what was filmed at the same time stays synced, stacked. Separate sounds are cut to the clips, aligned with them and linked to them (the “Whole sound” boxes are then not used). |
| 03 Highlight-uri | Short timeline with pieces of every moment. Choose total length and max piece length. |
| 04 Best Moment | Longer selection, focused on moments. Tab 02 limits are respected. |
| Un singur track video (One video track; 03 and 04, v7.7) | Unticked (default): 3 video tracks as before (V1 = the moment's clips, V2 = from the neighbouring moment, V3 = from farther moments). Ticked: every piece sits on **V1**, one after another, camera sound on A1; external sounds stay on their tracks. TOT moments shot with several cameras at once keep their cameras stacked (V1, V2), synced. |

## 6. In DaVinci Resolve (buttons 2 and 3)

- **📥 2. Importă (Import)**: puts clips and sounds in the Media Pool, with *Keywords* (the moment name) and colors. No timelines.
- **🎞 3. Timeline**: imports if not done yet, then builds the timelines: the main one, per-moment ones (Synced / Butted), Highlights and Best Moment.
- **Media Pool:** clips sit in the root. The only folder created is `Timelines`, with all timelines.
- **Moments:** in the Media Pool, the *Smart Bins › Keywords* panel, one per moment plus “00 MOMENTE WOW”. Resolve creates them itself. If the panel is small, drag its top edge.
- **On the timeline:** every video clip is linked to its own sound. In Butted, Highlights and Best Moment the external sound pieces under a clip are linked to it as well. Clips carry the moment color. The timeline has no markers.
- **⛔ Anulează (Cancel)** stops the running operation. What was imported stays. An unfinished timeline keeps the name `…_ANULAT`.

## 7. Common problems

| Problem | What to do |
|---|---|
| Moments are not kept | Since version 7.0.2 they save themselves for each source folder. Make sure it is the same source folder (exactly the same path). To be safe, also click “💾 Salvează în fișierul Momente”. |
| Clips are in the wrong moment (e.g. groom / bride swapped) | The times in tab 01 do not match what was filmed. Use “🧭 Propune momente” to see the real times and frames of each block, set the right names, and click button 1 again. |
| “Cannot connect to DaVinci Resolve” | Start Resolve Studio, open a project and set *External scripting* = Local. |
| I can't see Smart Bins | Media Pool › Smart Bins panel (bottom left) › Keywords. |
| Media Offline | Do not move or rename files after import, and do not change the Start TC of clips already used in timelines. |
| I want a new timeline version | Change the timeline name and click button 3 again. Old ones stay untouched. |

## 8. Where the program saves

- Moment program: `%APPDATA%\OrganizareMedia\Varianta08\program_momente.json`
- API key (if “Remember” is ticked), encrypted: `%APPDATA%\OrganizareMedia\Varianta08\cheie_anthropic.bin`
- Frames taken for “Suggest moments”: `%LOCALAPPDATA%\OrganizareMedia\Varianta08\cadre` (safe to delete anytime)
- Timeline plans (for checking): `%LOCALAPPDATA%\OrganizareMedia\Varianta08\planuri`
- AI stars: `recomandari_stele.json`, `raport_stele.txt`, `profil_gusturi.json` and `setari_ai_stele.json`, all in `%APPDATA%\OrganizareMedia\Varianta08`
- Version 08 writes nothing into the `Varianta07` folders. “📂 Preia din 7.x (doar citire)” (tab 01, take over from 7.x, read-only) only reads the moments and stars saved there for the source folder and copies them into 08.
- The only thing written to your media folder is `Momente.txt`, and only when you click “💾 Salvează în fișierul Momente”.

Press **F1** anytime to open this guide.
