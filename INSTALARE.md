# Instalare și distribuire

## Pentru utilizatorul aplicației

Rulează `dist/OrganizareMedia-Varianta07.7-v7.7.0-Setup.exe`, urmează pașii din installer și pornește aplicația „Organizare Media Varianta 07.7” din Start. Se instalează per utilizator, separat de variantele anterioare, care rămân neatinse.

Aplicația include Python, PyQt6, NumPy, Pillow și FFmpeg/FFprobe într-un executabil autonom. Pentru crearea timeline-urilor este necesar separat DaVinci Resolve Studio, pornit cu permisiunea de scripting local activată.

## Pentru regenerarea pachetului

1. Instalează Python 3.13 pe Windows, Inno Setup 7 și FFmpeg 9.0.2 (full build) cu `ffmpeg.exe` și `ffprobe.exe` disponibile în `PATH`.
2. Din PowerShell, în directorul proiectului, rulează:

   ```powershell
   .\build.ps1
   ```

3. Scriptul pregătește automat un mediu de build separat pentru Varianta 07 (folosit și de 07.5 și 07.7), apoi produce `dist/OrganizareMedia-Varianta07.7-v7.7.0.exe` (executabil autonom) și `dist/OrganizareMedia-Varianta07.7-v7.7.0-Setup.exe` (installer Windows). Versiunile PyInstaller 6.19.0 și PyQt6 6.8.1 sunt fixate.

## Durata segmentelor din timeline

În 02, „Clip complet” pune fișierele întregi; debifează pentru a seta limita segmentului plasat între 2 secunde și 10 minute. În 03 și 04, „Max. segment” este plafonul unei bucăți dintr-un clip, iar „Durată timeline” (2,5–30 min; implicit 3 min la Highlight-uri și 15 min la Best Moment) este lungimea întregului timeline. Programul alege clipuri din fiecare moment, mai multe din momentele cu mai mult material, câte o bucată de la 1,5 s până la „Max. segment”. Dacă materialul nu ajunge, timeline-ul iese mai scurt și apare un mesaj. Limitele nu editează și nu trunchiază fișierele sursă. Fișierele se importă în rădăcina Media Pool din locul lor (nu se copiază, nu se mută); clipurile importate deja se refolosesc. Timeline-urile merg în folderul „Timelines”; momentele apar în Media Pool › Smart Bins › Keywords.

## Folderul Drona

Pune clipurile de dronă într-un folder numit „Drona” în folderul sursă (literele mari/mici nu contează). La import primesc Keyword-ul „Drona” (Smart Bin). Cu „Momentul Drona la sfârșit” bifat în 02, ele se pun la sfârșitul timeline-ului principal, după pauza aleasă, lipite între ele. Nu intră în Highlight-uri și nici în Best Moment.

## Sincronizare

Pentru sincronizare alege **Timecode (TC)**, **Waveform** sau **TC + Waveform**. TC citește SMPTE timecode din media video și BWF `time_reference` din audio. Modul combinat aliniază și ceasurile diferite prin potriviri waveform robuste pe grupurile de înregistrare. Folosește TC-only dacă aparatele au fost jam-sync; modul combinat este recomandat când ceasurile nu sunt comune sau nu știi dacă au fost sincronizate. „Metadate (fallback)” păstrează comportamentul simplu după data/ora fișierului.

Bibliotecile și uneltele incluse sunt descrise în `THIRD_PARTY_NOTICES.txt`.


## Noutăți Varianta 07 (v7.0.0)
- Nu mai există folder destinație și nici metodă de scriere: fișierele rămân pe disc și doar se importă în DaVinci Resolve (butonul 2).
- Fiecare moment, inclusiv „00 MOMENTE WOW”, apare în Media Pool › Smart Bins › Keywords, cu video și sunete. Culoarea momentului este Clip Color.
- În tab-ul Momente, ultima coloană: nimic bifat = fără timeline separat; „Sincronizat” = clipurile la ora lor, sunete întregi; „Lipite” = clipurile unul după altul, fiecare sunet tăiat cât clipul lui.

## v7.0.1
- Pe toate timeline-urile, fiecare clip video e legat (Link) de sunetul camerei lui; la „Lipite”, Highlights și Best Moment, și bucățile de sunet extern tăiate cât clipul sunt legate de clipul de deasupra. La Sincron, sunetele externe întregi rămân libere.
- Timeline-urile nu mai au markere; clipurile își păstrează culoarea.

## v7.0.2
- **Unde corectezi momentele:** tab-ul „01 Program” (nume + ora de început; momentul ține până la ora rândului următor). După corectură apeși din nou „1. Scanează și Aplică”.
- Tabelul se **salvează singur** pentru fiecare folder sursă și revine la următoarea pornire (`%APPDATA%\OrganizareMedia\Varianta07\program_momente.json`). Redenumirile și culorile din tab-ul 02 se scriu și în tab-ul 01; alegerile Sincronizat / Lipite și limitele Best Moment se păstrează pe numele momentului.
- Butonul „💾 Salvează în fișierul Momente” scrie tabelul în `Momente.txt` din folderul sursă (cu confirmare). Fișierul `Momente` e propus la scanare doar dacă e nou sau s-a schimbat.
- Butonul „❓ Help / Ajutor” (și tasta F1): ghid complet, pas cu pas, în română și engleză.
- La prima pornire se încarcă presetul Nuntă (nu mai e exemplul de test).

## v7.1.0 — 🧭 Propune momente
- Butonul „🧭 Propune momente” (tab-ul 01) împarte filmarea în momente după pauzele în care toate camerele au fost oprite (implicit peste 15 minute) și arată câte 3 cadre din fiecare moment. Scrii numele (cu sugestii) sau apeși „🤖 Numește cu AI”, apoi „✔ Pune în tabelul de momente”.
- „🤖 Numește cu AI” trimite cadre mici la Anthropic (Claude, modelul `claude-opus-5-5`), doar la apăsare. Cere o cheie API Anthropic (sau `ant auth login`). Cheia se poate ține minte criptat (Windows DPAPI) în `%APPDATA%\OrganizareMedia\Varianta07\cheie_anthropic.bin`.
- Cadrele stau în `%LOCALAPPDATA%\OrganizareMedia\Varianta07\cadre`; în folderul media nu se scrie nimic.
- Iconița programului e acum emblema „Moments in Time”. Codul sursă și installerul sunt și în repo-ul privat GitHub `Editor-video` (Releases).
