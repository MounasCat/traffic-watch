import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { parseHTML } from "linkedom";
import { runtime } from "../scripts/runtime.mjs";
import worker from "../dist/server/index.js";
import { monthlyHistory } from "../src/monthly-history.js";
import { quizPage, rounds, winner } from "../src/quiz/page.js";
import { setupQuiz } from "../src/quiz/client.js";
import { actionCounter, channel } from "../src/quiz/metrics.js";

const origin = "https://quiz.example.org";

test("all six answers match full-month, exact-host records", async () => {
  const hosts = new Set();
  for (const { sites } of rounds)
    for (const [host, pages, pv] of sites) {
      assert.ok(!hosts.has(host));
      hosts.add(host);
      const data = monthlyHistory(new URL("https://" + host), "2026-11");
      assert.equal(data.source, "Umami");
      assert.deepEqual(data.hosts, [host]);
      assert.equal(data.months[0].value, pv);
      assert.ok(pages > 0);
    }
  assert.equal(hosts.size, 6);
});

test("either language lets readers finish, check the answer against the source and start over without sending choices", async () => {
  for (const en of [true, false]) {
    const { document } = parseHTML(quizPage(en));
    const copied = [];
    const win = {
      location: new URL(
        (en ? "/en/quiz" : "/quiz") + "?via=github&url=secret#private",
        origin,
      ),
      navigator: { clipboard: { writeText: async (s) => copied.push(s) } },
      fetch: assert.fail,
    };
    const el = (s) => document.querySelector(s);
    setupQuiz(document, win);
    assert.equal(el("#next"), null);
    for (const [i, { sites }] of rounds.entries()) {
      const correct = winner(i);
      el(`[data-choice="${i === 0 ? 1 - correct : correct}"] .art`).click();
      const best = el("button.best");
      assert.ok(best.disabled);
      assert.ok(
        best.textContent.includes(sites[correct][2].toLocaleString("en-US")),
      );
      assert.equal(
        el('a[data-action="record"]').href,
        (en ? "/en" : "") + "/lookup/" + sites[0][0],
      );
      if (en) assert.doesNotMatch(el("main").textContent, /[\u4e00-\u9fff]/);
      if (i === 2) assert.match(el("#stage strong").textContent, /2 \/ 3/);
      el("#next").click();
    }
    assert.ok(el("#stage").textContent.includes(rounds[0].sites[0][0]));
    assert.equal(el("#next"), null);
    el("#invite").click();
    await setImmediate();
    assert.deepEqual(copied, [
      origin + (en ? "/en/quiz" : "/quiz") + "?via=friend",
    ]);
  }
});

test("only named channels are accepted, without arbitrary identifiers", () => {
  assert.equal(channel("?via=github"), "github");
  assert.equal(channel("?ref=realrank.lol"), "directory");
  assert.equal(channel("?ref=realrank.lol&via=github"), "github");
  for (const s of [
    "",
    "?via=github&via=directory",
    "?via=user123",
    "?ref=https://realrank.lol/path",
    "?ref=realrank.lol&ref=example.org",
    "?via=bad&ref=realrank.lol",
    "?via=constructor",
    "?via=__proto__",
  ])
    assert.equal(channel(s), "other");
});

test("the Worker only increments day, language, fixed channel and action counters", async (t) => {
  const mf = runtime("quiz", { databaseOnly: true });
  t.after(() => mf.dispose());
  const DB = await mf.getD1Database("DB");
  for (const file of [
    "0000_monitors.sql",
    "0009_budget_expiry.sql",
    "0010_quiz_daily.sql",
  ]) {
    const migration = await readFile(
      new URL("../drizzle/" + file, import.meta.url),
      "utf8",
    );
    for (const sql of migration.split("--> statement-breakpoint"))
      await DB.prepare(sql).run();
  }
  const send = async (input, headers = {}, extra = "") =>
    (
      await worker.fetch(
        new Request(origin + "/events/quiz" + extra, {
          method: "POST",
          headers: {
            Origin: origin,
            "content-type": "application/json",
            ...headers,
          },
          body: JSON.stringify(input),
        }),
        { DB },
        {},
      )
    ).status;
  const start = { via: "github", lang: "en", action: "start" };
  assert.equal(await send(start), 204);
  assert.equal(await send(start), 204);
  assert.equal(await send(start, { Origin: "https://other.invalid" }), 403);
  assert.equal(await send(start, { "Content-Type": "text/plain" }), 415);
  assert.equal(await send(start, {}, "?name=example"), 400);
  assert.equal(await send(start, { DNT: "1" }), 204);
  assert.equal(await send(start, { "Sec-GPC": "1" }), 204);
  for (const bad of [
    { ...start, score: 2 },
    { ...start, via: "https://example.org" },
    { ...start, lang: "FR" },
    { ...start, action: "answer" },
    { ...start, action: "lookup", via: "other" },
    { ...start, action: "blind", via: "other" },
    { ...start, action: "example", via: "other" },
    { ...start, action: "repo", via: "other" },
    { ...start, action: "compare", via: "other" },
    { ...start, action: "evidence", via: "other" },
    null,
    [],
  ])
    assert.equal(await send(bad), 400);
  const { results } = await DB.prepare("SELECT * FROM quiz_daily").all();
  assert.equal(results.length, 1);
  const [{ day, ...rest }] = results;
  assert.match(day, /^\d{4}-\d{2}-\d{2}$/);
  assert.deepEqual(rest, { ...start, count: 2 });
  for (const action of ["compare", "evidence"]) {
    assert.equal(await send({ ...start, action }), 204);
    assert.equal(await send({ ...start, action, host: "example.org" }), 400);
  }
  assert.equal(
    (await worker.fetch(new Request(origin + "/events/quiz"), { DB }, {}))
      .status,
    405,
  );
});

test("a tagged link counts one real lookup with no query, path, cookie or referrer URL", () => {
  const hits = [];
  const win = {
    location: new URL(
      "/en?via=directory&url=private.example#sensitive",
      origin,
    ),
    navigator: {},
    fetch: async (path, options) => hits.push({ path, options }),
  };
  const count = actionCounter(win, true);
  count({ isTrusted: false }, "lookup");
  count({ isTrusted: true }, "unrecognized");
  win.navigator.doNotTrack = "1";
  count({ isTrusted: true }, "lookup");
  win.navigator.doNotTrack = "0";
  win.navigator.globalPrivacyControl = true;
  count({ isTrusted: true }, "lookup");
  assert.equal(hits.length, 0);
  win.navigator.globalPrivacyControl = false;
  for (let i = 0; i < 3; i++) count({ isTrusted: true }, "lookup");
  assert.equal(hits.length, 1);
  const { path, options } = hits[0];
  assert.equal(path, "/events/quiz");
  assert.equal(options.referrerPolicy, "origin");
  assert.equal(options.credentials, "omit");
  assert.deepEqual(JSON.parse(options.body), {
    via: "directory",
    lang: "en",
    action: "lookup",
  });
  for (const action of ["compare", "evidence"]) {
    count({ isTrusted: false }, action);
    count({ isTrusted: true }, action);
    count({ isTrusted: true }, action);
  }
  assert.deepEqual(
    hits.map((h) => JSON.parse(h.options.body).action),
    ["lookup", "compare", "evidence"],
  );
  assert.doesNotMatch(JSON.stringify(hits), /private|sensitive/);
  for (const query of ["", "?via=unknown", "?via=github&via=release"]) {
    win.location.search = query;
    for (const action of ["lookup", "compare", "evidence"])
      actionCounter(win, false)({ isTrusted: true }, action);
  }
  assert.equal(hits.length, 3);
});

test("entry counts require a tagged, user-activated cross-site navigation", async () => {
  const writes = [];
  const DB = {
    prepare: (sql) => ({
      bind: (...args) => ({
        run: async () => {
          if (sql.includes("quiz_daily")) writes.push(args);
        },
      }),
    }),
  };
  const via = "/en?via=directory";
  async function view(path, patch = {}, method = "GET") {
    const jobs = [];
    await worker.fetch(
      new Request(origin + path, {
        method,
        headers: {
          "Sec-Fetch-Mode": "navigate",
          "Sec-Fetch-Dest": "document",
          "Sec-Fetch-User": "?1",
          "Sec-Fetch-Site": "cross-site",
          ...patch,
        },
      }),
      { DB },
      { waitUntil: (p) => jobs.push(p) },
    );
    await Promise.all(jobs);
  }
  await view(via);
  await view("/quiz?via=github");
  await view("/stability?via=community");
  await view("/en/stability?via=friend");
  await view("/stability?via=friend", { "Sec-GPC": "1" });
  await view("/en/stability?via=directory", { DNT: "1" });
  for (const patch of [
    { "Sec-Fetch-Mode": "cors" },
    { "Sec-Fetch-Dest": "iframe" },
    { "Sec-Fetch-User": "?0" },
    { "Sec-Fetch-Site": "same-origin" },
    { "Sec-Purpose": "prefetch" },
    { Purpose: "preview" },
    { DNT: "1" },
    { "Sec-GPC": "1" },
  ])
    await view(via, patch);
  for (const path of [
    "/en",
    "/en?via=unknown",
    "/en?via=community&via=friend",
    "/en/lookup/site.example?via=github",
  ])
    await view(path);
  await view(via, {}, "HEAD");
  assert.deepEqual(
    writes.map((r) => r.slice(1)),
    [
      ["directory", "en", "arrival"],
      ["github", "zh", "arrival"],
      ["community", "zh", "arrival"],
      ["friend", "en", "arrival"],
    ],
  );
});
