# Debug tool: `tools/debug/warp.lua` (verified by `tools/debug/scenes.tsv`)

Cold boot, New Game with the default name, then the first script (`s01_op`) is swapped:

| Scene form | What it does |
|---|---|
| a `SCENES` name | menus, modes, battle screens (see the table in warp.lua) |
| `sc_<SCRIPT>` | runs `RES/SCRIPT/<SCRIPT>.BIN` |
| `map_<01-50>` | battle map formation screen (`FF 20 n-1`) |
| `ops:<hex>` | runs script command bytes (op first, no leading `FF`) |
| `str:<SCRIPT>:<hex offset>` (`str_<SCRIPT>_<hex>` in scenes.tsv) | string viewer: runs the script from that offset, in the game's own box. Start at the `FF` that opens the message (`FF 50` / `FF 56`), else no box draws |

```
python -X utf8 tools/run_skill.py emu.py "rom/<dump>" --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='str:S03_03TEIEN:ba'" --frames 4200 --sheet
```

`mode:1ac2a8` opens the extras with everything unlocked (it switches the mode struct at `gp-0x62EC` from the title menu
and makes the two flag readers, 0x1011C0 and 0x1012E0, return 1).

To look at many screens of one build, warp once and try button sequences from the savestate:

```
python -X utf8 tools/debug/explore.py build/marker.iso state shop "shop@3700" form "formation@3700"
python -X utf8 tools/debug/explore.py build/marker.iso try buy shop "circle 150 shot circle 150 shot" "down 30 circle 150 shot"
```

`SCRIPT/S02_OP_.BIN` is an unused older draft of `S02_OP` (only `DIR.TXT` names it; runs black). map_50..59
share one formation screen, so their proof shots match.

Menu, SYSTEM.DAT and ELF strings have no viewer: they are reached by their screen's scene. Texts a cold boot cannot
show are forced (`--var`, details at the top of `warp.lua`): `VIEWER=<frame>` opens the battle debug viewer (circle
wins: result screen), `SOUL=<frame>` gives everyone a soul god, `POKE={{frame,address,word},..}` writes memory. Used for
`docs/boxes.tsv`, all with `SCENE='ops:2010'` or `'ops:2000'`:
- battle popup / reward: `POKE={{7000,0x1E54E8,0x1BF1B8,4}}` copies a string to the banner while a command is chosen;
- bonus effect: `{3000,0x12F048,0x240F0001}`; battle bonus: `SOUL=3500`, `{3000,0x12F12C,0x240F0004}` and
  `{3800,0x12E9E0,0x24100008}`, then open equipment in the formation menu (shows the soul god page instead);
- formation count: `{3000,0x1310A4,0}`, item page;
- any skill in a list: copy its record over one the character has, `{3200,0xd430,0xedf8,4}` (name, Kujou's first skill in
  `ops:2010`) and `{3200,0xd468,0xcd24,1}` (description, record + 0x38); the hero's come from the set of his element (fire: 0x16c4c).

`AFFINITY=10` / `90` shows a line with a form of address in both its states (Hikawa: "you" / "Inami-kun").
Triangle on the map opens the party menu, Start the map menu, L2 the list of places.

## RAM (v2.01)

| Address | What |
|---|---|
| 0x13F3B0 | load script: a0 = path, copied to 0x1EFC18, but the loader keeps reading a0: to rename, hook the entry and repoint a0 |
| 0x1DB160 | money (u32, at most 99,999); spirit orbs at 0x1DB164 (at most 999) |
| 0x1DA27C | episode number; the shop offers "Tamagami" from episode 2 on |
| gp | 0x1E09F0 |
| 0x1405D8 | script reader loop: `00` end, `0A` newline, `FF` command, else 2-byte char |
| 0x1407E0 | command handler; jump table 0x1C52FC, script pointer `gp-0x6008` (past the `FF`) |
| 0x1DA278 | game mode word |

`python -X utf8 tools/debug/regen.py` regenerates every state (`work/states`) with a proof shot and loads the
stress saves. It writes the base save itself (`work/saves/base.ps2`) when missing. Only maps 01-30, 32-35, 50-59 exist.

## Save data

`tools/debug/save.py IN.ps2 OUT.ps2 [--money N] [--family/--given/--nick NAME]`; `tools/debug/mc.py CARD` lists or
extracts card files (528-byte pages; `write` recomputes ECC). File `BISLPM-65598/BISLPM-65598`, 103424 bytes:
`SYS1` block at 0, `SCR1` slot blocks of 0xC00 from 0x2C00. Block +4 = sum of the u32 words from +8 (ELF 0x112920),
money at +0x24 (loaded to 0x1DB160) and +0x0C (copy), +0xA76 family name (7 bytes), +0xA7D given (7), +0xA84 nickname (11).

Script commands that switch mode: `1E` effect/message, `1F len "sNN.bin" a b` map, `20 n` battle map n+1,
`21 n` shop, `22` fortune, `23 n` training, `26 02 00` chapter end (record / next / quit).
