import assert from "node:assert/strict";
import test from "node:test";
import { foldInterval } from "../src/fold-interval.js";

// Reference implementation deliberately uses the old full sort per query.
function reference(folds, points) {
  const lower = [],
    upper = [];
  folds.forEach(({ scores, lowerScale = 1 }, i) => {
    for (const score of scores) {
      lower.push(points[i] - lowerScale * score);
      upper.push(points[i] + score);
    }
  });
  const j = Math.floor((lower.length + 1) * 0.1) - 1;
  return [lower.sort((a, b) => a - b)[j], upper.sort((a, b) => b - a)[j]];
}

test("cached CV+ tails match full sorting across ties, unbalanced folds and asymmetric scales", () => {
  for (let n = 9; n < 250; n++) {
    const folds = Array.from({ length: 5 }, (_, i) => ({
      scores: [],
      lowerScale: i % 2 ? 1 : 1 + i / 4,
    }));
    for (let i = 0; i < n; i++)
      folds[(i * i + n) % 5].scores.push(((i + 3) ** 2 % 23) / 7);
    const original = structuredClone(folds);
    const bounds = foldInterval(folds);
    for (const points of [
      [0, 0, 0, 0, 0],
      [1, -7, 0, 5, 4],
      [3.14, 7, 1, 7, 3],
      [0, 0, 0, 0, 0],
    ]) {
      const [low, high] = bounds(points);
      const [a, b] = reference(folds, points);
      assert.ok(a === low && b === high);
    }
    assert.deepEqual(folds, original);
  }
});
test("invalid calibration data cannot produce a range", () => {
  for (const scores of [[1, 2], [NaN], [Infinity], [-1]])
    assert.throws(() => foldInterval([{ scores }]), RangeError);
  const scores = Array(10).fill(0);
  assert.throws(() => foldInterval([{ scores, lowerScale: 0 }]), RangeError);
  const bounds = foldInterval([{ scores }]);
  assert.throws(() => bounds([]), RangeError);
  assert.throws(() => bounds([NaN]), RangeError);
  assert.deepEqual(bounds([10]), [10, 10]);
});
