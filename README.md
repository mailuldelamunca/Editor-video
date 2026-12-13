# Editor video — Organizare Media (Varianta 07, v7.1.0)

Aplicație desktop pentru Windows (Python / PyQt6) care pregătește materialul unei nunți sau al unui botez în **DaVinci Resolve Studio**:

- importă clipurile și sunetele **fără să le copieze sau să le mute** (fișierele rămân pe disc);
- le împarte pe **momente** (Keywords → Smart Bins, culoare pe moment, „00 MOMENTE WOW”);
- face timeline-uri sincronizate (timecode + waveform): Sincron, pe momente (Sincronizat / Lipite), Highlights și Best Moment, cu fiecare clip legat (Link) de sunetul lui;
- **🧭 Propune momente**: găsește singur momentele după pauzele de filmare și arată câte 3 cadre din fiecare;
- tabelul de momente se salvează automat; Help complet în română și engleză (F1).

## Instalare
Installerul și executabilul sunt la **Releases**. Detalii în `INSTALARE.md`.

## Build
`powershell -NoProfile -ExecutionPolicy Bypass -File build.ps1` → `dist\` (PyInstaller + Inno Setup). Detalii pentru dezvoltare în `CLAUDE.md`, istoric în `HANDOFF.md`, ce e amânat în `TODO.md`.

Licențe terțe: `THIRD_PARTY_NOTICES.txt` (FFmpeg GPLv3, PyQt6 GPLv3).
