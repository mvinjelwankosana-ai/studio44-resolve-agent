--[[ Studio44 Resolve Agent - job runner.
In the Resolve console (Lua):
    AGENT = "/Users/<you>/Desktop/Studio44 Resolve Agent/"
    JOB = AGENT .. "jobs/my_job.lua"; DRY = true      -- DRY = true: check every step, change nothing
    dofile(AGENT .. "lua/apply_job.lua")

A job file returns a table:
  root     folder that relative `file` paths are under (ends with /)
  from     substring of the timeline to copy, e.g. "Cut v7"
  to       name fragment that replaces `from` in the copy's name, e.g. "Cut v8"
  inplace  true = change `from` itself (backup first). Only for a cut made earlier in the same task.
  backup   folder for .drt + .xml of the source before anything changes (optional, must exist)
  refs     named grade references: name = {kind, track, match, at | before | after}
  ops      list, run in order (see below)
  verify   {range = {a, b}, allow_audio = {"K17", "Bed LONG"}}   -- audio items allowed to differ

ops (frames are relative to the timeline start; src in seconds unless src_frame is given):
  {"delete", kind=, track=, match=, at=, as="name"}            remember + remove (no ripple)
  {"place",  from="name" | file="rel/path", fps="25"(import), src=sec | src_frame=n | shift=n (with from),
             len=n (default: remembered length), track=, at=, kind="video"|"audio", grade={copy="ref"}|{cdl={..}},
             props=true (copy the remembered clip's transform etc.)}
  {"swap",   track=, at=, match=, file=, src=, grade=, kind=}  same place and length, new source; restores the
             old clip if the new one cannot be placed
  {"grade",  track=, at=, match=, grade=, kind=}                 new grade on an existing clip (no edit change)
  swap/place: props=true copies the old clip's transform (zoom/pan/crop) onto the new one
  {"move",   kind=, track=, match=, at=, to=, shift=0, len=}   same source, new position (sync-locked pairs:
             move picture and its dialogue by the same amount)
  {"fill_holes", range={a, b}}                                1-3 frame black holes -> next frame of the shot
Prints one summary line ending in "PROBLEMS: none" or the list.                                  ]]
local AG = AGENT or "/Users/<you>/Desktop/Studio44 Resolve Agent/"
local L = dofile(AG .. "lua/lib.lua")
if not JOB then print("[job] set JOB = <path to job .lua> first") return end
local J = dofile(JOB)
local dry = (DRY == true)
local pr = L.project()
local src = L.timeline(J.from)
if not src then print("[job] source timeline '" .. tostring(J.from) .. "' not found") return end
local newname = src:GetName():gsub(J.from:gsub("%p", "%%%0"), J.to)
if not J.inplace and L.timeline(J.to) then print("[job] a timeline containing '" .. J.to .. "' already exists - nothing changed") return end
local log, bad = {}, {}
local function P(s) log[#log + 1] = s end
local function B(s) bad[#bad + 1] = s end

-- work timeline
local tl
if dry then tl = src; P("DRY RUN on " .. src:GetName() .. " (nothing changes)")
elseif J.inplace then   -- only for a cut made earlier in the SAME task and not yet shown to anyone
  if J.backup then local a, b = L.backup(src, J.backup, src:GetName():gsub("[^%w%-_ ]", "_") .. " before fix"); P("backup drt=" .. tostring(a) .. " xml=" .. tostring(b)) end
  pr:SetCurrentTimeline(src); tl = src; P("IN PLACE on " .. src:GetName())
else
  if J.backup then local a, b = L.backup(src, J.backup); P("backup drt=" .. tostring(a) .. " xml=" .. tostring(b)) end
  pr:SetCurrentTimeline(src)
  tl = src:DuplicateTimeline(newname)
  if not tl then print("[job] duplicate failed") return end
  pr:SetCurrentTimeline(tl)
  if tl:GetName() ~= newname then print("[job] unexpected timeline " .. tl:GetName()) return end
  P("new timeline " .. newname)
end
local A0 = L.snap(src, "audio")

-- grade references
local refs = {}
for name, loc in pairs(J.refs or {}) do
  refs[name] = L.locate(tl, loc); if not refs[name] then B("ref " .. name .. " not found") end
end
local function gradeOf(g)
  if not g then return nil end
  if g.copy then return { copy = refs[g.copy] } end
  return g
end
local function mtype(kind) return (kind == "audio") and 2 or 1 end
local function srcFrame(op, mpi)
  if op.src_frame then return op.src_frame end
  if op.src then return math.floor(op.src * L.fps(mpi) + 0.5) end
end

local mem = {}
local function remember(it) local a, b = L.pos(tl, it)
  return { mpi = it:GetMediaPoolItem(), rel = L.rel(it), len = it:GetDuration(), props = it:GetProperty(), at = a } end

for i, op in ipairs(J.ops or {}) do
  local kind = op.kind or "video"; local tag = "#" .. i .. " " .. op[1]
  if op[1] == "delete" then
    local it = L.find(tl, kind, op.track, op.match, op.at)
    if not it then B(tag .. " " .. op.match .. "@" .. op.at .. " not found")
    else mem[op.as or op.match] = remember(it); if not dry then tl:DeleteClips({ it }, false) end; P(tag .. " " .. op.match .. "@" .. op.at) end

  elseif op[1] == "place" then
    local m, sf, len, r = nil, nil, op.len, op.from and mem[op.from]
    if op.from then
      if not r then B(tag .. " unknown ref " .. op.from) else m = r.mpi; sf = op.src_frame or (r.rel + (op.shift or 0)); len = len or r.len end
    else m = L.mpi(J.root .. op.file, op.fps); sf = m and srcFrame(op, m) end
    if not m then B(tag .. " no media " .. tostring(op.file or op.from))
    elseif dry then P(tag .. " " .. (op.file or op.from) .. " src" .. tostring(sf) .. " len" .. tostring(len) .. " -> " .. kind .. op.track .. "@" .. op.at)
    else
      local n = L.place(tl, m, sf, len, op.track, op.at, mtype(kind))
      if not n then B(tag .. " could not place at " .. op.at)
      else
        if op.props and r then L.copyProps(r.props, n) end
        local g = gradeOf(op.grade); local ok = L.grade(n, g); if not ok then B(tag .. " grade") end
        P(tag .. " " .. (op.file or op.from) .. " @" .. op.at .. " len" .. n:GetDuration())
      end
    end

  elseif op[1] == "swap" then
    local it = L.find(tl, kind, op.track, op.match, op.at)
    local m = L.mpi(J.root .. op.file, op.fps)
    if not it then B(tag .. " " .. op.match .. "@" .. op.at .. " not found")
    elseif not m then B(tag .. " no media " .. op.file)
    else
      local old = remember(it); local sf = srcFrame(op, m); local len = op.len or old.len
      if dry then P(tag .. " " .. op.match .. "@" .. op.at .. " -> " .. op.file .. " src" .. sf .. " len" .. len)
      else
        tl:DeleteClips({ it }, false)
        local n = L.place(tl, m, sf, len, op.track, op.at, mtype(kind))
        if n then
          if op.props then L.copyProps(old.props, n) end
          local ok = L.grade(n, gradeOf(op.grade)); if not ok then B(tag .. " grade @" .. op.at) end
          P(tag .. " " .. op.match .. "->" .. n:GetName() .. " @" .. op.at .. " len" .. n:GetDuration())
        else
          L.place(tl, old.mpi, old.rel, old.len, op.track, op.at, mtype(kind))
          B(tag .. " could not place " .. op.file .. " @" .. op.at .. " (original put back)")
        end
      end
    end

  elseif op[1] == "grade" then
    local it = L.find(tl, kind, op.track, op.match, op.at)
    if not it then B(tag .. " " .. op.match .. "@" .. op.at .. " not found")
    elseif dry then P(tag .. " " .. op.match .. "@" .. op.at .. " regrade")
    else local ok = L.grade(it, gradeOf(op.grade)); if not ok then B(tag .. " grade @" .. op.at) end; P(tag .. " " .. op.match .. "@" .. op.at .. " regraded") end

  elseif op[1] == "move" then
    local it = L.find(tl, kind, op.track, op.match, op.at)
    if not it then B(tag .. " " .. op.match .. "@" .. op.at .. " not found")
    else
      local old = remember(it); local len = op.len or old.len; local sf = old.rel + (op.shift or 0)
      if dry then P(tag .. " " .. op.match .. " " .. op.at .. "->" .. op.to .. " src" .. sf .. " len" .. len)
      else
        tl:DeleteClips({ it }, false)
        local n = L.place(tl, old.mpi, sf, len, op.track, op.to, mtype(kind))
        if n then L.copyProps(old.props, n); P(tag .. " " .. op.match .. " " .. op.at .. "->" .. op.to)
        else L.place(tl, old.mpi, old.rel, old.len, op.track, op.at, mtype(kind)); B(tag .. " move failed, put back") end
      end
    end

  elseif op[1] == "fill_holes" then
    local H = L.holes(tl, op.range[1], op.range[2]); local filled = 0
    for _, h in ipairs(H) do
      if h[2] <= 3 then
        local at, n = h[1], h[2]
        local s0 = tl:GetStartFrame(); local pv, nx
        for _, it in ipairs(tl:GetItemListInTrack("video", 1) or {}) do
          if it:GetEnd() - s0 == at then pv = it end; if it:GetStart() - s0 == at + n then nx = it end end
        if dry then P(tag .. " hole @" .. at .. "+" .. n .. (pv and (" after " .. pv:GetName()) or ""))
        else
          local new
          if pv then local m = pv:GetMediaPoolItem(); local se = L.rel(pv) + math.floor(pv:GetDuration() * L.fps(m) / L.FPS + 0.5)
            local tot = tonumber(m:GetClipProperty("Frames")) or 0
            if se >= 0 and (tot == 0 or se + n <= tot) then new = L.place(tl, m, se, n, 1, at); if new then L.copyProps(pv:GetProperty(), new); L.grade(new, { copy = pv }) end end end
          if not new and nx then local m = nx:GetMediaPoolItem(); local ss = L.rel(nx)
            if ss - n >= 0 then new = L.place(tl, m, ss - n, n, 1, at); if new then L.copyProps(nx:GetProperty(), new); L.grade(new, { copy = nx }) end end end
          if new then filled = filled + 1 else B(tag .. " hole @" .. at .. " not filled") end
        end
      end
    end
    if not dry then P(tag .. " filled " .. filled .. " hole(s)") end
  else B(tag .. " unknown op") end
end

-- verify
if not dry and J.verify then
  local A1 = L.snap(tl, "audio"); local a, b = L.diff(A0, A1)
  local allow = J.verify.allow_audio or {}
  local function allowed(k) for _, s in ipairs(allow) do if k:find(s, 1, true) then return true end end return false end
  local unexpected = {}
  for _, k in ipairs(a) do if not allowed(k) then unexpected[#unexpected + 1] = "-" .. k end end
  for _, k in ipairs(b) do if not allowed(k) then unexpected[#unexpected + 1] = "+" .. k end end
  P("audio changes " .. (#a + #b) .. " (unexpected " .. #unexpected .. ")")
  if #unexpected > 0 then B("AUDIO CHANGED: " .. table.concat(unexpected, " ; ")) end
  if J.verify.range then
    local H = L.holes(tl, J.verify.range[1], J.verify.range[2])
    local short = {}; for _, h in ipairs(H) do if h[2] <= 3 then short[#short + 1] = h[1] .. "+" .. h[2] end end
    P("black holes " .. #short); if #short > 0 then B("black frames at " .. table.concat(short, ",")) end
  end
end
print("[job] " .. table.concat(log, " | ") .. " | PROBLEMS: " .. (#bad > 0 and table.concat(bad, " ; ") or "none"))
