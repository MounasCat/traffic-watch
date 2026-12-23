import { english, locale } from "../locale.js";
import { setDigits } from "./digits.js";
// The sample and the SVG share one coordinate system and one UTC time range.
// Scrubbing never calls the live API, or replaces a measured value with a tween.
import sample from "./sample.json" with { type: "json" };

export const plot = {
  x: 145,
  y: 203,
  w: 553,
  h: 149,
  low: 140000,
  high: 800000,
};
const start = Date.parse(sample.wikiUTC.split(" ")[0] + "T00:00:00Z");
const number = new Intl.NumberFormat(locale);
export const lastHour = sample.views.length - 1;
export const previewPoints = sample.views.map((views, i) => [
  +(plot.x + (i * plot.w) / lastHour).toFixed(1),
  +(plot.y + (plot.h * (plot.high - views)) / (plot.high - plot.low)).toFixed(
    1,
  ),
]);
export function readingAt(hour) {
  const time = new Date(start + hour * 3600000);
  const date = english
    ? time.toLocaleDateString(locale, {
        timeZone: "UTC",
        month: "short",
        day: "numeric",
      }) + ", "
    : time.getUTCMonth() + 1 + " 月 " + time.getUTCDate() + " 日 ";
  const stamp = date + time.toISOString().slice(11, 16) + " UTC";
  const value = number.format(sample.views[hour]);
  return { stamp, value, label: stamp + " · " + value + " PV" };
}

export function setupPreview(doc) {
  const slider = doc.getElementById("preview-hour");
  const device = doc.getElementById("preview-device");
  const cursor = doc.getElementById("preview-cursor");
  const amount = doc.getElementById("preview-amount");
  const daily = amount.textContent;
  const time = doc.getElementById("preview-time");
  const detail = doc.getElementById("preview-reading");
  let selected = -1;
  function show(index) {
    if (index === selected) return;
    const [x, y] = previewPoints[index];
    const { value, stamp, label } = readingAt(index);
    selected = index;
    slider.value = String(index);
    slider.setAttribute("aria-valuetext", label);
    setDigits(amount, value);
    time.textContent = stamp;
    detail.textContent = label;
    cursor.setAttribute("transform", "translate(" + x + " " + y + ")");
    device.classList.add("inspecting");
  }
  function clear() {
    selected = -1;
    setDigits(amount, daily);
    device.classList.remove("inspecting");
  }
  // Native range input handles keyboard and touch, including mobile screen readers.
  slider.addEventListener("pointerdown", () => show(Number(slider.value)));
  slider.addEventListener("pointercancel", clear);
  slider.addEventListener("input", () => show(Number(slider.value)));
  slider.addEventListener("focus", () => show(Number(slider.value)));
  slider.addEventListener("blur", clear);
  slider.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse" || e.buttons || !slider.clientWidth) return;
    const ratio = Math.max(0, Math.min(1, e.offsetX / slider.clientWidth));
    show(Math.round(lastHour * ratio));
  });
  slider.addEventListener("pointerleave", (e) => {
    if (e.pointerType === "mouse" && !slider.matches(":focus-visible")) clear();
  });
  slider.addEventListener("keydown", (e) => {
    if (e.key === "Escape") slider.blur();
  });
}
