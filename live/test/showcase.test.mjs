import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { parseHTML } from "linkedom";
import { showcase } from "../src/showcase/page.js";
import { setupShowcase } from "../src/showcase/client.js";
import { initTheme } from "../src/theme.js";
import { studyPage } from "../src/dap.js";
import { annualRows } from "../src/cn-reports.js";
import sample from "../src/showcase/sample.json" with { type: "json" };

const page = studyPage(
  showcase(
    await readFile(new URL("../src/traffic.html", import.meta.url), "utf8"),
  ),
);

test("showcase keeps valid routes, unique control IDs and dated real samples", () => {
  const { document } = parseHTML(page);
  assert.ok(!page.includes("{{"));
  const ids = Array.from(document.querySelectorAll("[id]"), (node) => node.id);
  assert.equal(ids.length, new Set(ids).size);
  for (const node of document.querySelectorAll(
    "[aria-controls],[aria-labelledby],[for]",
  )) {
    const id =
      node.getAttribute("aria-controls") ||
      node.getAttribute("aria-labelledby") ||
      node.getAttribute("for");
    for (const part of id.split(" ")) assert.ok(ids.includes(part), part);
  }
  for (const a of document.querySelectorAll("a[href^='#']"))
    assert.ok(
      document.querySelector(
        '[data-view="' + a.getAttribute("href").slice(1) + '"]',
      ),
    );
  assert.equal(document.querySelectorAll(".chapters [data-source]").length, 6);
  assert.equal(document.querySelectorAll(".product").length, 4);
  assert.equal(
    document.querySelectorAll("[data-swatch], .finish-label").length,
    0,
  );
  assert.equal(document.querySelectorAll(".story").length, 4);
  assert.equal(document.querySelectorAll("dialog").length, 4);
  assert.equal(sample.views.length, 96);
  assert.equal(
    sample.views.slice(-24).reduce((a, b) => a + b),
    9238123,
  );
  assert.equal(
    sample.suzhou.at(-1),
    annualRows("www.suzhou.gov.cn").find((r) => r[0] === 2025)[1],
  );
});

test("mobile menu, filters, tool links, carousel, modal, footer and themes", (t) => {
  const { document, window } = parseHTML(page);
  const get = (s) => document.querySelector(s);
  const mq = new window.EventTarget();
  mq.matches = true;
  window.matchMedia = () => mq;
  globalThis.document = document;
  globalThis.window = window;
  globalThis.ResizeObserver = class {
    observe() {}
  };
  t.after(() => {
    delete globalThis.document;
    delete globalThis.window;
    delete globalThis.ResizeObserver;
  });
  const lane = get("#stories");
  Object.assign(lane, { scrollLeft: 0, scrollWidth: 1450, clientWidth: 400 });
  lane.children[0].offsetLeft = 0;
  lane.children[1].offsetLeft = 345;
  lane.scrollBy = ({ left, behavior }) => {
    assert.equal(behavior, "instant");
    lane.scrollLeft += left;
    lane.dispatchEvent(new window.Event("scroll"));
  };
  setupShowcase();
  assert.equal(get("#global-nav").inert, true);
  get("#menu-toggle").click();
  assert.equal(get("#global-nav").inert, false);
  assert.equal(get("main").inert, true);
  assert.equal(get("#menu-toggle").getAttribute("aria-expanded"), "true");
  const key = new window.Event("keydown");
  key.key = "Escape";
  document.dispatchEvent(key);
  assert.equal(get("main").inert, false);
  assert.equal(get("#global-nav").inert, true);
  get("#menu-toggle").click();
  get(".brand").click();
  assert.equal(get("main").inert, false);
  assert.equal(get("#global-nav").inert, true);
  assert.equal(get("footer details").open, false);
  mq.matches = false;
  mq.dispatchEvent(new window.Event("change"));
  assert.equal(get("footer details").open, true);
  assert.equal(get("#global-nav").inert, false);
  mq.matches = true;
  get('[data-filter="实测"]').click();
  assert.equal(document.querySelectorAll(".product:not([hidden])").length, 2);
  get('[data-filter="全部"]').click();
  assert.equal(document.querySelectorAll(".product:not([hidden])").length, 4);
  assert.deepEqual(
    Array.from(document.querySelectorAll("a.product"), (a) =>
      a.getAttribute("href"),
    ),
    [
      "/lookup/zh.wikipedia.org",
      "/lookup/www.suda.edu.cn",
      "#annual",
      "#compare",
    ],
  );
  for (const card of document.querySelectorAll(".product")) {
    assert.ok(card.querySelector("h3").textContent);
    assert.ok(card.querySelector("small").textContent);
  }
  get('[data-step="1"]').click();
  assert.equal(lane.scrollLeft, 345);
  get('[data-step="-1"]').click();
  assert.equal(lane.scrollLeft, 0);
  for (const trigger of document.querySelectorAll("[data-story]")) {
    const panel = document.getElementById("story-" + trigger.dataset.story);
    panel.showModal = () => {
      panel.open = true;
    };
    panel.close = () => {
      panel.open = false;
    };
    trigger.click();
    assert.equal(panel.open, true);
    panel.querySelector("[data-dismiss]").click();
    assert.equal(panel.open, false);
  }
  initTheme(
    document.documentElement,
    document.querySelectorAll("[data-theme-choice]"),
    { onChange() {} },
  );
  get('[data-theme-choice="dark"]').click();
  assert.equal(document.documentElement.dataset.theme, "dark");
  get('[data-theme-choice="light"]').click();
  assert.equal(document.documentElement.dataset.theme, "light");
  get('[data-theme-choice="system"]').click();
  assert.ok(!document.documentElement.dataset.theme);
});

test("filtering only moves displaced cards and replaces in-flight animation", (t) => {
  const { document, window } = parseHTML(page);
  const mq = new window.EventTarget();
  mq.matches = false;
  window.matchMedia = () => mq;
  globalThis.window = window;
  globalThis.document = document;
  globalThis.ResizeObserver = class {
    observe() {}
  };
  t.after(() => {
    delete globalThis.window;
    delete globalThis.document;
    delete globalThis.ResizeObserver;
  });
  const cards = Array.from(document.querySelectorAll(".product"));
  const moves = [];
  for (const card of cards) {
    card.getBoundingClientRect = () => ({
      left: cards.filter((c) => !c.hidden).indexOf(card) * 300,
      top: 0,
    });
    card.animate = ([start]) => {
      const move = {
        card,
        start,
        cancel() {
          this.cancelled = true;
        },
      };
      moves.push(move);
      return move;
    };
  }
  setupShowcase();
  const category = cards.at(-1).dataset.category;
  const filter = document.querySelector('[data-filter="' + category + '"]');
  filter.click();
  const count = moves.length;
  assert.ok(count > 0);
  assert.ok(
    moves.every(
      (m) => m.start.opacity === 1 && m.start.translate !== "0px 0px",
    ),
  );
  filter.click();
  assert.equal(moves.length, count);
  assert.ok(!moves[0].cancelled);
  document.querySelector('[data-filter="全部"]').click();
  assert.ok(moves[0].cancelled);
  assert.ok(moves.slice(count).some((m) => m.start.opacity === 0));
  mq.matches = true;
  const after = moves.length;
  filter.click();
  assert.equal(moves.length, after);
});
