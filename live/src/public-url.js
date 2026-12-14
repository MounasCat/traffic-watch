const blockedSuffixes =
  /(?:^|\.)(?:localhost|local|internal|home|lan|test|invalid|example|onion|arpa)$/i;
const hostname =
  /^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])$/i;

export class Problem extends Error {
  constructor(message, status = 400) {
    super(message);
    this.status = status;
  }
}

export function normalizeTarget(value) {
  if (typeof value !== "string" || !value.trim() || value.trim().length > 512) {
    throw new Problem("请输入一个公网网址。");
  }
  const raw = value.trim();
  if (/[\s\\]/u.test(raw)) throw new Problem("网址不能包含空格或反斜杠。");
  let url;
  try {
    url = new URL(/^[a-z][a-z0-9+.-]*:/i.test(raw) ? raw : `https://${raw}`);
  } catch {
    throw new Problem("网址格式有误。");
  }
  url.hostname = url.hostname.replace(/\.$/, "");
  if (
    !["https:", "http:"].includes(url.protocol) ||
    !hostname.test(url.hostname) ||
    blockedSuffixes.test(url.hostname) ||
    url.username ||
    url.password ||
    url.port
  ) {
    throw new Problem("请使用公开域名和标准 HTTP 或 HTTPS 端口。");
  }
  if (url.search || url.hash) {
    throw new Problem("请使用不带查询参数或片段的公开链接。");
  }
  return url;
}

export async function stableId(value) {
  const hash = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(value),
  );
  return Array.from(new Uint8Array(hash).slice(0, 16), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
}
