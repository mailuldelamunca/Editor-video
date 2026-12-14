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
