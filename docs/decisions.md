# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 are the owner's standing answers, given in the harness prompt on 2026-12-26.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-26 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first) |
| D2 | 2026-12-26 | Romanization source for names | official, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-26 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-26 | Abbreviations | engine work first (default), abbreviate | Skill default: engine work first |
| D5 | 2026-12-26 | Graphics text left in Japanese | none (default), list | Translate all (titles, menus, banners, cards); keep the original Japanese logo only if it has no official English version |
| D6 | 2026-12-26 | Specs and plans | need approval, pre-approved | Pre-approved, every checkpoint; commit and push to main at each phase end. Never `gh release create`, never change repo visibility: the run ends at a built, verified release zip |
| D7 | 2026-12-26 | Existing saves or savestates | - | None: build the debug tool |
| D8 | 2026-12-26 | Review agent | agent[:model[:effort]] | `antigravity:gemini-4-neon-high`, run with the skill's `review_agent.py` / `vqa.py` (replaced by D9) |
| D9 | 2026-12-26 | Review agent | - | `codex`, run with the skill's `review_agent.py` / `vqa.py`: the harness prompt's setting wins over D8 |
| D10 | 2026-12-26 | Text engine and font | half-width original font, VWF | VWF in PT Serif Bold (OFL): 52 characters a line on average instead of 40, no abbreviations (D4). Digits keep half a cell so columns line up |
| D11 | 2026-12-26 | Name entry | keep kana pages, Latin page | One Latin page; family 6, given 6, nickname 10 letters, ranking 20 (the fields of the save stay as they are). Default hero: Asuka Inami, nickname Inamin (the default fields hold 5 and 8 letters) |
| D12 | 2026-12-26 | Text no player sees | translate, leave | Left Japanese: test mode, battle debug viewer, CSV column names, save title for the console's own browser (`tools/boxes_px.py` lists them; the gate refuses English there) |

D13-D17 were made by the agent under D6 (nobody to ask); the owner may overrule them.

| # | Date | Question | Options | Decision and reason |
|---|---|---|---|---|
| D13 | 2026-12-26 | Kanji icons in 24x24 cells (stats, conditions) | leave kanji, letter tags | Letter tags (HP, ATK, PSN ...): a full word can't be read in 24 px. The one exception to D4; the words stand beside most of them |
| D14 | 2026-12-26 | Vertical chapter cards and titles | horizontal, turned | English turned 90 degrees clockwise in the same column; the number as Roman numerals, because the game puts 11 and 12 together from two pictures (X over I) |
| D15 | 2026-12-26 | Logo | keep, redraw | The art stays (no official English logo, D5); its tiny kana reading becomes "Tenshou Gakuen Gensouroku" in every picture and movie |
| D16 | 2026-12-26 | Names in the skill movies | leave, caption, redraw | Standing names are rubbed out and redrawn in English; where the kanji fly about as the effect itself (combination skills) they stay and an English caption shows |
| D17 | 2026-12-26 | Form of speaker and character names | shorter names, smaller letters | Names in full; the name plate at 18 px, battle 20, shop 20, party menu 17 (`asm/vwf.asm`) |
| D18 | 2026-12-26 | Accents of Mikami and Houzouin | as each episode's translator had it, one form | Mikami drops his g's ("goin'"); Houzouin keeps them and says "ye", but "my", never "me own" (four story reviewers heard a pirate) |
| D19 | 2026-12-26 | Credits whose reading isn't certain | leave Japanese, most likely reading | Most likely reading, marked `?` in `docs/credits.md`; the user can correct them there and in `gfx/movies/credits.json` |
| D20 | 2026-12-26 | Mottoes on the walls (classroom, dojo) | scenery stays, redraw | Redrawn in English (D5 keeps the logo only): 進取果敢 "Initiative and Daring", 光風霽月 "Clear Wind, Bright Moon", 剛毅果断 "Firm and Decisive", 意気自如 "Calm and Composed" |
| D21 | 2026-12-26 | Skill names wider than their field | short form, narrower type | Full name at three quarters of the size (D4); the place name plate has room for the full names at the usual size |
| D22 | 2026-12-27 | Typed names wider than their field (name entry, ranking) | shorter limit, narrower type | The 6/6/10/20 limits stay (D11); the name is drawn smaller until it fits (`name_fit`, `asm/vwf.asm`; six W's: size 14) |
| D23 | 2026-12-27 | Two Japanese strings that share a row, too long in English | shorter English, a break where they join | A line break where the window has a free row, else a new page (one more button press); before a voice command the page ends the first string, so voice and text stay together |
| D24 | 2026-12-27 | Release patch carries 169 MB, mostly re-encoded movie pictures (`patchaudit.py` limit 16 MB) | subtitle at runtime, leave movies Japanese, carry the re-encoded video | Carry it (agent's call, unattended): only the changed GOPs of movies with drawn text are re-encoded (ENDING 58 MB, OPENING 42 MB, combination and summon movies the rest; D5, D16). These frames hold the game's own footage under the English text: the owner should weigh that before publishing. Owner, 2026-12-28: publish as is |
