import { describe, expect, it } from "vitest";
import { BUDGETS, PLANS, buildManifest } from "./finalize-manifest.mjs";

const report = (tier: "high" | "low") => ({
  blender: "5.3.0",
  villas: [{ name: "villa-00", position: [-152, 1.2, 11.15] }],
  palette: { plaster_cream: { key: "cream", palette: "#ecdfc7", mean: "#ecdfc7" } },
  triangles: { site: tier === "high" ? 21000 : 17000 },
  aoSize: tier === "high" ? 1024 : 512,
  lamps: 52,
});

const zaitunReport = (tier: "high" | "low") => ({
  ...report(tier),
  villas: [{ name: "villa-00", type: "courtyard", position: [-362, 1.2, 32.09] }],
  apartments: [{ name: "apartment-0", position: [-156, 1.2, 24.78] }],
  amenities: ["gym", "mosque"],
  counts: { villas: 60, carports: 60, benches: tier === "high" ? 16 : 0 },
  placedTriangles: tier === "high" ? 1_000_000 : 400_000,
});

describe("finalize-manifest", () => {
  it("combines both tier reports with the file sizes", () => {
    const m = buildManifest({ high: report("high"), low: report("low") }, (f: string) => (f === "compound-high.glb" ? 3_000_000 : 1_000_000));
    expect(m.files).toEqual({ "compound-high.glb": 3_000_000, "compound-low.glb": 1_000_000 });
    expect(m.budgets).toEqual({ "compound-high.glb": BUDGETS["compound-high.glb"], "compound-low.glb": BUDGETS["compound-low.glb"] });
    expect(m.villas).toEqual(report("high").villas);
    expect(m.triangles).toEqual({ high: { site: 21000 }, low: { site: 17000 } });
    expect(m.aoSize).toEqual({ high: 1024, low: 512 });
    expect(m).not.toHaveProperty("plan");
  });

  it("refuses a model over its budget", () => {
    expect(() => buildManifest({ high: report("high"), low: report("low") }, (f: string) => (f === "compound-low.glb" ? 2_100_000 : 1))).toThrow(/compound-low\.glb 2\.10 MB > 2 MB/);
  });

  it("builds the 28 ha Zaitun manifest from its own files, with the placement counts", () => {
    const sizes: Record<string, number> = { "compound-zaitun-high.glb": 4_000_000, "compound-zaitun-low.glb": 1_500_000 };
    type Zaitun = ReturnType<typeof zaitunReport> & { plan: string; files: object; budgets: object; counts: object; placedTriangles: object };
    const m = buildManifest({ high: zaitunReport("high"), low: zaitunReport("low") }, (f: string) => sizes[f], "zaitun") as unknown as Zaitun;
    expect(m.plan).toBe("zaitun");
    expect(m.files).toEqual(sizes);
    expect(Object.keys(m.budgets)).toEqual(PLANS.zaitun.files);
    expect(m.villas[0].type).toBe("courtyard");
    expect(m.apartments).toEqual(zaitunReport("high").apartments);
    expect(m.amenities).toEqual(["gym", "mosque"]);
    expect(m.counts).toEqual({ high: zaitunReport("high").counts, low: zaitunReport("low").counts });
    expect(m.placedTriangles).toEqual({ high: 1_000_000, low: 400_000 });
  });

  it("refuses a Zaitun model over its budget, and an unknown plan", () => {
    const reports = { high: zaitunReport("high"), low: zaitunReport("low") };
    const over = BUDGETS["compound-zaitun-high.glb"] + 1_000_000;
    expect(() => buildManifest(reports, (f: string) => (f === "compound-zaitun-high.glb" ? over : 1), "zaitun")).toThrow(new RegExp(`compound-zaitun-high\\.glb ${(over / 1e6).toFixed(2)} MB`));
    expect(() => buildManifest(reports, () => 1, "bustan")).toThrow(/Unknown plan "bustan"/);
  });

  it("names a manifest and build reports for each plan", () => {
    expect(PLANS.legacy.manifest).toBe("compound.manifest.json");
    expect(PLANS.zaitun.manifest).toBe("compound-zaitun.manifest.json");
    expect(PLANS.zaitun.report("low")).toBe("build-report-zaitun-low.json");
    expect(PLANS.legacy.report("high")).toBe("build-report-high.json");
  });
});
