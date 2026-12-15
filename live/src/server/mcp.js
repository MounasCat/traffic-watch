import { BudgetExceeded } from "./budget.js";
import { body, json } from "./http.js";
import { Problem } from "../public-url.js";
import { queryTraffic } from "./query.js";

const agentTool = {
  name: "query_traffic",
  description:
    "Read the best available public or verified traffic data for a URL. Returns metrics and provenance.",
  inputSchema: {
    type: "object",
    required: ["url"],
    properties: { url: { type: "string" } },
    additionalProperties: false,
  },
  annotations: { readOnlyHint: true },
};

export async function mcp(request, env) {
  const message = await body(request);
  const envelope = { jsonrpc: "2.0", id: message?.id ?? null };
  if (message?.method === "server/discover") {
    return json({
      ...envelope,
      result: {
        supportedVersions: ["2026-07-28"],
        capabilities: { tools: {} },
      },
    });
  }
  if (message?.method === "tools/list")
    return json({ ...envelope, result: { tools: [agentTool] } });
  if (
    message?.method !== "tools/call" ||
    message.params?.name !== agentTool.name
  ) {
    return json({
      ...envelope,
      error: { code: -32601, message: "Method not found" },
    });
  }
  try {
    const data = await queryTraffic(
      env,
      request,
      message.params.arguments?.url,
    );
    const { points, reports, ...result } = data;
    const compact = reports.map(({ points, ...report }) => ({
      ...report,
      buckets: points.length,
    }));
    return json({
      ...envelope,
      result: {
        content: [
          {
            type: "text",
            text: JSON.stringify({
              ...result,
              reports: compact,
              buckets: points.length,
            }),
          },
        ],
      },
    });
  } catch (error) {
    if (error instanceof BudgetExceeded) return error.response(envelope);
    if (!(error instanceof Problem)) throw error;
    return json({
      ...envelope,
      result: {
        content: [{ type: "text", text: error.message }],
        isError: true,
      },
    });
  }
}
