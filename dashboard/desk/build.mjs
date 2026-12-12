// Desk bundle build: bundles the shared DashboardApp (via desk entry)
// into ../../site with hashed assets, preserving snapshot.json.
// Run from dashboard/: bun desk/build.mjs
import { createHash } from "node:crypto";
import { readFile, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import tailwindPlugin from "bun-plugin-tailwind";

await rm("../site/assets", { recursive: true, force: true });
await rm("../site/index.html", { force: true });
await rm("../site/bundle-manifest.json", { force: true });

const result = await Bun.build({
  entrypoints: ["./desk/index.html"],
  outdir: "../site",
  minify: true,
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  naming: {
    asset: "assets/[name]-[hash].[ext]",
    chunk: "assets/[name]-[hash].[ext]",
    entry: "[name].[ext]",
  },
  plugins: [tailwindPlugin],
});
if (!result.success) {
  for (const log of result.logs) console.error(log);
  throw new Error("desk build failed");
}

// Bun emits imported-asset URLs without the assets/ prefix (same quirk
// the SDK build fixes); re-prefix so Pages serves them.
const assetFiles = result.outputs
  .filter((o) => o.kind === "asset")
  .map((o) => o.path.split("/").pop());
for (const output of result.outputs) {
  if (!/\.(js|css|html)$/.test(output.path)) continue;
  let text = await output.text();
  let changed = false;
  for (const name of assetFiles) {
    const bare = `./${name}`;
    if (text.includes(bare)) {
      text = text.split(bare).join(`./assets/${name}`);
      changed = true;
    }
  }
  if (changed) await writeFile(output.path, text);
}

// Bundle manifest: parity checker verifies the deployed page was built
// from the current shared source (hash of shared UI + desk adapter).
const hash = createHash("sha256");
for (const file of [
  "shared/DashboardApp.tsx",
  "shared/api.ts",
  "shared/theme.css",
  "desk/src/main.tsx",
  "desk/src/desk-api.ts",
  "desk/index.html",
]) {
  hash.update(await readFile(file));
}
const manifest = {
  builtAt: new Date().toISOString(),
  sharedSourceHash: hash.digest("hex"),
  outputs: result.outputs.map((o) => o.path.replace(/^.*\/site\//, "")),
};
await writeFile(join("../site", "bundle-manifest.json"), JSON.stringify(manifest, null, 1));
console.log(`desk bundle outputs=${manifest.outputs.join(",")} shared=${manifest.sharedSourceHash.slice(0, 12)}`);
