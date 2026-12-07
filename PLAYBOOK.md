# Playbook: DaVinci Resolve editing agent (Studio44)

These are the instructions the AI agent (Claude) works from. The toolkit in this repository is what it runs.

Use for any edit, revision, grade, mix or pre-export QC in DaVinci Resolve on the editor's Mac (reels, highlight reels, podcast cuts).

## Ground rules (the editor's brief)
- Never modify an earlier or approved cut. Each revision = duplicate the latest timeline to "Cut vN+1" and work only there. Before changing anything, export a .drt and an FCP7 XML backup of the source cut to Downloads.
- Non-destructive: no ripple deletes. Replace clips at the same start and length.
- Sync is sacred. Change video only. If a shot with lip-sync must move, its dialogue clip moves with it, and the music ducking is re-rendered for that region only. Finish every build with an audio diff against the previous cut: only intended items may differ.
- After each stage report: done / changed / clips and music used / problems / recommendation.
- Stop and ask on anything uncertain: music licensing (use only cleared tracks), names on lower thirds, which take to use, anything that would move audio.
- Client feedback is applied to the piece named (e.g. "main highlight reel only"); leave the others untouched.

## Driving Resolve (free 21.x)
- Free Resolve has no external or Python scripting (Python moved to Studio in 21.1). Lua still runs inside Resolve. Do not update Resolve without checking that Lua still works.
- Write each job as a .lua file in ~/Downloads, then run it in Workspace > Console with dofile("/Users/<you>/Downloads/<file>.lua"). Open the console via the app menu, screenshot window, app_type into element 0 (replace), press return, read the output with zoom.
- The console window jumps between Spaces and closes on page changes. Re-open it via the menu, re-list windows, and never press return blind (it re-runs the last command).
- In the console, io and os.execute are nil: print results; create folders from the device shell.
- Every script: finds timelines by name, refuses if the target cut already exists, ends with one line "... | PROBLEMS: none".
- Studio upgrade path: external Python (DaVinciResolveScript) from a shell on the Mac, no console needed.

## API facts that bite
- AppendToTimeline startFrame/endFrame = source frames from the file's first frame, in the clip's own fps; endFrame is exclusive. For non-25 fps sources use ef = sf + round(len*fps/25), then check GetDuration() and retry with ±1.
- GetSourceStartTime() includes the camera's start timecode on Fuji files. Subtract the clip's "Start TC" to get a file-relative frame. Phone files start at 0.
- New WAVs import as 24 fps: SetClipProperty("FPS","25") on new files only.
- DeleteClips(list,false) = no ripple. DuplicateTimeline(name), then SetCurrentTimeline.
- Grades: SetCDL({NodeIndex="1",Slope,Offset,Power,Saturation}) and item:CopyGrades({targets}) work; ExportLUT does not.
- QC stills: OpenPage("color"), SetCurrentTimecode, busy-wait ~2 s, ExportCurrentFrameAsStill(path). Without the wait the still repeats the previous frame.
- FCP7 XML export: in/out at the timeline rate, video end exclusive. Use it for offline analysis.
- Fairlight main-bus limiter is UI only: Fairlight > Mixer > Bus1 Dynamics > Limiter.

## Toolkit: ~/Desktop/Studio44 Resolve Agent
Read its README.md first. Use these tools instead of writing one-off scripts.
- Lua (run in the Resolve console with `AGENT = "/Users/<you>/Desktop/Studio44 Resolve Agent/"`):
  - lua/lib.lua: shared helpers
  - lua/apply_job.lua: runs a job file (JOB=..., DRY=true first); copies the source cut, backs it up, runs the ops, checks audio and black frames, ends with PROBLEMS: none|list
  - lua/export_xml.lua: CUT, OUT
  - lua/verify_cuts.lua: CUT_A, CUT_B, RANGE
  - lua/qc_stills.lua: CUT, FRAMES, OUTDIR
- Job files: jobs/*.lua, one per revision; template in jobs/example_swap.lua. Ops: delete, place, swap, move, fill_holes; refs give grade sources; verify.allow_audio lists the audio allowed to change.
- Python (device shell, ~/mnt paths), run from py/:
  - map_timeline.py: pieces, black holes, repeated shots, long stretches without cutaways
  - qc_soft.py: soft shots with a review sheet
  - find_slomo.py: slo-mo clips plus labelled strips
  - cdl_solve.py: prints a Lua CDL ready for a job file
  - bed_reduck.py: re-ducks a music bed after a line moves; bit-identical elsewhere
  - loudness.py, contact_sheet.py
- Graphics: anim/explainer.py plus a spots file (template anim/spots_example.py) gives bold explainers on a dark panel, ProRes 4444 alpha; use --preview before rendering; renders are budgeted and resumable.
- Per-project settings: projects/<name>/project.json (paths, path_map, tracks, cleared music, names, grade and mix targets). Create one for each new project; see projects/example.

## Pipeline
1. Map: export XML; build an item table (track, name, start/end, in/out, path); identify pieces by markers/end cards; mark lip-sync A-roll (on-screen speaker + A1 dialogue) vs B-roll.
2. Edit from a plan file (JSON/Lua table), never by hand-clicking.
3. Audio: dialogue chain (HPF 80 Hz, gain to speech target, comp 2.5:1, limiter, 96-sample latency fix, 13-frame handles). Remove hum by notching steady tonal peaks found in at least 8 one-second blocks. Music beds per piece with speech-activity ducking (open = speech -4 dB, duck = speech -14 dB, lift under the logo, silent on the last frame). Targets: about -16 LUFS per piece, true peak at most -1 dBTP; Bus1 limiter at -1.5 dB.
4. Grade: CDL solver per shot (white balance toward neutral, p1 to black, p99.3 to white, median power, saturation). Phone mid target 0.36-0.50. Always confirm with Resolve stills, not just source frames.
5. Graphics: PIL engine to ProRes 4444 alpha (Cormorant Garamond + Montserrat, gold/white). Explainers bold on a dark rounded panel, centred about 60% down the frame (below faces). Keep durations identical when replacing.
6. Slo-mo: the phone slo-mo clips are the 30 fps .mov files. Use distinct windows, and do not reuse the same window inside one piece.
7. QC before export:
   - black frames: holes of 3 frames or fewer; V5 animations and V3/V4 titles don't count as cover
   - soft shots: blur metric, then eyeball the worst 15
   - repeated shots: same file with overlapping ranges in one piece
   - grading coverage on every footage clip
   - loudness per piece
   - audio diff against the previous cut
   - stills contact sheet sent to the user
8. Deliver: In/Out per piece; H.264, 1080x1920, 25p, about 20 Mb/s, AAC 320. Review copies get a FOR REVIEW watermark and timecode burn-in.

## Per-project file
Keep project.json in the project folder with:
- footage roots, timeline names, piece ranges
- cleared music list, lower-third names
- CDLs, mix targets, slo-mo clip list
Read it at the start of every session.
