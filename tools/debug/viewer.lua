-- Script viewer: from a state where the script interpreter idles (tools/tour.py makes it), feeds the game pieces of its
-- own scripts one after another and shoots every page once it is fully typed.
--   --var "PLAYLIST=[[abs path]]": lines "bytes in hex<TAB>offset:rest:press=shot name,..". Offset: where the script
--   pointer rests while that page waits (-1: anywhere, for a list of choices); rest: frames to wait there before the
--   shot; press 1: circle goes on. An empty name goes on without a shot.
--   --var "KIND='battle'": the scripts of a battle map, which have their own interpreter
--   --var SHIFT=<bytes>: how far from the running script the pieces are written, when it has no room for them
local BATTLE = KIND == "battle"
local STEP = BATTLE and 0x129fb0 or 0x1405f4   -- reads the next script byte
local STUCK = 1500                       -- frames without progress: give up

local jobs = {}
for line in io.lines(PLAYLIST) do
  local hex, waits = line:match("^(%x+)\t(.*)$")
  local at = {}
  for o, rest, press, name in waits:gmatch("(%-?%d+):(%d+):(%d)=([^,]*)") do
    at[tonumber(o)] = { name = name, rest = tonumber(rest), press = press == "1" }
  end
  jobs[#jobs + 1] = { bytes = hex:gsub("%x%x", function(h) return string.char(tonumber(h, 16)) end), waits = at }
end

local base, where, job, n = nil, nil, nil, 0
local seen, rest, hold, typed = nil, 0, 0, 0  -- typed: past this offset the page has begun

L.on_exec(STEP, function()
  where = where or BATTLE and 0x1e9544 or (pcsx2.get_reg("gp") - 0x6008) & 0xffffffff
  local p = pcsx2.read32(where) & 0xffffffff
  if n > #jobs or (job and p ~= base + #job.bytes) then return end
  base, n = base or p + 1 + (SHIFT or 0), n + 1
  job, seen = jobs[n], nil
  if not job then
    L.log("VIEWER done " .. #jobs)
    L.stop()
    return
  end
  pcsx2.write_bytes(base - 1, "\n" .. job.bytes .. "\0\0\0\0")  -- a window is emptied when the byte before is a wait
  pcsx2.write32(where, base)
  local window = job.bytes:find(BATTLE and "\xff\x84" or "\xff\x56", 1, true)
  typed = window and not job.waits[-1] and window + 11 or 1 / 0  -- not before a choice: circle would answer it
end)

L.on_frame(function(f)
  if not job then return end
  local p = (pcsx2.read32(where) & 0xffffffff) - base
  if p == seen then rest = rest + 1 else seen, rest = p, 0 end
  if hold > 0 then hold = hold - 1; return end
  local key = job.waits[p] and p or -1
  local wait = job.waits[key]
  if not wait and p > typed then  -- circle types the rest of the page at once
    typed = 1 / 0
    local left = 1 / 0
    for o in pairs(job.waits) do if o > p then left = math.min(left, o - p) end end
    if left > 12 then L.press("circle", 4) end  -- a short page may end first: the press would take it away unseen
  end
  if wait and rest >= wait.rest then
    if wait.name ~= "" then
      L.shot(wait.name)
      L.log("SHOT " .. wait.name .. " frame " .. f)
    end
    if wait.press then L.press("circle", 4) end
    job.waits[key] = nil
    hold, typed = 16, p + 4
  elseif rest > STUCK then
    L.shot("stuck")
    L.fail("stuck in piece " .. n .. " at offset " .. p)
  end
end)
