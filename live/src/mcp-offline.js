// The tools use the same validators and snapshot functions as the HTTP API.
// The local server never imports a live provider, database or request handler.
import { structureTool, structureSnapshot } from "./blind/snapshot.js";
import { batchHosts, batchReport } from "./batch-snapshot.js";
import { historyInput, monthlyHistory } from "./monthly-history.js";
import { Problem } from "./public-url.js";
import { pageviewSnapshot } from "./server/estimates.js";
import spec from "./server/openapi.json" with { type: "json" };

export const serverInfo = {
  name: "traffic-watch",
  title: "Traffic Watch",
  version: "41.0.0",
  websiteUrl: "https://traffic-watch.verdantelm2048.chatgpt.site/en",
};

const schemas = spec.components.schemas;
const annotations = {
  readOnlyHint: true,
  destructiveHint: false,
  idempotentHint: true,
  openWorldHint: false,
};

// Return standalone JSON Schemas. A stdio client cannot resolve an OpenAPI
// component reference or use the HTTP endpoint's body size limit.
export const snapshotTools = [
  {
    name: "compare_pageviews",
    description:
      "Compare 1 to 20 homepages in a fixed offline snapshot. Results preserve input order. Compare only zero-based entries in the same group. Keep measurements, estimates and missing data separate.",
    inputSchema: {
      ...schemas.BatchInput,
      properties: {
        urls: {
          ...schemas.BatchInput.properties.urls,
          description:
            "Public domains or HTTP(S) homepages without credentials. Query strings and fragments are discarded.",
        },
      },
    },
    annotations,
  },
  {
    name: "monthly_pageviews",
    description:
      "Read all available calendar months or one YYYY-MM month for a homepage. Use the returned scope, dates and source. A gap does not imply zero. A project or group can cover several hosts.",
    inputSchema: {
      ...schemas.HistoryInput,
      properties: { url: schemas.Target, month: schemas.Month },
    },
    annotations,
  },
  structureTool,
];

const versions = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
const discoveryVersion = "2026-07-28";
const capabilities = { tools: {} };
const isObject = (value) =>
  value !== null && typeof value === "object" && !Array.isArray(value);

export function rpcError(id, code, message) {
  return { jsonrpc: "2.0", id, error: { code, message } };
}

function callTool(id, params, version) {
  const args = params?.arguments;
  const batch = params?.name === "compare_pageviews";
  const structure = params?.name === structureTool.name;
  if (!batch && !structure && params?.name !== "monthly_pageviews")
    return rpcError(id, -32602, "Expected a supported tool name");
  if (!isObject(args))
    return rpcError(id, -32602, "Expected a tool arguments object");
  if (batch) {
    if (!Array.isArray(args.urls) || Object.keys(args).length !== 1)
      return rpcError(id, -32602, "Expected a single urls array");
  } else if (structure) {
    if (typeof args.url !== "string" || Object.keys(args).length !== 1)
      return rpcError(id, -32602, "Expected a single url string");
  } else if (
    typeof args.url !== "string" ||
    (Object.hasOwn(args, "month") && typeof args.month !== "string") ||
    Object.keys(args).some((key) => !["url", "month"].includes(key))
  ) {
    return rpcError(id, -32602, "Expected url and an optional month");
  }

  try {
    let data;
    if (batch) {
      data = batchReport(batchHosts(args.urls), pageviewSnapshot);
    } else if (structure) {
      data = structureSnapshot(args.url);
    } else {
      const { url, month } = historyInput(args);
      data = monthlyHistory(url, month);
    }
    const result = { content: [{ type: "text", text: JSON.stringify(data) }] };
    if (version >= "2025-06-18") result.structuredContent = data;
    return { jsonrpc: "2.0", id, result };
  } catch (error) {
    // Rejected URLs and months are actionable tool errors. Never embed the
    // submitted address, a credential or a stack trace in the error response.
    if (!(error instanceof Problem))
      return rpcError(id, -32603, "Internal error");
    return {
      jsonrpc: "2.0",
      id,
      result: {
        content: [{ type: "text", text: error.message }],
        isError: true,
      },
    };
  }
}

export function createSession() {
  let version = versions[0];
  return (message) => {
    if (
      !isObject(message) ||
      message.jsonrpc !== "2.0" ||
      typeof message.method !== "string"
    )
      return rpcError(null, -32600, "Invalid request");
    // A notification must never run a query or produce a response.
    if (!Object.hasOwn(message, "id")) return null;
    const { id, method, params } = message;
    if (typeof id !== "string" && !Number.isSafeInteger(id))
      return rpcError(null, -32600, "Invalid request id");
    if (params !== undefined && !isObject(params))
      return rpcError(id, -32602, "Expected named parameters");

    const reply = (result) => ({ jsonrpc: "2.0", id, result });
    switch (method) {
      case "initialize":
        if (
          typeof params?.protocolVersion !== "string" ||
          !isObject(params.capabilities) ||
          typeof params.clientInfo?.name !== "string" ||
          typeof params.clientInfo.version !== "string"
        )
          return rpcError(id, -32602, "Invalid initialization parameters");
        version = versions.includes(params.protocolVersion)
          ? params.protocolVersion
          : versions[0];
        return reply({ protocolVersion: version, capabilities, serverInfo });
      case "server/discover":
        version = discoveryVersion;
        return reply({ supportedVersions: [version], capabilities });
      case "ping":
        return reply({});
      case "tools/list":
        return reply({
          tools:
            version === "2024-11-05"
              ? snapshotTools.map(({ name, description, inputSchema }) => ({
                  name,
                  description,
                  inputSchema,
                }))
              : snapshotTools,
        });
      case "tools/call":
        return callTool(id, params, version);
      default:
        return rpcError(id, -32601, "Method not found");
    }
  };
}
