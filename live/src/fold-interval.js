// Each fold's residual radii are fixed across queries. Sorting them once lets
// us merge the five ordered tails up to the required rank. A fold's prediction
// still pairs only with its own calibration scores, including every tie.
export function foldInterval(folds) {
  const upper = folds.map(({ scores }) => {
    if (!scores.every((v) => Number.isFinite(v) && v >= 0))
      throw new RangeError("Invalid calibration scores");
    return scores.toSorted((a, b) => b - a);
  });
  const lower = upper.map((radii, i) => {
    const scale = folds[i].lowerScale ?? 1;
    if (!Number.isFinite(scale) || scale <= 0)
      throw new RangeError("Invalid tail scale");
    return scale === 1 ? radii : radii.map((r) => r * scale);
  });
  const n = upper.reduce((total, scores) => total + scores.length, 0);
  const rank = Math.floor(0.1 * (n + 1));
  if (!rank) throw new RangeError("Too few observations for CV+");

  function tail(points, radii, direction) {
    const position = new Array(radii.length).fill(0);
    let selected;
    for (let step = 0; step < rank; step++) {
      selected = -Infinity;
      let fold = -1;
      for (let i = 0; i < radii.length; i++) {
        if (position[i] === radii[i].length) continue;
        // Negate lower candidates so both tails use a largest-first merge.
        const value = direction * points[i] + radii[i][position[i]];
        if (value > selected) {
          selected = value;
          fold = i;
        }
      }
      position[fold]++;
    }
    return direction * selected;
  }
  return (points) => {
    if (points.length !== folds.length || !points.every(Number.isFinite))
      throw new RangeError("Expected one prediction per fold");
    return [tail(points, lower, -1), tail(points, upper, 1)];
  };
}
