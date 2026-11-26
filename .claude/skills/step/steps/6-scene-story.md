# Step 6: Scene and story

**Goal:** the compound live in the web scene and its own showcase: opening, scroll story, captions in English and Arabic, explore modes, homes panel, day and dusk. This is Zaitun's 7B and 7C, on the components step 0 made generic, so the work here is the compound's config, story and copy, not new engine code.

Since H1, visitors see the story as a recorded reel and the live scene opens only on Explore. So this step builds the live scene and the story camera, which is what Explore shows and what the reel is recorded from, and proves the story on a **preview reel**. The final reel is step 7; the reel's player and its measurements are step 8.

Standards: `SHOWCASE_PROMPT.md` PHASE 7 and CINEMATIC PRINCIPLES. `components/sawad/experience/README.md` ("What a visitor gets", "The story", "The reel"). Numbers: `quality-bar.md` live 3D, reel and page sections.

## Skills

`threejs-react-three-fiber`, `threejs-interaction`, `threejs-loaders`, `threejs-performance`, `gsap-scrolltrigger`, `gsap-react`, `gsap-timeline`, `theatre-js`, `threejs-animation`, `threejs-postprocessing`, `design-motion-principles`, `frontend-design`, `impeccable`, `web-design-guidelines`, `arabic-writing`, `vercel-react-best-practices`, `next-dev-loop`, `webapp-testing`. MCP: playwright, chrome-devtools.

## Work

1. **Scene.** The compound's site in its own setting (ground, water of its kind or none, surroundings to the horizon, ground cover, sky and haze), ground under every road and step, the fallback compound, markers on every home, vegetation and life from step 4, the four start views, the tour and the orbit limits. The first frame waits for the far set (step 5) and the plant and life libraries; the full model replaces it after the poster hold. Shaders compile ahead in hidden frames, so no program is built in the first visible frame (F1).
2. **Story.** The compound's config file in `components/sawad/experience/compounds/`: a 14 s opening per start view (the reel's opening is 16 s: the 2 s hold on the poster frame, then the flight), five scroll stops from the brief's story, camera paths that pass the clearance, pan-rate (32 degrees per sequence second) and easing tests. The tour is recorded at 20 frames for every sequence second, so a path the tests pass at the sequence's own time step is also the path the frames show; keep stops on whole sequence seconds, because every stop is a key frame of the tour file. The ambient circuit for visitors who don't scroll was the live story's; the reel rests on the gate instead, so only author a circuit if the owner wants the live explorer to drift.
3. **Captions** in English and Arabic, with numbers from the data (`lib/sawad/i18n.ts` keys, editable inline like the rest of the site). Arabic written with `arabic-writing`, not translated word for word. Show the owner both before calling the step done.
4. **Explore:** the live scene opens on the shot the reel shows (a short flight in, or the gate), page scroll locks, Back removes the canvas and returns to the reel. Orbit, walk with the touch joystick (walk bounds and water from the site), clickable homes with the panel, day and dusk. Tier and gating are decided as `capability.ts` does (F1): by short side, pointer and GPU name, software renderers refused, no Explore button where the scene cannot run, the quality monitor removing it for a device that stays under 20 fps.
5. **Sound:** an ambience that fits the site (water, wind, birds, life), as AAC (`.m4a`, faststart, the way F4 shipped Zaitun's bed). Music only if the owner gives a track with its licence and credit.
6. **Stills** for the visitors who get no video (reduced motion, Save-Data, 2g, no JS, a reel that fails in every codec) with `render-story-stills.mjs --compound <slug>`.
7. **The early script** for the compound (`early.ts`): which opening file the browser takes, the tier's far model and the texture decoder as preload hints while the page is parsed, and the download sizes named on the Explore button (`LIVE_DOWNLOAD_MB`; set from a measurement, not copied from Zaitun's 3.6 and 6.1, which already under-state Zaitun's own Explore download).
8. **Preview reel.** Record the story with `render-story-reel.mjs --compound <slug> --views <one> --codecs h264` against a dev server run from a separate snapshot worktree (edits hot-reload a capture otherwise). It is labelled preview, never committed and never shipped. Use it to judge the scroll feel, the stops, the captions over the picture and the Explore handover. If the preview shows the scroll stepping, stop and look at `?reelstats=1` before blaming the story.
9. **Where it shows:** mount it where the owner chose in step 0; the compound's page, finder and links point at it; other compounds' pages unchanged. The finder's scene asks for the far set only.

## Owns

The compound's experience config, its caption keys, its stills, its early-script entries, its scene tests, its page wiring.

## Done when

- The experience runs end to end in EN and AR on desktop and the phone profile: the preview reel and its captions at every stop, Explore and Back, both languages, day and dusk in Explore.
- Fps and draw calls measured in Explore at the opening and each stop against the bar.
- Zaitun's showcase unchanged (its frames, its reel and tests). `npm run check` passes.
- Review page published; row 6 set to "awaiting approval".
