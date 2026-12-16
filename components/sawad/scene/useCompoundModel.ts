import { useEffect, useState } from "react";
import { useThree } from "@react-three/fiber";
import type { Group } from "three";
import { reportError } from "@/lib/monitoring";
import { disposeObject, loadCompound } from "./compoundModel";
import type { QualityTier, SceneVariant } from "./types";

/** How long the first frame waits for the baked model before showing the procedural compound. */
export const MODEL_TIMEOUT_MS = 8000;

export type CompoundModelState = {
  /** The baked compound, or null while loading and after a failure or timeout. */
  model: Group | null;
  /** True once the outcome is known: the model is in, it failed, or it took too long. */
  settled: boolean;
};

const PENDING: CompoundModelState = { model: null, settled: false };
const MISSING: CompoundModelState = { model: null, settled: true };

/**
 * Loads the baked compound for a quality tier and says when the scene may show its first
 * frame. The poster hands over to a finished compound, never to boxes that pop into a model:
 * a model that arrives after the timeout is freed, not swapped in.
 */
export function useCompoundModel(tier: QualityTier, variant: SceneVariant): CompoundModelState {
  const gl = useThree((s) => s.gl);
  const [state, setState] = useState(PENDING);

  useEffect(() => {
    let closed = false; // settled, or torn down
    let owned: Group | null = null;
    const timer = setTimeout(() => {
      if (closed) return;
      closed = true;
      reportError("sawad-scene", new Error(`Compound model not ready after ${MODEL_TIMEOUT_MS} ms; showing the procedural compound`), {
        stage: "compound-model",
        tier,
        variant,
      });
      setState(MISSING);
    }, MODEL_TIMEOUT_MS);

    loadCompound(tier, gl).then(
      (model) => {
        // Too late (timed out) or torn down: keep what is on screen and free the model.
        if (closed) {
          disposeObject(model);
          return;
        }
        closed = true;
        clearTimeout(timer);
        owned = model;
        setState({ model, settled: true });
      },
      // loadCompound has reported the failure; the procedural compound takes over.
      () => {
        if (closed) return;
        closed = true;
        clearTimeout(timer);
        setState(MISSING);
      },
    );

    return () => {
      closed = true;
      clearTimeout(timer);
      if (owned) {
        disposeObject(owned);
        setState(PENDING); // a new tier starts from a held first frame, not from a freed model
      }
    };
  }, [gl, tier, variant]);

  return state;
}
