--[[ Export a timeline as FCP7 XML (+ optional .drt) for offline analysis. Read-only.
    AGENT = "/Users/<you>/Desktop/Studio44 Resolve Agent/"
    CUT = "Cut v7"; OUT = "/Users/<you>/Downloads/cut_v7.xml"; DRT = false
    dofile(AGENT .. "lua/export_xml.lua")                                                   ]]
local AG = AGENT or "/Users/<you>/Desktop/Studio44 Resolve Agent/"
local L = dofile(AG .. "lua/lib.lua")
local tl = L.timeline(CUT or "")
if not tl then print("[xml] timeline '" .. tostring(CUT) .. "' not found") return end
local ok = tl:Export(OUT, resolve.EXPORT_FCP_7_XML)
local d = DRT and tl:Export((OUT:gsub("%.xml$", "")) .. ".drt", resolve.EXPORT_DRT)
print("[xml] " .. tl:GetName() .. " -> " .. OUT .. " " .. tostring(ok) .. (DRT and (" drt " .. tostring(d)) or "") ..
      " | tracks V" .. tl:GetTrackCount("video") .. " A" .. tl:GetTrackCount("audio") .. " start " .. tl:GetStartFrame())
