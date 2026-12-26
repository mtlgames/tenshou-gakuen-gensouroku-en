-- Debug warp (PS2): cold boot, New Game, then swap the first script for the wanted scene.
--   emu.py ISO --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='script:S02_OP'" --frames 4800
-- SCENE: a name in SCENES, or a raw form:
--   script:<NAME>        run RES/SCRIPT/<NAME>.BIN
--   ops:<hex>            run script command bytes (op first, without its leading FF)
--   str:<NAME>:<hex off> string viewer: run RES/SCRIPT/<NAME>.BIN from that byte offset (start at the FF that opens
--                        the message, so the game draws its own box)
--   mode:<hex>           switch to a mode struct from the title menu (1ac2a8 = the extras, normally locked)
-- --var "AFTER='300 circle down*3/60'" presses after the scene is up (frame 0 = New Game confirmed, ~3040): a number
--   waits, a button is pressed, button*N/GAP is pressed N times. A raw list {{'-',300},{'circle',8}} works too.
-- --var VIEWER=<frame>: in a battle, open the game's own unused battle debug viewer; circle then wins the battle.
-- --var "POKE={{<frame>,<address>,<word>},..}": writes memory, to force a rare text; {frame,to,from,words} copies.
--   An address below 0x40000 is an offset in SYSTEM.DAT: a skill record (docs/re/text.md) copied over another.
-- --var AFFINITY=<0-99>: how much everyone likes the hero, for both forms of address (70 and more: the familiar one).
-- --var SOUL=<frame>: gives the first characters a soul god (its menus and bonus texts are late in the game).
-- SCENE_FLAG/SCENE_VAL (scene_states.py): logs SCENE_OK/SCENE_FAIL; OK also needs the warp to have happened.

local LOAD = 0x13f3b0        -- script load, a0 = path
local SCRATCH = 0x1c3e00     -- end of the name-entry kanji table: unused once New Game is confirmed
local INTERP = 0x1407e0      -- command handler; script pointer at gp-0x6008, one past the FF
local STEP = 0x1405f4        -- reads the next script byte
local MODE = 0x1da278        -- game mode word
local MODE_FRAME = 2000      -- mode:<struct>: the title menu is up

-- New Game from the title: name entry is confirmed with its defaults.
local TITLE = { { "-", 900 }, { "start", 8 }, { "-", 150 }, { "start", 8 } }
-- no formatted card: pick slot 1, don't format, start without saving
local MENU = { { "-", 150 }, { "circle", 8 }, { "-", 100 }, { "circle", 8 }, { "-", 100 }, { "up", 8 },
  { "-", 40 }, { "circle", 8 }, { "-", 300 } }
local NAME = { { "circle", 8 }, { "-", 500 } }
if CARD then -- --var CARD=1 with --sav <card that has system data>: pick the slot, nothing to format
  MENU = { { "-", 150 }, { "circle", 8 }, { "-", 500 } }
end
local CONFIRM = { { "start", 8 }, { "-", 60 }, { "circle", 8 }, { "-", 150 }, { "start", 8 }, { "-", 60 },
  { "circle", 8 }, { "-", 150 }, { "start", 8 }, { "-", 60 }, { "circle", 8 }, { "-", 150 }, { "up", 8 },
  { "-", 30 }, { "circle", 8 } }

-- seq("500 start 80 up circle*3/200"): numbers wait, a button presses, button*N/GAP presses N times GAP apart.
local function seq(s)
  local t = {}
  for w in s:gmatch("%S+") do
    local b, n, gap = w:match("^(%a+)%*(%d+)/(%d+)$")
    if tonumber(w) then t[#t + 1] = { "-", tonumber(w) }
    elseif b then
      for _ = 1, tonumber(n) do t[#t + 1] = { b, 8 }; t[#t + 1] = { "-", tonumber(gap) } end
    else t[#t + 1] = { w, 8 }; t[#t + 1] = { "-", 40 } end
  end
  return t
end

local SCENES = {
  title = { "title" },
  titlemenu = { "titlemenu" },
  config = { "titlemenu", "200 down down down down circle 200" },
  name = { "name" },
  -- name entry, other character pages
  name_alnum = { "name", "200 r1 60" },
  name_kanji = { "name", "200 r1 r1 60" },
  -- modes, entered with their script command
  map = { "ops:1f077330312e62696e010100" },
  map_menu = { "ops:1f077330312e62696e010100", "600 triangle 100" },
  shop = { "ops:2100" },
  shop_buy = { "ops:2100", "600 circle*3/150" },
  fortune = { "ops:22" },
  fortune_draw = { "ops:22", "600 down circle*4/200" },
  training = { "ops:2300" },
  training_pick = { "ops:2300", "600 circle*3/150" },
  chapter_end = { "ops:260200" },
  chapter_save = { "ops:260200", "600 circle 200" },
  -- battle: formation, its unit menu, then the fight
  formation = { "ops:2000" },
  formation_menu = { "ops:2000", "500 circle 100" },
  formation_equip = { "ops:2000", "500 circle 60 down circle 100" },
  formation_items = { "ops:2000", "500 circle 60 down down circle 100" },
  formation_skills = { "ops:2000", "500 circle 60 down down down circle 100" },
  formation_affinity = { "ops:2000", "500 circle 60 down down down down circle 100" },
  formation_save = { "ops:2000", "500 circle 60 down down down down down circle 100" },
  battle_start = { "ops:2000", "500 start 80 up circle 200 circle*3/200" },
  battle_conditions = { "ops:2000", "500 start 80 up circle 600 circle*10/200" },
  battle_command = { "ops:2000", "500 start 80 up circle 600 circle*30/150" },
  battle_menu = { "ops:2000", "500 start 80 up circle 600 circle*20/150 triangle 100" },
}

local spec = tostring(SCENE or "")
local after = AFTER
if SCENES[spec] then
  spec, after = SCENES[spec][1], SCENES[spec][2] or AFTER
end
if type(after) == "string" then after = seq(after) end
-- file-safe names for scenes.tsv: sc_<SCRIPT>, str_<SCRIPT>_<hex>, map_<NN> (battle map: command byte is NN - 1)
spec = spec:gsub("^str_(.+)_(%x+)$", "str:%1:%2"):gsub("^sc_(.+)$", "script:%1"):gsub("^map_(%d+)$", function(n) return string.format("ops:20%02x", n - 1) end)
local kind, arg = spec:match("^([^:]*):?(.*)$")

local function press(steps)
  for _, s in ipairs(steps) do L.press(s[1], s[2]) end
end
local SKIP = { { "-", 700 }, { "start", 8 } } -- past the logos and opening movie
local NEEDS = { title = { SKIP },titlemenu = { TITLE, MENU }, name = { TITLE, MENU, NAME },
  script = { TITLE, MENU, NAME, CONFIRM }, ops = { TITLE, MENU, NAME, CONFIRM },
  str = { TITLE, MENU, NAME, CONFIRM }, mode = { TITLE, MENU } }
if kind ~= "" then
  if not NEEDS[kind] then error("warp.lua: no scene " .. spec) end
  for _, steps in ipairs(NEEDS[kind]) do press(steps) end
  press(after or {})
end

local warped = kind == "" or kind == "title" or kind == "titlemenu" or kind == "name"
local armed = false
local function done(extra)
  warped = true
  L.log("WARP " .. SCENE .. " frame " .. pcsx2.frame() .. (extra or ""))
end
local function script_ptr() return (pcsx2.get_reg("gp") - 0x6008) & 0xffffffff end

local file, offset = arg:match("^([^:]*):?(%x*)$")
if not warped then
  L.on_exec(LOAD, function()
    local a0 = pcsx2.get_reg("a0") & 0xffffffff
    if armed or a0 == 0 or pcsx2.read_bytes(a0, 24):match("^[^%z]*") ~= "res/script/s01_op.bin" then return end
    armed = true
    if kind == "script" or kind == "str" then
      -- the loader keeps using a0, so the new path needs a buffer that outlives the call
      pcsx2.write_bytes(SCRATCH, "res/script/" .. file:lower() .. ".bin\0")
      pcsx2.set_reg("a0", SCRATCH)
      if kind == "script" then done() end
    end
  end)
end
if kind == "str" then
  L.on_exec(STEP, function()
    if warped or not armed then return end
    local p = pcsx2.read32(script_ptr()) & 0xffffffff
    if p == 0 then return end
    pcsx2.write32(script_ptr(), p + tonumber(offset, 16))
    done(string.format(" from %x", p))
  end)
elseif kind == "ops" then
  local bytes = arg:gsub("%x%x", function(h) return string.char(tonumber(h, 16)) end) .. "\0"
  L.on_exec(INTERP, function()
    if warped or not armed then return end
    local p = pcsx2.read32(script_ptr()) & 0xffffffff
    if p == 0 then return end
    pcsx2.write_bytes(p, bytes)
    done()
  end)
elseif kind == "mode" then
  L.on_frame(function(n)
    if warped or n < MODE_FRAME then return end
    for _, get_flag in ipairs({0x1011c0, 0x1012e0}) do   -- every flag reads as set: all extras are open
      pcsx2.write32(get_flag, 0x03e00008)                -- jr ra
      pcsx2.write32(get_flag + 4, 0x24020001)  -- addiu v0, zero, 1
    end
    pcsx2.write32((pcsx2.get_reg("gp") - 0x62ec) & 0xffffffff, tonumber(arg, 16))
    done()
  end)
end

local last
L.on_frame(function(n)
  for _, p in ipairs(POKE or {}) do
    if p[1] == n then
      local sys = pcsx2.read32((pcsx2.get_reg("gp") - 0x62e4) & 0xffffffff)
      local function at(a) return a < 0x40000 and a + sys or a end
      for i = 0, 4 * (p[4] or 1) - 4, 4 do pcsx2.write32(at(p[2]) + i, p[4] and pcsx2.read32(at(p[3]) + i) or p[3]) end
    end
  end
  if AFFINITY and warped then -- of characters 1-13 for the hero: from 70 on they use their familiar form of address
    local party = pcsx2.read32((pcsx2.get_reg("gp") - 0x5f8c) & 0xffffffff)
    for i = 1, 13 do pcsx2.write8(party + 0xa25 + i, AFFINITY) end
  end
  if SOUL == n then -- +0x114 of a character: -1 = no soul god
    local actors = pcsx2.read32((pcsx2.get_reg("gp") - 0x7f7c) & 0xffffffff)
    for i = 0, 15 do pcsx2.write32(actors + 0x140 * i + 0x114, 5) end
  end
  if VIEWER == n then pcsx2.write32((pcsx2.get_reg("gp") - 0x6148) & 0xffffffff, 1) end
  if VIEWER and VIEWER + 10 == n then pcsx2.write32(0x1E9BC0, 2) end -- its page: win, win (second kind), lose
  if SCENE_FLAG then
    local ok = warped and pcsx2.read8(SCENE_FLAG) == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
  if n % 100 == 0 then L.log(string.format("MODE %d frame %d", pcsx2.read32(MODE), n)) end
end)
