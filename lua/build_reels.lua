--[[ Build short reels inside a NEW cut from the long piece's own clips.
Console:  AGENT=...; SPEC=AGENT.."jobs/your_reels_job.lua"; DRY=true|false; dofile(AGENT.."lua/build_reels.lua")
- duplicates S.from -> S.to (refuses if S.to exists), backs up S.from
- deletes every item that starts before S.long0 (the old short reels), on every track
- for each reel: copies every video item overlapping each segment (all video tracks, trimmed, same track, props + grade
  copied), the dialogue on A1 where the segment has dialogue on, the held end card (V card_track), the CTA (V cta_track)
  and the reel's music bed (A3)
- checks the long piece is unchanged (video and audio) and prints "PROBLEMS: none" or the list           ]]
local L = dofile(AGENT .. "lua/lib.lua")
if not SPEC then print("[reels] set SPEC first") return end
local S = dofile(SPEC); local dry = (DRY == true)
local pr = L.project(); local src = L.timeline(S.from)
if not src then print("[reels] no timeline " .. S.from) return end
if L.timeline(S.to) then print("[reels] '" .. S.to .. "' already exists - nothing changed") return end
local bad, log = {}, {}
local function B(s) bad[#bad + 1] = s end
local function P(s) log[#log + 1] = s end
local function inLong(snap, l0, l1)
  local o = {}
  for k in pairs(snap) do
    local a = tonumber(k:match("^[^|]+|[^|]*|(%-?%d+)|"))
    if a and a >= l0 and a < l1 then o[k] = true end
  end
  return o
end
local V0 = inLong(L.snap(src, "video"), S.long0, S.long1); local A0 = inLong(L.snap(src, "audio"), S.long0, S.long1)

local tl
if dry then tl = src; P("DRY RUN on " .. src:GetName())
else
  local a, b = L.backup(src, S.backup); P("backup drt=" .. tostring(a) .. " xml=" .. tostring(b))
  pr:SetCurrentTimeline(src); tl = src:DuplicateTimeline((src:GetName():gsub(S.from:gsub("%p", "%%%0"), S.to)))
  if not tl then print("[reels] duplicate failed") return end
  pr:SetCurrentTimeline(tl); P("new timeline " .. tl:GetName())
end
local s0 = tl:GetStartFrame()

-- 1. remove the old short reels
local del = {}
for _, kind in ipairs({ "video", "audio" }) do
  for k = 1, tl:GetTrackCount(kind) do
    for _, it in ipairs(tl:GetItemListInTrack(kind, k) or {}) do
      if it:GetStart() - s0 < S.long0 then del[#del + 1] = it end
    end
  end
end
P("old reel items " .. #del)
if not dry and #del > 0 then if not tl:DeleteClips(del, false) then B("delete failed") end end
if not dry then while tl:GetTrackCount("video") < S.cta_track do tl:AddTrack("video") end end

-- 2. source items of the long piece
local function items(kind, k)
  local o = {}
  for _, it in ipairs(tl:GetItemListInTrack(kind, k) or {}) do
    local a = it:GetStart() - s0
    if a >= S.long0 and a < S.long1 then o[#o + 1] = { it = it, a = a, b = it:GetEnd() - s0 } end
  end
  return o
end
local nV = math.min(tl:GetTrackCount("video"), S.card_track)
local V = {}; for k = 1, nV do V[k] = items("video", k) end
local D = items("audio", 1)
local card = L.mpi(S.root .. S.card); local cta = L.mpi(S.root .. S.cta)
if not card or not cta then B("card/cta media missing") end

local function copy(x, s, e, track, at, mtype)
  local m = x.it:GetMediaPoolItem()
  if not m then B("no media for " .. (x.it:GetName() or "?") .. "@" .. x.a); return 0 end
  local sf = L.rel(x.it) + math.floor((s - x.a) * L.fps(m) / L.FPS + 0.5)
  if dry then return 1 end
  local n = L.place(tl, m, sf, e - s, track, at, mtype)
  if not n then B("could not place " .. x.it:GetName() .. " -> " .. track .. "@" .. at); return 0 end
  if mtype == 1 then
    L.copyProps(x.it:GetProperty(), n)
    local ok = false; pcall(function() ok = x.it:CopyGrades({ n }) end)
    if not ok then B("grade copy " .. x.it:GetName() .. "@" .. at) end
  end
  return 1
end

for _, R in ipairs(S.reels) do
  local q = R.at; local nv, na = 0, 0
  for _, sg in ipairs(R.segs) do
    local f0, f1, dial = sg[1], sg[2], sg[3]
    for k = 1, nV do
      for _, x in ipairs(V[k]) do
        local s, e = math.max(f0, x.a), math.min(f1, x.b)
        if s < e then nv = nv + copy(x, s, e, k, q + (s - f0), 1) end
      end
    end
    if dial then
      for _, x in ipairs(D) do
        local s, e = math.max(f0, x.a), math.min(f1, x.b)
        if s < e then na = na + copy(x, s, e, 1, q + (s - f0), 2) end
      end
    end
    q = q + (f1 - f0)
  end
  if q + S.card_len ~= R.at + R.total then B(R.name .. " length mismatch") end
  if not dry then
    if not L.place(tl, card, 0, S.card_len, S.card_track, q, 1) then B(R.name .. " end card") end
    if not L.place(tl, cta, 0, S.card_len, S.cta_track, q, 1) then B(R.name .. " CTA") end
    local bed = L.mpi(S.root .. R.bed, "25", "Agent Imports")
    if not bed or not L.place(tl, bed, 0, R.total, 3, R.at, 2) then B(R.name .. " music bed") end
    pcall(function() tl:AddMarker(R.at, "Green", R.name, "Ad reel " .. R.n .. " - " .. string.format("%.2f", R.total / L.FPS) .. " s", 1) end)
  end
  P(string.format("%s @%d len%d: %d picture + %d dialogue clips", R.name, R.at, R.total, nv, na))
end

-- 3. the long piece must be untouched
if not dry then
  local v1, a1 = inLong(L.snap(tl, "video"), S.long0, S.long1), inLong(L.snap(tl, "audio"), S.long0, S.long1)
  local x1, x2 = L.diff(V0, v1); local y1, y2 = L.diff(A0, a1)
  P("long piece: video " .. #x1 .. "/" .. #x2 .. " changes, audio " .. #y1 .. "/" .. #y2 .. " changes")
  if #x1 + #x2 + #y1 + #y2 > 0 then B("LONG PIECE CHANGED") end
end
print("[reels] " .. table.concat(log, " | ") .. " | PROBLEMS: " .. (#bad == 0 and "none" or table.concat(bad, "; ")))
