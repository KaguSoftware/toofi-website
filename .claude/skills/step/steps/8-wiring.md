# Step 8: Wiring, performance and the reel player

**Goal:** the final files in place and tuned: baked light on the live scene (what Explore shows and the reel is recorded from), the reel playing and scrolling smoothly on every kind of visitor's device, the handovers, performance by device tier, all inside the bar. This is Zaitun's 7D, the optimization tracks' fixes that apply to a compound, and H1's player with the tour decoder.

Standards: `SHOWCASE_PROMPT.md` PHASE 7 and ACCEPTANCE CRITERIA; the 7D notes in `docs/zaitun/STATUS.md`; `docs/zaitun/perf/F1.md`, `F2A.md`, `F2B.md`, `H1.md`; `components/sawad/experience/README.md` "The reel". Numbers: `quality-bar.md` reel, live 3D, page and model sections.

Two parts, in this order: **8a** the live scene and the optimized delivery, **8b** the reel player. If 8a changes the scene's look beyond the look gate, the reel is recorded again (step 7's recording) before 8b is measured.

## Skills

`threejs-performance`, `threejs-loaders`, `threejs-react-three-fiber`, `next-bundle-optimizer`, `next-dev-loop`, `vercel-react-best-practices`, `webapp-testing`, `read-the-damn-docs` (WebCodecs, Mediabunny and the video codecs differ by browser version). MCP: playwright, chrome-devtools; the P0 rig in `scripts/perf/` for every timing.

## 8a Live scene and delivery

1. **Baked light** for the compound through `scene/bakedLight.ts`: day with the model, dusk on first request, blended with the sky; real-time shadows kept for plants, people and cars. The first frame takes the day buildings page at half size and the full page replaces it after the poster hold, on its own frames.
2. **Delivery as F1, F2A, F2B built it, for the compound:** the far set first and the full file swapped in place after the poster hold (one texture or mesh per frame, meshopt in workers); the early inline script's preloads; hidden-scene pause and keep (kept through a hide, freed after 3 minutes or at once when the canvas leaves the page); the finder's scene on the far set only; every address through `assetUrl()`.
3. **Handover:** Explore opens on the reel's shot, then the live scene takes over; measure the mean diff at the cut and report it next to Zaitun's (11.3/255 at acceptance, from poster to live scene, before the reel).
4. **Performance** of the live scene: per-copy culling, people and car distances, quality levels driven by frame rate; measure fps, draw calls and triangles at the opening and every stop on desktop and the phone profile, and the Explore download per tier, on the rig. Memory after five Explore and Back cycles: no growth.
5. Fix what misses the bar here. A fix that needs another step's files goes back to that step (say which), it doesn't get patched around.

## 8b The reel player

The player is shared code (step 0). This part proves the compound's reel runs through it on real conditions and measures it; it does not rewrite the decoder.

1. **Scroll smoothness, with `?reelstats=1` in development.** Slow scroll, a scroll back, a far jump and 4× CPU throttle, on desktop and the phone shape: missed frames (refreshes that showed the nearest frame because the right one was not decoded) must stay near zero, except right after a far jump where they must clear. Record the codec the decoder chose and say whether it decoded in hardware: the CPU throttle does not slow hardware HEVC decoding. Zaitun's result is 0 missed frames in all four.
2. **Stops are exact:** at each of the five stops the frame shown is the stop's frame, 0 frames off, both shapes, both locales; the top of the page is frame 0; one caption at a time on fast scrolls. Drive scrolls by watching the playhead, not page fractions: the story section is short, and about 30% down the page the playhead can already be at the tour's last frame.
3. **Every path, forced:** the decoder path in Chrome; no `VideoDecoder` (the `<video>` seek fallback, as Safari before 26 and Firefox on Android get it); the decoder failing (one `StoryReel` warning with `stage: "decoder"`, then the fallback); each codec aborted or served as junk in turn (AV1, then HEVC, then both; the next codec plays, a warning is reported, only H.264 failing brings the stills); the reel blocked (stills, an "Explore in 3D" button, reported as `StoryReel`); reduced motion, Save-Data and 2g (no video request at all). Nothing uncaught, no console errors.
4. **Bytes, counted fresh:** the opening's first frame plus 5 s, a full scroll through the tour (with the decoder's range requests), and pressing Explore, on the phone and the desktop shape, in every codec Chrome can be made to take. Zaitun's old table (4.5 and 6.7 MB to first frame) came from the first encode and is stale: its second encode fetched 12.4 MB desktop and 6.9 MB phone, because the tour is fetched during the opening. Report the compound's number, and put the question of holding the tour until the first scroll to the owner with the saving it would give. Set `LIVE_DOWNLOAD_MB` from the measured Explore download.
5. **Browsers and devices:** Chrome is the floor. Check Safari 26 or later (WebCodecs), Safari before 26 (fallback), Firefox, a real phone, and a device that decodes AV1 in software, or tell the owner each one is unchecked. Zaitun's reel has only been seen in Chrome. If the owner has a real phone, run `?reelstats=1` there and report.
6. **Reel and Explore:** the cross-fade from the reel to the live scene shows plants changing detail and nothing else; report the mean diff of the explorer's first shot against the reel's frame, and fix a camera or framing difference in the compound's config, not in the shared player.

## Owns

The compound's wiring and its performance settings; the compound's measured values in `early.ts` (`LIVE_DOWNLOAD_MB`, far-model addresses); shared performance or player code only where the change keeps Zaitun's frames, reel and numbers the same or better.

## Done when

- Every web, reel and model number in `quality-bar.md` measured and met, in a table next to Zaitun's, each labelled as a rig timing, a byte count or a behaviour seen in a browser.
- The forced-path table (8b.3) all green, the browsers and devices checked or listed as unchecked.
- Zaitun's frames, reel and numbers unchanged or better. `npm run check` passes.
- Review page published; row 8 set to "awaiting approval".
