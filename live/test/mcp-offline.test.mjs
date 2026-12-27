import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import Ajv from "ajv/dist/2020.js";
import { batchHosts, batchReport } from "../src/batch-snapshot.js";
import {
  createSession,
  serverInfo,
  snapshotTools,
} from "../src/mcp-offline.js";
import { historyInput, monthlyHistory } from "../src/monthly-history.js";
import { pageviewSnapshot } from "../src/server/estimates.js";
import history from "../src/data/monthly-history.json" with { type: "json" };
import publishers from "../src/data/sectors.json" with { type: "json" };
import { disclosures } from "../src/disclosures.js";

const root = fileURLToPath(new URL("../../", import.meta.url));
const script = (name) => join(root, "live/scripts", name + ".mjs");
const rpc = (method, params, id = 0) => ({
  jsonrpc: "2.0",
  id,
  method,
  params,
});
const call = (name, args, id) =>
  rpc("tools/call", { name, arguments: args }, id);
const init = (protocolVersion) =>
  rpc(
    "initialize",
    {
      protocolVersion,
      capabilities: {},
      clientInfo: { name: "test", version: "1" },
    },
    "init",
  );

function run(file, input, options = {}) {
  // Fail even if the handler catches an accidental request and returns fallback data.
  const guard = [
    'import net from "node:net"',
    "const fail = () => process.exit(99)",
    "globalThis.fetch = fail",
    "net.Socket.prototype.connect = fail",
    "net.Server.prototype.listen = fail",
  ].join(";\n");
  const output = execFileSync(
    process.execPath,
    ["--import=data:text/javascript," + encodeURIComponent(guard), file],
    {
      input: Array.isArray(input)
        ? input.map((row) => JSON.stringify(row)).join("\n") + "\n"
        : input,
      encoding: "utf8",
      timeout: 30000,
      maxBuffer: 32 * 1024 * 1024,
      ...options,
    },
  );
  assert.ok(output.endsWith("\n"));
  return output
    .trimEnd()
    .split("\n")
    .map((line) => JSON.parse(line));
}

test("stdio negotiation supports discovery, older clients and standalone input schemas", () => {
  const dispatch = createSession();
  for (const version of [
    "2024-11-05",
    "2025-03-26",
    "2025-06-18",
    "2025-11-25",
    "future",
  ]) {
    const hello = dispatch(init(version));
    assert.equal(hello.id, "init");
    assert.equal(
      hello.result.protocolVersion,
      version === "future" ? "2025-11-25" : version,
    );
    assert.equal(hello.result.serverInfo.version, "40.0.0");
    assert.deepEqual(hello.result.capabilities, { tools: {} });
    const { result } = dispatch(
      call("monthly_pageviews", { url: "example.org" }),
    );
    assert.equal(result.content[0].type, "text");
    assert.equal(
      "structuredContent" in result,
      hello.result.protocolVersion >= "2025-06-18",
    );
  }
  assert.deepEqual(dispatch(rpc("server/discover")).result, {
    supportedVersions: ["2026-07-28"],
    capabilities: { tools: {} },
  });
  const { tools } = dispatch(rpc("tools/list")).result;
  assert.deepEqual(
    tools.map((tool) => tool.name),
    ["compare_pageviews", "monthly_pageviews", "estimate_from_structure"],
  );
  for (const tool of tools) {
    assert.equal(tool.annotations.readOnlyHint, true);
    assert.equal(tool.annotations.openWorldHint, false);
    assert.doesNotMatch(JSON.stringify(tool), /\$ref|4096/);
  }
  const ajv = new Ajv();
  const [batch, monthly] = tools.map((tool) => ajv.compile(tool.inputSchema));
  assert.ok(batch({ urls: ["www.nasa.gov"] }));
  assert.equal(batch({ urls: Array(21).fill("example.org") }), false);
  assert.ok(monthly({ url: "zh.wikipedia.org", month: "2024-02" }));
  assert.equal(monthly({ url: "example.org", month: "2026-13" }), false);
});

test("bad input stays on its own line and notifications produce no output", () => {
  const ping = JSON.stringify(rpc("ping", {}, "ok"));
  const lines = Buffer.concat([
    Buffer.from('{"jsonrpc":\r\n'),
    Buffer.from([0xc3, 10]), // Missing a UTF-8 continuation byte.
    Buffer.from("a".repeat(130000) + "\n"),
    Buffer.from('{"jsonrpc":"2.0","method":"notifications/initialized"}\r\n'),
    Buffer.from('{"jsonrpc":"2.0","method":"tools/call"}\n'),
    Buffer.from(ping + "\r\n" + ping), // Also accept EOF after a complete message.
  ]);
  const replies = run(script("mcp-offline"), lines);
  assert.deepEqual(
    replies.map((r) => r.error?.code ?? r.id),
    [-32700, -32700, -32600, "ok", "ok"],
  );
  assert.deepEqual(replies.at(-1), { jsonrpc: "2.0", id: "ok", result: {} });
});

test("protocol errors, rejected tool input and missing observations stay distinct", () => {
  const dispatch = createSession();
  for (const [message, code] of [
    [null, -32600],
    [[rpc("ping")], -32600],
    [rpc("ping", {}, false), -32600],
    [rpc("ping", {}, 2.5), -32600],
    [rpc("ping", {}, null), -32600],
    [rpc("tools/list", []), -32602],
    [rpc("initialize", {}), -32602],
    [rpc("absent"), -32601],
    [call("query_traffic", { url: "secret" }), -32602],
    [call("compare_pageviews", { urls: [], secret: true }), -32602],
    [call("monthly_pageviews", { url: "example.org", secret: true }), -32602],
    [call("monthly_pageviews", { url: "example.org", month: 1 }), -32602],
  ]) {
    assert.equal(dispatch(message).error.code, code);
    assert.doesNotMatch(JSON.stringify(dispatch(message)), /secret/);
  }
  for (const request of [
    call("compare_pageviews", {
      urls: ["www.nasa.gov", "http://user:secret@example.org"],
    }),
    call("compare_pageviews", { urls: Array(21).fill("secret.org") }),
    call("monthly_pageviews", { url: "http://localhost/secret" }),
    call("monthly_pageviews", { url: "secret.org/private" }),
    call("monthly_pageviews", { url: "example.org", month: "2026-13" }),
  ]) {
    const reply = dispatch(request);
    assert.equal(reply.result.isError, true);
    assert.doesNotMatch(JSON.stringify(reply), /secret|user:|private|nasa/);
  }
  const reply = dispatch(call("monthly_pageviews", { url: "example.org" }));
  assert.equal(reply.result.structuredContent.status, "unavailable");
  assert.deepEqual(reply.result.structuredContent.months, []);
});

test("reproducible MCPB runs outside the checkout with the same source and scope as the snapshot", async (t) => {
  const folder = await mkdtemp(join(tmpdir(), "traffic watch "));
  t.after(() => rm(folder, { force: true, recursive: true }));
  const file = join(folder, "extension.mcpb");
  const build = (cwd) =>
    JSON.parse(
      execFileSync(process.execPath, [script("build-mcpb"), file], {
        encoding: "utf8",
        cwd,
        timeout: 60000,
      }),
    );
  const first = build(root);
  const archive = await readFile(file);
  assert.equal(
    first.fileSha256,
    createHash("sha256").update(archive).digest("hex"),
  );
  assert.deepEqual(build(folder), first);
  t.diagnostic("MCPB SHA-256 " + first.fileSha256);
  assert.deepEqual(await readFile(file), archive);
  const dir = join(folder, "unpacked");
  execFileSync("unzip", ["-q", file, "-d", dir]);
  const manifest = JSON.parse(
    await readFile(join(dir, "manifest.json"), "utf8"),
  );
  assert.equal(manifest.manifest_version, "0.3");
  assert.equal(manifest.version, serverInfo.version);
  assert.equal(manifest.display_name, "Traffic Watch");
  assert.equal(manifest.homepage, serverInfo.websiteUrl);
  assert.deepEqual(
    manifest.tools,
    snapshotTools.map(({ name, description }) => ({ name, description })),
  );
  assert.equal(manifest.server.mcp_config.command, "node");
  const [cmd] = manifest.server.mcp_config.args;
  const entry = cmd.replace("${__dirname}", dir);
  assert.equal(entry, join(dir, manifest.server.entry_point));
  for (const item of [
    "LICENSE",
    "COPYRIGHT.md",
    "docs/CHINESE-INDEPENDENT-BLOGS-LICENSE.txt",
    "docs/data-sources.md",
  ]) {
    assert.deepEqual(
      await readFile(join(dir, item)),
      await readFile(join(root, item)),
    );
  }
  const code = await readFile(entry, "utf8");
  assert.doesNotMatch(
    code,
    /\b(fetch|require|import|WebSocket|EventSource)\s*\(/,
  );
  assert.doesNotMatch(
    code,
    /midnightTotals|scopeNote|\.local\/|node_modules\//,
  );
  const urls = [
    "HTTPS://WWW.NASA.GOV./?private=secret",
    "www.nih.gov",
    "lemonde.fr",
    "www.lemonde.fr",
    "blog.diqigan.cn",
    "www.nasa.gov",
    "vinci.sdut.edu.cn",
    "36kr.com",
    "example.org",
    "ouest-france.fr",
    "www.moecard.app",
    "tsinghua.edu.cn",
    "102no.com",
    "bücher.de",
  ];
  const [hello, list, comparison, specific, structure] = run(
    entry,
    [
      init("2025-11-25"),
      { jsonrpc: "2.0", method: "notifications/initialized" },
      rpc("tools/list"),
      call("compare_pageviews", { urls }),
      call("monthly_pageviews", { url: "zh.wikipedia.org", month: "2024-02" }),
      call("estimate_from_structure", { url: "ameow.xyz" }),
    ],
    { cwd: folder },
  );
  assert.deepEqual(hello.result.serverInfo, serverInfo);
  assert.deepEqual(list.result.tools, snapshotTools);
  assert.equal(structure.result.structuredContent.estimate.value, 2477);
  assert.equal(structure.result.structuredContent.activity.value, 2437);
  assert.match(
    structure.result.structuredContent.activity.sourceUrl,
    /cold-activity-lock\.json$/,
  );
  assert.equal(structure.result.structuredContent.provenance, "locked");
  const report = batchReport(batchHosts(urls), pageviewSnapshot);
  assert.deepEqual(comparison.result.structuredContent, report);
  assert.deepEqual(JSON.parse(comparison.result.content[0].text), report);
  assert.doesNotMatch(JSON.stringify(comparison), /secret/);
  assert.match(
    specific.result.structuredContent.months[0].sourceUrl,
    /2024022900$/,
  );

  // Compare every historical project or publisher in the source snapshot.
  const hosts = new Set([
    ...Object.keys(history.projects),
    ...publishers.published.flatMap((row) => row.domains),
    ...disclosures
      .filter((row) => row.monthlyPv !== undefined)
      .flatMap((r) => r.hosts ?? [r.host]),
    "www.gov.hk",
    "www.moi.gov.tw",
    "playlistout.lengxiqwq.com",
  ]);
  const messages = [...hosts].map((url, i) =>
    call("monthly_pageviews", { url }, i),
  );
  const replies = run(entry, messages, { cwd: folder });
  assert.equal(replies.length, messages.length);
  for (const [i, reply] of replies.entries()) {
    const { url, month } = historyInput(messages[i].params.arguments);
    assert.equal(reply.id, i);
    assert.deepEqual(
      reply.result.structuredContent,
      monthlyHistory(url, month),
      url.hostname,
    );
  }
});
