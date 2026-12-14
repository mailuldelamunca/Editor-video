# Editor video — Organizare Media (Varianta 07)

**Versiunea curentă: 7.5.0** (Varianta 07.5) · Windows 10/11 · necesită **DaVinci Resolve Studio**

Aplicație desktop care pregătește materialul unei nunți sau al unui botez (camere, lavaliere, recordere, dronă) direct în DaVinci Resolve. Fișierele tale **nu se copiază, nu se mută și nu se modifică**: rămân pe disc exact unde sunt.

[English below](#english)


## Noutăți în 7.5.0
- **Timecode care sare:** dacă la câteva clipuri ale unei camere TC-ul se abate de restul zilei (TC schimbat o vreme), clipurile se așază după ora filmării, nu mai urcă pe alte piste peste alt moment. Start TC-ul din Resolve nu se schimbă.
- **Căsuță nouă în panoul 02, „Scoate golurile dintre filmări”** (nebifată implicit): clipurile se lipesc în ordinea filmării; cu mai multe camere, ce se filmează deodată rămâne sincronizat; sunetele separate se taie cât clipurile și se leagă de ele.
- **Raportul de la final** are scroll, se poate redimensiona și copia.
- Manualele PDF descriu încă 7.1.0; noutățile de mai sus sunt și în Help (F1) și în [HELP.md](HELP.md).

## Ce face
- **Momente**: împarte materialul pe momente (pregătiri, biserică, ședință foto, petrecere...). În Resolve fiecare moment devine un Smart Bin (din Keywords) cu video și sunete, plus „00 MOMENTE WOW” pentru clipurile speciale. Culoarea momentului e Clip Color.
- **🧭 Propune momente**: găsește singur momentele după pauzele în care toate camerele au fost oprite și îți arată câte 3 cadre din fiecare, ca să le pui nume.
- **Sincronizare**: timecode, waveform sau ambele. Ceasurile greșite ale recorderelor se corectează din sunet.
- **Timeline-uri**: Sincron (toată ziua), pe moment („Sincronizat” sau „Lipite”), Highlights și Best Moment, cu durata aleasă de tine. Fiecare clip video e legat (Link) de sunetul lui; timeline-urile nu au markere.
- **Drona**: tot ce e în folderul „Drona” merge la finalul timeline-ului mare.
- **Programul de momente se salvează singur**, pe fiecare folder sursă; poate fi scris și în `Momente.txt`.
- **Help complet** în română și engleză, în aplicație (tasta F1) și în [HELP.md](HELP.md).

## Instalare
1. Descarcă de la **[Releases](../../releases/latest)** fișierul `OrganizareMedia-Varianta07.5-v7.5.0-Setup.exe`.
2. Rulează-l: se instalează doar pentru utilizatorul tău, fără drepturi de administrator, separat de variantele anterioare.
3. Pornește „Organizare Media Varianta 07” din Start.

Alternativ, `OrganizareMedia-Varianta07.5-v7.5.0.exe` rulează direct, fără instalare. Detalii: [INSTALARE.md](INSTALARE.md).

În DaVinci Resolve Studio: *Preferences › System › General › External scripting using* = **Local**.

## Pe scurt
1. Alegi **Folderul sursă**.
2. Tab-ul **01 Program**: pui momentele (cel mai simplu cu **🧭 Propune momente**). Aici corectezi momentele.
3. **🔍 1. Scanează și Aplică**.
4. Verifici tab-urile **02 Momente** și **03 Fișiere** (⭐ WOW).
5. Cu proiectul deschis în Resolve: **📥 2. Importă** și/sau **🎞 3. Timeline**.

Ghidul complet, pas cu pas: **[HELP.md](HELP.md)**.

📘 **Manual PDF detaliat** (fiecare buton și fiecare setare, cu capturi de ecran): **[Română](docs/Manual_Editor_Video_RO.pdf)** · **[English](docs/Manual_Editor_Video_EN.pdf)**

## Documente
| Fișier | Ce conține |
|---|---|
| [HELP.md](HELP.md) | Ghidul utilizatorului, română + engleză (același ca în aplicație) |
| [docs/Manual_Editor_Video_RO.pdf](docs/Manual_Editor_Video_RO.pdf) | Manualul complet în română (PDF) |
| [docs/Manual_Editor_Video_EN.pdf](docs/Manual_Editor_Video_EN.pdf) | Full user manual in English (PDF) |
| [INSTALARE.md](INSTALARE.md) | Instalare, build, noutățile fiecărei versiuni |
| [HANDOFF.md](HANDOFF.md) | Istoricul dezvoltării: ce s-a schimbat, ce s-a verificat, ce a rămas |
| [TODO.md](TODO.md) | Ce e amânat |
| [CLAUDE.md](CLAUDE.md) | Note tehnice și reguli de proiect pentru dezvoltare |
| [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) | Bibliotecile și uneltele incluse |

## Pentru dezvoltare
- Python 3.13+ cu `pip install -r requirements.txt`; interfața: `python app_gui.py`.
- Build EXE + installer: `powershell -NoProfile -ExecutionPolicy Bypass -File build.ps1` (PyInstaller + Inno Setup 7) → `dist\`.
- Teste: `python test_<nume>.py` (testele de fereastră cer PyQt6; rulează-le cu `APPDATA` pus pe un folder temporar).
- După orice schimbare în `help_text.py`: `python export_help.py` (refacere `HELP.md`).
- Manualele PDF: se editează `docs/manual/Manual_RO.html` / `Manual_EN.html`, apoi `powershell -File docs\make_pdf.ps1`.

## Confidențialitate
Programul nu trimite nimic pe internet. Singura excepție, opțională și amânată (vezi [TODO.md](TODO.md)), e butonul „🤖 Numește cu AI”, care trimite cadre mici la Anthropic doar când îl apeși și doar cu cheia ta API.

## Licență
[GNU General Public License v3.0](LICENSE). Aplicația include PyQt6 și FFmpeg, ambele sub GPLv3; vezi [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).

---

## English

**Editor video — Media Organizer (Version 07.5), v7.5.0.** A Windows desktop app that prepares wedding and christening footage (cameras, lavalier mics, recorders, drone) in **DaVinci Resolve Studio**, without copying, moving or changing your files.

- Splits footage into **moments**: Smart Bins from Keywords, a color per moment, plus “00 MOMENTE WOW”.
- **Suggest moments**: finds moments from the breaks when all cameras were off and shows 3 frames of each.
- **Sync** by timecode, waveform or both; wrong recorder clocks are fixed from the audio.
- **Timelines**: full-day sync, per moment (synced or butted), Highlights and Best Moment; every video clip is linked to its sound; no markers.
- The moment program **saves itself** per source folder. Full **help in Romanian and English** (F1 in the app, or [HELP.md](HELP.md)).

**Install:** download `OrganizareMedia-Varianta07.5-v7.5.0-Setup.exe` from [Releases](../../releases/latest) and run it (per-user install). In Resolve set *External scripting using* = **Local**.

📘 **Detailed PDF manual:** [English](docs/Manual_Editor_Video_EN.pdf) · [Română](docs/Manual_Editor_Video_RO.pdf)

**License:** [GPL-3.0](LICENSE).
