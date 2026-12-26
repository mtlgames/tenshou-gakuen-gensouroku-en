# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/PT_Serif-Web-Bold.ttf` | ParaType PT Serif, Google Fonts (`ofl/ptserif`) | OFL 1.1 (`fonts/PT_Serif-OFL.txt`) | yes, as rendered glyphs | all game text (`tools/font.py`) | rendered at 21 px with a soft outline; pictures (`gfx/`) |
| `fonts/KaushanScript-Regular.ttf` | Pablo Impallari, Google Fonts (`ofl/kaushanscript`) | OFL 1.1 (`fonts/KaushanScript-OFL.txt`) | yes, as rendered glyphs | brush lettering in pictures and movies (`gfx/`) | none |
| `fonts/BarlowCondensed-Bold.ttf` | The Barlow Project Authors, Google Fonts (`ofl/barlowcondensed`) | OFL 1.1 (`fonts/BarlowCondensed-OFL.txt`) | yes, as rendered glyphs | labels under 14 px in pictures (`gfx/`) | none |
