// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";

const reportError = vi.fn();
vi.mock("@/lib/monitoring", () => ({ reportError: (...args: unknown[]) => reportError(...args) }));

const ticker = vi.hoisted(() => ({ add: vi.fn(), remove: vi.fn(), lagSmoothing: vi.fn() }));
vi.mock("gsap", () => ({ default: { ticker } }));
const update = vi.hoisted(() => vi.fn());
vi.mock("gsap/ScrollTrigger", () => ({ ScrollTrigger: { update } }));

import { REEL_SMOOTH_SECONDS } from "./beats";
import { LENIS_LERP, LENIS_REEL_SMOOTH_SECONDS, lenisWanted, reelSmoothSeconds, startLenis } from "./smoothScroll";

class FakeLenis {
  static made: FakeLenis[] = [];
  listeners: Array<() => void> = [];
  raf = vi.fn();
  stop = vi.fn();
  start = vi.fn();
  destroy = vi.fn();
  constructor(public options: { lerp: number; autoRaf: boolean }) {
    FakeLenis.made.push(this);
  }
  on(_event: "scroll", cb: () => void) {
    this.listeners.push(cb);
  }
}
const load = () => Promise.resolve({ default: FakeLenis });
const flush = () => new Promise((r) => setTimeout(r, 0));

afterEach(() => {
  FakeLenis.made = [];
  vi.clearAllMocks();
  document.documentElement.style.overflow = "";
});

describe("lenisWanted", () => {
  it("is on unless ?lenis=0", () => {
    expect(lenisWanted("")).toBe(true);
    expect(lenisWanted("?reelstats=1")).toBe(true);
    expect(lenisWanted("?lenis=1")).toBe(true);
    expect(lenisWanted("?lenis=0")).toBe(false);
  });

  it("reads the page's address when given none", () => {
    window.history.replaceState(null, "", "/?lenis=0");
    expect(lenisWanted()).toBe(false);
    window.history.replaceState(null, "", "/");
    expect(lenisWanted()).toBe(true);
  });
});

describe("reelSmoothSeconds", () => {
  it("tightens the spring under Lenis and keeps the loose one without it", () => {
    expect(reelSmoothSeconds("")).toBe(LENIS_REEL_SMOOTH_SECONDS);
    expect(reelSmoothSeconds("?lenis=0")).toBe(REEL_SMOOTH_SECONDS);
    expect(LENIS_REEL_SMOOTH_SECONDS).toBeLessThan(REEL_SMOOTH_SECONDS);
  });

  it("reads the page's address when given none", () => {
    window.history.replaceState(null, "", "/?lenis=0");
    expect(reelSmoothSeconds()).toBe(REEL_SMOOTH_SECONDS);
    window.history.replaceState(null, "", "/");
    expect(reelSmoothSeconds()).toBe(LENIS_REEL_SMOOTH_SECONDS);
  });
});

describe("startLenis", () => {
  it("drives Lenis from GSAP's ticker and tells ScrollTrigger of every scroll", async () => {
    const stop = startLenis(load);
    await flush();
    const lenis = FakeLenis.made[0];
    expect(lenis.options).toEqual({ lerp: LENIS_LERP, autoRaf: false });
    expect(lenis.listeners).toEqual([update]);
    expect(ticker.lagSmoothing).toHaveBeenCalledWith(0);
    const raf = ticker.add.mock.calls[0][0] as (t: number) => void;
    raf(1.5);
    expect(lenis.raf).toHaveBeenCalledWith(1500);
    stop();
    expect(ticker.remove).toHaveBeenCalledWith(raf);
    expect(ticker.lagSmoothing).toHaveBeenLastCalledWith(500, 33);
    expect(lenis.destroy).toHaveBeenCalled();
  });

  it("stops while the page is locked and starts again when it is let go", async () => {
    const stop = startLenis(load);
    await flush();
    const lenis = FakeLenis.made[0];
    expect(lenis.start).toHaveBeenCalledTimes(1);
    document.documentElement.style.overflow = "hidden";
    await flush();
    expect(lenis.stop).toHaveBeenCalledTimes(1);
    document.documentElement.style.overflow = "";
    await flush();
    expect(lenis.start).toHaveBeenCalledTimes(2);
    stop();
  });

  it("never starts when cleaned up before Lenis has loaded", async () => {
    const stop = startLenis(load);
    stop();
    await flush();
    expect(FakeLenis.made).toHaveLength(0);
    expect(ticker.add).not.toHaveBeenCalled();
  });

  it("reports a Lenis that fails to load, and the page scrolls natively", async () => {
    const error = new Error("chunk failed");
    startLenis(() => Promise.reject(error));
    await flush();
    expect(reportError).toHaveBeenCalledWith("smoothScroll", error);
    expect(ticker.add).not.toHaveBeenCalled();
  });
});
