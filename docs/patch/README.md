# Tenshou Gakuen Gensouroku - English translation v{VERSION}

Unofficial English fan translation of Tenshou Gakuen Gensouroku (PlayStation 2, Asmik Ace Entertainment, 2004).

Dialogue, menus, items and skills, name entry and the text drawn in pictures and movies are in English. Japanese voices
are unchanged. Movies with text show English.

## What you need

Your own dump of the Japanese disc (SLPM-66382, v2.01). The patch contains no game data.

Original ISO: {BASE}

Version 1.04 (SLPM-65598) is not supported.

## Patching

Use any xdelta3 patcher (e.g. Delta Patcher) with your ISO as the source and the `.xdelta` file from this zip, or:

    xdelta3 -d -B 2056945664 -s "your_japanese.iso" Tenshou_Gakuen_Gensouroku_EN_v{VERSION}.xdelta english.iso

The patched ISO must be: {PATCHED}

## Playing

Start a new game from the patched ISO. Do not load emulator savestates made on the Japanese disc: they keep
the old text in memory. Tested in PCSX2 only, not on real hardware.

## Bugs

Report them at https://github.com/mtlgames/tenshou-gakuen-gensouroku-en/issues with a savestate if you can.

## Licence

Do not share patched ISOs. Tenshou Gakuen Gensouroku is (c) 2004 Asmik Ace Entertainment, Inc.; this project is not
affiliated with them. Fonts: PT Serif, Kaushan Script, Barlow Condensed (SIL OFL 1.1).
The translation was made with extensive AI assistance (Claude by Anthropic).
