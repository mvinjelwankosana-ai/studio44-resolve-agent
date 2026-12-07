--[[ Queue and start renders of frame ranges of a cut (uses the project's current Deliver settings for codec/quality;
sets only range, name, folder, 1080x1920, 25 fps, mp4/H.264).
Console: CUT="Cut v13"; TARGET="/path/"; RANGES={{"name", in, out_excl}, ...}; dofile(AGENT.."lua/render_ranges.lua")
Frames are relative to the timeline start.  Prints the job ids; rendering runs in Resolve's queue.         ]]
local L = dofile(AGENT .. "lua/lib.lua")
local pr = L.project(); local tl = L.timeline(CUT)
if not tl then print("[render] no timeline " .. tostring(CUT)) return end
pr:SetCurrentTimeline(tl)
local s0 = tl:GetStartFrame(); local ids, bad = {}, {}
local okf = pr:SetCurrentRenderFormatAndCodec("mp4", "H264")
for _, r in ipairs(RANGES) do
  local ok = pr:SetRenderSettings({ SelectAllFrames = false, MarkIn = s0 + r[2], MarkOut = s0 + r[3] - 1,
    TargetDir = TARGET, CustomName = r[1], ExportVideo = true, ExportAudio = true,
    FormatWidth = 1080, FormatHeight = 1920, FrameRate = 25, AudioSampleRate = 48000 })
  local id = ok and pr:AddRenderJob()
  if id then ids[#ids + 1] = id else bad[#bad + 1] = r[1] end
end
local started = (#ids > 0) and pr:StartRendering(ids, false)
print("[render] format " .. tostring(okf) .. " | queued " .. #ids .. " | started " .. tostring(started) .. " | PROBLEMS: " .. (#bad == 0 and "none" or table.concat(bad, "; ")))
