-- Who draws which text where: "DRAW <return address> x y size <string bytes in hex>" once per distinct call, for the
-- two text routines (docs/re/font.md). Run it on a savestate:
--   emu.py ISO --state-in work/states/battle_command.p2s --script tools/lua/drawcalls.lua --frames 60 --out DIR
local seen = {}
for _, routine in ipairs({0x109A18, 0x139520}) do
  L.on_exec(routine, function()
    local function reg(r) local v = pcsx2.get_reg(r) & 0xffffffff; return v < 0x80000000 and v or v - 0x100000000 end
    local text = pcsx2.read_bytes(reg("t0") & 0x1ffffff, 48):match("^[^%z]*")
    local hex = text:gsub(".", function(c) return string.format("%02x", c:byte()) end)
    local line = string.format("DRAW %06x %d %d %d %s", reg("ra"), reg("a0"), reg("a1"), reg("a3"), hex)
    if not seen[line] then seen[line] = true; L.log(line) end
  end)
end
