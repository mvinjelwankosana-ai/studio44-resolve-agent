--[[ Export graded stills (what the viewer shows) at given frames for a contact sheet.
Switches to the Color page and back to Edit. The output folder must already exist.
    AGENT = "/Users/<you>/Desktop/Studio44 Resolve Agent/"
    CUT = "Cut v7"; FRAMES = {14300, 14470}; OUTDIR = "/Users/<you>/Downloads/qc/"; PREFIX = "v7_"
    dofile(AGENT .. "lua/qc_stills.lua")                                                     ]]
local AG = AGENT or "/Users/<you>/Desktop/Studio44 Resolve Agent/"
local L = dofile(AG .. "lua/lib.lua")
local pr = L.project(); local tl = L.timeline(CUT or "")
if not tl then print("[stills] timeline '" .. tostring(CUT) .. "' not found") return end
pr:SetCurrentTimeline(tl); resolve:OpenPage("color")
local s0 = tl:GetStartFrame(); local out = {}
if FRAMES and FRAMES[1] then tl:SetCurrentTimecode(L.tc(s0 + FRAMES[1])); L.wait(4) end   -- warm-up: the first still after a page switch is stale
for _, f in ipairs(FRAMES or {}) do
  tl:SetCurrentTimecode(L.tc(s0 + f)); L.wait(WAIT or 2.2)        -- without the wait the still lags a frame behind
  local it = tl:GetCurrentVideoItem()
  local ok = pr:ExportCurrentFrameAsStill(OUTDIR .. (PREFIX or "") .. f .. ".png")
  out[#out + 1] = f .. ":" .. (it and it:GetName():sub(1, 12) or "?") .. "=" .. tostring(ok)
end
resolve:OpenPage("edit")
print("[stills] " .. tl:GetName() .. " " .. table.concat(out, " "))
