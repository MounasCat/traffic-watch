import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import { readFileSync } from "node:fs";
import { digitPlan, setDigits, setMetricRows } from "../src/showcase/digits.js";
import {
  positionIndicator,
  setupDisclosure,
  setupRimLight,
  syncRange,
} from "../src/showcase/feedback.js";
import { showcase } from "../src/showcase/page.js";

const page = showcase(
  readFileSync(new URL("../src/traffic.html", import.meta.url), "utf8"),
);
const documentFor = (body) =>
  parseHTML("<html><body>" + body + "</body></html>").document;

test("rolling digits preserve place value, punctuation, fractional precision and date boundaries", () => {
  for (const [source, target, old, fresh] of [
    ["19,519,093 PV", "19,519,193 PV", ["0"], ["1"]],
    ["999", "1,000", ["9", "9", "9"], ["1", ",", "0", "0", "0"]],
    ["1,000", "999", ["1,", "0", "0", "0"], ["9", "9", "9"]],
    ["2.94%", "3.04%", ["2", "9"], ["3", "0"]],
    ["2025-12-31", "2026-01-01", ["5", "1", "2", "3"], ["6", "0", "1", "0"]],
    [
      "第 31–45 条，共 679 条",
      "第 46–60 条，共 679 条",
      ["3", "1", "4", "5"],
      ["4", "6", "6", "0"],
    ],
  ]) {
    const steps = digitPlan(source, target);
    assert.equal(steps.map((p) => p.text).join(""), target);
    assert.deepEqual(
      steps.filter((p) => p.from).map((p) => p.from),
      old,
    );
    assert.deepEqual(
      steps
        .filter((p) => p.from !== undefined && !p.removed)
        .map((p) => p.text),
      fresh,
    );
  }
});

test("only the actual new value is exposed, even during rapid changes or missing readings", () => {
  const doc = documentFor("<strong>12,900 PV</strong>");
  const node = doc.querySelector("strong");
  setDigits(node, "12,901 PV");
  assert.equal(node.querySelectorAll(".roll-new").length, 1);
  assert.equal(
    node.querySelector('.roll-old[aria-hidden="true"]').dataset.previous,
    "0",
  );
  assert.equal(node.textContent, "12,901 PV");
  for (let i = 0; i < 180; i++) setDigits(node, i + " PV");
  assert.equal(node.textContent, "179 PV");
  assert.ok(node.querySelectorAll(".roll-old").length <= 3);
  setDigits(node, "—");
  assert.equal(node.textContent, "—");
  assert.equal(node.children.length, 0);
  setDigits(node, "97 PV");
  assert.equal(node.textContent, "97 PV");
  assert.equal(node.children.length, 0);
});

test("hidden reports and reduced motion retain plain values", () => {
  const doc = documentFor("<div hidden><b>85</b></div>");
  const node = doc.querySelector("b");
  setDigits(node, "98");
  assert.equal(node.innerHTML, "98");
  const simulated = {
    textContent: "140",
    ownerDocument: { defaultView: { matchMedia: () => ({ matches: true }) } },
  };
  setDigits(simulated, "150");
  assert.equal(simulated.textContent, "150");
});

test("model rows update in place and never blend different model names", () => {
  const doc = documentFor("<table><tbody></tbody></table>");
  const table = doc.querySelector("tbody");
  setMetricRows(table, [["Huber", 230, "12.7%"]], doc);
  const row = table.children[0];
  setMetricRows(table, [["Huber", 238, "12.8%"]], doc);
  assert.equal(table.children[0], row);
  assert.equal(row.children[1].textContent, "238");
  assert.equal(row.querySelectorAll(".roll-new").length, 2);
  setMetricRows(table, [["LightGBM", 244, "15.3%"]], doc);
  assert.notEqual(table.children[0], row);
  assert.equal(table.querySelector(".roll-new"), null);
});

test("the same selection layer follows different widths, a wrapped row, and a recreated card", () => {
  const doc = documentFor(
    '<div><button aria-pressed="true">A</button><button>B</button></div>',
  );
  const group = doc.querySelector("div");
  const [first, last] = group.children;
  function place(node, x, y, w, h) {
    Object.assign(node, {
      offsetLeft: x,
      offsetTop: y,
      offsetWidth: w,
      offsetHeight: h,
    });
    positionIndicator(group);
    assert.deepEqual(
      ["x", "y", "w", "h"].map((k) =>
        group.style.getPropertyValue("--choice-" + k),
      ),
      [x, y, w, h].map((v) => v + "px"),
    );
  }
  place(first, 0, 0, 70, 44);
  first.setAttribute("aria-pressed", "false");
  last.setAttribute("aria-pressed", "true");
  place(last, 124, 56, 118, 48);
  const replacement = last.cloneNode(true);
  group.replaceChildren(replacement);
  place(replacement, 12, 0, 132, 44);
  replacement.setAttribute("aria-pressed", "false");
  positionIndicator(group);
  assert.equal(group.dataset.gliding, undefined);
});

test("all disclosures support reversing mid-animation; stale callbacks cannot reopen a panel", () => {
  const { document, window } = parseHTML(page);
  const details = document.querySelectorAll("details");
  assert.equal(details.length, 13);
  assert.ok(document.querySelector("#hz-report summary"));
  for (const panel of details) {
    const reduce = new window.EventTarget();
    const animations = [];
    const summary = panel.querySelector("summary");
    panel.open = false;
    let midway = null;
    Object.defineProperty(panel, "offsetHeight", {
      get() {
        return midway ?? (panel.open ? 260 : 44);
      },
    });
    panel.animate = (frames) => {
      const a = {
        frames,
        cancel() {
          this.cancelled = true;
          midway = null;
        },
      };
      animations.push(a);
      return a;
    };
    setupDisclosure(panel, reduce);
    summary.click();
    assert.ok(panel.open);
    midway = 161;
    summary.click();
    assert.ok(animations[0].cancelled);
    assert.deepEqual(animations[1].frames, [
      { height: "161px" },
      { height: "44px" },
    ]);
    animations[0].onfinish();
    assert.equal(panel.dataset.folding, "close");
    animations[1].onfinish();
    assert.equal(panel.open, false);
    assert.equal(panel.dataset.folding, undefined);
    summary.click();
    reduce.matches = true;
    reduce.dispatchEvent(new window.Event("change"));
    assert.equal(panel.open, true);
    assert.ok(animations[2].cancelled);
  }
});

test("both time controls retain their native range and bound visual movement", () => {
  const { document } = parseHTML(page);
  for (const id of ["chart-cursor", "compare-period"]) {
    const input = document.getElementById(id);
    const parent = input.parentElement;
    assert.ok(parent.classList.contains("scrubber"));
    assert.equal(input.type, "range");
    input.min = 0;
    input.max = 20;
    input.value = "5";
    syncRange(input);
    assert.equal(parent.style.getPropertyValue("--fraction"), "0.25");
    input.hidden = true;
    input.max = 0;
    syncRange(input);
    assert.ok(parent.hidden);
    assert.equal(parent.style.getPropertyValue("--fraction"), "0");
  }
});

test("the rim tracks one local light sample per frame and cancels on exit or an accessibility change", () => {
  const { document, window } = parseHTML(page);
  const bar = document.getElementById("masthead");
  const reduce = document.createElement("div");
  const flat = document.createElement("div");
  flat.matches = reduce.matches = false;
  let nextId = 0,
    measures = 0;
  const frames = new Map();
  bar.getBoundingClientRect = () => {
    measures++;
    return { left: 15, top: 10, width: 300, height: 54 };
  };
  setupRimLight(
    bar,
    {
      requestAnimationFrame(fn) {
        frames.set(++nextId, fn);
        return nextId;
      },
      cancelAnimationFrame(id) {
        frames.delete(id);
      },
      matchMedia: () => flat,
    },
    reduce,
  );
  const emit = (event, clientX, clientY, pointerType = "mouse") =>
    bar.dispatchEvent(
      Object.assign(new window.Event(event), { clientX, clientY, pointerType }),
    );
  const flush = () => {
    for (const fn of frames.values()) fn();
    frames.clear();
  };
  for (let x = 25; x <= 300; x++) emit("pointermove", x, 16);
  assert.equal(frames.size, 1);
  flush();
  assert.equal(measures, 1);
  assert.equal(bar.style.getPropertyValue("--light-origin"), "285px 6px");
  assert.equal(bar.dataset.lit, "");
  emit("pointermove", 160, 121);
  flush();
  assert.equal(bar.dataset.lit, undefined);
  emit("pointerdown", 100, 50, "touch");
  flush();
  assert.equal(bar.dataset.lit, "");
  emit("pointerup", 100, 50, "touch");
  assert.equal(bar.dataset.lit, undefined);
  for (const type of ["pointerleave", "pointercancel"]) {
    emit("pointermove", 101, 42);
    emit(type);
    assert.equal(frames.size, 0);
  }
  for (const preference of [reduce, flat]) {
    emit("pointermove", 128, 22);
    assert.equal(frames.size, 1);
    preference.matches = true;
    preference.dispatchEvent(new window.Event("change"));
    emit("pointermove", 162, 22);
    assert.equal(frames.size, 0);
    assert.equal(bar.dataset.lit, undefined);
    preference.matches = false;
  }
});
