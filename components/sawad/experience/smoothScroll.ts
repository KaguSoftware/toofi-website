import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { reportError } from "@/lib/monitoring";
import { REEL_SMOOTH_SECONDS } from "./beats";

/**
 * Lenis smooths the page's own scroll, so the captions and the panels glide with the reel instead
 * of stepping with each notch of a mouse wheel while the reel glides behind them. `?lenis=0` turns
 * it off, to compare with the browser's own scroll.
 */
export function lenisWanted(search: string = typeof location === "undefined" ? "" : location.search): boolean {
  return new URLSearchParams(search).get("lenis") !== "0";
}

/**
 * With Lenis on, the page scroll is already eased (lerp 0.1 a frame, about 0.16 s to close), so the
 * reel's spring is tightened to match: the picture stays with the captions (9 frames apart on a
 * mouse wheel against 37 with the browser's scroll and the loose spring) and stays as smooth.
 */
export const LENIS_REEL_SMOOTH_SECONDS = 0.08;
/** How far a frame of Lenis closes on its target. */
export const LENIS_LERP = 0.1;

/** The reel's spring time for this page: tight under Lenis, loose (to hide wheel notches) without it. */
export function reelSmoothSeconds(search?: string): number {
  return lenisWanted(search) ? LENIS_REEL_SMOOTH_SECONDS : REEL_SMOOTH_SECONDS;
}

type LenisLike = {
  raf(time: number): void;
  on(event: "scroll", cb: () => void): void;
  stop(): void;
  start(): void;
  destroy(): void;
};
type LenisModule = { default: new (options: { lerp: number; autoRaf: boolean }) => LenisLike };

/**
 * Starts Lenis on the window, driven by GSAP's ticker so ScrollTrigger and Lenis read one clock.
 * It stops while the page is locked (`overflow: hidden` on <html>, which the explorer sets), since
 * Lenis would otherwise still move a locked page. Lenis leaves touch scrolling to the browser and
 * honours reduced motion by itself. Returns the cleanup.
 */
export function startLenis(load: () => Promise<LenisModule> = () => import("lenis") as Promise<LenisModule>): () => void {
  let stopped = false;
  let teardown: (() => void) | null = null;
  load()
    .then(({ default: Lenis }) => {
      if (stopped) return;
      const lenis = new Lenis({ lerp: LENIS_LERP, autoRaf: false });
      lenis.on("scroll", ScrollTrigger.update);
      const raf = (time: number) => lenis.raf(time * 1000);
      gsap.ticker.add(raf);
      gsap.ticker.lagSmoothing(0);
      const html = document.documentElement;
      const sync = () => (html.style.overflow === "hidden" ? lenis.stop() : lenis.start());
      const observer = new MutationObserver(sync);
      observer.observe(html, { attributes: true, attributeFilter: ["style"] });
      sync();
      teardown = () => {
        observer.disconnect();
        gsap.ticker.remove(raf);
        gsap.ticker.lagSmoothing(500, 33);
        lenis.destroy();
      };
    })
    .catch((error: unknown) => reportError("smoothScroll", error));
  return () => {
    stopped = true;
    teardown?.();
  };
}
