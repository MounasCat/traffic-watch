import { cp, mkdir, writeFile } from "node:fs/promises";
import { build } from "esbuild";
import { buildBlind } from "./scripts/build-blind.mjs";
import { buildDashboards } from "./scripts/dashboard-pages.mjs";
import { packIndex } from "./scripts/pack-index.mjs";

await mkdir("dist/.openai", { recursive: true });
await mkdir("dist/server", { recursive: true });
// A fresh checkout has a public template only. Never commit a bound Site ID.
try {
  await cp(".openai/hosting.json", "dist/.openai/hosting.json");
} catch (error) {
  if (error.code !== "ENOENT") throw error;
  await cp(".openai/hosting.example.json", "dist/.openai/hosting.json");
}
await cp("drizzle", "dist/drizzle", { recursive: true });
await mkdir("dist/web", { recursive: true });
await buildDashboards();
await buildBlind();
for (const [name, entry] of [
  ["traffic", "traffic-client"],
  ["language", "language"],
  ["challenge", "challenge"],
  ["english", "english"],
  ["lab", "lab/client"],
  ["quiz", "quiz/client"],
  ["stability", "stability/client"],
  ["benchmark", "benchmark/client"],
  ["blind-metrics", "blind/metrics"],
  ["dashboard", "dashboard/client"],
]) {
  const web = await build({
    entryPoints: [`src/${entry}.js`],
    bundle: true,
    write: false,
    platform: "browser",
    format: "iife",
    target: "es2022",
    charset: "utf8",
    minifyWhitespace: true,
    legalComments: "none",
  });
  await writeFile(`dist/web/${name}.bundle.txt`, web.outputFiles[0].contents);
}
await build({
  entryPoints: ["src/worker.js"],
  outfile: "dist/server/index.js",
  plugins: [packIndex()],
  platform: "neutral",
  target: "es2022",
  charset: "utf8",
  minifyWhitespace: true,
  format: "esm",
  bundle: true,
  loader: {
    ".html": "text",
    ".css": "text",
    ".txt": "text",
    ".svg": "text",
    ".jpg": "binary",
  },
  legalComments: "none",
});
