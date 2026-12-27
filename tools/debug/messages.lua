-- Text viewer for strings of the executable: puts one after another where the screen reads its text from, and shoots each
-- (tools/records.py).
--   --var "LIST=[[abs path]]": one text per line, "name<TAB>bytes in hex"  --var FROM=<frame the screen is up>
--   --var PLACE=<address the screen draws from anew every frame>  --var ROW=<bytes from one row of text to the next>
local HOLD = 8
local jobs, n = {}, 0
for line in io.lines(LIST) do
  local name, hex = line:match("^(%x+)\t(%x+)$")
  jobs[#jobs + 1] = { name, (hex:gsub("%x%x", function(h) return string.char(tonumber(h, 16)) end)) }
end

L.on_frame(function(f)
  if f < FROM or (f - FROM) % HOLD ~= 0 or (n == 1 and f < FROM + 48) then return end  -- a banner fades in with the first
  if n > 0 then L.shot(jobs[n][1]) end
  n = n + 1
  if n > #jobs then
    L.log("RECORDS done " .. #jobs)
    L.stop()
    return
  end
  local text = jobs[n][2] .. "\0\0\0\0"
  if ROW then
    text = (jobs[n][2] .. "\n"):gsub("([^\n]*)\n", function(row) return row .. ("\0"):rep(ROW - #row) end) .. ("\0"):rep(ROW)
  end
  pcsx2.write_bytes(PLACE, text)
end)
