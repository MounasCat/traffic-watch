import { test } from "node:test";
import assert from "node:assert/strict";
import { refreshSite, summary } from "./refresh-traffic.mjs";

const site = "https://traffic.example";
const ranks = { checked: 1, refreshed: 1, pending: 0 };
const sources = {
  checked: 1,
  failed: 0,
  review: 0,
  added: 0,
  pending: 0,
  inFlight: 0,
};
function fixture(options = {}) {
  const calls = { ranks: 0, sources: 0, status: 0 };
  async function fetcher(url, init) {
    assert.equal(init.redirect, "error");
    assert.ok(init.signal instanceof AbortSignal);
    if (url === site + "/api/updates/status") {
      assert.equal(init.method, "GET");
      const finished = ++calls.status;
      const status = {
        scheduler: {
          mode: "http",
          lastHttp: { ranks: { finished }, sources: { finished } },
        },
        annual: { added: 7, total: 300 },
        dap: { period: "2026-12-18" },
        pending: 0,
        inFlight: 0,
      };
      return Response.json({
        ...status,
        ...(finished === 1 ? options.before : options.after),
      });
    }
    assert.equal(init.method, "POST");
    assert.equal(init.body, "{}");
    assert.equal(init.headers["Content-Type"], "application/json");
    const name = url === site + "/api/ranks/refresh" ? "ranks" : "sources";
    if (name === "sources") assert.equal(url, site + "/api/updates/refresh");
    const num = ++calls[name];
    const data = options[name]?.(num) ?? (name === "ranks" ? ranks : sources);
    return data instanceof Response ? data : Response.json(data);
  }
  return { calls, run: () => refreshSite(site, { fetcher, now: options.now }) };
}
test("batch both queues until drained, verify writes and keep the annual count distinct from jobs", async () => {
  const { run, calls } = fixture({
    sources: (i) => ({ ...sources, pending: 3 - i, added: i === 1 ? 1 : 0 }),
    after: { annual: { added: 8, records: 2175, jobs: 369 } },
  });
  const result = await run();
  assert.deepEqual(calls, { ranks: 1, sources: 3, status: 2 });
  assert.equal(result.state, "updated");
  assert.equal(result.sources.added, 1);
  assert.match(summary(result), /2175/);
  assert.doesNotMatch(summary(result), /369/);
});
test("native clocks and invalid statuses never trigger writes", async () => {
  const native = fixture({ before: { scheduler: { mode: "native" } } });
  assert.equal((await native.run()).state, "native");
  assert.deepEqual(native.calls, { ranks: 0, sources: 0, status: 1 });
  const broken = fixture({ before: { pending: -1 } });
  await assert.rejects(broken.run(), /schema/);
  assert.deepEqual(broken.calls, { ranks: 0, sources: 0, status: 1 });
});
test("reject non-origin, plaintext and credential-bearing targets before connecting", async () => {
  let calls = 0;
  for (const uri of [
    "http://a.test",
    "https://a.test/path",
    "https://a.test:444",
    "https://a.test?x",
    "https://user:pw@a.test",
  ]) {
    await assert.rejects(
      refreshSite(uri, {
        fetcher: () => {
          calls++;
        },
      }),
      /HTTPS/,
    );
  }
  assert.equal(calls, 0);
});
test("respect leases, skipped work and per-document review without forcing retries", async () => {
  const busy = fixture({
    sources: () => ({ ...sources, checked: 0, pending: 5, inFlight: 1 }),
    after: { pending: 5, inFlight: 1 },
  });
  assert.equal((await busy.run()).state, "busy");
  assert.equal(busy.calls.sources, 1);
  const none = fixture({
    sources: () => ({ ...sources, checked: 0 }),
    ranks: () => ({ checked: 0, refreshed: 0, pending: 0 }),
  });
  assert.equal((await none.run()).state, "not-due");
  assert.equal(
    (await fixture({ sources: () => ({ ...sources, review: 1 }) }).run()).state,
    "partial",
  );
});
test("one queue failing does not block the other or leak provider responses", async () => {
  for (const failure of [
    () => new Response("secret", { status: 429 }),
    () => {
      throw new DOMException("secret", "TimeoutError");
    },
    () => ({ ...ranks, pending: 2, checked: 0, refreshed: 0 }),
    () => ({ ...ranks, refreshed: 30 }),
  ]) {
    const { run, calls } = fixture({
      ranks: failure,
      sources: (i) => ({ ...sources, pending: 2 - i }),
    });
    const result = await run();
    assert.equal(result.state, "incomplete");
    assert.doesNotMatch(summary(result), /secret/);
    assert.deepEqual(calls, { ranks: 1, sources: 2, status: 2 });
  }
});
test("enforce limits even if the server always reports more jobs", async () => {
  const capped = fixture({
    ranks: () => ({ ...ranks, pending: 1 }),
    sources: () => ({ ...sources, pending: 1 }),
  });
  assert.equal((await capped.run()).state, "incomplete");
  assert.deepEqual(capped.calls, { ranks: 20, sources: 40, status: 2 });
  let time = 0;
  const expired = fixture({ now: () => (time += 1e6) });
  assert.equal((await expired.run()).state, "incomplete");
  assert.deepEqual(expired.calls, { ranks: 0, sources: 0, status: 2 });
});
test("unconfirmed writes, data regression and outstanding jobs are not a success", async () => {
  for (const after of [
    { scheduler: { mode: "http" } },
    { pending: 4 },
    { annual: { added: 6 } },
    { dap: { period: "2026-12-17" } },
    { dap: { period: "2026-12-18", outcome: "failed:http-500" } },
  ]) {
    assert.equal((await fixture({ after }).run()).state, "incomplete");
  }
  const missed = fixture({ sources: () => ({ ...sources, added: 1 }) });
  assert.equal((await missed.run()).state, "incomplete");
});
