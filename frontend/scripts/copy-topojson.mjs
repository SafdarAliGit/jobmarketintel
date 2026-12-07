// Copies the world topojson used by Plotly choropleths so maps render fully offline.
import { mkdirSync, copyFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
const require = createRequire(import.meta.url);
const src = path.join(path.dirname(require.resolve("sane-topojson/package.json")), "dist", "world_110m.json");
mkdirSync("public/topojson", { recursive: true });
copyFileSync(src, "public/topojson/world_110m.json");
console.log("topojson copied");
