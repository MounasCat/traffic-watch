import { historyInput, monthlyHistory } from "../monthly-history.js";
import { takeBudget } from "./budget.js";

// HTTP and MCP use the same validation, quota reservation and evidence.
export async function queryHistory(env, request, input) {
  const { url, month } = historyInput(input);
  await takeBudget(env.DB, request, "query");
  return monthlyHistory(url, month);
}
