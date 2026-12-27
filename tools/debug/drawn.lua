-- Logs every different string the game's text routines draw, as "DRAWN <hex bytes>" (docs/re/font.md lists the routines).
-- tools/coverage.py reads the logs.
local MOST = 256
local seen = {}

local function text(at)
  local bytes = {}
  for k = 0, MOST - 1 do
    local c = (pcsx2.read32((at + k) & ~3) >> (8 * ((at + k) & 3))) & 255
    if c == 0 then break end
    bytes[#bytes + 1] = string.format("%02x", c)
  end
  return table.concat(bytes)
end

-- routine -> the register that holds its string
for pc, register in pairs({ [0x109A18] = "t0", [0x139520] = "t0", [0x1392E8] = "t2", [0x132C90] = "a3" }) do
  L.on_exec(pc, function()
    local at = pcsx2.get_reg(register) & 0xffffffff
    if at < 0x100000 or at >= 0x2000000 then return end
    local key = at .. ":" .. (pcsx2.read32(at & ~3) & 0xffffffff) .. ":" .. (pcsx2.read32((at & ~3) + 4) & 0xffffffff)
    if seen[key] then return end
    seen[key] = true
    local hex = text(at)
    if hex ~= "" and not seen[hex] then
      seen[hex] = true
      L.log("DRAWN " .. hex)
    end
  end)
end
