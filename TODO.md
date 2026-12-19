# De făcut — Organizare Media Varianta 08

## Release v9.0 — „One-Click Setup” (obligatoriu, cerut 2026-12-19)
Installerul final trebuie să ruleze din prima pe un PC Windows curat, fără configurări manuale.
- [ ] Python 3.13 cu OpenCV, NumPy, ONNX Runtime și faster-whisper incluse (azi programul caută un Python 3.13 instalat pe PC).
- [ ] FFmpeg / ffprobe incluse.
- [ ] Ollama instalat silențios.
- [ ] Descărcare automată, cu bară de progres (la instalare / prima pornire): `gemma4:12b` și modelul Whisper.
- [ ] Instalare offline: copiere automată din folderul local `Modele_AI\` (stick USB).
- [ ] Test pe un PC / o mașină virtuală Windows curată.

De lămurit înainte:
- Modelul implicit pentru analiza vizuală din program e acum `qwen2.5vl:7b` (`modul_ai_stele.DEFAULT_MODEL`); `gemma4:12b` e folosit la antrenarea din referințe. Fie le includem pe amândouă, fie trecem totul pe `gemma4:12b` după o probă.
- CUDA pentru faster-whisper și ce se întâmplă pe un PC fără placă NVIDIA.
- Mărimea pachetului offline și condițiile de redistribuire (FFmpeg, Ollama, modelele).
- DaVinci Resolve Studio nu se poate include: rămâne instalat de utilizator.

## v8.9.0 (2026-12-19) — „Stil Regie Curs”, de verificat
- [ ] Vizionare în Resolve: `02_Film_Principal_30min_profil_curs_162426` (hook, final, B-roll V2, lipituri muzică, hore).
- [ ] Highlights cu bifa, probat în Resolve.
- [ ] O dată din două probe, Resolve a pus doar 7 crossfade-uri din 372 (cauza necunoscută); de urmărit „Tranziții nepuse”.
- [ ] Lavaliera 02: o bucată tot nu se pune în Resolve.
- [ ] De făcut mai târziu: tăietură audio la nivel de cuvânt (transcrierea are doar fraze); clasă vizuală „horă”.

## v8.8.0 — de verificat
- [ ] În Resolve: lista de 4 melodii, rețeta Highlights, muzica pe moment cu rețeta bifată.
- [ ] Anunțurile de la petrecere pe o nuntă în care chiar se aud.

## v8.8.0 — de făcut mai târziu
- [ ] Rețetă personalizată scrisă ca text (aceleași chei ca `reteta_long_film.json`, vezi `reteta.py`).

## v8.7.0 (2026-12-19) — de verificat
- [ ] Lavaliera 02: în `02_Film_Principal_30min_profil_124943` (proiect `TEST_Film_v87`) Resolve n-a pus o bucată din `20260719_2000_0148_32Float.wav`, la 631,4 s pe timeline (~10:31). De ascultat acolo și de găsit cauza (lot respins de `AppendToTimeline`, apoi respinsă și singură).
- [ ] De ce Resolve respinge tot lotul de 40 de clipuri care conține acea bucată.
- [ ] Filmul v8.7.0 n-a fost încă vizionat / ascultat.
- [ ] „Învață din montajul meu” de încercat pe un timeline editat de utilizator.

## v8.6.0 (2026-12-18) — stabil Highlights
Gata: regia vizuală, antrenarea din referințe, Highlights pe beat, Speech-uri cu lip-sync și J/L-Cut, ducking −24 dB fără pompaj sub 3 s, egalizare Speech −20 LUFS, Mute pe restul pistelor, maxim 3 decoruri pe moment. Manual actual: `Ghid_Utilizare_OrganizareMedia_v8.8.0.pdf`.

De făcut / de verificat:
- [ ] În testul din Resolve 3 clipuri video au ieșit mai scurte decât planul (ex. `C0962.MP4`, 19 cadre în loc de 43) și 3 n-au fost legate (Link). Cauza necăutată.
- [ ] Speech foarte încet: plafonul de +20 dB îl lasă la circa −23,6 LUFS în mix. Pentru egalizare completă ar fi nevoie de compresie / limiter (fișiere audio procesate).
- [ ] Vârfuri izolate la 0 dB în mix (66 de eșantioane: muzică și ultimul Speech).
- [ ] Camera sincronă nu e verificată că îl arată pe vorbitor; cadrele de reacție sunt vecine în timp.
- [ ] Best Moment pe muzică aplică încă regula TOT întreg și nu are limita de 3 decoruri.
- [ ] Fără muzică, stilul învățat dă aceeași durată (1,72 s) tuturor clipurilor lungi.
- [ ] Scorul Speech-urilor nu deosebește predica de discursuri.

## Amânat (decizia utilizatorului, 2026-12-14)
- [ ] **Numirea momentelor cu AI (Claude / cheie API Anthropic).** Butonul „🤖 Numește cu AI” din „🧭 Propune momente” e deja în program (v7.1.0), dar nu e folosit și nu a fost testat cu un apel real. Când utilizatorul vrea:
  - își face cheie API pe platform.claude.com (cont separat de claude.ai, cu credit plătit în avans și limită de cheltuieli);
  - test real pe nunta din `D:\0000 Proiect In Lucru`: numele propuse se compară cu momentele reale (atenție la Mire / Mireasă);
  - se verifică faptul că importul bibliotecii `anthropic` merge din EXE-ul instalat. Importul se face abia la apăsarea butonului și n-a fost încă rulat în EXE.
  - Până atunci, „Propune momente” se folosește fără AI: pauzele găsesc momentele, iar numele se scriu manual, după cadre. Utilizatorul l-a testat și merge.

## Observații rămase
- [ ] `media_organizer.py`: `"MIRE"` se verifică înaintea lui `"MIREASA"`, deci lavaliera miresei primește eticheta „Lav Mire”. Neschimbat, la alegerea utilizatorului.
- [ ] De verificat: un moment de după miezul nopții (ex. tort la 00:30) pare să fie sortat la începutul zilei în `cluster_by_schedule`.
- [ ] Rămas din v6: la același fps, clipurile ies cu un cadru mai scurte și se repun (lent pe nunți mari).

## Din Varianta 07.5 (2026-12-14)
- Cu „Scoate golurile” bifat, sunetele fără niciun clip deasupra merg tot la sfârșit (ca înainte); de văzut dacă utilizatorul le vrea acolo.
- Ora filmării la Sony MXF e precisă la secundă: clipurile cu TC reparat pot fi cu cel mult ~1 s pe lângă (ordinea e corectă).

## Din Varianta 07.7 (2026-12-14) — de verificat în DaVinci Resolve real
Testat doar în teste automate (`test_v77.py`); pe nunta de test momentul TOT avea o singură cameră și niciun sunet extern.
- [ ] **Highlights cu un moment TOT filmat cu două camere deodată și cu lavalieră**, pe un timeline NOU:
  - toate clipurile momentului întregi, la locul lui, camerele sincronizate una sub alta (V1, V2);
  - lavaliera tăiată cât clipurile, fără bucăți dublate, legată (Link) de clipuri; sunetul camerei sub fiecare clip.
- [ ] **Best Moment cu același moment TOT**, pe un timeline NOU, aceleași verificări.
- [ ] Același lucru cu **„Un singur track video” bifat**: bucățile pe V1, iar camerele momentului TOT tot una sub alta.
- [ ] Fereastra **Continuă / Anulează** când durata cerută e sub dublul momentelor TOT, și avertismentul în raport.

## Varianta 08 (v8.0.0, 2026-12-15) — de verificat cu Ollama real
Testat doar cu Ollama simulat (`test_v80_ai_stele.py`).
- [ ] „🤖 Recomandă stele” pe nunta de test cu `qwen3-vl:4b-instruct`: cât durează pe clip, câte stele propune, dacă propunerile au sens.
- [ ] Același lucru cu `qwen2.5vl:7b`; de comparat calitatea.
- [ ] Ciclul complet: Pune propunerile în tabel → corecturi în tab 03 → „🧠 Învață” → o a doua nuntă cu profilul (se vede efectul regulilor?).
- [ ] Scorul minim (6 din 10) și numărul de cadre pe clip (1-3) — de reglat după primele rezultate reale.
- [x] Drona cu stele intră în Highlights / Best Moment (hotărât de utilizator 2026-12-15): ⭐ / ⭐⭐ la început, ⭐⭐⭐ la final (`drone_star_items`). Dronele fără stele rămân doar în timeline-ul mare.
- [ ] Scenariul 🔵 Început / 🟡 Cuprins / 🔴 Final (Blue / Yellow / Pink): testat doar cu Resolve simulat (`test_v80_scenariu.py`). De verificat în Resolve real: citirea Clip Color (butonul 🎨 și butoanele 2 / 3), un clip colorat de mână nu e acoperit.
- [ ] Culorile automate ale momentelor nu mai folosesc Blue / Yellow / Pink (rezervate scenariului). Momentele salvate înainte cu aceste culori dau doar avertisment; de schimbat de mână în tab 01.
- [ ] 🟡 Cuprins: acum „intră sigur, la locul lui” cu bucata obișnuită (Max. segment). De întrebat dacă trebuie pus ÎNTREG (netăiat).
- [ ] „🎬 Generează Film Principal” (v8.0.0, panoul 05): rulat pe nunta reală 2026-12-16 (transcriere OK, ieșise doar biserica + dansul → reparat: fiecare moment primește o parte, biserica 7 min din momentele slujbei). De verificat în Resolve real noua variantă: dacă momentele slujbei sunt găsite pe transcrierea reală (raportul ✔ / ✘), ritmul montajului (bucăți de 5 s), lungimea filmului.
- [ ] v8.1.0 regia: de verificat în Resolve real pe noul film: Slow-Mo (50%) arată bine, sunetul dezactivat pe pista „Slow-Mo · sunet (dezactivat)”, tranzițiile / crossfade-urile puse (raportul spune câte n-au încăput), dublele scoase corect, pragurile (`dup_threshold` 0,92, panoramarea ≥ 8 px). Tăietura pe mișcare la 2 camere: testată doar simulat (nunta de test are o cameră).
- [ ] Film Principal: frazele slujbei (`ritualuri_cununie.json`) sunt scrise din textul slujbei, nu verificate pe mai multe nunți; de completat după ce greșește Whisper în realitate. Nunta catolică: netestată pe material real.
- [ ] Film Principal: 🔵 Început / 🔴 Final nu sunt încă folosite (doar 🟡 Cuprins, întreg). De întrebat dacă filmul trebuie să înceapă / să se încheie cu ele.
- [ ] Proba reală după reguli: doar 2 ⭐⭐⭐ (sărutul de la biserică a fost etichetat „ceremonie” de 4b). De refăcut analiza cu 7b pe toată nunta și de comparat.
- [ ] ⭐ se completează și cu alte categorii (detalii, pregătiri, dronă) după emoție / zâmbete / verighete; de întrebat dacă ⭐ trebuie să fie STRICT doar emoție / zâmbete / verighete.
- [ ] EXE + installer v8.0.0 neconstruite încă (primul build face un `build-env` nou în `Varianta08`).

## Varianta 08 v8.2.0 (2026-12-17) — regia vizuală, de verificat în Resolve real
- [ ] Un timeline NOU cu v8.2.0 încheiat (`02_Film_Principal_v820` rămâne pentru comparație): Întâmpinarea și Restaurantul montate din analiza vizuală (pe nunta de test nu au vorbire). Cere Ollama pornit (clipurile lor nu au fost încă analizate).
- [ ] Resolve 21.2.2 (instalat după v8.1.0): de reverificat `SetSpeed` fără ripple, `SetClipEnabled(False)` și crossfade-urile (măsurate în 21.2.1).
- [ ] Restaurantul: tortul / masa cu tortul nu are subiect propriu (AI-ul îl dă de obicei „other” → doar alternativă). De întrebat dacă trebuie subiect separat (ar cere reanaliza clipurilor).
- [x] Durata sub 25 min (proba: 20,7 min): HOTĂRÂT de utilizator — nu se lungește cu umplutură; raportul doar o spune.
- [ ] Push pe GitHub al ramurii `feature/ai-regizor` cu v8.2.0: doar la cererea utilizatorului.

## Următorul: antrenarea din filme de referință (v8.3.0 Film Principal, v8.4.0 Highlights / Best Moment)
- Planul complet: `docs/PLAN_Antrenare_din_referinte.md` (2026-12-17). Începe după v8.2.0, cu faza A-1.
