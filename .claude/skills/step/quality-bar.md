# Quality bar

Every new compound must meet these numbers. They are what Zaitun Hills measured at acceptance (`docs/zaitun/QA.md`, `docs/zaitun/EXPORT.md`, the 7D notes in `docs/zaitun/STATUS.md`), revised on 2026-11-27 for the optimization plan (F tracks) and the reel (H1 and the tour decoder, commit 8e9083d).

**How to read the numbers.** Three kinds, and every figure in a report says which it is:
- **Bar:** a number the compound must meet.
- **Zaitun measured (acceptance):** from 2026-11-20, before the optimization tracks and before the reel. Where the optimization has moved the figure, the old one stays only as a ceiling.
- **Zaitun now:** file sizes read from `public/sawad/` on 2026-11-27, or numbers from an H1 or F-track document. Not rig timings: the rig pass (decision D16) and QA2 have not run, so no optimization timing is accepted yet. When QA2 records them, they replace the ceilings here.

Measure the same way Zaitun did: production build (`next build` + `next start`), Chrome, Apple-silicon Mac at 120 Hz, quality level 2 unless stated. Timings go through the P0 rig (`scripts/perf/`, rig lock, AC power, Low Power Mode off); the chrome-devtools and Playwright MCP servers are for behaviour and bytes.

A number that is missed means the step is not done. Raising a budget is the owner's call, with the options and their costs laid out (as 6B did), never the step's.

## Code

| Check | Bar |
|---|---|
| `npm run check` | passes; 0 lint errors and 0 warnings; coverage thresholds not lowered |
| Test gate | every new or changed source file has a test; `untested-baseline.json` not grown |
| Data matches model | every home in `lib/sawad/data.ts` has a modelled plot of the right type and every plot has a home (tests) |
| Placement | every building within 5 cm of its plot in the layout data (manifest test) |
| Zaitun | Zaitun's reference frames within 1/255 mean diff of step 0's capture; Zaitun's tests unchanged; Zaitun's 30 reel files keep their hashes |
| Shared reel code | the `TOUR_GOP` test, the decoder, frame and beats tests pass; `?reelstats=1` on Zaitun's tour still shows no missed frames |

## Model and assets

| Check | Bar | Zaitun measured (acceptance) | Zaitun now |
|---|---|---|---|
| Compound GLB, full, high / low | ≤ 10.5 / 5.2 MB (ceiling until QA2) | 10.26 / 4.97 MB | 5.85 / 3.63 MB (the diet, F2B) |
| Far set, high / low (what the first frame waits for) | ≤ 4.7 / 2.7 MB | none | 4.55 / 2.62 MB |
| Models at first load, high / low | ≤ 12.0 / 5.8 MB (ceiling until QA2) | 11.73 / 5.61 MB | far set + vegetation + life: 5.45 / 3.25 MB |
| Lightmap set per state (day, dusk), high / low | ≤ 1.0 / 0.35 MB | 0.94 / 0.31 MB | same; the first frame takes the day buildings page at half size (0.26 MB, T36) |
| Textures | 2K max (1K low tier), KTX2; the high vegetation atlas 1K, the high building atlas 1K with 512 normals (F2B) | same | same |
| The diet | AO maps and the unused second UV set stripped except where a mesh needs them (court lattices); the far set built from the dieted full file with the same nodes, transforms and bounds (`zaitun-far.json` `passed: true` equivalent) | none | yes |
| Content hashes | every file the scene fetches from `public/sawad/` has a hash in its name; `node scripts/blender/version-assets.mjs --check` and `version-assets.test.ts` pass | none | yes |
| Far-set look gate | all reference cameras within 2/255 on the visitor's path (`scripts/blender/far/gate.mjs far\|full\|mixed`) | none | 0.33–1.22/255, 22 cameras (F2A; F2B's changes not yet gated) |
| Validation | glTF validator and `ktx validate` clean | clean | clean |
| Detail level | both tiers carry the same features as Zaitun's: high has bevels, trims, lattices or screens, benches; low drops them | | |
| Visual faults | no z-fighting, light leaks, stretched textures, floating objects, seams | none | |

## Setting

| Check | Bar |
|---|---|
| Own setting | land, water, surroundings, plants, ground cover, sky, sun and sound all from the brief; nothing of Zaitun's setting appears unless the brief asks for it |
| Horizon | every wide shot shows the compound's own surroundings out to the horizon, with no edge of the world, no empty ground and no repeated tiles in view |
| Real place | the land matches the elevation data and the sun matches the coordinates, date and time |
| Water | each kind present looks as good as Zaitun's stream: reflections, sun glitter, movement, a believable edge |

## Light

| Check | Bar | Zaitun measured |
|---|---|---|
| Web day lightmap vs Cycles | median within 2% | 1.7% |
| States | day and dusk baked, dusk practicals at every modelled fitting | yes |
| Orientation | baked for the real north from the owner | yes |

## The reel (what nearly every visitor sees)

Zaitun's figures here come from `docs/zaitun/perf/H1.md` (second encode), the reel README and the tour decoder work, all in headless Chrome on one Mac. Nothing below has been timed on the rig, on Safari, on Firefox or on a real phone.

| Check | Bar | Zaitun measured |
|---|---|---|
| Nothing 3D before Explore | no `.glb`, `.ktx2`, transcoder or three.js request, no `<canvas>`, no WebGL context until the visitor presses Explore (reduced motion, Save-Data and 2g fetch no video either) | pass |
| Scroll smoothness (the mp4 problem) | `?reelstats=1`: no missed frames on a slow scroll, a scroll back, and at 4× CPU throttle; missed frames only right after a far jump, and they clear. Decoder path in Chrome. The CPU throttle does not slow hardware HEVC decode, so say which decoder was used | 0 missed frames on slow scroll, scroll back, a far jump and 4× CPU (HEVC, hardware) |
| The `<video>` fallback | forced on (no `VideoDecoder`), the tour still reaches every stop's exact frame and is reported nowhere as an error; forced decoder failure reports one `StoryReel` warning with `stage: "decoder"` | before the decoder: median seek 6 ms desktop, 4 ms phone shape, 0 frames off at all stops (the seek path now backs it up; its smoothness on a slow scroll is the weak point) |
| Stops are exact | at each of the five stops the frame shown is the stop's frame (`tourSeekTime(at)`), 0 frames off, both shapes, both locales; at the top the tour sits on frame 0 | 2.350, 6.017, 11.350, 17.350, 24.017 s, 0 off |
| Tour file | 20 frames per sequence second, a key frame every `TOUR_GOP` (20), no B-frames in HEVC and H.264, one quality for all frames (`flat`); colour step at key frames small | 1,441 frames; U error at key frames 0.032 HEVC, 0.047 H.264, 0.101 AV1 (first encode 0.107 to 0.158) |
| Tour quality | VMAF against its own recording: HEVC and AV1 ≥ 90, H.264 ≥ 85 | 90.4 HEVC, 90.5 AV1, 85.1 H.264 |
| Opening quality | VMAF ≥ 90 for the default (flight) wide AV1 | 89.8 AV1 (flight, wide) |
| Sizes, wide / tall | report next to Zaitun's; the owner decides any rise | tour 25.5 / 11.9 MB AV1, 29.0 / 13.4 HEVC, 27.3 / 12.2 H.264; opening flight 5.26 / 2.74 AV1. Whole reel 30 files, about 315 MB |
| Codecs | every clip in AV1, HEVC and H.264; the first the browser "probably" plays is used; a file that fails (aborted or served as junk) gives way to the next, reported as a warning; only H.264 failing brings the stills | pass in Chrome |
| Bytes to the opening's first frame plus 5 s, desktop / phone | report, with the tour's range requests counted; no more than Zaitun's | 12.4 / 6.9 MB (second encode, dev server, tour fetched during the opening). The 4.5 / 6.7 MB in older notes are from the first encode: stale |
| Bytes of pressing Explore, desktop / phone | the number `LIVE_DOWNLOAD_MB` names on the button equals the measured one | 8.0 / 4.9 MB measured against 6.1 / 3.6 MB named (first encode era; still to correct) |
| Poster to reel | the opening's first frame against its poster: mean diff reported | not measured |
| Reel to Explore | the explorer's first shot against the reel's frame: mean diff reported; the cross-fade shows no jump other than plants changing detail | close, "not identical" (H1 open item i), no number |
| Browsers | Chrome, Safari 26 or later, Safari before 26 (fallback), Firefox, a real phone, software AV1 on a weak device: each checked, or listed to the owner as unchecked | Chrome only |
| Recording | 3840 × 2160, every plant at its finest level, two recordings of the same frame byte-identical; rerecorded after any change to story, look or model | yes |
| Repo weight | the owner has decided where the video lives (git, LFS or a CDN) before the files are added | 300 MB in git for Zaitun alone (H1 open item l); undecided for a second compound |

## Live 3D (opened by Explore, and the source of the reel)

| Check | Bar | Zaitun measured (acceptance) |
|---|---|---|
| Desktop fps | opening ≥ 65, tour stops ≥ 90 (target after F3: 60 held, no frame over 20 ms) | 65–70, 91–120 |
| Draw calls at the opening (desktop level 2) | ≤ 350 | 313 |
| Triangles at the heaviest stop | ≤ 0.9M desktop, ≤ 150k phone tier (target after F2B and F3: 300k phone) | 0.89M, 150k |
| Phone emulation (low tier, 4× CPU) | ≥ 30 fps, worst frame ≤ 33 ms | 60–76 fps, 26 ms |
| Start-up stall, phone profile (4× CPU) | target: under 0.3 s, no task over 200 ms; no shader program built in the first visible frame (F1) | 2–3 s before F1; 0 programs in the first frame after |
| Explore load, phone profile (Fast 4G, 4× CPU, cold) | target: live scene in 5 s | 9.6 s before F2A and F1; 5.34 s after F2A |
| Handover in | Back from Explore returns to the reel; Explore opens on the reel's shot; no console errors across five open and close cycles; memory flat after them | pass (cycles not measured) |
| Quality monitor | a device under 20 fps at its lowest level for ten seconds loses the Explore button and keeps the reel | in |
| Camera paths | tests for clearance, pan rate and easing on every path | yes |

## Page and accessibility

| Check | Bar | Zaitun measured |
|---|---|---|
| Content load, phone profile (Fast 4G, 4× CPU, cold) | LCP ≤ 1.4 s, CLS 0 | 0.65–1.4 s, 0 |
| Poster hold | the opening holds on its poster frame for 2 s, then plays | 11.3/255 mean diff at the cut before the reel (live scene settle over 3.5 s) |
| Scroll sync | the picture within a fraction of a second of the scroll (about 0.3 s, the follow spring); one caption at a time on fast scrolls | yes |
| Lighthouse accessibility / best practices / SEO | 100 / 100 / 100 on every page that shows the compound, EN and AR | 100 / 100 / 100 |
| Lighthouse performance, mobile, `/` and `/ar` | target: 80 or more on an official run | 62 and 58 at baseline |
| Bilingual | EN ltr and AR rtl end to end: captions, panels, numbers in Arabic-Indic digits, no Latin digits in the Arabic viewport | pass |
| Homes | real clicks fly to the home and open the panel with type, status, bedrooms, areas, outlook, handover, price, finder link; enquiry link when available | pass |
| Reduced motion, Save-Data, 2g | no canvas, no models, no video fetched; stills with an "Explore in 3D" button (not for Save-Data and 2g) | pass |
| Errors | 0 console errors; every error reported as `StoryReel` or the component's name, never swallowed | 0 |

## Film and stills (when the brief asks for a film)

| Check | Bar |
|---|---|
| Storyboard | approved before any final render |
| Posters | one per web start view at 1920 × 1080, framed and tone mapped as the web opening shots |
| Stills | 8–10 at 4K: aerial hero, eye level, details, dusk |
| Film | 60–90 s at 4K, plus a 15 s vertical cut; AgX, grade, grain, vignette; music with its credit |

## Still open on Zaitun too (not yet a bar)

Real-phone fps and a real mid-range Android phone (30 fps or more, no frame over 50 ms), response to taps under 200 ms, Safari and Firefox on the reel's decoder, the plan's transfer targets (5 MB desktop and 3 MB phone before the live scene, which H1 changes to bytes before Explore), Lighthouse performance. Measure them for every compound and report them next to Zaitun's; they become a bar once QA2 records them.
