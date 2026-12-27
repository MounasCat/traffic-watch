import { BudgetExceeded } from "./budget.js";
import { body, json, response } from "./http.js";
import { Problem } from "../public-url.js";
import { structureTool } from "../blind/snapshot.js";
import { queryStructure } from "./structure.js";
import { queryHistory } from "./history.js";
import { queryBatch } from "./batch.js";
import spec from "./openapi.json" with { type: "json" };
import { queryTraffic } from "./query.js";

// Older clients use initialize. The discovery-based client already shipped
// with this service has a separate handshake and does not need a session.
const discoveryVersion = "2026-07-28";
const initializeVersions = ["2025-11-25", "2025-06-18", "2025-03-26"];
const capabilities = { tools: {} };

const agentTool = {
  name: "query_traffic",
  description:
    "Read public or verified metrics and their sources for a public URL. Distinguish measured page views from visits, estimates and rankings.",
  inputSchema: {
    type: "object",
    required: ["url"],
    properties: {
      url: {
        type: "string",
        description:
          "Public hostname or HTTP(S) URL. Query strings and fragments are discarded.",
      },
    },
    additionalProperties: false,
  },
  annotations: { readOnlyHint: true },
};

const batchTool = {
  name: "compare_pageviews",
  description:
    "Look up 1 to 20 public homepages from a fixed snapshot. Results preserve input order. Compare only entries in the same returned group, using zero-based item indexes. Distinguish measured pageviews, estimates and missing evidence.",
  inputSchema: spec.components.schemas.BatchInput,
  annotations: {
    readOnlyHint: true,
    idempotentHint: true,
    openWorldHint: false,
  },
};

const historyTool = {
  name: "monthly_pageviews",
  description:
    "Read complete calendar-month pageviews for one public homepage from fixed sources. Include month as YYYY-MM for one month. Never treat a gap as zero or equate a project, group of hosts or historical domain with one current host.",
  inputSchema: spec.components.schemas.HistoryInput,
  annotations: batchTool.annotations,
};

const isObject = (value) =>
  value !== null && typeof value === "object" && !Array.isArray(value);

function rpcError(id, code, message, status = 200) {
  return json({ jsonrpc: "2.0", id, error: { code, message } }, status);
}

function initialize(id, params) {
  if (
    typeof params?.protocolVersion !== "string" ||
    !isObject(params.capabilities) ||
    typeof params.clientInfo?.name !== "string" ||
    typeof params.clientInfo.version !== "string"
  )
    return rpcError(id, -32602, "Invalid initialization parameters");
  const protocolVersion = initializeVersions.includes(params.protocolVersion)
    ? params.protocolVersion
    : initializeVersions[0];
  return json({
    jsonrpc: "2.0",
    id,
    result: {
      protocolVersion,
      capabilities,
      serverInfo: { name: "traffic-watch", version: spec.info.version },
    },
  });
}

// Preserve metric labels and provenance. Omit the potentially long time
// series at both levels, retaining each series length for existing clients.
function compactReport({ points, reports, sources, ...summary }) {
  const reach = summary.reach;
  if (reach?.scenarios) {
    // As on the dashboard, a very wide interval is not a usable point estimate.
    summary.reach = {
      ...reach,
      scenarios: reach.scenarios.map((row) =>
        row.wide ? { ...row, estimate: null } : row,
      ),
    };
  }
  return {
    ...summary,
    sources: sources.map(({ source, status }) => ({ source, status })),
    reports: reports.map(({ points, ...report }) => ({
      ...report,
      buckets: points.length,
    })),
    buckets: points.length,
  };
}

async function callTool(request, env, envelope, params) {
  if (typeof params?.name !== "string")
    return rpcError(envelope.id, -32602, "Missing tool name");
  const batch = params.name === batchTool.name;
  const history = params.name === historyTool.name;
  const structure = params.name === structureTool.name;
  if (!history && !batch && !structure && params.name !== agentTool.name)
    return rpcError(envelope.id, -32601, "Method not found");
  const args = params.arguments;
  if (
    batch &&
    (!isObject(args) ||
      !Array.isArray(args.urls) ||
      Object.keys(args).length !== 1)
  )
    return rpcError(envelope.id, -32602, "Expected a single urls array");
  if (
    !batch &&
    !history &&
    (!isObject(args) ||
      typeof args.url !== "string" ||
      Object.keys(args).length !== 1)
  )
    return rpcError(envelope.id, -32602, "Expected a single url string");

  if (
    history &&
    (!isObject(args) ||
      typeof args.url !== "string" ||
      Object.keys(args).some((key) => !["url", "month"].includes(key)) ||
      (Object.hasOwn(args, "month") && typeof args.month !== "string"))
  )
    return rpcError(envelope.id, -32602, "Expected url and an optional month");

  try {
    if (batch || history || structure) {
      const lookup = structure
        ? queryStructure
        : history
          ? queryHistory
          : queryBatch;
      const data = await lookup(env, request, args);
      return json({
        ...envelope,
        result: {
          content: [{ type: "text", text: JSON.stringify(data) }],
          structuredContent: data,
        },
      });
    }
    const data = await queryTraffic(env, request, args.url);
    return json({
      ...envelope,
      result: {
        content: [{ type: "text", text: JSON.stringify(compactReport(data)) }],
      },
    });
  } catch (error) {
    if (error instanceof BudgetExceeded) return error.response(envelope);
    // A rejected URL is a tool result. Keep the same actionable message as
    // the web client, but never return provider exceptions or upstream keys.
    if (error instanceof Problem)
      return json({
        ...envelope,
        result: {
          content: [{ type: "text", text: error.message }],
          isError: true,
        },
      });
    return rpcError(envelope.id, -32603, "Internal error", 500);
  }
}

export async function mcp(request, env) {
  if (request.method !== "POST") {
    const result = response(null, "application/json", 405);
    result.headers.set("Allow", "POST");
    return result;
  }
  const origin = request.headers.get("Origin");
  if (origin !== null && origin !== new URL(request.url).origin)
    return rpcError(null, -32600, "Invalid origin", 403);
  const version = request.headers.get("MCP-Protocol-Version");
  if (
    version !== null &&
    version !== discoveryVersion &&
    !initializeVersions.includes(version)
  )
    return rpcError(null, -32600, "Unsupported protocol version", 400);

  let message;
  try {
    message = await body(request);
  } catch (error) {
    if (!(error instanceof Problem)) throw error;
    if (error.status === 400) return rpcError(null, -32700, "Parse error", 400);
    return rpcError(null, -32600, error.message, error.status);
  }
  if (
    !isObject(message) ||
    message.jsonrpc !== "2.0" ||
    typeof message.method !== "string"
  )
    return rpcError(null, -32600, "Invalid Request", 400);

  // Notifications have no response payload. Never run a query or consume
  // quota for a message with no request ID, even if it says tools/call.
  if (!Object.hasOwn(message, "id"))
    return response(null, "application/json", 202);
  const { id, method, params } = message;
  if (typeof id !== "string" && !Number.isSafeInteger(id))
    return rpcError(null, -32600, "Invalid request id", 400);
  if (params !== undefined && !isObject(params))
    return rpcError(id, -32602, "Expected named parameters");

  const envelope = { jsonrpc: "2.0", id };
  switch (method) {
    case "initialize":
      return initialize(id, params);
    case "server/discover":
      return json({
        ...envelope,
        result: {
          supportedVersions: [discoveryVersion],
          capabilities,
        },
      });
    case "ping":
      return json({ ...envelope, result: {} });
    case "tools/list":
      return json({
        ...envelope,
        result: { tools: [agentTool, batchTool, historyTool, structureTool] },
      });
    case "tools/call":
      return callTool(request, env, envelope, params);
    default:
      return rpcError(id, -32601, "Method not found");
  }
}
