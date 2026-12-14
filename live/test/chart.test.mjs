import assert from "node:assert/strict";
import { test } from "node:test";
import { paintChart } from "../src/traffic-chart.js";

test("a multi-point chart labels both ends and can highlight any recorded time", () => {
  const labels = [];
  const context = new Proxy(
    {},
    {
      get: (target, key) =>
        target[key] ??
        (key === "fillText"
          ? (text) => labels.push(text)
          : key === "createLinearGradient"
            ? () => ({ addColorStop() {} })
            : () => {}),
    },
  );
  const canvas = {
    clientWidth: 390,
    clientHeight: 220,
    getContext: () => context,
  };
  const points = [
    { time: 1, views: 10 },
    { time: 5, views: 30 },
    { time: 13, views: 22 },
  ];
  const bounds = paintChart(canvas, points, {
    selectedPoint: 1,
    ratio: 2,
    formatTime: (n) => `time-${n}`,
    formatNumber: String,
  });
  assert.equal(canvas.width, 780);
  assert.ok(bounds.right > bounds.left);
  assert.deepEqual(labels.slice(-2), ["time-1", "time-13"]);
});
