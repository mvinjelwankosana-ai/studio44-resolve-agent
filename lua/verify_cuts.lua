--[[ Compare two cuts. Read-only. Lists every audio item that differs (sync check), counts video
changes, and finds 1-3 frame black holes in a range of the second cut.
    AGENT = "/Users/<you>/Desktop/Studio44 Resolve Agent/"
    CUT_A = "Cut v6"; CUT_B = "Cut v7"; RANGE = {14267, 25375}     -- RANGE optional
    dofile(AGENT .. "lua/verify_cuts.lua")                                                   ]]
local AG = AGENT or "/Users/<you>/Desktop/Studio44 Resolve Agent/"
local L = dofile(AG .. "lua/lib.lua")
local a, b = L.timeline(CUT_A or ""), L.timeline(CUT_B or "")
if not (a and b) then print("[verify] need CUT_A and CUT_B timelines") return end
local aa, ab = L.diff(L.snap(a, "audio"), L.snap(b, "audio"))
local va, vb = L.diff(L.snap(a, "video"), L.snap(b, "video"))
local out = { a:GetName() .. " vs " .. b:GetName(),
  "AUDIO only-in-A " .. #aa .. " [" .. table.concat(aa, " ; ") .. "] only-in-B " .. #ab .. " [" .. table.concat(ab, " ; ") .. "]",
  "VIDEO items only-in-A " .. #va .. ", only-in-B " .. #vb }
if RANGE then
  local H = L.holes(b, RANGE[1], RANGE[2]); local s = {}
  for _, h in ipairs(H) do if h[2] <= 3 then s[#s + 1] = h[1] .. "+" .. h[2] end end
  out[#out + 1] = "black holes in B " .. #s .. (#s > 0 and (" " .. table.concat(s, ",")) or "")
end
print("[verify] " .. table.concat(out, " | "))
