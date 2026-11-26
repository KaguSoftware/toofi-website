# Step 5: Light and export

**Goal:** day and dusk light baked for the compound's real orientation, and the final web files (GLBs and KTX2 lightmaps) exported and inside budget. This is Zaitun's tracks 4 and 6B.

**Blocks without the real north direction.** If the brief doesn't have it, ask for it and stop.

Standards: `SHOWCASE_PROMPT.md` PHASE 4 and PHASE 6. The lightmap contract in `docs/zaitun/LIGHTING.md` and the export notes in `docs/zaitun/EXPORT.md` apply unchanged. Numbers: `quality-bar.md` light and model sections.

## Skills

`lighting`, `rendering`, `lookdev`, `archviz`, `threejs-lighting`, `threejs-textures`, `threejs-asset-pipeline`, `export-pipeline`, `asset-optimization`. MCP: blender.

## Work

1. **Sun and sky** worked out from the compound's own latitude, real north, date and time of day, with the brief's sky and air (clear, hazy, dusty, humid). The compound's setting record gets them. Don't start from Zaitun's 4.2° Erbil sun or its dusty-rose sky unless the brief asks for that look.
2. **Bake** with `lighting.py` and `bake-lightmaps.sh` for the compound, both tiers: day and dusk rigs, lights at every modelled fitting (windows room by room, street lamps, gates, amenities, pools, courts), diffuse irradiance on UV2, the page layout Zaitun uses. Check for seams, leaks and blotches; Zaitun's dusk bake came out blotchy, so look hard at dusk before calling it done.
3. **Match Cycles:** web day frames within 2% median of the Cycles reference.
4. **Export** with `export-final.sh --compound <slug>`: meshopt + KTX2, UV2 kept as `TEXCOORD_2`, ETC1S lightmap pages, glTF validator and `ktx validate` clean, lit copies match their tiles, budgets met. The pipeline is now: encode, then the diet (`diet.mjs`: AO maps and the unused second UV set stripped, the high vegetation and building atlases one or two mip levels down, the day buildings page also cut to half size for the first frame), then the export checks and budgets, then `version-assets.mjs`. A byte-exact diet: every kept buffer view copied unchanged.
5. **Far set** with `export-far.sh --compound <slug>`, built from the dieted full file (same nodes, transforms and bounds; `<slug>-far.json` records the structure check and must say `passed: true`). The first frame waits for the far set, not the full file. Zaitun's far set is 4.69 / 2.69 MB at F2A and about 4.55 / 2.62 MB now; the full files load right after it and replace it in place after the poster hold.
6. **Look gate on the far set.** `scripts/blender/far/gate.mjs far|full|mixed` across the reference cameras of the four start views, five stops and the aerial, both tiers: every camera within 2/255 on the path a visitor gets (Zaitun: 0.33 to 1.22/255). A far set rejected on sight is rejected even under 2/255 (Zaitun's first cut smeared windows).
7. **Content hashes.** `version-assets.mjs` renames every file to `name.<hash>.ext` and rewrites `assetVersions.json`; `--check` and its test must pass. Scene code reads addresses only through `assetUrl()`. The scripts keep writing stable names; `shippedPath()` finds the fresh or the versioned file.
8. Lightmap PNG masters stay out of `public/` (keep them in the git-ignored build output; only a page the scene really fetches may stay).

## Owns

The compound's lighting record, its bake outputs, its exported GLBs (full and far) and lightmaps, their content hashes, its export report and their tests.

## Done when

- Day and dusk renders from the four start views, Cycles against web comparisons with their numbers, the size table (full, far, lightmaps, first-frame set) against the bar and next to Zaitun's, and the far-set gate result per camera.
- Every shipped file has a content hash (`version-assets.mjs --check` passes).
- Zaitun's exports, far set, hashes and lightmaps unchanged. `npm run check` passes.
- Review page published; row 5 set to "awaiting approval".
