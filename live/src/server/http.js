import { Problem } from "../public-url.js";

const sharedHeaders = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self' https://dashboard.simpleanalytics.com https://simpleanalytics.com https://api.stackexchange.com https://api.npmjs.org https://api.github.com https://huggingface.co https://*.goatcounter.com https://stats.arp242.net; base-uri 'none'; frame-ancestors 'self'; form-action 'self'",
};

export function response(body, type, status = 200) {
  return new Response(body, {
    status,
    headers: {
      ...sharedHeaders,
      "Content-Type": type,
      "Cache-Control": "no-store",
    },
  });
}

export const json = (value, status) =>
  response(JSON.stringify(value), "application/json; charset=utf-8", status);

export async function readText(request, limit) {
  if (!request.body) throw new Problem("缺少请求数据。");
  const reader = request.body.getReader();
  const decoder = new TextDecoder();
  let bytes = 0;
  let content = "";
  for (;;) {
    const part = await reader.read();
    if (part.done) break;
    bytes += part.value.byteLength;
    if (bytes > limit) {
      await reader.cancel();
      throw new Problem("查询内容过长。", 413);
    }
    content += decoder.decode(part.value, { stream: true });
  }
  return content + decoder.decode();
}

export async function body(request) {
  const type = request.headers
    .get("Content-Type")
    ?.split(";", 1)[0]
    .trim()
    .toLowerCase();
  if (type !== "application/json") {
    throw new Problem("请发送 JSON 格式的查询。", 415);
  }
  const content = await readText(request, 4096);
  try {
    return JSON.parse(content);
  } catch {
    throw new Problem("查询数据格式有误。");
  }
}
