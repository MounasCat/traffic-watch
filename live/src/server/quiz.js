import { actions, channel, channels, needsChannel } from "../quiz/metrics.js";
import { Problem } from "../public-url.js";
import { takeBudget } from "./budget.js";
import { body, response } from "./http.js";

async function increment(db, via, lang, action) {
  await db
    .prepare(
      `INSERT INTO quiz_daily (day, via, lang, action, count) VALUES (?, ?, ?, ?, 1)
     ON CONFLICT(day, via, lang, action) DO UPDATE SET count = count + 1`,
    )
    .bind(new Date().toISOString().slice(0, 10), via, lang, action)
    .run();
}

function allowsMeasurement(headers) {
  return headers.get("Sec-GPC") !== "1" && headers.get("DNT") !== "1";
}

// Browser activation is a useful signal, not proof that a unique person
// arrived. Do not infer arrivals from reloads, API requests or preview bots.
export function taggedArrival(request, url, db) {
  const headers = request.headers;
  if (
    request.method !== "GET" ||
    ![
      "/",
      "/en",
      "/quiz",
      "/en/quiz",
      "/blind",
      "/en/blind",
      "/stability",
      "/benchmark",
      "/en/stability",
      "/en/benchmark",
    ].includes(url.pathname) ||
    !allowsMeasurement(headers) ||
    headers.get("Sec-Fetch-Mode") !== "navigate" ||
    headers.get("Sec-Fetch-Dest") !== "document" ||
    headers.get("Sec-Fetch-User") !== "?1" ||
    headers.get("Sec-Fetch-Site") !== "cross-site" ||
    headers.has("Sec-Purpose") ||
    headers.has("Purpose")
  )
    return;
  const via = channel(url.search);
  if (via === "other") return;
  return increment(
    db,
    via,
    url.pathname.startsWith("/en") ? "en" : "zh",
    "arrival",
  );
}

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
    (needsChannel(data.action) && data.via === "other") ||
    !["zh", "en"].includes(data.lang)
  )
    throw new Problem("无效的计数类别。");
  if (allowsMeasurement(request.headers)) {
    await takeBudget(db, request, "quiz");
    await increment(db, data.via, data.lang, data.action);
  }
  return response(null, "text/plain", 204);
}
