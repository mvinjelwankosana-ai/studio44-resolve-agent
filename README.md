# Studio44 Resolve Agent

**Lets Claude revise, grade, mix and check social video in the free version of DaVinci Resolve, without ever touching an approved cut.**

An AI editing agent for **DaVinci Resolve**, built by [Nkosana Mvinjelwa](https://linktr.ee/mvinjelwankosana) at Studio44 Cape Town.

**Who it's for:** video editors and small studios who cut reels, highlight reels and podcast clips in Resolve and want an AI to handle revision rounds, grading checks, audio and QC while they stay in charge of every change.

![A lower third rendered by anim/lower_third.py](docs/lower-third.gif)

*A lower third made with `anim/lower_third.py`: ProRes 4444 with alpha, shown here over a plain background.*

Claude drives Resolve through this toolkit to revise, grade, mix and quality-check social video (reels, highlight reels, podcast cuts). It runs on the **free** version of Resolve, where external scripting isn't available, by writing Lua jobs that run inside Resolve's own console, plus Python tools for analysis, grading, audio and motion graphics.

It was built and proven on a real client project: a 12-reel social campaign plus a long highlight reel, revised through more than ten cuts. The client's files and names have been removed from this public copy.

## What it does

| Stage | Tool | What happens |
|---|---|---|
| Map | `lua/export_xml.lua`, `py/map_timeline.py` | Exports the cut and lists every piece, black frame, repeated shot and long stretch without a cutaway |
| Check | `py/qc_soft.py`, `py/find_slomo.py`, `py/cdl_solve.py` | Finds soft shots, finds slow-motion clips, solves a colour grade (CDL) for replacement shots |
| Plan | `jobs/*.lua` | One job file per revision: swaps, adds, moves, hole fills, grades, and which audio is allowed to change |
| Dry run | `lua/apply_job.lua` with `DRY = true` | Every step is located and reported; nothing changes |
| Build | `lua/apply_job.lua` | Backs up the source cut, duplicates it to a new cut name, runs the job on the copy, compares the audio, ends with `PROBLEMS: none` or a list |
| Proof | `lua/qc_stills.lua`, `py/contact_sheet.py`, `lua/verify_cuts.lua` | Graded stills and a contact sheet for review; compares two cuts for sync, video changes and black frames |
| Graphics | `anim/explainer.py`, `anim/lower_third.py` | Renders explainers and lower thirds to ProRes 4444 with alpha |
| Audio | `py/bed_reduck.py`, `py/loudness.py` | Re-ducks a music bed when a line moves; checks loudness per piece |
| Social cut-downs | `py/ad_reels.py`, `lua/build_reels.lua`, `py/reel_sync_check.py` | Builds ad reels from an approved export, with a call-to-action end card, at -14 LUFS for social |

## Rules the agent follows

- **Never touch an approved cut.** Every revision copies the latest cut to "Cut vN+1" and refuses if that name already exists. The source is backed up (.drt and FCP7 XML) first.
- **No ripple edits.** Replacements keep the same start and length. If a new clip can't be placed, the old one goes back.
- **Sync is sacred.** Audio is compared after every job; only the changes listed in the job may differ. A lip-sync shot only moves together with its line, and the music bed is re-ducked for that stretch only.
- **Human checks.** Each stage reports what was done, what changed and any problems. The agent stops and asks about music licensing, names on lower thirds, which take to use, and anything that would move audio.

## Quick start

Open **Workspace > Console** in Resolve, choose Lua, and paste:

```lua
AGENT = "/Users/<you>/Desktop/Studio44 Resolve Agent/"
JOB = AGENT .. "jobs/example_swap.lua"; DRY = true
dofile(AGENT .. "lua/apply_job.lua")
```

- Resolve's free version (21.x) has no Python or external scripting, but Lua inside Resolve works. Check that Lua still runs before installing any Resolve update.
- The console has no `io` or `os.execute`, so results come back as one printed line. Create output folders from a shell first.
- With Resolve Studio, the same logic can run from Python outside Resolve (DaVinciResolveScript).

Python tools need Python 3, `numpy`, `Pillow` and `ffmpeg`. For example, to make a lower third like the one above:

```bash
python3 anim/lower_third.py --name "Jane Doe" --role "Founder, Example Co." --out lower_third.mov --preview preview.png
```

**Fonts:** the motion graphics use Cormorant Garamond and Montserrat (both free on Google Fonts, OFL licence). Download them and save them in `anim/font/` as `cg-400-normal.ttf`, `cg-400-italic.ttf`, `cg-500-normal.ttf`, `cg-600-normal.ttf`, `ms-400.ttf`, `ms-500.ttf` and `ms-600.ttf`.

## Folders

- `lua/`: shared library, job runner, XML export, cut comparison, QC stills, reel builder, range renders
- `py/`: timeline map, soft-shot QC, slow-motion finder, CDL solver, music bed re-ducker, loudness, contact sheet, ad reels, reel sync check
- `anim/`: motion graphics engine, explainers, lower thirds, example spots file
- `jobs/`: job files, one per revision (`example_swap.lua` is the template)
- `projects/<name>/project.json`: per-project settings (paths, tracks, cleared music, names, grade and mix targets)
- `PLAYBOOK.md`: the instructions the AI agent works from

## Technical notes learned the hard way

- `AppendToTimeline` source frames count from the file's first frame, in the clip's own fps, and the end frame is exclusive. Clips that aren't 25 fps are retried until the length on the timeline is exact.
- Fuji files carry a camera start timecode that has to be subtracted; phone files start at 0.
- New WAVs import as 24 fps; set them to 25 on import.
- Exporting a still straight after a page switch returns the previous frame, so the QC tool waits first.
- Grades: `SetCDL` and `CopyGrades` work from the API; `ExportLUT` does not.
- At a dialogue join, finish the speaker's sentence under a cutaway, where lip-sync can't be seen, and add short fades on every audio edit.
- Never leave a music-only stretch while a speaker's face is on screen.

## More

This is one of the Lusana agents (Lusana Cut). The others, including [Lusana Ask](https://github.com/mvinjelwankosana-ai/lusana-ask) and [Lusana Chase](https://github.com/mvinjelwankosana-ai/lusana-chase), are on my profile: [github.com/mvinjelwankosana-ai](https://github.com/mvinjelwankosana-ai). Follow along if they're useful to you.
