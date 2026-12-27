# Visual-QA reviewer brief - Tenshou Gakuen Gensouroku (PS2)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok` (the controller adds the game's own below):
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet.
- `scenario/` and `battle/` sheets: 14 dialogue windows of a string viewer, cut from the screen, one per tile, each with
  its last page as the game types it. The black (or one same battlefield) behind them, a missing portrait, a missing
  name plate and tiles that do not follow each other as a conversation are the viewer's doing. The orb at the lower
  right is the "press a button" light; its colour changes.
- A sentence that starts with `...`, `,` or in lower case, or that ends without a full stop, when the tile before or
  after goes on with it: long lines are cut into pages. Report a page that stops in the middle only when the break makes
  it hard to read (one word alone on the last line is worth a report).
- A last line that is a whole sentence of one word ("Right?", "Begone!") is meant; report a lone word only when its
  sentence starts on the line above.
- In battle windows the text scrolls: the last row of a tile may be the first row of the next.
- A list of choices may cover the right part of the speaker's name plate, as in the Japanese; its options are left-aligned.
- Light blue text is a thought or an emphasised line of the original.
- `menu/` and `picture/` sheets: several moments of one route, left to right, top to bottom; a half-faded or moving
  picture is caught in its animation.
- A picture's viewer leaves out windows shown on an earlier sheet, so a sentence may go on where you cannot see it.
  So with a line before a choice ("You'll drop off so fast," goes on in its last page).
- `movie/` sheets: frames of the redrawn movies, in order; fades and motion blur are the movie's. Where Japanese letters flew
  over a moving picture they are rubbed out for a few frames and leave soft smudges: fine, unless a letter can still be read.
  Kanji that fly about as a combination skill's own effect stay, with an English caption (D16). Staff and cast names are
  romanised from `docs/credits.md`.
- `record/` sheets: one skill, item or character name per tile, put into one page of the menu; the icons, numbers, rank and
  element beside it belong to the page's own entry. Versions of one skill share a description.
  An empty description is empty in the Japanese (keys, Skill 1.., Fuutenmaru, Challenge, Healing, Cheering, the potions and
  dusts of the skill list), and so is the cut text of "None"; "For %1" is filled in on the real page ("For Inami").
  `message` tiles stand in the fortune teller's window (with its Yes/No) whoever says them; "Trailokyavijaya" and 99 are samples.
  `banner`, `training`: the line at the top of a battle or training; `saved`, `episode`: the first save's place and episode;
  `effect`: a bonus of a soul god in the first row, the rows below stay; `condition`: its condition, one text in both rows.
  "Time" half under a `training` line is the training's own panel. The same screen behind every tile is the viewer's doing.
- Not "detail view not toured", because the detail is on another sheet: the album's pictures play the scenes of
  `scenario/` (OMAKE scripts); skill, item and character texts are on the `record/` sheets; a character's biography
  goes on over the numbered `extras_char_*` sheets. "7: Chrysanthemum Festival" drops "Episode" for want of room.
  Long biography pages scroll by one line, so a line shows twice; a portrait may cover the end of "Characters".
- `menu/battle_result`: the small Japanese list on the first tile is the developers' own menu, opened by our tool to end
  the battle; no player sees it. Its numbers and item name spin before they stop: a tile may catch two names in one. `record/message`: "-san, is it?" follows a name put in by the game, "Obtained ???." is so
  in the Japanese. "Tsukuyomi's Quelling" (a stage title) uses Tenshoukan's word on purpose, as the Japanese does.
- "BATTLE START" and "BATTLE OVER" read downwards, turned 90 degrees; their pieces fly in one by one.
- `menu/name*`: "AAAA" is typed by our tool to fill the fields; a full field draws its name smaller on purpose. So does a
  102-pixel box in the shop and the affinity reading ("Tamagami", "Sakakibara"). At that size an A shows little crossbar.
- "Yabe, maybe?" is a slip of the speaker in the Japanese too (矢倍 for 安倍). The stretched "TEEEEEETH!!!!" stands alone on
  its line on purpose. ". . . . . ." is a silence. "elders of the village" (郷のご老人達) are not the Elders (長老衆).
  "the rear Demon Gate" has its capitals where tenma are spoken of in the same breath. "fir--" / "--st?" is one speaker cut off by the next. An item list without items has one empty highlighted row.
- "Hades" is 冥府, "Yomi" is 黄泉: two words in the Japanese too. The chosen element icon grows over its neighbours in the
  tamagami shop, its Orbs panel opens over the character's name, and the box of "Affinity" in battle is empty while a character has no bonus: both as in the Japanese.
- `menu/plate_*`: a few lines of one speaker, started in the middle of a scene, to show the name plate.
- A tile with a blank first row: in the game the line above it is still on the screen (the text joins it).
- Several speakers under one name plate, as in the Japanese (one message quotes the others).
- An item receipt at the left edge ("Received a Groopy Plush.") where the Japanese has it there; "Tsukiyomi, the moon of
  Yomi" is a play on Tsukuyomi. The small "?" of a name plate has its dot apart.
- The game's own look, as in the Japanese: the red arrow of the party screen lies over a JOIN stamp; opened menus cover
  the rank, the TRN label and the edge of "Party Setup"; item slots with "?" are items never owned (their descriptions
  are on the `shop_*` sheets); the leftmost place of the tournament bracket is empty; name cards sit off-centre.
- Narrow description boxes wrap by themselves: one word on their last line is fine.
- Decided by the project (docs/decisions.md D14, D15): the brush-written logo 転生學園幻蒼録 stays; chapter titles are
  turned 90 degrees, their numbers are Roman numerals made of brush strokes. Shop lanterns and curtains, framed
  calligraphy and other scenery of a street or room stay Japanese.
- "Misa" is one man's nickname for Misaki, and a promotion "trial" is another event than the "bouts". The map says
  "Kouwaen", lists say "Kouwaen Garden". Hikawa calls the hero "you", in lower case.
- The crest 天 on uniforms, name plates and banners, and illegible background writing stay.
- The hero is Asuka Inami, nickname Baracchi; a character's own accent (Mikami, Houzouin) is meant.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
