import test from "node:test";
import assert from "node:assert/strict";
import { parseHTML } from "linkedom";
import { readFileSync } from "node:fs";
import { createMotion } from "../src/showcase/motion.js";
import { heroArt } from "../src/showcase/art.js";
import {
  setupPreview,
  readingAt,
  previewPoints,
} from "../src/showcase/preview.js";
import { createProbe, nearestPoint } from "../src/chart-probe.js";

test("preview uses the correct 96 hourly UTC observations, including keyboard and touch", () => {
  const { document, window } = parseHTML(
    "<html><body>" + heroArt() + "</body></html>",
  );
  const get = (id) => document.getElementById(id);
  setupPreview(document);
  const slider = get("preview-hour");
  assert.equal(slider.getAttribute("max"), "95");
  assert.equal(previewPoints.length, 96);
  assert.equal(readingAt(0).label, "12 月 8 日 00:00 UTC · 470,633 PV");
  assert.equal(readingAt(95).label, "12 月 11 日 23:00 UTC · 224,473 PV");
  for (let i = 0; i < 96; i++) {
    slider.value = String(i);
    slider.dispatchEvent(new window.Event("input"));
    assert.equal(
      get("preview-cursor").getAttribute("transform"),
      "translate(" + previewPoints[i].join(" ") + ")",
    );
    assert.equal(slider.getAttribute("aria-valuetext"), readingAt(i).label);
    assert.equal(get("preview-reading").textContent, readingAt(i).label);
  }
  slider.dispatchEvent(
    Object.assign(new window.Event("pointerleave"), { pointerType: "touch" }),
  );
  assert.ok(get("preview-device").classList.contains("inspecting"));
  slider.dispatchEvent(new window.Event("blur"));
  assert.ok(!get("preview-device").classList.contains("inspecting"));
});

test("new motion replaces the old flight, including changes to accessibility and visibility", () => {
  const doc = new EventTarget();
  doc.documentElement = { clientHeight: 800 };
  const reduce = new EventTarget();
  const motion = createMotion(doc, reduce);
  const calls = [];
  let y = 400;
  const bar = {
    getBoundingClientRect: () => ({
      width: 600,
      left: 40,
      top: y,
      bottom: y + 55,
    }),
    animate(frames, options) {
      const effect = {
        frames,
        options,
        cancel() {
          this.cancelled = true;
        },
      };
      calls.push(effect);
      return effect;
    },
  };
  motion.relocate(bar, () => {
    y = 100;
  });
  assert.equal(calls[0].frames[0].translate, "0px 300px");
  y = 163;
  motion.relocate(bar, () => {
    y = 400;
  });
  assert.ok(calls[0].cancelled);
  assert.equal(calls[1].frames[0].translate, "0px -237px");
  calls[0].oncancel();
  reduce.matches = true;
  reduce.dispatchEvent(new Event("change"));
  assert.ok(calls[1].cancelled);
  motion.relocate(bar, () => {
    y = 95;
  });
  assert.equal(y, 95);
  assert.equal(calls.length, 2);
  reduce.matches = false;
  motion.relocate(bar, () => {
    y = 400;
  });
  doc.hidden = true;
  doc.dispatchEvent(new Event("visibilitychange"));
  assert.ok(calls[2].cancelled);
});

test("nearest timestamp matches a full scan on irregular, gapped and singleton series", () => {
  assert.equal(nearestPoint([], 0), -1);
  assert.equal(nearestPoint([{ time: 40 }], -100), 0);
  const series = [1, 4, 9, 37, 55, 107, 110, 257].map((time) => ({ time }));
  for (let at = -6; at < 275; at++) {
    const deltas = series.map((p) => Math.abs(p.time - at));
    assert.equal(nearestPoint(series, at), deltas.indexOf(Math.min(...deltas)));
  }
});

test("the probe handles dense pointer input once per frame without redrawing the canvas", () => {
  const html = readFileSync(
    new URL("../src/traffic.html", import.meta.url),
    "utf8",
  );
  const { document, window } = parseHTML(html);
  const get = (id) => document.getElementById(id);
  const frames = new Map();
  let sequence = 0;
  const win = {
    requestAnimationFrame(fn) {
      frames.set(++sequence, fn);
      return sequence;
    },
    cancelAnimationFrame(id) {
      frames.delete(id);
    },
  };
  const probe = createProbe({
    doc: document,
    win,
    describe: (p) => ({ stamp: "T" + p.time, amount: p.views + " PV" }),
  });
  const chart = get("traffic-chart");
  chart.getContext = () =>
    assert.fail("pointer input should never repaint the canvas");
  const bounds = {
    width: 320,
    left: 20,
    right: 300,
    top: 10,
    bottom: 180,
    x: (n) => 20 + n * 28,
    y: (v) => 180 - v,
  };
  const data = [
    { time: 0, views: 2 },
    { time: 2, views: 8 },
    { time: 10, views: 50 },
  ];
  probe.attach(bounds, data);
  const fire = (type, offsetX = 0, pointerType = "mouse") =>
    chart.dispatchEvent(
      Object.assign(new window.Event(type), { offsetX, pointerType }),
    );
  const flush = () => {
    for (const fn of frames.values()) fn();
    frames.clear();
  };
  for (let x = 300; x >= 84; x--) fire("pointermove", x);
  assert.equal(frames.size, 1);
  flush();
  assert.equal(get("chart-value").textContent, "8 PV");
  assert.equal(get("chart-cursor").getAttribute("aria-valuetext"), "T2 · 8 PV");
  assert.equal(
    get("chart-marker").style.transform,
    "translate3d(76px,172px,0)",
  );
  fire("pointermove", 300);
  fire("pointerleave");
  assert.equal(frames.size, 0);
  assert.equal(get("chart-reading").hidden, true);
  fire("pointerdown", 0, "touch");
  fire("pointerleave", 0, "touch");
  flush();
  assert.equal(get("chart-value").textContent, "2 PV");
  assert.equal(get("chart-reading").hidden, false);
  fire("pointercancel");
  assert.equal(get("chart-reading").hidden, true);
  get("chart-cursor").value = "1";
  get("chart-cursor").dispatchEvent(new window.Event("input"));
  assert.equal(get("chart-time").textContent, "T2");
  fire("pointermove", 240);
  probe.reset();
  assert.equal(frames.size, 0);
  assert.equal(get("chart-marker").hidden, true);
});

test("scrubbing across alternating peaks keeps the readout above the plot, including after resize", () => {
  const { document, window } = parseHTML(
    readFileSync(new URL("../src/traffic.html", import.meta.url), "utf8"),
  );
  const get = (id) => document.getElementById(id);
  const readout = get("chart-reading");
  const marker = get("chart-marker");
  const slider = get("chart-cursor");
  const lane = readout.parentElement;
  assert.ok(lane.classList.contains("chart-readout"));
  assert.equal(lane.nextElementSibling, marker.parentElement);
  assert.equal(get("trend-span").parentElement, lane);
  const probe = createProbe({
    doc: document,
    win: window,
    describe: ({ time, views }) => ({
      stamp: "T" + time,
      amount: views + " PV",
    }),
  });
  const points = Array.from({ length: 41 }, (_, time) => ({
    time,
    views: time % 2 ? 1 : 10000000,
  }));
  slider.max = "40";
  for (const width of [1024, 272, 375, 768]) {
    const x = (t) => 48 + (t * (width - 60)) / 40;
    const y = (v) => (v > 1 ? 15 : 230);
    probe.attach(
      { width, top: 14, bottom: 232, left: 48, right: width - 12, x, y },
      points,
    );
    for (let n = 0; n <= 80; n++) {
      const t = n > 40 ? 80 - n : n;
      slider.value = String(t);
      slider.dispatchEvent(new window.Event("input"));
      const level = points[t].views;
      assert.equal(readout.hidden, false);
      assert.equal(readout.getAttribute("data-lower"), null);
      assert.equal(readout.style.getPropertyValue("--sample-x"), x(t) + "px");
      assert.ok(
        !readout.style.top &&
          !readout.style.translate &&
          !readout.style.transform,
      );
      assert.equal(
        marker.style.transform,
        "translate3d(" + x(t) + "px," + y(level) + "px,0)",
      );
      assert.equal(get("chart-value").textContent, level + " PV");
      assert.equal(
        slider.getAttribute("aria-valuetext"),
        "T" + t + " · " + level + " PV",
      );
    }
  }
  slider.dispatchEvent(
    Object.assign(new window.Event("keydown"), { key: "Escape" }),
  );
  assert.ok(readout.hidden);
  assert.equal(slider.value, "40");
});
