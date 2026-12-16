#!/usr/bin/env node
/**
 * Writes a model manifest from the Blender build reports (the villa-NN empties' world positions
 * in three.js space, the palette check, triangle counts) plus the optimised file sizes, and fails
 * if a file is over its budget.
 *
 *   node scripts/blender/finalize-manifest.mjs                 7 ha layout -> compound.manifest.json
 *   node scripts/blender/finalize-manifest.mjs --plan zaitun   28 ha masterplan -> compound-zaitun.manifest.json
 *
 * (run by scripts/blender/build.sh)
 */
import { readFileSync, statSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const BUDGETS = {
  "compound-high.glb": 5_000_000,
  "compound-low.glb": 2_000_000,
  // Provisional (track 1B) until track 6A sets the 28 ha budgets: 4x the site, 60 villas and seven
  // amenity models. With the vegetation and life GLBs this stays inside the 15 MB initial load.
  "compound-zaitun-high.glb": 10_000_000,
  "compound-zaitun-low.glb": 5_000_000,
};

/**
 * legacy: the 7 ha layout, still drawn for Bustan Dijla and Shatt Gardens.
 * zaitun: the 28 ha Zaitun Hills masterplan (layout.ts `plan...`).
 */
export const PLANS = {
  legacy: { files: ["compound-high.glb", "compound-low.glb"], manifest: "compound.manifest.json", report: (tier) => `build-report-${tier}.json` },
  zaitun: { files: ["compound-zaitun-high.glb", "compound-zaitun-low.glb"], manifest: "compound-zaitun.manifest.json", report: (tier) => `build-report-zaitun-${tier}.json` },
};

const here = (p) => fileURLToPath(new URL(p, import.meta.url));
export const MODELS_DIR = here("../../public/sawad/models/");
export const MANIFEST_PATH = here("../../public/sawad/models/compound.manifest.json");

/** Builds the manifest from the per-tier build reports; `sizeOf` returns a file's size in bytes. */
export function buildManifest(reports, sizeOf, plan = "legacy") {
  if (!PLANS[plan]) throw new Error(`Unknown plan "${plan}" (expected ${Object.keys(PLANS).join(" or ")})`);
  const { high, low } = reports;
  const names = PLANS[plan].files;
  const files = Object.fromEntries(names.map((f) => [f, sizeOf(f)]));
  const budgets = Object.fromEntries(names.map((f) => [f, BUDGETS[f]]));
  const over = Object.entries(files).filter(([f, size]) => size > budgets[f]);
  if (over.length) throw new Error(`Over budget: ${over.map(([f, s]) => `${f} ${(s / 1e6).toFixed(2)} MB > ${budgets[f] / 1e6} MB`).join(", ")}`);
  const manifest = {
    generatedBy: "scripts/blender/build.sh",
    blender: high.blender,
    villas: high.villas,
    files,
    budgets,
    palette: high.palette,
    triangles: { high: high.triangles, low: low.triangles },
    aoSize: { high: high.aoSize, low: low.aoSize },
    lamps: high.lamps,
  };
  if (plan !== "zaitun") return manifest;
  return {
    plan,
    ...manifest,
    apartments: high.apartments,
    amenities: high.amenities,
    counts: { high: high.counts, low: low.counts },
    placedTriangles: { high: high.placedTriangles, low: low.placedTriangles },
  };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const flag = process.argv.indexOf("--plan");
  const plan = flag > 0 ? process.argv[flag + 1] : "legacy";
  const { report, manifest: out } = PLANS[plan] ?? PLANS.legacy;
  const read = (tier) => JSON.parse(readFileSync(here(`./out/${report(tier)}`), "utf8"));
  const manifest = buildManifest({ high: read("high"), low: read("low") }, (f) => statSync(MODELS_DIR + f).size, plan);
  writeFileSync(MODELS_DIR + out, JSON.stringify(manifest, null, 2) + "\n");
  for (const [f, size] of Object.entries(manifest.files)) console.log(`${f}: ${(size / 1e6).toFixed(2)} MB (budget ${manifest.budgets[f] / 1e6} MB)`);
}
