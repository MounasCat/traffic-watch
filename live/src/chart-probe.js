import { syncRange } from "./showcase/feedback.js";
import { setDigits } from "./showcase/digits.js";
// Search recorded timestamps instead of interpolating across missing observations.
export function nearestPoint(points, time) {
  let lo = 0,
    hi = points.length - 1;
  if (hi < 0) return -1;
  while (lo < hi) {
    const mid = (hi + lo) >>> 1;
    if (points[mid].time < time) lo = mid + 1;
    else hi = mid;
  }
  return lo && time - points[lo - 1].time <= points[lo].time - time
    ? lo - 1
    : lo;
}

// The canvas is only painted on data, theme or size changes. A single, small
// DOM overlay handles inspection without reallocating a high-DPI backing store.
export function createProbe({ doc, win, describe }) {
  const get = (id) => doc.getElementById(id);
  const chart = get("traffic-chart");
  const cursor = get("chart-cursor");
  const marker = get("chart-marker");
  const guide = get("chart-guide");
  const card = get("chart-reading");
  let points = [];
  let plot;
  let selected = null;
  let frame = null;
  let nextX;
  const cancel = () => {
    if (frame !== null) win.cancelAnimationFrame(frame);
    frame = null;
  };
  function show(index, force = false) {
    if (!plot || (!force && index === selected)) return;
    const at = index ?? points.length - 1;
    const point = points[at];
    if (!point) return;
    selected = index;
    const x = plot.x(point.time),
      y = plot.y(point.views);
    const { stamp, amount } = describe(point);
    cursor.value = String(at);
    syncRange(cursor);
    cursor.setAttribute("aria-valuetext", stamp + " · " + amount);
    marker.hidden = false;
    marker.dataset.active = String(index !== null);
    marker.style.transform = "translate3d(" + x + "px," + y + "px,0)";
    guide.hidden = card.hidden = index === null;
    if (index === null) return;
    guide.style.transform = "translateX(" + x + "px)";
    get("chart-time").textContent = stamp;
    setDigits(get("chart-value"), amount);
    // The readout has its own lane above the plot. Only the marker follows
    // the ordinate, even when consecutive samples span the entire y axis.
    card.style.setProperty("--sample-x", x + "px");
  }
  function inspect(e) {
    if (!plot) return;
    nextX = e.offsetX;
    if (frame !== null) return;
    frame = win.requestAnimationFrame(() => {
      frame = null;
      const fraction = Math.max(
        0,
        Math.min(1, (nextX - plot.left) / (plot.right - plot.left)),
      );
      const first = points[0].time;
      show(
        nearestPoint(points, first + fraction * (points.at(-1).time - first)),
      );
    });
  }
  function leave() {
    cancel();
    show(null);
  }
  chart.addEventListener("pointermove", inspect);
  chart.addEventListener("pointerdown", inspect);
  chart.addEventListener("pointerleave", (e) => {
    if (e.pointerType !== "touch") leave();
  });
  chart.addEventListener("pointercancel", leave);
  cursor.addEventListener("input", () => {
    cancel();
    show(Number(cursor.value));
  });
  cursor.addEventListener("focus", () => {
    cancel();
    show(Number(cursor.value));
  });
  cursor.addEventListener("blur", leave);
  cursor.addEventListener("keydown", (e) => {
    if (e.key === "Escape") leave();
  });
  function reset() {
    cancel();
    points = [];
    plot = selected = null;
    marker.hidden = guide.hidden = card.hidden = true;
  }
  return {
    reset,
    attach(bounds, series) {
      if (!bounds || !series?.length) return reset();
      plot = bounds;
      points = series;
      guide.style.top = plot.top + "px";
      guide.style.height = plot.bottom - plot.top + "px";
      show(selected, true);
    },
  };
}
