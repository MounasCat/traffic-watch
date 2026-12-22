import assert from "node:assert/strict";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import { gzipSync } from "node:zlib";
import { build } from "esbuild";
import { packIndex } from "../scripts/pack-index.mjs";
import reach from "../src/data/reach-index.json" with { type: "json" };
import regional from "../src/data/regional.json" with { type: "json" };

test("bundled traffic indexes retain every domain, field, zero and missing value", async (t) => {
  const folder = await mkdtemp(join(tmpdir(), "traffic-index-"));
  t.after(() => rm(folder, { recursive: true, force: true }));
  const outfile = join(folder, "index.mjs");
  await build({
    stdin: {
      resolveDir: fileURLToPath(new URL("../src/", import.meta.url)),
      contents: `
        import reach from "./data/reach-index.json" with {type:"json"};
        import regional from "./data/regional.json" with {type:"json"};
        export { reach, regional };
      `,
    },
    plugins: [packIndex()],
    bundle: true,
    minify: true,
    target: "es2022",
    format: "esm",
    outfile,
  });
  const bundle = await import(pathToFileURL(outfile));
  for (const [key, expected] of Object.entries({ reach, regional })) {
    const { rows, ...meta } = bundle[key];
    const { rows: original, ...source } = expected;
    assert.deepEqual(meta, source);
    assert.deepEqual(Object.keys(rows), Object.keys(original));
    for (const name of Object.keys(original)) {
      assert.deepEqual(rows[name], original[name], key + " " + name);
    }
  }
  const compact = await readFile(outfile);
  const source = JSON.stringify([reach, regional]);
  assert.ok(compact.length < Buffer.byteLength(source) * 0.6);
  assert.ok(gzipSync(compact).length < gzipSync(source).length * 0.85);
});
