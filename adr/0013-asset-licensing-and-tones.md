# 0013: Assets must allow private and commercial use; five shipped tones

Status: Accepted (2026-12-08)

Amended by [0020](0020-design-system-in-code.md) (2026-12-09): two font families (Plus Jakarta Sans, Instrument Sans); Source Code Pro dropped.

Amended by [0026](0026-reminder-handlers.md) (2026-12-14): tones play through QtMultimedia and are CC0 sounds from Freesound; copying an uploaded tone into app data moves to change 09.

## Context
The owner wants private and commercial use possible. They confirmed OFL and Apache are fine for fonts and icons, and the same for tones.

## Decision
- Accepted licences: CC0/public domain, OFL, Apache 2.0, MIT; CC-BY only with attribution recorded and shown in the app (this CC-BY rule is the assistant's reading, not explicitly confirmed). Rejected: NonCommercial, NoDerivatives, share-alike/GPL, custom personal-use terms. Prefer CC0 where there is a choice.
- Every asset is recorded (source URL, author, licence) in `assets/LICENSES.md` before it is added.
- Fonts (expected OFL): Plus Jakarta Sans, Instrument Sans, Source Code Pro; fewer families is fine. Icons: exported SVGs, not the icon font (Material Symbols expected Apache 2.0). All unverified until recorded.
- Five tones ship: 1–2 chimes, one nature sound (bird), one deep xylophone/marimba-like tone, one alarm. Users can also upload their own file, copied into app data. Default tone for the 15% rule: first chime (suggested, open).

## Consequences
- Tone and font sourcing is part of changes 08 and 00.
