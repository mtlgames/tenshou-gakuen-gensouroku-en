-- Logs every different string the game's text routines draw, as "DRAWN <hex bytes>" (docs/re/font.md lists the routines).
-- One drawn beside the screen, because it is wider than its box, is logged as OFFSCREEN too. tools/coverage.py reads the logs.
local MOST = 256
local seen = {}

local function text(at)
  local parts, skip = {}, at & 3  -- whole words are read: this runs for every string of every frame
  for a = at & ~3, at + MOST, 4 do
    local word = string.pack("<I4", pcsx2.read32(a) & 0xffffffff):sub(skip + 1)
    skip = 0
    local stop = word:find("\0", 1, true)
    parts[#parts + 1] = stop and word:sub(1, stop - 1) or word
    if stop then break end
  end
  return table.concat(parts)
end

-- routine -> the register that holds its string
for pc, register in pairs({ [0x109A18] = "t0", [0x139520] = "t0", [0x1392E8] = "t2", [0x132C90] = "a3" }) do
  L.on_exec(pc, function()
    local at = pcsx2.get_reg(register) & 0xffffffff
    if at < 0x100000 or at >= 0x2000000 then return end
    local bytes = text(at)
    if bytes ~= "" and not seen[bytes] then
      seen[bytes] = true
      L.log("DRAWN " .. bytes:gsub(".", function(c) return string.format("%02x", c:byte()) end))
    end
    local x = pcsx2.get_reg("a0") & 0xffffffff  -- a negative x halved without its sign: the text is nowhere
    if x > 0x7fff0000 and x < 0x80010000 and not seen["x" .. bytes] then
      seen["x" .. bytes] = true
      L.log("OFFSCREEN " .. bytes:gsub(".", function(c) return string.format("%02x", c:byte()) end))
    end
  end)
end
