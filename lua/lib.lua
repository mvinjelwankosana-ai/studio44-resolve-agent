--[[ Studio44 Resolve Agent - shared Lua helpers.
Load inside DaVinci Resolve (Workspace > Console, Lua):  local L = dofile(AGENT .. "lua/lib.lua")
Free Resolve 21.x: Lua only, `io` and `os.execute` are unavailable in the console - report with print().

Frame rules learned the hard way:
  * AppendToTimeline start/end = source frames counted from the FILE's first frame, in the clip's own fps;
    endFrame is exclusive.
  * GetSourceStartTime() includes the camera start timecode (Fuji) - L.rel() subtracts "Start TC".
  * New WAVs import as 24 fps - pass fps "25" to L.mpi() for audio you import.
  * DeleteClips(list, false) = no ripple.                                                        ]]
local L = {}
L.FPS = 25

function L.project() return resolve:GetProjectManager():GetCurrentProject() end
function L.pool() return L.project():GetMediaPool() end

-- first timeline whose name contains `sub` (plain text match)
function L.timeline(sub)
  local pr = L.project()
  for i = 1, pr:GetTimelineCount() do
    local t = pr:GetTimelineByIndex(i)
    if t:GetName():find(sub, 1, true) then return t end
  end
end

function L.fps(mpi) return tonumber(mpi:GetClipProperty("FPS")) or L.FPS end

function L.tcframes(tc, fps)
  local h, m, s, f = (tc or ""):match("(%d+):(%d+):(%d+)[:;](%d+)")
  if not h then return 0 end
  local r = math.floor(fps + 0.5)
  return ((tonumber(h) * 60 + tonumber(m)) * 60 + tonumber(s)) * r + tonumber(f)
end

-- file-relative source frame of an item's in-point (clip fps)
function L.rel(it)
  local m = it:GetMediaPoolItem(); local fps = L.fps(m)
  return math.floor(it:GetSourceStartTime() * fps + 0.5) - L.tcframes(m:GetClipProperty("Start TC"), fps)
end

-- start/end relative to the timeline start (frames)
function L.pos(tl, it) local s0 = tl:GetStartFrame(); return it:GetStart() - s0, it:GetEnd() - s0 end

-- item on track whose name contains `match` and starts at `at` (relative frames)
function L.find(tl, kind, track, match, at)
  local s0 = tl:GetStartFrame()
  for _, it in ipairs(tl:GetItemListInTrack(kind, track) or {}) do
    if (it:GetName() or ""):find(match, 1, true) and it:GetStart() - s0 == at then return it end
  end
end

-- first item matching name with a start position that satisfies pred(start)
function L.findWhere(tl, kind, track, match, pred)
  local s0 = tl:GetStartFrame()
  for _, it in ipairs(tl:GetItemListInTrack(kind, track) or {}) do
    if (it:GetName() or ""):find(match, 1, true) and pred(it:GetStart() - s0) then return it end
  end
end

-- locator table -> item.  {kind="video", track=2, match="IMG_9698", at=24497} or before=/after= instead of at
function L.locate(tl, loc)
  local kind = loc.kind or "video"
  if loc.at then return L.find(tl, kind, loc.track, loc.match, loc.at) end
  return L.findWhere(tl, kind, loc.track, loc.match, function(s)
    return (not loc.before or s < loc.before) and (not loc.after or s >= loc.after) end)
end

-- media pool item for a file path; imports into bin `binname` if not already in the pool
function L.mpi(path, setfps, binname)
  local mp = L.pool()
  local function walk(folder)
    for _, c in ipairs(folder:GetClipList() or {}) do if c:GetClipProperty("File Path") == path then return c end end
    for _, sf in ipairs(folder:GetSubFolderList() or {}) do local r = walk(sf); if r then return r end end
  end
  local r = walk(mp:GetRootFolder()); if r then return r, false end
  local root = mp:GetRootFolder(); local bin
  for _, f in ipairs(root:GetSubFolderList() or {}) do if f:GetName() == (binname or "Agent Imports") then bin = f end end
  if not bin then bin = mp:AddSubFolder(root, binname or "Agent Imports") end
  mp:SetCurrentFolder(bin)
  local imp = mp:ImportMedia({ path }); r = imp and imp[1]
  if r and setfps then r:SetClipProperty("FPS", setfps) end
  return r, true
end

-- place `len` timeline frames of mpi starting at source frame `src` on track at `at`.
-- tl must be the CURRENT timeline.  Non-25 fps sources: retries the source length so the
-- timeline length is exact.  Returns the new item or nil (nothing left behind on failure).
function L.place(tl, mpi, src, len, track, at, mtype)
  local mp = L.pool(); local s0 = tl:GetStartFrame()
  local base = math.floor(len * L.fps(mpi) / L.FPS + 0.5)
  for _, adj in ipairs({ 0, -1, 1 }) do
    local r = mp:AppendToTimeline({ { mediaPoolItem = mpi, startFrame = src, endFrame = src + base + adj,
                                      trackIndex = track, recordFrame = s0 + at, mediaType = mtype or 1 } })
    local n = r and r[1]
    if n then
      if n:GetStart() - s0 == at and n:GetDuration() == len then return n end
      tl:DeleteClips({ n }, false)
    end
  end
end

function L.copyProps(from, to)
  for k, v in pairs(from or {}) do pcall(function() to:SetProperty(k, v) end) end
end

-- g = {copy = <item>} or {cdl = {slope, offset, power, sat}} (strings "r g b"); returns true/false
function L.grade(item, g)
  if not g then return true end
  if g.copy then local ok = false; pcall(function() ok = g.copy:CopyGrades({ item }) end); return ok end
  if g.cdl then
    local c = g.cdl
    return item:SetCDL({ NodeIndex = "1", Slope = c[1], Offset = c[2], Power = c[3], Saturation = c[4] })
  end
  return false
end

-- snapshot of every item on a track kind: key "track|name|start|end|srcTime" -> true
function L.snap(tl, kind)
  local o, s0 = {}, tl:GetStartFrame()
  for k = 1, tl:GetTrackCount(kind) do
    for _, it in ipairs(tl:GetItemListInTrack(kind, k) or {}) do
      o[k .. "|" .. it:GetName() .. "|" .. (it:GetStart() - s0) .. "|" .. (it:GetEnd() - s0) .. "|" ..
        string.format("%.3f", it:GetSourceStartTime())] = true
    end
  end
  return o
end

function L.diff(a, b)
  local onlyA, onlyB = {}, {}
  for k in pairs(a) do if not b[k] then onlyA[#onlyA + 1] = k end end
  for k in pairs(b) do if not a[k] then onlyB[#onlyB + 1] = k end end
  table.sort(onlyA); table.sort(onlyB)
  return onlyA, onlyB
end

-- frames with no picture between from..to (relative).  overlay = set of tracks that never count as
-- picture (animations); titles = set of tracks where only footage (IMG_/DSCF/…) counts.
function L.holes(tl, from, to, overlay, titles, footage)
  overlay = overlay or { [5] = true }; titles = titles or { [3] = true, [4] = true }
  footage = footage or { "^IMG_", "^DSCF", "^C%d%d%d%d", "^A%d%d%d_" }
  local cov, s0 = {}, tl:GetStartFrame()
  local function isFootage(nm) for _, p in ipairs(footage) do if nm:find(p) then return true end end return false end
  for k = 1, tl:GetTrackCount("video") do
    if not overlay[k] then
      for _, it in ipairs(tl:GetItemListInTrack("video", k) or {}) do
        local nm = it:GetName() or ""
        if not titles[k] or isFootage(nm) then
          for f = it:GetStart() - s0, it:GetEnd() - s0 - 1 do cov[f] = true end
        end
      end
    end
  end
  local out, f = {}, from
  while f < to do
    if not cov[f] then local g = f; while g < to and not cov[g] do g = g + 1 end; out[#out + 1] = { f, g - f }; f = g
    else f = f + 1 end
  end
  return out
end

-- .drt + FCP7 XML backup of a timeline (dir must exist; create it from a shell)
function L.backup(tl, dir, stem)
  stem = stem or tl:GetName():gsub("[^%w%-_ ]", "_")
  local a = tl:Export(dir .. stem .. ".drt", resolve.EXPORT_DRT)
  local b = tl:Export(dir .. stem .. ".xml", resolve.EXPORT_FCP_7_XML)
  return a, b
end

function L.tc(frame, fps)
  fps = fps or L.FPS
  local h = math.floor(frame / (fps * 3600)); frame = frame % (fps * 3600)
  local m = math.floor(frame / (fps * 60)); frame = frame % (fps * 60)
  return string.format("%02d:%02d:%02d:%02d", h, m, math.floor(frame / fps), frame % fps)
end

function L.wait(sec) local c = os.clock(); while os.clock() - c < sec do end end

return L
