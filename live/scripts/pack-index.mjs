// Bundle the two matrices under a single domain dictionary. The source JSON
// remains readable and directly importable by Python and unbundled JS.
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const dir = fileURLToPath(new URL("../src/data/", import.meta.url));
const globalPath = dir + "reach-index.json";
const regionPath = dir + "regional.json";

// Reserve 0 for null. Emit big-endian digits, starting at ASCII 48 for
// the last digit or 48 + 32 for any preceding continuation digit.
function encode(value) {
  if (
    value !== null &&
    (!Number.isSafeInteger(value) || value < 0 || value >= 0xffffffff)
  )
    throw new Error("Expected nullable, unsigned index value");
  let n = value === null ? 0 : value + 1;
  let out = String.fromCharCode(48 + (n & 31));
  for (n >>>= 5; n; n >>>= 5) out = String.fromCharCode(80 + (n & 31)) + out;
  return out;
}

function pack(names, table) {
  const { rows, ...meta } = table;
  // regional_sources.py filters the global index in insertion order.
  // Fail the build if that contract changes instead of dropping any sites.
  const keys = Object.keys(rows);
  let i = 0;
  const stream =
    names
      .map((name) => {
        if (!Object.hasOwn(rows, name)) return "";
        const fields = rows[name];
        if (keys[i++] !== name || fields.length !== meta.fields.length)
          throw new Error("Index order or width changed");
        return fields.map(encode).join("");
      })
      .join(" ") + " ";
  if (i !== keys.length) throw new Error("Unknown domain in regional index");
  return { meta, stream };
}

export function packIndex() {
  return {
    name: "traffic-index",
    setup(builder) {
      let snapshot;
      const read = async (path) => JSON.parse(await readFile(path, "utf8"));
      builder.onLoad(
        { filter: /[\\/](reach-index|regional)\.json$/ },
        async ({ path }) => {
          if (path !== globalPath && path !== regionPath) return;
          const regional = path === regionPath;
          const index = await (snapshot ??= read(globalPath));
          const names = Object.keys(index.rows);
          if (names.some((name) => name.includes(" ")))
            throw new Error("Invalid domain name");
          const { meta, stream } = pack(
            names,
            regional ? await read(path) : index,
          );
          const keys = regional
            ? "Object.keys(index.rows)"
            : JSON.stringify(names.join(" ")) + '.split(" ")';
          return {
            loader: "js",
            resolveDir: dir,
            contents: `
            import { unpackRows } from "../packed-rows.js";
            ${regional ? 'import index from "./reach-index.json" with {type:"json"};' : ""}
            const snapshot = ${JSON.stringify(meta)};
            snapshot.rows = unpackRows(${keys},${JSON.stringify(stream)},snapshot.fields.length);
            export default snapshot;
          `,
          };
        },
      );
    },
  };
}
