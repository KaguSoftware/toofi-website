# The compound scene

The 3D view of a compound: a film on Home and an explorer in the residence finder. It is built on three.js 0.187 with React Three Fiber 9.8 (`@react-three/fiber`, pinned in `package.json`). The page-level description, the model pipeline and the owner settings are in [docs/SAWAD.md](../../../docs/SAWAD.md).

## How it is put together

```
SceneViewport.tsx     the only component pages use: poster, capability gate, buttons, status
└─ SceneCanvas.tsx    the <Canvas>: renderer settings per quality tier, frame loop on/off   (lazy chunk)
   └─ SceneRoot.tsx   everything inside the canvas, plus the render pass
      ├─ SceneWorld.tsx     haze, sky, lights, terrain, water, palms, trees, buildings
      ├─ SceneMarkers.tsx   one status marker per home (explorer only)
      ├─ CameraRig.tsx      film camera, orbit controls, flights, zoom and reset
      └─ useCompoundModel.ts  loads the baked model and decides when the first frame may show
```

Plain modules with no React in them:

| File | What it holds |
| --- | --- |
| `layout.ts` | Where everything is. The single source of truth for the site plan. |
| `world.ts` | Factories for the procedural world (sky, terrain, water, palms, trees, fallback buildings), the palette, sun and haze settings. |
| `markers.ts` | Marker drawing, materials, size, draw order and picking. |
| `viewpoints.ts` | The four named views, the film path and easing. |
| `flight.ts` | Explorer camera maths: flight arc, zoom step, marker framing, orbit limits. |
| `compoundModel.ts` | Loading the baked `.glb` (KTX2 + meshopt), shadows, disposal. |
| `capability.ts` | Whether a device gets 3D at all, and which quality tier. |

## Behaviours and where they live

| Behaviour | Where |
| --- | --- |
| The poster paints first; the 3D code is a separate chunk fetched only on a capable device | `SceneViewport.tsx` (`next/dynamic`, `ssr: false`) |
| No 3D on weak devices, with Save-Data, on slow connections, or for the film under reduced motion | `capability.ts` |
| On phones the finder waits for a tap on "Show the 3D view" | `autoLoad` in `SceneViewport.tsx` |
| Nothing is drawn until the model is in, so the poster hands over to the finished compound | `SceneCanvas.tsx` holds the frame loop at `never` until `SceneRoot` reports ready |
| Model missing, or not ready after 8 seconds: procedural buildings, reported as `sawad-scene`; a late model is freed, never swapped in | `useCompoundModel.ts`, `Architecture` in `SceneWorld.tsx` |
| A failed start, a failed draw or a lost WebGL context: reported as `SceneViewport`, back to the poster | `RenderPass` in `SceneRoot.tsx`, the error boundary in `SceneViewport.tsx` |
| Paused, offscreen or in a hidden tab: no frames are drawn | `playing` in `SceneCanvas.tsx` (frame loop `demand`) |
| The film holds its opening shot (the poster frame), then circles the compound, shifted clear of the headline (mirrored in Arabic) | `CameraRig.tsx`, `viewpoints.ts` |
| Explorer: damped orbit that cannot leave the site or go underground, eased flights, a press interrupts a flight | `CameraRig.tsx`, `flight.ts` |
| Status markers by shape and colour; selection is an ink ring, never brass; a drag is not a click | `markers.ts`, `SceneMarkers.tsx` |
| The canvas is hidden from screen readers; the residence list is the accessible route | `SceneViewport.tsx` |
| Capture mode for stills (`?capture=1`, development only) | `SceneViewport.tsx`, `scripts/render-scene-stills.mjs` |

## Working on it

- **Three.js objects are mutated in helpers, not in components.** The lint rules forbid writing to values that come from hooks. Camera, scene and material writes therefore sit in small module-level functions (`applyPose`, `setSceneEnvironment`, `advanceTime`, `setCursor`).
- **Whoever creates a resource frees it.** Parts built by the factories in `world.ts` are mounted with `<primitive>` and disposed by the component that built them. The baked model belongs to `useCompoundModel`.
- **`RenderPass` owns the draw call** (`useFrame` at priority 1). A post-processing composer must replace that draw, not add a second one.
- **Frame time is clamped to 0.1 s** (`MAX_FRAME_SECONDS`), so a stalled tab resumes without a jump. Animate from the frame delta, not from the wall clock.
- **To swap one part of the world**, replace its component in `SceneWorld.tsx`. Each part (sky, terrain, water, palms, trees, buildings) is independent.

## Tests

Every file has its test beside it. Components inside the canvas are tested with `@react-three/test-renderer`: it mounts the React Three Fiber tree on a stand-in WebGL context and steps the frame loop by hand.

```sh
npx vitest run components/sawad/scene
npm run check
```

Two things to know when writing these tests:

- The test renderer cannot draw. Tests that reach `gl.render` replace it with a spy (see `SceneRoot.test.tsx`), and PMREM is stubbed (see `SceneWorld.test.tsx`).
- React Three Fiber is loaded as CommonJS in tests while the scene code imports three as an ES module, so two copies of three exist in the test process. Pass arrays (not `Vector3` instances) as JSX props, and compare objects by flags such as `isMesh`, not with `instanceof`.

After changing how the scene looks, re-render the stills with `node scripts/render-scene-stills.mjs`.
