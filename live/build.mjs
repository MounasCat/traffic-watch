import { cp, mkdir, writeFile } from "node:fs/promises";
import { build } from "esbuild";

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
const web = await build({
  entryPoints: ["src/traffic-client.js"],
  bundle: true,
  write: false,
  platform: "browser",
  format: "iife",
  target: "es2022",
  legalComments: "none",
});
await writeFile("dist/web/traffic.bundle.txt", web.outputFiles[0].contents);
await build({
  entryPoints: ["src/worker.js"],
  outfile: "dist/server/index.js",
  platform: "neutral",
  target: "es2022",
  format: "esm",
  bundle: true,
  loader: { ".html": "text", ".css": "text", ".txt": "text" },
  legalComments: "none",
});
