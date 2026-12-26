# Disc and archives

## Disc (verified: `tools/iso9660.py list`)

| File | LBA | Bytes |
|---|---|---|
| `SYSTEM.CNF` | 285 | |
| `SLPM_655.98` | 286 | 903612 |
| `MODULES/*.IRX` | 728-1055 | |
| `IMAGE.BIN` | 1056 | 1928929280 |
| `DUMMY.` | 942916 | 104857600 (padding) |

The executable opens `\IMAGE.BIN;1` through the ISO directory (string in the ELF). No earlier patch is known.

## Rebuilding the disc (verified: `tools/build.py`, byte-identical)

`dumps2iso -n` + `mkps2iso` with `tools/disc.xml`. `dumps2iso`'s own XML drops the trailing dot of ISO9660 `DUMMY.`
(UDF calls the same file `dummy`), so disc.xml says `dummy.` and `build.fix_udf_dummy` restores the UDF name.

## IMAGE.BIN = ARC (verified: `tools/arc.py`, `tests/test_recon.py`)

`"ARC "`, u32 count (5550), u32 header end (0x388FC), u32 0; count x (u32 name offset, u32 sector, u32 size, u32 0);
NUL-terminated cp932 names. Offsets and sectors are relative to the start of `IMAGE.BIN`; data starts at sector 114.
Layout (verified: identity build, `tests/test_build.py`): names in table order, data in table order from the first
sector after the header, each entry zero-padded to 2048, no gaps (`arc.pack` rewrites it).
Entries are uncompressed. The game asks for files by path (`res/...`), so files can be resized and moved if the table
is rewritten (guess until the phase-5 build proves it in game). `RES/DIR.TXT`, `*.TXT` logs and `SKILLCHECK.EXE` are
developer leftovers.

## Sub-containers (guess, from headers)

- `SYSTEM.BIN`, `BATTLE/BATTLE.BIN`, `NAME/NAMEDAT.BIN` and similar: u32 header size (0x80 or 0xC0), then
  (u32 offset, u32 size) pairs; members are mostly TIM2.
- `BATTLE/MAP/*.BIN`: magic `BATL`, then a count/offset table; holds map data, TIM2 and the battle script.

## Executable (verified: program headers)

One load segment: file offset 0x1000 -> 0x100000, filesz 0xDA698, memsz 0xFBB2C. `address = file offset + 0xFF000`.
Plain ELF, not packed.

## Free space

- Disc: `DUMMY.` is 100 MB of padding after `IMAGE.BIN`; the DVD image can also grow.
- Archive: rebuilt whole, so data files have no fixed limit. RAM limits (script and texture buffers) are unmeasured.
- Executable: no free range identified yet. Needed only if phase 5 adds code (VWF); find it then and prove it with a
  trap fill.
