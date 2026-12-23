import { actions, channels } from "../quiz/metrics.js";
import { Problem } from "../public-url.js";
import { takeBudget } from "./budget.js";
import { body, response } from "./http.js";

export async function recordQuiz(request, db) {
  const url = new URL(request.url);
  if (request.method !== "POST") throw new Problem("仅支持 POST。", 405);
  if (request.headers.get("Origin") !== url.origin)
    throw new Problem("无效来源。", 403);
  const data = await body(request);
  if (
    url.search ||
    !data ||
    typeof data !== "object" ||
    Array.isArray(data) ||
    Object.keys(data).length !== 3 ||
    !channels.includes(data.via) ||
    !actions.includes(data.action) ||
    !["zh", "en"].includes(data.lang)
  )
    throw new Problem("无效的计数类别。");
  if (
    request.headers.get("Sec-GPC") !== "1" &&
    request.headers.get("DNT") !== "1"
  ) {
    await takeBudget(db, request, "quiz");
    await db
      .prepare(
        `INSERT INTO quiz_daily (day, via, lang, action, count) VALUES (?, ?, ?, ?, 1)
      ON CONFLICT(day, via, lang, action) DO UPDATE SET count = count + 1`,
      )
      .bind(
        new Date().toISOString().slice(0, 10),
        data.via,
        data.lang,
        data.action,
      )
      .run();
  }
  return response(null, "text/plain", 204);
}
