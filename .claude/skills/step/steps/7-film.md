# Step 7: Posters, stills, reel, film

**Goal:** posters that hand over to the reel without a jump, 4K stills, **the reel** (the video the visitor's scroll moves through), and (if the brief asks for one) the film and its vertical cut. This is Zaitun's 5A and 5B plus H1's recording. Runs after step 6 because the posters are framed on the web opening shots and the reel is recorded from the story step 6 built.

"Film" already means two other things in this repo (the Cycles film in `scripts/blender/film/`, and `tweaks.experience = film`), so the video story is "reel" in code, docs and review pages.

Standards: `SHOWCASE_PROMPT.md` PHASE 5 and CINEMATIC PRINCIPLES; `scripts/blender/film/FILM.md`; `components/sawad/experience/README.md` "The reel". Numbers: `quality-bar.md` reel and film sections.

This step has three approvals: the storyboard first (film only), then the reel, then the renders.

## Skills

`camera-cinematography`, `archviz`, `rendering`, `compositing`, `lighting`, `lookdev`, `visual-plan`, `ffmpeg-skill`. MCP: blender, playwright (the reel is recorded from the live scene).

## Work

1. **Storyboard** (film only): shots placed from the compound's plan with `shots.mjs --compound <slug>`, greybox boards with `storyboard.py`. Shot list after the prompt's PHASE 5, adapted to the compound's own story and amenities. Tests for clearance, speed, easing and level verticals. **Stop for approval.**
2. **Posters:** one per web start view at 1920 × 1080, framed and tone mapped as the web opening shots. A poster is what shows until the opening video has its first frame, and the opening holds on its poster frame for 2 s, so the poster and the video's first frame must match: measure the mean diff and report it (Zaitun's was never measured).
3. **Stills:** 8–10 at 4K (aerial hero, eye level, details, dusk). They are also the story's fallback for visitors with no video, so they follow the story's stops.
4. **The reel.** Recorded from the compound's live scene in its capture mode (`ReelCapture.tsx`, `/?reel=1&view=<view>`) by `scripts/render-story-reel.mjs --compound <slug>`, against a dev server from a **separate snapshot worktree** (edits hot-reload a capture otherwise), at 3840 × 2160 with every plant at its finest level. It must be the final story, light and wiring: record only after steps 5 and 6 are approved, and again after any change to them or to the model.
   - **Contents:** per start view, an opening (16 s: the poster hold, then the flight to the gate; one per owner start view; a key frame every 60 frames), and one tour (1,441 frames for Zaitun's 86-unit story: 20 frames per sequence second; it is never played). Each in wide (1920 × 1080) and tall (720 × 1280, the middle strip of the wide frame), each in AV1, HEVC and H.264. Content hash in every name.
   - **The tour is encoded for the page's decoder, not for playing:** a key frame every `TOUR_GOP` (20) frames so every stop is one, no B-frames in HEVC and H.264, all frames of one quality (`flat` in `ENCODE`), because encoders give key frames more bits and at a strong setting the whole picture's colour jumps at each one, which showed as flicker on the first Zaitun reel. Do not shorten the key-frame interval to 1: Zaitun tried it for the old seeking `<video>` and the wide tour came out 57 to 65 MB against 25 to 29.
   - **Checks, per compound, before asking for approval:** two recordings of one frame byte-identical; VMAF of the tour against its own recording (HEVC and AV1 ≥ 90, H.264 ≥ 85) and of the default opening (≥ 90); the colour step at key frames (the U channel's error against the source, compare Zaitun's 0.03 to 0.10); file sizes next to Zaitun's (tour 25.5 / 11.9 MB AV1, 29.0 / 13.4 HEVC, 27.3 / 12.2 H.264, wide / tall); the first frame of the tour equals the last frame of every opening.
   - **Storage:** put the files where the owner decided in step 0. Show the owner the repo weight (about 315 MB for Zaitun) before anything is added to git.
   - **Time:** about 12 minutes for the whole reel on this Mac. Tell the owner before starting. `--views`, `--codecs`, `--no-tour`, `--encode-only`, `--no-encode` re-run a part; a stopped run resumes.
5. **Film:** preview render first (960 × 540) and the 15 s vertical cut, with the owner's music and logo (`render.sh edit --music ... --logo ...`). The music's credit goes where its licence says. Fix any shot the owner flags before the final render.
6. **Final 4K render** (`render.sh final`, ~30 h for Zaitun) only after the owner approves the preview. Tell them the expected time before starting.

## Owns

The compound's shots and storyboard, `public/sawad/scene-<slug>-*.jpg`, its stills, its reel files (`reel/<slug>-*`) and their hashes, its film outputs.

## Done when

- Storyboard approved (film only); posters, stills and the reel delivered; the poster-to-first-frame diff reported.
- The reel's numbers in a table next to Zaitun's (sizes, VMAF, key-frame colour step, recording repeatability).
- The final film render started or done, as the owner chose.
- Zaitun's posters, reel files and film files unchanged. `npm run check` passes.
- Review page published (a reel excerpt per start view, a scrub through the tour, the stops' frames, the numbers); row 7 set to "awaiting approval".
