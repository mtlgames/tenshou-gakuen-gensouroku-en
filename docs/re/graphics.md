# Graphics text survey

Static sweep of 2305 unique TIM2 pictures (`tools/tim2.py sheets work/arc work/sweep/tim2`; `index.tsv` there maps
the numbers below to file and offset) and frame sheets of every `.PSS`. Phase 8's tours must add anything that is not here. All rows are in scope (D5) unless marked.

## Textures

| Pictures | File (under `RES/`) | Element |
|---|---|---|
| 0, 1 | `SAVE.BIN` | save / load headers |
| 2, 4 | `SYSTEM.BIN` | single-kanji stat and status icons |
| 3 | `SYSTEM.BIN` | item icons; talisman writing unreadable (likely decorative) |
| 14, 15, 21-26 | `ADVMODE/ADVFOR.BIN` | fortune buttons and results |
| 59-74 | `ADVMODE/ADVMODE.BIN` | emotion icons (single kanji) |
| 82-87 | `ADVMODE/ADVSHO.BIN` | element icons |
| 93-95 | `ADVMODE/ADVTRA.BIN` | training buttons |
| 97, 98 | `ADVMODE/ENDMODE.BIN` | end menu; logo |
| 99, 116 | `BATTLE/BATTLE*.BIN` | stat icons; battle rating header |
| 135-138 | `BATTLE/CONDITION.BIN`, `CONFIG.BIN` | victory/defeat banners; settings header and options |
| 141-142, 151-163 | `BATTLE/END.BIN`, `INTRO.BIN`, `START.BIN` | battle start/end banners |
| 166-169 | `BATTLE/STATUS.BIN` | unit setup, ability labels |
| 198, 199 | `BATTLE/TITLE.BIN` | title logo (with furigana) and title menu |
| 1229 | `BG/ABG600A.TM2` | museum floor map |
| 1390-1395 | `BG/EV0405*.TM2` | tournament bracket names |
| 1538 | `BG/OMAKE_01.TM2` | project title card |
| 1621, 1622, 1628, 1617, 1528, 1637 | `BG/*.TM2` | UI mock-ups and `見本` placeholders (probably unused: confirm) |
| 1633-1636 | `BG/TAIKEN*.TM2` | trial-version cards (probably unused: confirm) |
| 1100-1101, 1159-1162, 1227, 1270, 1273 | `BG/ABG*.TM2` | readable scenery signs and plaques |
| 1964-1992 | `EFFECT/N*.BIN` | character name cards with furigana |
| 1994-2018 | `EFFECT/ST_FONT_*`, `ST_TITLE*` | chapter-number glyphs and 12 chapter titles |
| 2100-2125 | `MAPMODE/MAPMODE.BIN` | map location labels |
| 2131-2138 | `NAME/NAMEDAT.BIN` | name-entry buttons and tabs |
| 2139-2157 | `OBJ/DAY*.TM2`, `END.TM2`, `EPEND.TM2` | time cards, `終劇`, title art |
| 2158, 2164, 2165 | `OBJ/EV0606A, N77, N78` | SFX bubble, two name plates |
| 2169-2176 | `OBJ/TIT01-08.TM2` | episode 0 title, one glyph per picture |
| 2179-2196 | `OMAKE/*.BIN`, thumbnails | extras-menu headers and items |
| 2287-2303 | `TRAMODE/TRAMODE.BIN` | training rules, HUD and ranking banners |

Kept as art (guess, revisit in phase 6): the `天` school crest on uniforms and banners, illegible background signs
(ABG020/021, 070/071, 120, 190-202, 250-252, 690-700, BG_SPORT), talismans and coin (2276, 2282).

## Video (`BATTLE/MOVIE/`, MPEG-2 PSS)

| File | Japanese burned in |
|---|---|
| `OPENING.PSS` | staff credits, title logo |
| `ENDING.PSS` | cast and staff credits (English per D3), title logo, `終劇` |
| `COMBINATION/*.PSS` (19) | combination attack names |
| `SUMMON/*.PSS` (22) | summoned-spirit names |
| `BUMPER, HEIWA, HUNKA, KAGOME` | none (Latin logos only) |

State: every row is redrawn or has a reason to stay (`gfx/rows.tsv`); recipes are `gfx/*.json` (`tools/gfx.py check`) and
`gfx/movies/*.json` (`tools/movies.py check`), and the build applies both.

New pictures go into a movie with `tools/pss.py`. Only the GOPs that show a changed frame are encoded again (ffmpeg, I pictures
at the old places, the movie's own non-intra matrix); each picture starts where its old one did, with zeros in between, so
the file size, the audio packets and the timing stay as they were.

Unchecked: any non-TIM2 texture data inside containers (the tour would show it).
