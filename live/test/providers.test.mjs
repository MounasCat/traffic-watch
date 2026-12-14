import assert from "node:assert/strict";
import { test } from "node:test";
import { serviceResults } from "../src/service-providers.js";
import { trafficTarget, wikimediaRequest } from "../src/traffic.js";
import { applyTheme, initTheme } from "../src/theme.js";

const time = Date.parse("2026-12-11T08:00:00Z");
const copy = [
  [
    "https://gitee.com/OpenHarmony/docs",
    "gitee.com",
    "Gitee",
    "repository",
    {
      full_name: "openharmony/docs",
      stargazers_count: 7599,
      forks_count: 8092,
      watchers_count: 1420,
    },
  ],
  [
    "https://github.com/vuejs/core",
    "api.github.com",
    "GitHub",
    "repository",
    {
      full_name: "vuejs/core",
      stargazers_count: 5,
      forks_count: 2,
      subscribers_count: 1,
    },
  ],
  [
    "https://stackoverflow.com/questions/11227809/example",
    "api.stackexchange.com",
    "Stack Exchange",
    "question-views",
    { items: [{ view_count: 2068256, answer_count: 25 }] },
  ],
  [
    "https://npmjs.com/package/@scope/lib",
    "api.npmjs.org",
    "npm",
    "downloads",
    { downloads: [{ day: "2026-12-09", downloads: 10 }] },
  ],
  [
    "https://pypi.org/project/requests/",
    "pypistats.org",
    "PyPI Stats",
    "downloads",
    {
      data: [
        { date: "2026-12-09", downloads: 10, category: "without_mirrors" },
        { date: "2026-12-09", downloads: 100, category: "with_mirrors" },
      ],
    },
  ],
  [
    "https://stats.arp242.net/",
    "stats.arp242.net",
    "GoatCounter",
    "public-counter",
    { count: "1\u202f101\u202f607" },
  ],
  [
    "https://divezone.net/",
    "demo.matomo.cloud",
    "Matomo",
    "visits",
    { "2026-12-09": { nb_visits: 50 }, "2026-12-11": { nb_visits: 3 } },
  ],
  [
    "https://huggingface.co/google-bert/bert-base-uncased",
    "huggingface.co",
    "Hugging Face",
    "model",
    { id: "google-bert/bert-base-uncased", downloads: 102, likes: 10 },
  ],
];
for (const [target, upstream, name, metric, payload] of copy) {
  test(
    name + " requests a known public origin and preserves metric meaning",
    async () => {
      const parsed = await serviceResults(trafficTarget(target), {
        now: time,
        fetcher: async (address) => {
          const resource = new URL(address);
          assert.equal(resource.hostname, upstream);
          return Response.json(payload);
        },
      });
      assert.equal(parsed[0].source, name);
      const data = parsed[0].report;
      assert.equal(data.metric, metric);
      assert.ok(data.points.length || data.facts.length);
      if (name === "PyPI Stats") assert.equal(data.summary.total, 10);
      if (name === "Matomo") assert.equal(data.summary.total, 50);
      if (name === "GoatCounter") assert.equal(data.facts[0].value, 1101607);
      if (name === "Gitee") assert.equal(data.facts[2].value, 1420);
    },
  );
}

test("authorization is sent only to documented hosts and only for a configured Baidu site", async () => {
  const config = {
    baiduToken: "test",
    baiduHost: "school.example.com",
    baiduSiteId: "5",
  };
  const other = await serviceResults(trafficTarget("example.com"), { config });
  assert.deepEqual(other, []);
  const response = await serviceResults(trafficTarget("school.example.com"), {
    config,
    now: time,
    fetcher: async (address) => {
      const url = new URL(address);
      assert.equal(url.hostname, "openapi.baidu.com");
      assert.equal(url.searchParams.get("site_id"), "5");
      return Response.json({
        result: { items: [[["2026/12/10"]], [[42, 25]]] },
      });
    },
  });
  assert.equal(response[0].report.summary.recent, 42);
  assert.equal(response[0].report.facts[0].value, 25);
});

test("expanded Wikimedia families, including mobile wiki sites, resolve to the right project", () => {
  assert.match(
    wikimediaRequest(trafficTarget("en.wiktionary.org/wiki/house"), time)
      .endpoint,
    /\/en\.wiktionary\//,
  );
  assert.match(
    wikimediaRequest(trafficTarget("zh.m.wikipedia.org"), time).endpoint,
    /\/zh\.wikipedia\//,
  );
  assert.match(
    wikimediaRequest(trafficTarget("www.wikidata.org"), time).endpoint,
    /\/www\.wikidata\//,
  );
});

test("theme preference is persistent, system removes the override, and toggle state is accessible", () => {
  const root = { dataset: { theme: "dark" } };
  const prefs = new Map();
  const storage = { setItem: (key, value) => prefs.set(key, value) };
  const buttons = ["system", "light", "dark"].map((themeChoice) => ({
    dataset: { themeChoice },
    setAttribute(_key, value) {
      this.pressed = value;
    },
    addEventListener(_type, handler) {
      this.click = handler;
    },
  }));
  let changes = 0;
  initTheme(root, buttons, { storage, onChange: () => changes++ });
  assert.equal(buttons[2].pressed, "true");
  buttons[1].click();
  assert.equal(root.dataset.theme, "light");
  assert.equal(buttons[1].pressed, "true");
  buttons[0].click();
  assert.equal(root.dataset.theme, undefined);
  assert.equal(prefs.get("traffic-watch-theme"), "system");
  assert.equal(changes, 3);
  assert.equal(applyTheme(root, "something-else", null), "system");
});
