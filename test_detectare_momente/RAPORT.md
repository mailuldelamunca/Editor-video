# Test: poate programul să recunoască singur momentele? (2026-12-14)

Testul a fost **doar de citire** pe `D:\0000 Proiect In Lucru`: 574 de fișiere, dintre care 520 video (Sony FX3) și 34 de sunete (lavaliere, ZOOM H6, ZOOM M3). Folderul Drona nu a intrat în calcul. Nu s-a scris nimic în folderul media.

## Metoda
1. **Pauzele de filmare.** Am căutat momentele în care toate camerele au fost oprite. Cu o pauză de cel puțin 10 minute ies 10 blocuri. Cu cel puțin 15 minute ies 8, pentru că se lipesc #4+#5 și #6+#7.
2. **Recunoașterea imaginii.** Din fiecare bloc am luat primul, mijlocul și ultimul clip și i-am pus numele după cadre. Pozele sunt `strip_NN.jpg`.

## Rezultat (pauză ≥ 10 min)

| # | Ora | Clipuri | Pauză înainte | Ce se vede (recunoaștere vizuală) |
|---|-----|---------|---------------|-----------------------------------|
| 01 | 11:30–12:24 | 81 | – | **Pregătiri MIREASĂ**: detalii „BRIDE”, rochia, invitațiile |
| 02 | 12:49–13:32 | 61 | 25 min | **Pregătiri MIRE**: costum, papion, mirele se îmbracă |
| 03 | 14:02–14:06 | 7 | 29 min | Plecarea după mireasă, afară, cu lăutarii |
| 04 | 14:39–15:29 | 74 | 33 min | **Luatul miresei**: mireasa cu domnișoarele de onoare, mirele îi pune butoniera |
| 05 | 15:39–15:42 | 1 | 10 min | Plecarea de la bloc (un singur clip; ar intra în #04) |
| 06 | 16:12–17:17 | 202 | 30 min | **Cununia religioasă** în biserică |
| 07 | 17:29–17:33 | 6 | 11 min | Ieșirea din biserică, poza de grup (ar intra în #06) |
| 08 | 18:15–18:41 | 63 | 42 min | **Ședința foto** în parc |
| 09 | 19:38–19:45 | 22 | 58 min | **Restaurant**: detalii sală, candy bar |
| 10 | 21:27–21:31 | 3 | 102 min | **Dansul mirilor** (fum, artificii reci) |

## Concluzii
- **Despărțirea pe ore** după pauze merge bine pe nunta asta. Cu pragul de 15 minute ies 8 momente curate, cu ora exactă de început. Butonul „⚡ Preluare Automată din Fișiere” face deja asta, dar dă nume generice.
- **Numele potrivite** le dă recunoașterea vizuală. Pe nunta asta ar fi prins inversarea Mire / Mireasă: presetul are Mire la 11:00 și Mireasă la 12:30, dar în realitate mireasa s-a pregătit prima.
- **Limite:**
  - Două momente lipite fără pauză, de exemplu intrarea în sală urmată imediat de primul dans, rămân un singur bloc.
  - Blocurile mici de 1–6 clipuri trebuie lipite de vecinul lor.
  - Recunoașterea imaginii are nevoie de un serviciu AI (cheie API, cost mic) sau de un model local instalat.
- **Pas următor posibil:** un buton „🧭 Propune momente”. Ar face blocuri după pauze, ar lipi blocurile mici și ar da nume din cadre. Rezultatul ar ajunge în tabelul din tab-ul 01, unde utilizatorul îl corectează.
