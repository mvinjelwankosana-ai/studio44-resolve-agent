-- Example job (reference project). Safe to dry-run:  JOB = AGENT .. "jobs/example_swap.lua"; DRY = true
-- It copies "Cut v7" to "Cut v8 example" and shows each kind of step. Positions are frames from the
-- timeline start, exactly as map_timeline.py prints them.
local C = {   -- CDLs from cdl_solve.py
  interior_display = { "1.0520 1.0635 1.0452", "-0.0099 -0.0099 -0.0099", "1.3374 1.3374 1.3374", "1.060" },
}
return {
  root = "/Users/<you>/Desktop/Projects/Example/",
  from = "Cut v7", to = "Cut v8 example",
  backup = "/Users/<you>/Downloads/",
  refs = {   -- already-graded uses of a shot, for {copy = name}
    slomo_9699 = { kind = "video", track = 2, match = "IMG_9699", at = 23157 },
  },
  ops = {
    -- replace a cutaway: same place, same length, new source (seconds into the file), graded
    { "swap", track = 2, at = 17094, match = "IMG_9700", file = "Phone /IMG_9700.mov", src = 6.0, grade = { cdl = C.interior_display } },
    { "swap", track = 2, at = 17433, match = "IMG_9699", file = "Phone /IMG_9699.mov", src = 2.0, grade = { copy = "slomo_9699" } },
    -- add a cutaway on an empty stretch of V2
    { "place", file = "Phone /IMG_9701.mov", src = 12.0, len = 75, track = 2, at = 16500, grade = { copy = "slomo_9699" } },
    -- move a lip-sync pair together: picture and its line by the same amount
    -- { "move", kind = "video", track = 1, match = "IMG_xxxx", at = 1000, to = 1100 },
    -- { "move", kind = "audio", track = 1, match = "K05", at = 1000, to = 1100 },
    { "fill_holes", range = { 14267, 25375 } },
  },
  verify = { range = { 14267, 25375 }, allow_audio = {} },   -- no audio may change in this job
}
