-- Logs once on frame 1, so tools/smoke.py can tell a launch hang (empty log) from a game that froze.
local seen = false
L.on_frame(function(n)
  if not seen then
    seen = true
    L.log("alive at frame " .. n)
  end
end)
