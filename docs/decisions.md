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
