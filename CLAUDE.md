# Organizare Media — Varianta 07.7 (v7.7.0)

Aplicație desktop Python/PyQt6 care importă materialul video/audio în DaVinci Resolve fără să-l copieze sau să-l mute (fișierele rămân pe disc), îl etichetează pe momente (Keywords → Smart Bins, Clip Color) și construiește timeline-uri în DaVinci Resolve Studio (sincron, highlights, Best Moment). Din v7.0.1: fiecare clip video legat (Link) de sunetele lui, fără markere pe timeline. Limba de lucru cu utilizatorul: română.

## Înainte de orice
1. Citește `TODO.md` (ce e amânat) și `HANDOFF.md` din acest folder (istoric complet; ultima secțiune, 2026-12-03, e cea mai nouă). Consultă și `C:\Users\gugum\.agents\HANDOFF.md` dacă există.
2. Lucrează DOAR în `Varianta 07.7`. `Varianta 07.6` (v7.6.0, locală, neurcată), `Varianta 07.52` (v7.5.2, locală), `Varianta 07.51` (v7.5.1, locală), `Varianta 07.5` (v7.5.0, pe GitHub), `Varianta 07` (v7.1.0), `Varianta 06` (v6.0.0), `Varianta 05` (v5.0.3), `Varianta 04` (v4.0.1) și `Varianta 03` (v3.3) rămân neatinse ca referință.
3. La finalul unei sesiuni de lucru adaugă la `HANDOFF.md` o intrare datată, semnată cu platforma și cu „Ultimul task: …”. Nu șterge istoricul.
4. Proces cerut de utilizator: citește-i datele, fă un rezumat al înțelegerii, începe doar când scrie „Analizează” (sau confirmă clar).

## Structură
- `moment_detect.py` — „Propune momente”: blocuri după pauzele de filmare (`detect_blocks`), cadre cu ffmpeg în %LOCALAPPDATA% (`extract_frames`), nume din imagini cu Claude (`name_blocks_with_claude`, `claude-opus-5-5`, JSON schema, fallback la refuz).
- `propose_dialog.py` — fereastra „🧭 Propune momente” + cheia API criptată cu DPAPI.
- `help_text.py` — textul ferestrei Help / Ajutor (HTML, română + engleză). Actualizează-l când se schimbă fereastra.
- `app_gui.py` — fereastra PyQt6, thread-uri (scanare / organizare / timeline), butonul Anulează, fișierul Momente (butonul „Din fișierul Momente”).
- `media_organizer.py` — scanare, clustering pe momente, `media_tags` (Keywords + culoare pe fișier, `WOW_KEYWORD`), `MomentCluster.timeline_mode`, `find_moments_file` / `parse_moments_text`, `OperationCancelled`.
- `resolve_timeline.py` — planul timeline-ului (sync TC / waveform GCC-PHAT / combinat, aliniere fină audio) și construirea în Resolve (`build_plan`, `build_in_resolve`, highlights, best moment), `tag_in_resolve` (import în rădăcină + Keywords + culori + bin `Timelines`), `moment_plan` (timeline pe moment: Sincronizat / Lipite).
- `build.ps1`, `installer.iss` — EXE (PyInstaller, generează și `.spec`-ul) + installer (Inno Setup). Ieșirea e în `dist\`.
- Teste: `test_moments.py`, `test_ltc_channels.py`, `test_proxy_filter.py` (rulează cu `python <fișier>`), `test_timeline_plan.py` (trece din 2026-11-28; așteaptă audio extern întreg și plafonul Best Moment de 4 s), `test_resolve_cancel.py` (anularea în Resolve, cu Resolve simulat; cazul GUI rulează doar în Python 3.14 cu PyQt6).
- `test_propune_momente.py` (v7.1.0; fereastra doar în 3.14): blocuri, cadre, Claude simulat, cheia criptată, tabelul. Nu apelează API-ul real.
- `test_program_salvat.py` (v7.0.2, doar Python 3.14): salvarea/revenirea tabelului de momente, sincronizarea tab 02 → 01, Momente.txt, Help. Testele GUI se rulează cu `APPDATA` pus pe un folder temporar, ca să nu atingă salvarea reală a utilizatorului.
- `test_v80_ai_stele.py` (v8.0.0, Varianta 08): stele AI local (Ollama simulat), învățarea, datele separate de 07.
- `test_v80_film.py` (v8.0.0): Film Principal (Whisper simulat + `tiny` real pe GPU dacă Python 3.13 îl are).
- `test_v80_scenariu.py` (v8.0.0): Drona cu stele în Highlights / Best Moment, scenariul Început / Cuprins / Final, citirea culorilor din Resolve (simulat).
- `test_v77.py` (v7.7.0): momentele TOT și „Un singur track video” în Highlights / Best Moment, avertismentul de durată.
- `test_v76.py` (v7.6.0): stelele în Highlights / Best Moment (prioritate, început, sfârșit, bucata în jurul cadrului).
- `test_v75.py` (v7.5.0): salturi de TC la o cameră (`_tc_jumps`), căsuța „Scoate golurile dintre filmări” (`close_gaps`, `_close_gaps`).
- `test_drona_durata.py` (Varianta 05): folderul Drona, plasarea lipită, durata totală; partea de fereastră doar în Python 3.14.

## Varianta 08 — ramura `feature/ai-regizor` (început 2026-12-15)
- Folder: `D:\Proiecte AI\Varianta 08` = clonă Git a repo-ului public `mailuldelamunca/Editor-video`, ramura `feature/ai-regizor`, pornită din `main` = v7.7.0 (commit 239baa2).
- Lucrează DOAR pe această ramură, în acest folder. `main` (v7.7.0) și folderele `Varianta 07.x` de pe Desktop rămân neatinse; sesiunea veche de lucru rămâne pe `C:\Users\gugum\Desktop\Organizare_Media-11`.
- Repo PUBLIC: fără media, cadre cu oameni, chei sau nume de clienți. Commit-uri cu `-c user.name=mailuldelamunca -c user.email=mailuldelamunca@users.noreply.github.com`.
- Hotărât (2026-12-15): (1) TOATE datele lui 08 în `Varianta08` — `app_paths.py` (`roaming_dir` = %APPDATA%, `local_dir` = %LOCALAPPDATA%): `program_momente.json`, `cadre`, `planuri`, `cheie_anthropic.bin`, `recomandari_stele.json`, `raport_stele.txt`, `profil_gusturi.json`, `setari_ai_stele.json`, `build-env`. 08 NU scrie nimic în `Varianta07`; doar „📂 Preia din 7.x (doar citire)” (tab 01, `import_from_07`) citește `legacy_store_path_07()`. (2) v8.0.0: EXE `OrganizareMedia-Varianta08-v8.0.0.exe`, AppId nou `{F5B8F56E-4C10-4924-9BB4-9A60711A951E}`, instalare `%LOCALAPPDATA%\Programs\Organizare Media Varianta 08`. (3) „AI regizor”, primul pas = stele recomandate de AI LOCAL, gratuit (Ollama, `http://localhost:11434`, RTX 4070 Ti Super 16 GB), fără API plătit.
- `modul_ai_stele.py` (fără PyQt): `recommend_stars` (1-3 cadre/clip prin `moment_detect.cached_frame`, cache comun cu „Propune momente”; ⭐⭐ început / ⭐⭐⭐ final / ⭐ WOW; scor minim 6; Drona sărită — nu intră în Highlights/Best Moment), `report_text`/`write_report`, `proposals` (nu înlocuiește stelele puse de om), `learn_from_corrections` (compară propunerile cu `folders[...]["wow"]`; regulile calculate `compute_rules` + `reguli_ai` scrise de model; o nuntă învățată din nou se înlocuiește), `profile_prompt` (intră automat în instrucțiuni). Modele: implicit `qwen2.5vl:7b` (de la 2026-12-15, cererea utilizatorului), alternativ `qwen3-vl:4b-instruct` (combo în tab 03, ținut minte). Instrucțiunile, schema JSON și categoriile sunt în ENGLEZĂ (`CATEGORIES`, chei ca `details`, `kiss`); raportul le traduce (`category_ro`); cheile vechi în română se acceptă (`OLD_CATEGORIES`, `norm_category`).
- `select_stars` (cele 5 reguli ale utilizatorului, `SELECTION`): max 60 clipuri cu stele / nuntă și 8 / moment, după scor; același subiect (categorie) în 90 s de la primul clip al grupului = doar cel mai bun; „neclar / blur / mișcat / blurry / shaky” în motiv = scor −3 și fără stele; ⭐⭐ max 6 (details / venue / drone, din momente „Pregătiri / Drona / Locație”), ⭐⭐⭐ max 6 (fireworks / dance / party / kiss, după mijlocul zilei), ⭐ restul (întâi emotion / smiles / rings). Drona e ANALIZATĂ (cererea utilizatorului), dar stelele de pe Drona NU ajung încă în Highlights / Best Moment (regula veche a timeline-urilor, neschimbată).
- Proba reală (2026-12-15, nunta din `D:\0000 Proiect In Lucru`): 4b = 519 clipuri în 35 min (4 s/clip), 263 stele înainte de reguli (prea generos); 7b pe 40 de clipuri: 8 stele, 3,5 s/clip. După reguli: 50 de stele (⭐⭐ 6, ⭐⭐⭐ 2, ⭐ 42), puse în `program_momente.json` al lui 08 (momentele copiate din 07, doar citit).
- Tab 03, rândul „🤖 AI local”: Model, „Doar clipurile fără stele”, „🤖 Recomandă stele” (`AiStarsThread`, Anulează păstrează ce s-a analizat), „📥 Pune propunerile în tabel”, „📄 Raport”, „🧠 Învață din corecțiile mele” (`AiLearnThread`; cere ca propunerile să fi fost puse în tabel).
- Scenariul omului peste AI (v8.0.0): `MediaFile.scene_role` = "inceput" / "cuprins" / "final" (`ROLE_COLORS` Blue / Yellow / Pink în Resolve; Pink fiindcă Resolve nu are roșu). Tab 03, coloana „🎬 Scenariu (peste AI)” + „🎨 Citește culorile din Resolve” (`read_roles_from_resolve`, Resolve are ultimul cuvânt). `tag_in_resolve` citește culoarea înainte s-o scrie și nu acoperă culoarea de scenariu, cu excepția clipurilor alese în tab 03 (`scene_role_fixed`). Salvat în `folders[...]["rol"]` (`"-"` = scos de om). În `_take_star_clips`: 🔵 primele, apoi ⭐⭐; 🔴 ultimele, după ⭐⭐⭐; 🟡 rămâne în momentul lui și intră sigur (`forced` în `_fit_to_duration`); ⭐⭐ / ⭐⭐⭐ devin neobligatorii când omul a ales acel capăt. Culorile automate ale momentelor nu mai folosesc Blue / Yellow / Pink (`DEFAULT_COLOR_SEQUENCE`, preseturile). Test: `test_v80_scenariu.py`.
- „🎬 Generează Film Principal” (v8.0.0, panoul 05; cererea utilizatorului): `film_principal.py` (în EXE, fără Whisper) + `transcriere_whisper.py` (rulat SEPARAT prin Python 3.13 cu `-I -X utf8`, NU e în EXE; pus lângă EXE cu `--add-data` și în installer). Transcrie Lavaliere + Recorder_DJ (ambientalul NU), faster-whisper `large-v3`, CUDA float16 (DLL-urile din `site-packages\nvidia\*\bin`, adăugate cu `os.add_dll_directory`), sunetul decodat cu ffmpeg pe bucăți de 20 min (PyAV-ul instalat nu merge cu faster-whisper 1.2.1). Cache în `%LOCALAPPDATA%\OrganizareMedia\Varianta08\transcrieri` (doar local: vorbele clienților). Planul: blocuri vorbite (pauză < 1,5 s, margine 0,3 s) + OBLIGATORIU momentele cheie după nume (`KEY_MOMENT_RE`: dans, vals, tort, artificii, buchet, jartieră) + 🟡 Cuprins ÎNTREGI; scorul alege blocurile până la ținta de 25–30 min; V1 cu camerele alternând la capăt de frază (4–10 s), sunetul extern continuu. Timeline NOU `02_Film_Principal_30min`. Măsurat: large-v3 pe 4070 Ti SUPER = ~150× timp real. Test: `test_v80_film.py`.
- Film Principal, alegerea (2026-12-16, după proba reală: ieșise doar biserica + dansul, nunta are O SINGURĂ cameră și fără DJ): fiecare moment primește o parte (`choose_intervals`). Obligatorii: momentele cheie + 🟡. Biserica (`is_church`: biseric/cununi/slujb/ceremon, nu „civil”) = `church_seconds` 7 min din momentele slujbei găsite în transcriere (`church_intervals`, `find_ritual`, potrivire fără diacritice + aproximativă `difflib`), după `ceremony` auto / ortodoxa (și greco-catolică) / catolica (`guess_ceremony` după `semne`). Listele: `DEFAULT_RITUALS` + `ritualuri_cununie.json` în `roaming_dir` (completabil; `_merge_rituals` păstrează frazele utilizatorului și le adaugă pe cele noi din program); pasul `final` = ultimele 30 s din biserică. Celelalte momente: `_water_fill` după minutele filmate, cel mult 1/3 (1/2 dacă filmul ar ieși sub 27 min, cererea utilizatorului); întâi vorbirea lor (≤ 50% din partea lor), apoi `_montage` (bucăți ~5 s, întâi cele cu stele în jurul `wow_at`, apoi răspândite). Panoul 05: „Cununie”, „Biserica” (min), „✏ Cuvintele slujbei”. O singură cameră → raportul o spune.
- Test: `test_v80_ai_stele.py` (Ollama SIMULAT cu un server local + Ollama oprit; fereastra doar în 3.14; verifică și că `Varianta07` rămâne neatinsă). Ollama REAL netestat încă.

## Descrierea simplă a programului (cerința utilizatorului, 2026-12-15)
- `Descriere_Simpla_Program.txt` (română + engleză, pas cu pas, fără etape sărite) descrie ce face programul.
- La FIECARE update de acum încolo: actualizeaz-o (funcțiile noi, versiunea din antet) și include-o peste tot: în folderul variantei noi, în installer (`installer.iss`, secțiunea [Files]), în repo-ul GitHub și ca fișier atașat la release.

## Reguli de proiect
- Drona: recunoscută după numele folderului, nu după fișier (`is_drone`). În v7 e un Keyword „Drona” (Smart Bin), nu folder. Toată în timeline-ul principal (`append_drone`); nu se sincronizează. Din v8.0.0 (cererea utilizatorului, 2026-12-15) clipurile din Drona CU STELE sau cu rol de scenariu intră și în Highlights / Best Moment (`drone_star_items` → `extra`): ⭐ / ⭐⭐ / 🔵 / 🟡 la început, ⭐⭐⭐ / 🔴 la final, fără sunetul altor surse. Cele fără stele, nu.
- Durata din 03/04 = tot timeline-ul (`highlight_total_seconds`, `best_total_seconds`); „Max. segment” = o bucată dintr-un clip; minimul e 1,5 s. `None` = comportamentul vechi (toate clipurile).
- v7: NICIODATĂ nu copia/muta materialul pe disc; doar import în Resolve. Media Pool: clipurile în rădăcină + un singur folder `Timelines` cu toate timeline-urile. Momentele = Smart Bins automate pe Keywords (Resolve 21 le creează singur în Smart Bins › Keywords; verificat 2026-12-13).
- Un singur obiect `resolve` pe toată rularea: clipurile luate printr-o conexiune nu pot fi puse pe timeline prin alta (`AppendToTimeline` întoarce 0, fără eroare).
- Proxy-urile camerelor nu se folosesc ca material și nu intră pe timeline.
- Nu atinge timeline-urile existente din Resolve (SyncronV18 etc.); creează unele noi cu alt nume (ex. SyncronV19).
- Fișierul `Momente`: nume case-insensitive, linii `ORA:MIN Nume` sau `AAAA:LL:ZZ:HH:MM:SS - Nume`.
- Anulare: confirmările au „Anulează” implicit; operațiile lungi verifică un flag `cancelled`. „Anulează” oprește ce rulează în acel moment, inclusiv construirea în Resolve (între loturile de 40 de clipuri); timeline-ul nou neterminat rămâne `<nume>_ANULAT` (alegerea utilizatorului: se păstrează, nu se șterge).
- „Ora telefonului” = fișierul text `Momente` (deja făcut). Speech-to-text NU e cerut.
- AI (Numește cu AI): nimic nu pleacă la Anthropic fără click explicit al utilizatorului; pozele conțin oameni (clienți). Cheia nu se scrie niciodată în clar și nu se cere în chat.

## Mediu (PC-ul utilizatorului, Windows)
- Python 3.13 (numpy, Pillow): `C:\Users\gugum\AppData\Local\Programs\Python\Python313\python.exe`. PyQt6 e în Python 3.14 (teste GUI) și în mediul de build.
- Mediu build: `%LOCALAPPDATA%\OrganizareMedia\Varianta07\build-env`. `build.ps1` se rulează cu `powershell -File` (din PowerShell direct, stderr-ul PyInstaller oprește scriptul).
- ffmpeg: `C:\Users\gugum\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe`. Inno Setup 7: `%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe`.
- Apelurile de scripting în Resolve sunt limitate la 60 s: joburile lungi se pornesc detașat și se verifică într-un jurnal.

## Backup GitHub
Repo PUBLIC (din 2026-12-14) pentru Varianta 07: `mailuldelamunca/Editor-video` — nu urca acolo media, cadre cu oameni sau chei (`main` + release-uri cu EXE/installer), clona `%LOCALAPPDATA%\Temp\EditorVideo-repo`. După schimbări în `help_text.py`: `python export_help.py` (refacere `HELP.md`). Iconița: `assets/ICON_SOURCE.txt`.

Repo privat `mailuldelamunca/Organizare_Media-11`, ramura `backup/varianta-06-v6.0` (doar surse, fără `dist/`, `build/`, EXE). Ramura `main` nu se atinge. Mesajele de commit se încheie cu liniile `Co-Authored-By` ale sesiunii. Folderul de lucru nu e repo Git: se urcă din clona `%LOCALAPPDATA%\Temp\OrganizareMedia-Backup-V04` (se copiază sursele din `Varianta 05` în `Varianta 05/` din clonă; ramura Variantei 04 este `backup/varianta-04-sync-v4.0`).

## Starea la 2026-11-28
- Sincron reparat (momentul teal: decalaj maxim 1,48 s → 0,04 s în SyncronV19).
- Momente + Anulează + v4.0.0 implementate; EXE și installer construite.
- v4.0.1: „Anulează” oprește și construirea în Resolve; `test_timeline_plan.py` reparat.
- Rămas: testarea manuală a butoanelor în fereastra reală și o anulare reală în Resolve (testată doar cu Resolve simulat); 11 vs 12 piste audio în SyncronV19 (neinvestigat).

## Starea la 2026-12-03
- Varianta 05 v5.0.1: Drona și durata totală, implementate și testate; EXE și installer construite; test mic reușit în Resolve real.
- v5.0.1: clipurile dintre 06:00 și 12:00 rămân în ziua evenimentului; doar cele dinainte de 06:00 pot fi socotite „a doua zi” (`NIGHT_END_HOUR`). Varianta 04 are încă regula veche (ora 12).
- v5.0.1: TC-ul „Rec Run” al camerei (nu e oră) e detectat și ignorat (`_rec_run_groups`); axa timeline-ului acoperă 24 h, fără poziții tăiate la 0; clipurile fără TC se aliniază individual după sunet când potrivirea e sigură.
- v5.0.2: ceasul fiecărui recorder se măsoară din sunet pe toată ziua (`_correct_clocks`, `_measure_clocks`), chiar dacă e greșit cu ore; contează acordul dintre clipuri, nu cel mai mare vârf. Apoi toate clipurile și înregistrările se potrivesc împreună (`_settle_together`). Valabil la Waveform și TC + Waveform. Test: `test_ceasuri.py`.
- v5.0.3: imediat după scanare, `correct_moments` (în `ClockThread`) mută înregistrările cu ceas greșit în momentul real, deci tabelul, folderele, `00_MOMENTE_WOW` și timeline-ul folosesc aceleași momente. `MediaFile.clock_offset` = secunde până la ora camerei; `start_time` rămâne cel din fișier. „Anulează” sare peste verificare.
- Varianta 06 v6.0.0: `arrange_main` (doar timeline-ul mare) lasă fiecare sursă de sunet întreagă sau o taie cât clipurile (`cut_audio_sources`, căsuțe în fereastră) și pune compact, înaintea dronei, sunetele fără video și clipurile fără sunet și fără timecode. Highlights și Best Moment se fac tot din planul neschimbat al lui `build_plan`. Test: `test_sunet.py`.

## Starea la 2026-12-13
- Varianta 07 v7.0.0: fără folder destinație / metodă de scriere; import + Keywords + Clip Color; folder unic `Timelines`; per moment „Fără timeline” / „Sincronizat” / „Lipite”. Test: `test_momente_v7.py`. Detalii în HANDOFF.md.

## Starea la 2026-12-14
- v7.0.2: tabelul de momente (tab 01) se salvează automat pe folder sursă în `%APPDATA%\OrganizareMedia\Varianta07\program_momente.json` și revine la pornire; tab 02 → tab 01; „💾 Salvează în fișierul Momente”; Help RO/EN (F1). Prima pornire = preset Nuntă.
- Test de detectare automată a momentelor (doar citire, nunta din D:): `test_detectare_momente\RAPORT.md`. Pauzele ≥15 min dau momente bune; numele vin din recunoașterea imaginii (încă neimplementată în program).
- v7.1.0: „🧭 Propune momente” (moment_detect.py + propose_dialog.py), `anthropic==2.20.0` în requirements. Pe nunta din D: 8 momente corecte la pragul de 15 min; numirea AI reală NETESTATĂ (doar cu client simulat).

## Varianta 07.5 (v7.5.0, 2026-12-14)
- Folder separat, copiat din Varianta 07 (v7.1.0 rămâne neatinsă). EXE `OrganizareMedia-Varianta07.5-v7.5.0.exe`, installer separat (alt AppId), instalare în `%LOCALAPPDATA%\Programs\Organizare Media Varianta 07.5`. Datele salvate (`%APPDATA%\OrganizareMedia\Varianta07`) sunt comune cu 7.1.0.
- `_tc_jumps` (în `build_plan`, la TC / TC + Waveform): clipurile unei camere al căror TC − ora filmării se abate cu peste 2 min de diferența obișnuită a camerei primesc TC-ul din ora filmării + diferența obișnuită (doar în plan; Start TC-ul din Resolve NU se schimbă). Cazul real: FX6, Workshop0117–0124 cu TC cu 1 h 54 min în urmă au ajuns pe V2 peste alt moment.
- `close_gaps` (căsuță în panoul 02, NEBIFATĂ implicit, cerința utilizatorului): în timeline-ul mare scoate golurile în care nu filmează nicio cameră; blocurile (clipuri care se ating/suprapun) se lipesc în ordinea filmării; sunetele externe se taie cât clipurile și primesc `link_key` = clipul lor. Highlights, Best Moment și timeline-urile pe moment nu se schimbă.
- `show_report` (app_gui.py): rapoartele de la final (timeline, import, anulare, erori) într-o fereastră cu scroll, redimensionabilă, cu „Copiază”.

## Varianta 07.51 (v7.5.1, 2026-12-14, NEURCATĂ pe GitHub — cererea utilizatorului)
- „Propune momente”: 7 cadre pe moment (`FRAMES_PER_BLOCK`), răspândite pe timpul filmat (`frame_points`; la mai multe camere deodată, pe rând), fiecare cu ora lui (`Block.frame_info`, `Frame`). La Claude pleacă tot 3 pe moment (`ai_frames`).
- Click pe un cadru → „✂ Începe un moment nou de la acest clip” (`detect_blocks(..., splits)`, `Block.split_by_user`); „⟲ Anulează împărțirile mele”; dublu-click = mărește. Ora momentului nou = începutul clipului ales.
- Pauza minimă coboară la 1 min (era 3). Pe nunta de test: 15 min → 3 momente, 5 min → 6, 1 min → 40.
- Instalare separată: AppId nou, `Organizare Media Varianta 07.51`, EXE `OrganizareMedia-Varianta07.51-v7.5.1.exe`.

## Varianta 07.52 (v7.5.2, 2026-12-14) — se urcă pe GitHub doar după verificarea utilizatorului
- „Propune momente”: rândurile vin DEBIFATE; buton „☑ Selectează tot” / „☐ Deselectează tot” (`toggle_all`). Bifat = aici începe un moment; nebifat = se lipește de momentul bifat dinainte; primul rând e oricum început.
- Bifele (`chosen`) și numele/descrierile (`memo`) se țin minte după primul clip al rândului (`block_key`) și rămân la „Recalculează”: un rând bifat devine împărțire forțată la orice pauză (`detect_blocks(..., split_paths | chosen)`), afișat „✂ început ales de tine”.
- Reparat: după „Recalculează” cât încă se scoteau cadre, semnalele rulării vechi ajungeau în tabelul nou (`_stop_frames` le deconectează, `_show_frames` verifică `sender()`, `clearContents`).

## Varianta 07.6 (v7.6.0, 2026-12-14) — include 07.51 + 07.52; se urcă pe GitHub după verificarea utilizatorului (07.51 și 07.52 rămân locale)
- Stele pe clip: `MediaFile.wow_stars` (0-3) + `wow_at` (secunda cadrului marcat); `set_wow_stars`, `stars_of`, `STAR_TEXT` în media_organizer. Orice stea = WOW (verde, „00 MOMENTE WOW”, ca Shot Mark-ul FX6, care dă ⭐).
- Se pun în „Propune momente” (☆ pe fiecare cadru: click ☆ → ⭐ → ⭐⭐ → ⭐⭐⭐ → ☆) și în tab-ul 03 (alegere —/⭐/⭐⭐/⭐⭐⭐). Se țin minte pe folder în `program_momente.json` → `folders[...]["wow"] = {cale: [stele, secunda]}` și revin după fiecare scanare (`_apply_saved_wow`).
- Highlights / Best Moment (`_take_star_clips`, `_with_star_zones`, `_fit_to_duration(fixed)`, `_piece_offset`): ⭐ = prioritate la durata totală; ⭐⭐ = zona „⭐⭐ Început” înaintea momentelor; ⭐⭐⭐ = zona „⭐⭐⭐ Final” după ele (intră sigur, o singură dată, în ordinea filmării); bucata se ia în jurul cadrului marcat. Timeline-ul mare și cele pe moment nu se schimbă.

## Varianta 07.7 (v7.7.0, 2026-12-14) — include 07.6; se urcă pe GitHub după verificarea utilizatorului (07.6 rămâne locală)
- „Un singur track video” (căsuțe în panourile 03 și 04, NEBIFATE implicit): `highlight_single_track` / `best_single_track`. Bifat: toate bucățile pe V1 (sunetul camerei pe A1), sunetele externe pe pistele lor.
- Momentul „TOT” (`MomentCluster.keep_whole`, `TimelineOptions.whole_moments`): căsuță în tab 02 (coloana 9) și în „Propune momente” (lângă „Folosește”; un rând nebifat cu TOT face TOT momentul în care se lipește). Se ține minte pe folder în `folders[...]["moments"][nume]["whole"]`.
- În Highlights / Best Moment (`_whole_layout`): toate clipurile întregi, la locul lor în ordinea zilei, pauzele fără nicio cameră scoase (`_close_gaps`), camerele simultane una sub alta (culoare/piste suplimentare „Video N” la nevoie, și în modul un singur track), sunetul camerei sub clip, sunetele externe tăiate cât clipurile și legate (`link_key` „TOT·nume·blocN”). Nu dau și nu primesc clipuri (donarea se face doar între momentele active).
- Durata: fiecare TOT se socotește `whole_count_seconds` = 10 s; restul duratei cerute merge la celelalte momente. Sub dublul sumei → `whole_moment_warning`: fereastră Continuă / Anulează înainte de construire + avertisment în plan (raport).
- ⭐⭐ / ⭐⭐⭐ dintr-un moment TOT respectă regula stelelor (pleacă la început / sfârșit); ⭐ rămâne întreg în moment. Scris și în Help.
- Instalare separată: AppId nou, `Organizare Media Varianta 07.7`, EXE `OrganizareMedia-Varianta07.7-v7.7.0.exe`.
