import { structureSnapshot } from "../blind/snapshot.js";
import { takeBudget } from "./budget.js";

export async function queryStructure(env, request, { url }) {
  // Validate before taking quota. No externally supplied analytics are needed.
  const result = structureSnapshot(url);
  await takeBudget(env.DB, request, "query");
  return result;
}
