import { batchHosts, batchReport } from "../batch-snapshot.js";
import { Problem } from "../public-url.js";
import { takeBudget } from "./budget.js";
import { pageviewSnapshot } from "./estimates.js";

export async function queryBatch(env, request, input) {
  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input) ||
    Object.keys(input).length !== 1 ||
    !Object.hasOwn(input, "urls")
  )
    throw new Problem("只接受 urls 数组。 / Expected a single urls array.");
  const hosts = batchHosts(input.urls);
  // Validation, then a single all-or-nothing reservation. No domain is
  // evaluated if either the per-client or shared minute cap would be exceeded.
  await takeBudget(env.DB, request, "query", Date.now(), new Set(hosts).size);
  return batchReport(hosts, pageviewSnapshot);
}
