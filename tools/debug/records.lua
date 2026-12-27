-- Record viewer: on a page of the party menu that shows one record of SYSTEM.DAT (a skill, a character), puts the text of
-- every other record of its kind in that place, one after another, and shoots each (tools/records.py).
--   --var "LIST=[[abs path]]": one offset in SYSTEM.DAT per line, in hex
--   --var "TARGETS={..}": offsets of the record the page shows (all are written, when several have its name)
--   --var "WORDS={..}": offsets of the words of a record that hold its text  --var FROM=<frame the page is up>
local HOLD = 8  -- frames for each: the page is drawn anew every frame
local records, texts, n, since = {}, {}, 0, 0
for line in io.lines(LIST) do records[#records + 1] = tonumber(line, 16) end

L.on_frame(function(f)
  if f < FROM then return end
  local sys = pcsx2.read32((pcsx2.get_reg("gp") - 0x62e4) & 0xffffffff)
  if n == 0 then  -- all are read before the first is written over
    for k, at in ipairs(records) do
      texts[k] = {}
      for _, w in ipairs(WORDS) do texts[k][w] = pcsx2.read32(sys + at + w) end
    end
  elseif since < HOLD then
    since = since + 1
    if since == HOLD then L.shot(string.format("%06x", records[n])) end
    return
  end
  n, since = n + 1, 0
  if n > #records then
    L.log("RECORDS done " .. #records)
    L.stop()
    return
  end
  for _, target in ipairs(TARGETS) do
    for w, word in pairs(texts[n]) do pcsx2.write32(sys + target + w, word) end
  end
end)
