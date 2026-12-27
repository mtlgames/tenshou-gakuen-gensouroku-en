# Bugs

Playtest reports of 2026-12-28 (agents, episodes 1-12, from episode-opening states). Tick `- [x]` once fixed or ruled.
`tools/release.py` fails on an open box. Raw reports: `work/playtest/sessions/epNN/report.md` (gitignored).

- [x] (fixed) Episode cards: the 話 disc's bar read as 一 after the number ("Episode X 一"): now a dot.
- [x] (fixed) Episode cards: "Episode" reached the disc's edges: smaller.
- [x] (fixed) Map: "Kikumiya-dou" and "Classroom" squeezed thin: two lines / usual size.
- [x] (fixed) Settings: the button icon covered the "R" of "Restore the default settings".
- [x] (fixed) Episode 3: the mishearing pun on "exchange student" ("ex-stench").
- [x] (fixed) Episode 5: a page opened on "huh...?".
- [x] (fixed) Episode 7: a lost line break left a stray "..." on Kaze's line.
- [x] (fixed) Episode 8: missing comma in the opening narration. Episode 9: Iwami's "Trust ... to do so".
- [x] (ruled) "... in Slot 1, formatting was successful.": the game joins a shared prefix to each result.
- [x] (ruled) Saves made from an episode-opening state show "Episode 1": the playtest warp skips the episode counter.
- [x] (ruled) Episode VII card: the "Japanese" flashing during the reveal is "Dark Clouds" squeezed by the card's
  animation; no picture on the built disc still has a Japanese original's pixels.
- [x] (ruled) Opening credits: soft patches where the Japanese credits were rubbed off a moving, textured picture; a
  tighter mask was tried and left dark blotches. Same kind as the smudges in `docs/status.md`, "Meant to be so".
- [x] (ruled) Opening movie: the carving on the gravestone (鎮守人之墓) is part of the 3D scenery.
- [x] (ruled) A Mikami line ends next to the page orb; it stays inside the measured width.
- [x] (ruled) Episode VI card: the brackets are the picture's own, spaced for a long title.
- [x] (ruled) "Kouwaen" on the map, "Kouwaen Garden" in the place list: the map label has room for the short form only.
