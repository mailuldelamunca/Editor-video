# Plan — „🎓 Antrenare din filme de referință” (Varianta 08, ramura `feature/ai-regizor`)

Stare (2026-12-17, după verificare): faze FĂCUTE și testate = A-1 (neutralizarea), A-2 (tăieturi: `analiza_referinte.py`, fără filmele reale), B-1 (profil Film Principal: `antrenare_stil.py`) și cârligul B-2 (`FilmOptions.style_profile` + `apply_profile`). NEFĂCUTE: A-3 (descriere + momente + tabel), tab-ul „05 Antrenare” din GUI, timeline-ul nou în Resolve (B-2 complet), tot Planul 2 (C-1…C-4), A-4, A-5. 
Actualizare (2026-12-17, seara): FĂCUTE și A-3 (`referinte_descriere.py`: descriere AI cu cache, momente cu Viterbi, corecturi, raport HTML), tab-ul „05 Antrenare” (`antrenare_panel.py`, tabel de verificare) și B-2 (combo „Profil de stil” în Film Principal → timeline `..._profil`). Tăieturile calibrate pe 28 de filme Aenaon (recall ~98%, precizie ~90% față de `select=scene` din ffmpeg). Model pentru descriere: `gemma4:12b` cu `think=false` (~3,6 s/plan). NEFĂCUT: verificarea manuală a tabelelor, prima antrenare reală, ordinea grupurilor din profil, Planul 2. 
Actualizare v8.4.0 (2026-12-17, noaptea): FĂCUTE C-3a/C-3b în parte: `muzica_beats.py` (beat-uri, măsuri, energie, secțiuni; CPU), `montaj_beat.py` (rețea de tăieturi pe beat, Speech-uri, ducking), `TimelineOptions.highlight_music*`, pista „Muzica” în plan, selector de melodie în panoul 03. HOTĂRÂRE NOUĂ: muzica se coboară sub Speech (−12 dB implicit, 0 = deloc) — înlocuiește „fără volum reglat de program”. NEFĂCUT: aplicarea plicului de ducking în Resolve (API-ul nu are keyframe-uri de volum), fereastra „Alege Speech-urile”, învățarea din referințe a beat-urilor pe secțiune, pista „Camera · sunet (dezactivat)”, Best Moment cu muzică. Mai jos, planul original.
Verificat: toate numele de funcții / parametri din plan există în cod; HEAD e acum v8.2.0 încheiat (2fab287), nu 4984b5c.
Descoperit la teste: vigneta și grain-ul stricau trăsăturile → s-a adăugat normalizare locală + blur în `neutralize`. Propus ca v8.3.0 (Film Principal) și v8.4.0 (Highlights), după ce v8.2.0 (regia vizuală) e încheiată.
Scris 2026-12-17. Hotărârile utilizatorului din aceeași zi:
- referințele sunt **doar filme randate, fără materialul brut** (nu mai există pe disc pentru niciunul);
- referințele sunt **Film Principal de până la 30 min**; se face și antrenarea pentru **Highlights de 3–5 min**;
- **două planuri de antrenare**, separate: Planul 1 = Film Principal, Planul 2 = Highlights;
- utilizatorul **are și Highlights-uri montate de el** ca referință → Planul 2 învață din Highlights reale, nu din Film Principal;
- **muzica pentru Highlights se alege în program** → tăietura pe beat și arcul pe muzică intră în Planul 2 (funcție nouă: azi programul nu are nimic pentru muzică);
- **Highlights-urile utilizatorului au Speech-uri și sunt obligatorii** → vorbele intră în Planul 2 ca parte de bază (v8.4.0), nu opțional;
- pistele audio la Highlights: „Muzica”, „Vorbe” și „Camera · sunet (dezactivat)”, separate, fără volum reglat de program;
- **Best Moment folosește profilul Highlights** (nu are profil propriu).

Fără date de clienți în acest fișier (repo public).

Structura documentului: **Partea A** = baza comună (analiza filmelor, o singură dată pentru ambele planuri). **Partea B** = Planul 1, Film Principal. **Partea C** = Planul 2, Highlights. **Partea D** = arhitectură, teste, riscuri, întrebări.

---

## 0. Ce am verificat înainte

- Proiectul: `D:\Proiecte AI\Varianta 08`, clonă Git, ramura activă `feature/ai-regizor` (curată, 3 commit-uri înaintea `origin`, ultimul 4984b5c „Regia vizuală în Film Principal (v8.2.0, în lucru)”). `main` = v7.7.0 rămâne neatins.
- Citite: `CLAUDE.md`, `TODO.md`, `HANDOFF.md` (până la sesiunea 20), `modul_ai_stele.py`, `regie_vizuala.py`, `analiza_miscare.py`, `film_principal.FilmOptions`, `resolve_timeline.build_highlight_plan` + `TimelineOptions.highlight_*` / `best_*`, firele din `app_gui.py`.
- Mediu: Python 3.13 are `opencv-python-headless`, `numpy`, `onnxruntime`, `faster-whisper`, `pillow` (NU are scikit-learn / torch). GPU RTX 4070 Ti SUPER 16 GB.

## 1. Ce „modele” avem și ce înseamnă „a antrena”

| Ce există | Unde | Ce decide |
|---|---|---|
| Model vizual local `qwen2.5vl:7b` / `qwen3-vl:4b-instruct` (Ollama) | `modul_ai_stele`, `regie_vizuala.describe_clips` | stele, categorie, subiect / mărime / mișcarea camerei |
| Profilul de gusturi (învață din corecturile omului) | `profil_gusturi.json`, `learn_from_corrections` | reguli + exemple în instrucțiuni |
| Regia Filmului Principal (parametri scriși de mână) | `FilmOptions`, `scene_plan`, `order_shots`, `match_action`, `apply_slowmo` | durata, ordinea, detaliile, Slow-Mo, tăietura |
| Highlights / Best Moment (parametri scriși de mână, bucăți luate la întâmplare) | `TimelineOptions.highlight_*` / `best_*`, `build_highlight_plan`, `_piece_offset`, `highlight_donation_weights`, `_take_star_clips` | lungimea bucăților, amestecul între momente, zonele ⭐⭐ / ⭐⭐⭐ |
| Analiza de mișcare (OpenCV) | `analiza_miscare.py` v2 | curbele cameră / subiect |

„Antrenarea” = programul învață din filmele tale **deciziile de montaj, nu aspectul imaginii**, pe niveluri:
1. **Profil de stil** — statistici din filme → parametrii (unul pentru Film Principal, unul pentru Highlights).
2. **Gustul tău** — clasificator „ce fel de cadru ajunge în filmele tale” (comun ambelor planuri).
3. **Exemple pentru modelul vizual** (few-shot, comun).
4. **(Opțional, la final) LoRA pe `qwen2.5vl:7b`**.

---

# PARTEA A — Baza comună (o singură dată, pentru ambele planuri)

## A1. Neutralizarea tehnică

Referințele sunt colorizate, cu balansul de alb și expunerea reglate; materialul brut e log / plat. Cu doar filme randate, TOATE exemplele „alese” sunt gradate și TOT brutul e log: un model lăsat liber ar învăța „gradat = ales”. De aceea neutralizarea e în cod, nu doar în instrucțiuni.

**Ce se ignoră (lista neagră)**: culoare, nuanță, saturație, balans de alb, expunere, contrast / curbe / gamma (log vs Rec.709), LUT-uri, vignetă, grain, sharpening, scorul `quality` al modelului vizual.

**Ce se învață (lista albă)**: subiectul, mărimea cadrului, mișcarea camerei / subiectului, emoția, oameni da/nu, durata planului, ordinea, poziția tăieturii față de mișcare, Slow-Mo (estimat), punch-in, partea fiecărui moment, tranzițiile, vorbirea, (la Highlights) poziția în film și ritmul muzicii.

**Cum** (la fel pentru referință și pentru brut):
1. Letterbox tăiat; titluri / text peste imagine și fade-uri la negru marcate și excluse.
2. Doar luminanța (Y) → culoarea și balansul dispar.
3. Normalizare pe ranguri (egalizarea histogramei, p2–p98) → orice curbă tonală globală (log → 709, ±2 EV, contrast) dă aceeași imagine.
4. Trăsături structurale: margini, ORB, fluxul optic (deja pe gri în `analiza_miscare.py`), după un blur ușor (anulează grain-ul).
5. Modelul vizual primește cadre cu „neutralizare de afișare” (auto-levels + gray-world) + fraza: ignoră gradarea / balansul / expunerea; `quality` nu intră în învățare.

**Teste obligatorii** (dacă pică, nu mergem mai departe):
- invarianța trăsăturilor (±2 EV, curbă log, WB cald / rece, saturație 0–150%, LUT, vignetă, grain);
- invarianța modelului vizual: cadre brute reale gradate sintetic cu un LUT Rec.709 → aceleași răspunsuri în ≥ 90% din cazuri;
- testul de scurgere (A5): scorul de gust nu se schimbă când un clip brut e gradat sintetic sau un plan de referință e aplatizat spre log.

## A2. Analiza unui film de referință (aceeași pentru Film Principal și Highlights)

1. **Adaugă film**: fișierul (MP4 / MOV) + **tipul** (Film Principal / Highlights) + profilul de stil. Local: `%LOCALAPPDATA%\OrganizareMedia\Varianta08\referinte\<id>`; nimic pe internet / GitHub.
2. **Decodare** (worker Python 3.13): ffmpeg NVDEC + `scale_cuda` → luminanță 160×90 la fiecare cadru.
3. **Curățare**: letterbox, fade-uri, text peste imagine.
4. **Tăieturile** pe luminanța normalizată (diferență de histogramă + margini schimbate + corelație de fază, ca o panoramare rapidă să nu fie luată drept tăietură); separat tăietură / dizolvare / fade. La Highlights, atenție la tăieturile foarte dese (sub 0,5 s) și la flash-uri.
5. **Fiecare plan**: curba de mișcare; 2 cadre neutralizate → modelul vizual (câmpurile `Visual` + `moment`, `slow_motion_look`, `text_overlay`); Slow-Mo estimat (semnalul modelului + mișcare anormal de lentă și netedă).
6. **Momentele**: ghicite pe plan. La Film Principal netezite cu ordinea zilei (Viterbi). La Highlights NU (Highlights nu e cronologic), doar ghicite → mai multe corecturi.
7. **Sunetul filmului**: unde e vorbire (Whisper / VAD pe sunetul mixat cu muzica); la Highlights și ritmul muzicii (beat-urile, ca să vedem cât de des cade tăietura pe beat).
8. **Tabelul de verificare** (`referinte_dialog.py`): miniaturi pe planuri; muți granițele momentelor, corectezi subiectul / Slow-Mo; corecturile se țin minte (ca `regie_corectii.json`). „🎓 Învață” cere ca tabelul să fi fost verificat.

Timp: un Film Principal de 30 min (400–700 planuri) ≈ 1 h cu modelul vizual; un Highlights de 4 min (80–200 planuri) ≈ 15–20 min. O singură dată (cache).

## A3. Gustul tău (clasificator comun)

- **Ce învață**: „cum arată un plan care ajunge în filmele tale”, nu „care dublă ai ales” (brutul referințelor nu există).
- **Date**: pozitive = planurile din toate referințele (cu tipul filmului ca trăsătură, ca Highlights să-și poată avea propriile preferințe); neetichetate = ferestre de aceeași lungime din brutul nunților deja analizate de program (cache-urile `vizual` și `miscare`). Învățare „pozitiv–neetichetat” (PU), regresie logistică în numpy.
- **Trăsături**: doar lista albă; `Visual` fără `quality`, mișcarea pe fereastră, momentul, poziția în moment.
- **Testul de scurgere** obligatoriu (A1).
- Oprit până sunt măcar 2–3 nunți analizate de program (azi: una).

## A4. Exemplele pentru modelul vizual (comun)
Cadre de referință pe fiecare subiect / mărime, cu eticheta corectată de tine, în `VISION_SYSTEM` / `profile_prompt` → mai puține corecturi în tabelul regiei vizuale.

---

# PARTEA B — Planul 1: Film Principal (până la 30 min)

## B1. Ce se învață și unde intră

| Învățat din filmele tale | Parametrul / funcția |
|---|---|
| Durata planurilor pe moment și pe tip (mediană, p10, p90) | `calm_min_shot`, `scene_max_shot`, `piece_seconds`, `shot_min` / `shot_max`, `shot_shortest` |
| Ordinea grupurilor (din secvența de subiecte) | `PREP_GROUPS` / `GROOM_GROUPS` / `STORY_GROUPS` prin `groups_for` |
| Trecerile între mărimi și subiecte (larg → mediu → detaliu) | costul din `order_shots`, pragul din `is_jump` |
| Câte detalii statice pe moment | `max_props` |
| Tăietura față de mișcare (ieșire pe vârful gestului? intrare cu câte cadre înainte?) | `match_action`, `action_window`, `trim_stops` (`edge`) |
| Camera la tăietură (în mișcare / oprită) | `trim_stops`, `_window` |
| Slow-Mo: cât, unde, pe ce (estimat + corecturile tale) | `slowmo_max`, `slowmo_share`, `slow_moments`, `apply_slowmo` |
| Partea fiecărui moment din film | `_water_fill`, `montage_share`, `church_seconds` |
| Vorbire / montaj pe moment | alegerea blocurilor vorbite din `choose` |
| Tranzițiile | `transition_frames`, `xfade_frames` |

Siguranța: minim de exemple pe valoare (ca `compute_rules`), limite (niciun plan sub 1,5 s), un film reimportat se înlocuiește (ca `event_id`).

## B2. Aplicarea
`FilmOptions.style_profile` (None = ca acum); `scene_plan` citește ordinea grupurilor și pragurile din profil. Combo „Profil de stil” în panoul Film Principal. Nu suprascrie ce ai scris de mână în fereastră.

## B3. Gata când
Un timeline NOU `02_Film_Principal_<profil>` în Resolve, comparat de tine cu cel fără profil. Pentru început: 2–3 filme.

---

# PARTEA C — Planul 2: Highlights (3–5 min)

Highlights e alt fel de film: nu e cronologic, e construit pe muzică, cu planuri scurte, cu un arc (deschidere → creștere → vârf → final) și des cu vorbe (jurăminte, discursuri) peste muzică. Azi programul ia bucăți **la întâmplare** din clipuri (`_piece_offset`) și le amestecă între momente cu procente fixe (`highlight_stay` 0,55 / `near` 0,15 / `far` 0,075). Deci Planul 2 înseamnă și parametri învățați, și câteva reguli noi de regie.

## C1. Ce se învață și unde intră

| Învățat din Highlights-urile tale | Unde intră |
|---|---|
| **Arcul**: pe fiecare poziție în film (0–100%), ce momente / subiecte / mărimi / emoție apar (ce deschide, ce e la vârf, ce închide) | zonele ⭐⭐ Început / ⭐⭐⭐ Final (`_take_star_clips`, `_with_star_zones`), scenariul 🔵 / 🟡 / 🔴, plus o ordonare nouă pe arc |
| **Cât de amestecat e** (cât de des un plan stă în afara momentului lui cronologic) | `highlight_stay` / `highlight_near` / `highlight_far` (`highlight_donation_weights`) |
| **Ritmul**: durata planurilor în funcție de poziție (de obicei se scurtează spre vârf) | în loc de `highlight_short_seconds` / `highlight_long_seconds` fixe: o curbă „durata după poziție” |
| **De unde din clip se ia bucata** (în jurul vârfului de mișcare, la început de gest…) | în loc de `_piece_offset` aleator: poziția învățată pe curba de mișcare (cere `analiza_miscare` și pentru Highlights) |
| **Fără jump cut-uri**: trecerile între mărimi / subiecte | `regie_vizuala.is_jump` / `order_shots` refolosite în Highlights |
| **Partea fiecărui moment** (cât din film e dans, biserică, pregătiri…) | împărțirea duratei în `_fit_to_duration` |
| **Slow-Mo** (de obicei mai mult decât în Film Principal) | regula `apply_slowmo`, cu plafonul învățat pentru Highlights |
| **Drona**: cât și unde | `drone_star_items` |
| **Speech-urile** (obligatorii): câte, cât de lungi, ce fel (jurăminte, discursul părinților / nașilor, toast, vorbele mirilor între ei), unde în arc, cât din ele se văd cu vorbitorul în cadru și cât au alte planuri peste | C3c: alegerea frazelor din transcrieri + așezarea lor |
| **Tăietura pe beat**: cât din tăieturi cad pe beat (±2 cadre), pe ce beat-uri (fiecare / din 2 / din 4 / început de măsură) | rețeaua de tăieturi pe melodia aleasă (C3) |
| **Durata planului în beat-uri, după energia muzicii** (planuri mai scurte când muzica e puternică) | curba de ritm, legată de energia melodiei (C3) |
| **Arcul pe muzică**: vârful filmului pe refren / drop, Slow-Mo pe părțile liniștite, finalul pe sfârșitul melodiei | așezarea arcului pe secțiunile melodiei (C3) |

## C2. Aplicarea
`TimelineOptions.highlight_profile` (None = ca acum). Combo „Profil de stil” în panoul 03 (Highlights).

**Best Moment** (hotărât 2026-12-17: folosește profilul Highlights): `TimelineOptions.best_profile` = același profil Highlights, ales din combo-ul panoului 04. În `build_best_moment_plan` se aplică la fel: arcul, ritmul, bucata după mișcare, anti-jump-cut, Slow-Mo, muzica (panoul 04 primește și el „🎵 Muzica”) și Speech-urile, cu pistele „Muzica” / „Vorbe” / „Camera · sunet (dezactivat)”. Rămân ale lui Best Moment: durata lui (`best_total_seconds`) și plafonul de 4 s pe bucată (`best_clip_max_seconds`, regula proiectului). Amestecul învățat se traduce în parametrii lui (`best_max_from_next`, `best_first_from_last`, `best_last_from_first`). Fără profil = exact ca azi.

## C3. Muzica (aleasă în program) și vorbele peste muzică

Hotărât 2026-12-17: melodia se alege în program. Azi programul nu are nimic pentru muzică, deci se construiește în 3 pași.

**C3a. Muzica în program (funcție nouă, fără învățare)**
- Panoul 03: „🎵 Muzica” (alegi unul sau mai multe fișiere audio; rămân pe disc, doar se importă în Resolve, ca restul materialului) + căsuța „Durata = melodia” (altfel durata din panou, cu fade-out la final).
- Analiza melodiei (în worker-ul Python 3.13, cu numpy, fără biblioteci noi): tempo, beat-uri, început de măsură, curba de energie, secțiunile (intro / strofă / refren / final, după energie). Cache pe fișier.
- În Resolve (hotărât 2026-12-17: „muzica separat și vorbele separat”), fiecare sunet pe pista lui, fără volum reglat de program — mixajul îl faci tu:
  - „Muzica” — melodia;
  - „Vorbe” — frazele alese (C3c);
  - „Camera · sunet (dezactivat)” — sunetul camerelor sub fiecare plan, cu clipurile dezactivate (ca pista Slow-Mo din v8.1.0), ca să-l poți porni unde vrei.

**C3b. Tăietura pe beat și arcul pe muzică (învățate din Highlights-urile tale)**
- Din referințe: beat-urile se scot din sunetul filmului (muzica e mixată cu vorbe / ambient, deci cu o încredere; tăieturile se compară doar unde beat-ul e sigur) → rata de tăieturi pe beat, pe ce beat-uri, durata în beat-uri după energie, unde cade vârful filmului față de refren.
- În `build_highlight_plan` (doar cu profil + melodie): o rețea de tăieturi pe beat-urile melodiei după regulile învățate; fiecare tăietură pe cadrul cel mai apropiat de beat (timeline 25p); arcul (deschidere → vârf → final) așezat pe secțiunile melodiei; Slow-Mo pe părțile liniștite; ultimul plan se termină odată cu melodia.
- Fără melodie: ritmul învățat în secunde, fără beat (ca în C1).

**C3c. Speech-urile (obligatorii, parte din v8.4.0)**

Hotărât 2026-12-17: Highlights-urile utilizatorului au Speech-uri și trebuie să le aibă și cele făcute de program.

*Din referințe (ce se învață):*
- unde e vorbire în sunetul filmului (detectarea vocii peste muzică, apoi Whisper local; textul rămâne doar pe PC, ca transcrierile Filmului Principal);
- câte Speech-uri are un Highlights, cât durează fiecare, cât e pauza dintre ele, unde cad în arc (deschidere / mijloc / vârf / final) și pe ce parte a melodiei (liniștită / refren);
- ce fel sunt (modelul local, doar text: jurământ / discursul părinților sau nașilor / toast / mirii între ei / altceva);
- cât din timpul unui Speech se vede vorbitorul în cadru și cât sunt alte planuri peste vocea lui.

*La construire (ce face programul):*
- sursa: transcrierile pe care Film Principal le face deja (Lavaliere + Recorder_DJ, faster-whisper `large-v3`, cache-ul din `transcrieri`); dacă lipsesc, Highlights pornește întâi transcrierea (același worker Python 3.13);
- candidații: fraze întregi (început / sfârșit de propoziție, 3–15 s), din momentele potrivite (biserică, discursuri, restaurant), notate de modelul local (doar text, local) după emoție și după tipul cel mai des întâlnit în referințele tale;
- fereastra „✏ Alege Speech-urile”: lista propusă, cu textul și ascultare; tu bifezi / scoți / muți ordinea; alegerile se țin minte pe nuntă (ca tabelul de momente);
- așezare: pe pista „Vorbe”, la pozițiile învățate, de preferat pe părțile liniștite ale melodiei; tăieturile video din jurul lor se potrivesc cu fraza (nu se taie un plan cu vorbitorul în mijlocul unui cuvânt);
- video peste Speech: planul vorbitorului (din același clip, sincron, legat cu Link) pentru partea învățată, iar restul cu alte planuri ale momentului;
- muzica NU se coboară automat sub vorbe (o reglezi tu); sunetul camerelor rămâne pe „Camera · sunet (dezactivat)”.

## C4. Gata când
Un timeline NOU `Timeline_Highlights_<profil>` în Resolve, comparat de tine cu cel de azi. Pentru început: 3–5 Highlights-uri (sunt scurte, deci trebuie mai multe ca să iasă statistici bune).

---

# PARTEA D — Arhitectură, faze, teste, riscuri

## D1. Fișiere
- `antrenare_stil.py` (nou, fără PyQt, în EXE): lista referințelor, cele două profiluri, gustul (PU, numpy), aplicarea în `FilmOptions` / `TimelineOptions`, raportul.
- `analiza_referinte.py` (nou, rulat SEPARAT prin Python 3.13, ca `analiza_miscare.py`; NU în EXE, adăugat cu `--add-data` și în installer): decodare, letterbox, fade-uri, text, tăieturi, curbe pe plan, beat-uri.
- `analiza_miscare.py` → v3: + amprentele normalizate (pentru ferestrele PU).
- `regie_vizuala.py`: neutralizarea de afișare + fraza nouă; câmpurile `moment`, `slow_motion_look`, `text_overlay` pentru referințe.
- `referinte_dialog.py` (nou): tabelul de verificare a planurilor.
- `film_principal.py`: `FilmOptions.style_profile`.
- `resolve_timeline.py`: `TimelineOptions.highlight_profile`; în `build_highlight_plan`: arcul, curba de ritm, bucata după mișcare, anti-jump-cut (toate active DOAR cu profil; fără profil = exact ca azi); `TimelineOptions.highlight_music` (melodia / melodiile) + `highlight_music_length` („Durata = melodia”), pista „Muzica”, rețeaua de tăieturi pe beat.
- `analiza_referinte.py` include și analiza audio (beat-uri, energie, secțiuni) pentru melodiile alese și pentru sunetul referințelor, doar cu numpy.
- `app_gui.py`: tab nou „05  🎓 Antrenare” cu `TrainThread` (Anulează păstrează ce s-a analizat): „➕ Adaugă film” (cu tipul), „🔍 Analizează”, „✏ Verifică planurile”, „🎓 Învață”, „📄 Raport”, „🗑 Scoate”; combo „Profil de stil” în Film Principal și în Highlights.
- Date: `referinte\` în `local_dir`; `profil_stil.json` în `roaming_dir`, cu secțiunile `film_principal` și `highlights` (separat de `profil_gusturi.json` al stelelor).
- `help_text.py` / `HELP.md` / `Descriere_Simpla_Program.txt` / `CLAUDE.md` / `TODO.md` / `HANDOFF.md` actualizate la fiecare fază.

## D2. Ordinea fazelor

| # | Faza | Gata când |
|---|---|---|
| A-1 | Neutralizarea + cele 3 teste de invarianță | trec pe cadre sintetice și pe cadre reale log gradate sintetic |
| A-2 | Analiza filmului (tăieturi, curbe, curățare) | pe un film sintetic toate tăieturile găsite; pe unul de-al tău, eșantion verificat ≥ 95% corect (un Film Principal și un Highlights) |
| A-3 | Descriere + momente + tabelul de verificare | momentele corecte după verificare; corecturile ținute minte |
| **B-1** | **Profilul Film Principal + raportul** | profilul are sens pentru tine |
| **B-2** | **Aplicarea în Film Principal → timeline nou** | îți place comparația în Resolve → **v8.3.0** |
| **C-1** | **Profilul Highlights (arc, amestec, ritm, bucata, Slow-Mo) + raportul** | profilul are sens pentru tine |
| **C-2** | **Aplicarea în Highlights → timeline nou** | îți place comparația în Resolve → **v8.4.0** |
| C-3a | Muzica în program: alegerea melodiei, analiza beat-urilor / energiei, pistele separate în Resolve | beat-urile corecte pe 3 melodii ascultate de tine; pistele „Muzica” / „Vorbe” / „Camera · sunet (dezactivat)” corecte în Resolve real |
| C-3b | Tăietura pe beat + arcul pe muzică (învățate) | timeline nou cu melodie, comparat de tine → intră în **v8.4.0** |
| C-3c | Speech-urile (obligatorii): învățate din referințe, alese din transcrieri, fereastra „✏ Alege Speech-urile”, pista „Vorbe” | timeline nou cu melodie + Speech-uri, comparat de tine → intră în **v8.4.0** |
| C-4 | Best Moment cu profilul Highlights (+ muzică și Speech-uri în panoul 04) | timeline nou `Best_Moment_<profil>`, comparat de tine → intră în **v8.4.0** |
| A-4 | Gustul (PU) + testul de scurgere | după 2–3 nunți analizate de program |
| A-5 | Exemplele few-shot | mai puține corecturi în tabelul regiei vizuale |
| opț. | Învățarea din timeline-urile corectate de tine la nunțile noi (selecția exactă); LoRA | decizii separate |

Partea A se face o dată. Planul 1 merge primul (regia Filmului Principal e deja cea mai avansată și filmele tale de referință sunt de acest tip); Planul 2 refolosește tot ce s-a făcut în A și în B.

## D3. Învățarea din nunțile noi (opțional, mai târziu)
Brutul referințelor vechi nu există, deci „care dublă e cea bună” se poate învăța doar de acum înainte: programul construiește timeline-ul (Film Principal sau Highlights), tu îl corectezi în Resolve, programul citește varianta finală (ca „🎨 Citește culorile din Resolve”) și compară. Valabil pentru ambele planuri.

## D4. Teste noi
- `test_v83_invarianta.py`: transformările din A1 pe video generat cu OpenCV + letterbox + fade + text.
- `test_v83_film_referinta.py`: film sintetic cu tăieturi, dizolvări, fade-uri, panoramări rapide și planuri foarte scurte (Highlights) → planurile corecte.
- `test_v83_profil_film.py`: planuri simulate → profilul Film Principal; limite, minim de exemple, reimport.
- `test_v84_profil_highlights.py`: arcul, amestecul, curba de ritm, bucata după mișcare; fără profil `build_highlight_plan` dă EXACT ce dă azi (același `highlight_seed`).
- `test_v84_muzica.py`: semnal sintetic cu tempo cunoscut (și cu o schimbare de tempo) → beat-urile și secțiunile găsite; rețeaua de tăieturi cade pe cadrele corecte la 25p; ultimul plan se termină cu melodia; fără melodie, comportamentul fără beat.
- `test_v84_speech.py`: transcriere simulată → fraze întregi, fără tăieturi în mijlocul cuvântului; numărul / durata / poziția după profil; pistele „Muzica”, „Vorbe”, „Camera · sunet (dezactivat)” separate, clipurile camerei dezactivate; vorbitorul sincron cu vocea lui.
- `test_v84_best_moment.py`: profilul Highlights aplicat în `build_best_moment_plan`; plafonul de 4 s respectat; fără profil, EXACT ce dă azi.
- `test_v83_gust.py`: regulă ascunsă găsită; testul de scurgere pică intenționat pe o trăsătură de luminozitate.
- Toate testele vechi trec neschimbate cu „Fără profil”.

## D5. Riscuri
- **Fără ce s-a respins** → gustul învățat e „gen de cadru”, nu „dubla bună”; spus în raport; D3 completează.
- **Slow-Mo nesigur** din film → estimat + confirmat de tine.
- **Momentele la Highlights** (necronologic) se ghicesc mai greu → mai multe corecturi în tabel.
- **Tăieturi ratate** (flash-uri, panoramări rapide, planuri sub 0,5 s la Highlights) → corelația de fază + eșantionul verificat.
- **Puține Highlights-uri** → statistici zgomotoase; minim de exemple, încrederea în raport.
- **Stiluri amestecate** → profiluri separate.
- **Gradări locale** (măști, cer înlocuit) → trăsături structurale, nu pixeli.
- **Beat-urile din referințe** sunt scoase din sunetul mixat (muzică + vorbe + ambient) → doar unde beat-ul e sigur; restul nu intră în statistică.
- **Melodii fără beat clar** (lente, rubato, schimbări de tempo) → rețeaua pe energie / fraze în loc de beat; raportul o spune.- **Clienții în imagini**: totul local; nimic în repo-ul public.

## D6. Întrebări rămase
1. ~~Materialul brut al referințelor?~~ Răspuns 2026-12-17: nu există, doar filmele.
2. ~~Ce fel de filme?~~ Răspuns 2026-12-17: Film Principal până la 30 min (+ antrenare și pentru Highlights 3–5 min, două planuri).
3. ~~Ai și Highlights-uri ca referință?~~ Răspuns 2026-12-17: da. Rămâne de aflat la începutul fazei A-2: câte din fiecare tip (țintă: 2–3 Film Principal, 3–5 Highlights) și dacă sunt în același stil.
4. ~~Best Moment?~~ Răspuns 2026-12-17: folosește profilul Highlights (C2, faza C-4).
5. ~~Muzica la Highlights?~~ Răspuns 2026-12-17: se alege în program (C3).
6. ~~Sunetul la Highlights cu muzică?~~ Răspuns 2026-12-17: muzica separat și vorbele separat, fiecare pe pista lui, fără volum reglat de program; sunetul camerelor pe pistă proprie, dezactivat (confirmat). Speech-urile sunt obligatorii.
