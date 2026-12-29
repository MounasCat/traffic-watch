// Run from any working directory with Node 24 and live/package-lock.json.
// Usage: node live/scripts/build-mcpb.mjs [output.mcpb]
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { crc32, deflateRawSync } from "node:zlib";
import { build } from "esbuild";
import { packIndex } from "./pack-index.mjs";
import { serverInfo, snapshotTools } from "../src/mcp-offline.js";
import playlist from "../src/data/playlist-utc.json" with { type: "json" };

const live = fileURLToPath(new URL("../", import.meta.url));
const root = dirname(resolve(live));
const repository = "https://github.com/MounasCat/traffic-watch";
const entry = "server/index.mjs";
const { name, version, title, websiteUrl } = serverInfo;
const manifest = {
  manifest_version: "0.3",
  name,
  display_name: title,
  version,
  description:
    "Check URL-only estimates and compare historical pageviews offline with source links.",
  long_description:
    "Look up public homepages in a fixed Traffic Watch snapshot. Review the reporting period, source, scope and uncertainty before comparing sites. Runs locally without accounts or API keys.",
  author: { name: "MounasCat", url: "https://github.com/MounasCat" },
  homepage: websiteUrl,
  repository: { type: "git", url: repository + ".git" },
  documentation: repository + "#readme",
  support: repository + "/issues",
  server: {
    type: "node",
    entry_point: entry,
    mcp_config: { command: "node", args: ["${__dirname}/" + entry] },
  },
  tools: snapshotTools.map(({ name, description }) => ({ name, description })),
  keywords: ["pageviews", "web analytics", "traffic", "offline"],
  compatibility: { runtimes: { node: ">=24.0.0" } },
  license: "MIT",
};

function select(row, keys) {
  return Object.fromEntries(keys.map((key) => [key, row[key]]));
}

// Only retain data consumed by the offline lookup paths. Never package quotes,
// daily series, raw pages or browser-only presentation and benchmark data.
function project(file, data) {
  const fields = [
    "host",
    "hosts",
    "period",
    "monthlyPv",
    "kind",
    "url",
    "page",
  ];
  switch (file) {
    case "openapi":
      return {
        components: {
          schemas: select(data.components.schemas, [
            "BatchInput",
            "HistoryInput",
            "Target",
            "Month",
          ]),
        },
      };
    case "disclosures":
      return data
        .filter((row) => Number.isSafeInteger(row.monthlyPv))
        .map((row) => select(row, [...fields, "value"]));
    case "cn-months":
    case "cn-external":
    case "cn-extra-months":
    case "cn-history":
    case "cn-transfer":
    case "cn-followup":
    case "cn-verified":
      return { rows: data.rows.map((row) => select(row, fields)) };
    case "playlist-utc":
      return select(data, [
        "name",
        "canonicalHost",
        "source",
        "timezone",
        "monthlyPageviews",
      ]);
    case "sectors":
      return {
        start: data.start,
        end: data.end,
        published: data.published.map((row) =>
          select(
            row,
            row.domains.length === 1 ? ["domains", "pv", "path"] : ["domains"],
          ),
        ),
      };
    case "dap":
      return {
        ...select(data, ["start", "end", "source"]),
        hosts: Object.fromEntries(
          Object.entries(data.hosts).map(([h, values]) => [
            h,
            [null, values[1]],
          ]),
        ),
      };
    case "sparse-month":
      return { hosts: data.hosts, peers: [] };
    case "small-sites":
      return Object.fromEntries(
        Object.entries(data).map(([host, row]) => [
          host,
          {
            ...select(row, ["low", "high", "caution"]),
            estimate: row.high > 100 * row.low ? null : row.estimate,
          },
        ]),
      );
    case "reach-history":
    case "campus-tiers":
      return {};
    // These files contain precomputed model inputs, parameters and monthly
    // aggregates. The two largest matrices use packIndex() before this hook.
    case "cn-single-market":
    case "dap-calibration":
    case "market-model":
    case "cold-catalog":
    case "monthly-history":
    case "publisher-series":
    case "publisher-months":
    case "portal-months":
    case "prior-month":
    case "reach-model":
    case "regional-model":
    case "sitemap-examples":
      return data;
    default:
      throw new Error("Unreviewed snapshot input: " + file);
  }
}

const projections = {
  name: "offline-snapshot",
  setup(builder) {
    builder.onLoad(
      { filter: /[\\/]src[\\/](data[\\/].*|server[\\/]openapi)\.json$/ },
      async ({ path }) => {
        const data = JSON.parse(await readFile(path, "utf8"));
        return {
          loader: "json",
          contents: JSON.stringify(project(basename(path, ".json"), data)),
        };
      },
    );
  },
};

async function bundle() {
  const result = await build({
    absWorkingDir: live,
    entryPoints: ["scripts/mcp-offline.mjs"],
    bundle: true,
    platform: "node",
    target: "node24",
    format: "esm",
    charset: "utf8",
    plugins: [packIndex(), projections],
    write: false,
    metafile: true,
  });
  const [output] = Object.values(result.metafile.outputs);
  // Keep the server independently runnable with no dynamic imports. Adding
  // packages requires a deliberate license review before distribution.
  if (
    result.outputFiles.length !== 1 ||
    output.imports.length ||
    Object.keys(result.metafile.inputs).some((file) =>
      file.includes("node_modules/"),
    )
  )
    throw new Error("Unexpected runtime dependency in offline bundle");
  return result.outputFiles[0].contents;
}

// Minimal ZIP32 for this fixed, short list of trusted archive names. Fixed
// dates, permissions, entry order and compression avoid host metadata.
function zip(files) {
  const local = [];
  const directory = [];
  let offset = 0;
  for (const [file, value] of files) {
    const label = Buffer.from(file);
    const data = Buffer.from(value);
    const packed = deflateRawSync(data, { level: 9 });
    const header = Buffer.alloc(30);
    header.writeUInt32LE(0x04034b50);
    header.writeUInt16LE(20, 4); // ZIP 2.0
    header.writeUInt16LE(0x800, 6); // UTF-8 names
    header.writeUInt16LE(8, 8); // Deflate
    header.writeUInt16LE(33, 12); // 1980-01-01 00:00:00
    header.writeUInt32LE(crc32(data), 14);
    header.writeUInt32LE(packed.length, 18);
    header.writeUInt32LE(data.length, 22);
    header.writeUInt16LE(label.length, 26);
    local.push(header, label, packed);

    const index = Buffer.alloc(46);
    index.writeUInt32LE(0x02014b50);
    index.writeUInt16LE(0x0314, 4); // Unix
    header.copy(index, 6, 4);
    index.writeUInt32LE(0o100644 * 65536, 38);
    index.writeUInt32LE(offset, 42);
    directory.push(index, label);
    offset += header.length + label.length + packed.length;
  }
  const central = Buffer.concat(directory);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50);
  end.writeUInt16LE(files.length, 8);
  end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(central.length, 12);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...local, central, end]);
}

const guide = [
  "# Traffic Watch",
  "",
  "Run node server/index.mjs with Node.js 24 or later. The server reads and writes",
  "one UTF-8 JSON-RPC message per line over stdio. The input limit is 64 KiB per line.",
  "The three read-only tools use a fixed offline snapshot. They send no requests,",
  "write no local history and require no account, credentials or package installation.",
  "",
  "- estimate_from_structure accepts an exact public homepage such as ameow.xyz.",
  "  Distinguish locked records, controls and replays. A gap is never zero.",
  "- compare_pageviews accepts a urls array of 1 to 20 public homepages.",
  "- monthly_pageviews accepts a url and optionally a month such as 2026-11.",
  "",
  "Try comparing www.nasa.gov with www.nih.gov or looking up en.wikipedia.org.",
  "Keep each period, scope and source with its result. Missing data is unknown.",
  "Model ranges are empirical. A rolling 30-day window can span two calendar months.",
  "",
  "[Dashboard](" + websiteUrl + ") · [Source](" + repository + ")",
  "",
  "## Attribution and reuse",
  "",
  "The MIT license covers Traffic Watch code. Third-party data and derived",
  "indicators retain their own terms. Review [source credits](docs/data-sources.md)",
  "and [copyright](COPYRIGHT.md) before reuse or redistribution.",
  "Read the [online source catalog](" +
    repository +
    "/blob/main/docs/data-sources.md)",
  "for links to supporting studies and data outside the bundle.",
  "The Chinese independent blogs directory is credited to Tim Qian in",
  "[the bundled license](docs/CHINESE-INDEPENDENT-BLOGS-LICENSE.txt).",
  "GA4 views from [PGSTY](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/docs/impact-evidence/ga_monthly.csv)",
  "are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).",
  "Traffic Watch selected complete calendar months and grouped them by hostname.",
  "Monthly web application totals for [Playlist Out](" + playlist.source + ")",
  "come from " +
    playlist.publisher +
    ". See the [upstream license](" +
    playlist.license +
    ").",
  "",
].join("\n");

const json = (value) => JSON.stringify(value, null, 2) + "\n";
const packageInfo = {
  name,
  version,
  private: true,
  type: "module",
  license: "MIT",
  engines: manifest.compatibility.runtimes,
};
const files = [
  ["manifest.json", json(manifest)],
  ["package.json", json(packageInfo)],
  ["README.md", guide],
  [entry, await bundle()],
];
for (const file of [
  "LICENSE",
  "COPYRIGHT.md",
  "docs/data-sources.md",
  "docs/CHINESE-INDEPENDENT-BLOGS-LICENSE.txt",
  "docs/NAB-LICENSE.txt",
]) {
  files.push([file, await readFile(join(root, file))]);
}

const output = resolve(
  process.argv[2] ?? join(root, "dist/v42/traffic-watch-v42.mcpb"),
);
if (!output.endsWith(".mcpb") || process.argv.length > 3)
  throw new Error("Expected an optional output.mcpb file");
const bytes = zip(files);
await mkdir(dirname(output), { recursive: true });
await writeFile(output, bytes);
const fileSha256 = createHash("sha256").update(bytes).digest("hex");
console.log(
  JSON.stringify({ output, version, bytes: bytes.length, fileSha256 }),
);
