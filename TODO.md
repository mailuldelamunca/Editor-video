# De făcut — Organizare Media Varianta 07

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
- [ ] Pasul următor: „🎬 Generează Film Principal (30 min)” (faster-whisper) — plan în HANDOFF.md, 2026-12-15 (15). CUDA gata (pachetele `nvidia-*` în Python 3.13). De hotărât: doar lavaliere sau și DJ; în EXE sau prin Python 3.13 separat.
- [ ] Proba reală după reguli: doar 2 ⭐⭐⭐ (sărutul de la biserică a fost etichetat „ceremonie” de 4b). De refăcut analiza cu 7b pe toată nunta și de comparat.
- [ ] ⭐ se completează și cu alte categorii (detalii, pregătiri, dronă) după emoție / zâmbete / verighete; de întrebat dacă ⭐ trebuie să fie STRICT doar emoție / zâmbete / verighete.
- [ ] EXE + installer v8.0.0 neconstruite încă (primul build face un `build-env` nou în `Varianta08`).
