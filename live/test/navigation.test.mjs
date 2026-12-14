import assert from "node:assert/strict";
import { test } from "node:test";
import {
  readJsonResponse,
  readSharedTarget,
  sharePath,
} from "../src/navigation.js";

const host = "https://monitor.example.com";

test("school links use a URL-free path and old query-parameter links still work", () => {
  assert.equal(
    sharePath("https://www.suda.edu.cn/?utm_source=chat"),
    "/lookup/www.suda.edu.cn",
  );
  assert.equal(
    readSharedTarget(new URL("/lookup/suda.edu.cn", host)),
    "suda.edu.cn",
  );
  assert.equal(
    readSharedTarget(new URL("/?url=www.suda.edu.cn", host)),
    "www.suda.edu.cn",
  );
  const article = "https://en.wikipedia.org/wiki/Python_(programming_language)";
  const link = new URL(sharePath(article), host);
  assert.equal(link.search, "");
  assert.equal(readSharedTarget(link), article);
});

test("CDN HTML error pages surface as a readable query error", async () => {
  const blocked = new Response("<html>403 CloudFront</html>", {
    status: 403,
    headers: { "Content-Type": "text/html" },
  });
  await assert.rejects(readJsonResponse(blocked), /查询请求被访问规则拒绝/);
  await assert.rejects(
    readJsonResponse(Response.json({ error: "请输入网址。" }, { status: 400 })),
    /请输入网址/,
  );
  assert.deepEqual(await readJsonResponse(Response.json({ status: "ready" })), {
    status: "ready",
  });
});
