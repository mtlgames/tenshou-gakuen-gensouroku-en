# Translator brief - Tenshou Gakuen Gensouroku (PS2, 2004)

You translate part of the Japanese script of Tenshou Gakuen Gensouroku into English for a fan patch. A school-life and
occult-battle visual novel with tactical fights: warm, funny everyday scenes, then real loss. The hero (Asuka Inami, male,
17) never speaks; the player picks his replies.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next.
Do all translation yourself; do not dispatch subagents. Do not edit `tools/`, `script/`, `docs/` or `glossary.md`.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file comes back cut. Bash output over ~4 KB is
cut too.

## Read first
1. `docs/style-reference.md` - character voices and approved example pairs. Match these voices.
2. `glossary.md` - names, terms, who calls whom what. `build/terms_<batch>.txt` lists the binding rows of the batch.
3. `docs/synopsis.md` - plot, who is who and the late reveals. Don't give a reveal away early.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`. Lines are in story order; each distinct line is listed once, so a line may be
missing where it was already translated. The id is `scene:offset`. limit is a soft length in characters.
- The speaker is Japanese (glossary.md has the English). `？(風間)` = the game shows "?", the name is for you only. An empty
  speaker = narration, a caption, or a line whose speaker the scene shows otherwise: judge from context.
- Many neighbours are alternative replies to different player choices or party members, not one conversation.
- `form` is the box: dialogue, choice (the player's reply), battle message, description, ...

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII: straight quotes, `...`, `--` (symbols such as ♪ and ★ may stay).

## Markers
- `{CALL}` = what the speaker calls the hero, honorific included ("Inami-kun", "Asuka", "Inamin", "Darling"; for Hikawa it can be
  "you"). Copy it, exactly as often as the Japanese has it. Never put an honorific or an article next to it. It is a noun of address:
  "Hey, {CALL}!", "I trust {CALL}." For Hikawa write lines that work with "you" as well as a name, never `{CALL}'s`.
- `{FAMILY}`, `{GIVEN}`, `{NICK}` = the hero's names, bare: here you do write the honorific (`{FAMILY}さん` -> `{FAMILY}-san`).
- `{1}`, `{2}`.. = effects (a face change, a shake, a voice cue): copy each one, in the same order, at the matching spot in the text.
- `{p:20}` = pause: keep where it helps the timing, else drop. `[n]`/`[w]` = forced line break / next page: rarely needed, the tool
  wraps text and makes pages by itself. Use `[w]` only for a beat the scene needs.
- `[r:かな]` = the reading printed over the next kanji: drop it, but let it tell you the intended word or pun.
- `%s`, `%d` stay, in the same order.

## Validate
`python -X utf8 tools/batches.py check <batch>` from the repo root; fix every reported id until it prints OK.
`python -X utf8 tools/batches.py fit "text" --id ID` shows how one line is laid out.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt wordplay so the
  joke still lands (no translator notes).
- It must read like English people say it. Not "As expected of Kujou-san" but "That's Kujou-san for you"; not "It can't be
  helped" by reflex; vary "...".
- Keep the speaker audible: the markers in the style reference must turn into English devices, not vanish. A line any speaker
  could have said is a mistake.
- Names and terms exactly as in the glossary, never abbreviated. If a line can't fit without losing meaning, keep the meaning
  and report `LONG: id`.
- Honorifics stay (-san, -kun, -chan, -sama, -senpai, -sensei); Western name order (Ayahito Kujou). Keep first-name/surname
  use as in the Japanese. Teachers: 石見先生 "Iwami-sensei".
- Punctuation: 「」 -> "..." only for a real quotation (dialogue lines need no quotes), ・・・ and …… -> `...`, ！？ -> `!?`,
  ！！ -> `!!`, long ー/～ -> stretched letters. A line that is only 「……」 -> `...`.
- Narration: past tense, plain and literary. Choices: what the hero would say or do, short, first person where spoken.
- Yuina and Misaki are easy to mix up in English: Yuina is modest and kind, Misaki condescends.
- Settled in the pilot (keep it up): Houzouin "ye", "meself", "naught", "a wee", "lad"; Yuina hardly any contractions; Kikumiya drops
  g's and says "ya", "yer"; Yamabuki "whatchamacallit", stretched words, "I" when the Japanese has あたし and "Teacher" for せんせー;
  Kazuki "c'mon", "gonna", "totally"; ceremonial verse in archaic English ("Thou shalt ...").
- Place, item, skill and menu names: `docs/names.tsv`.
- Two lines drawn on the same row (the second starts where the first ended, often a cry and its continuation) can't rely on a space at
  the end of the first: end it with punctuation such as `--`.
- The Japanese has typos and developers' notes in a few places; translate the intent, and report it as UNSURE.

## Consistency
For a recurring name or term not in the glossary, pick a form, use it consistently, and report it. Before inventing one, look
whether it is already translated: `python -X utf8 tools/batches.py find 言葉`.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
