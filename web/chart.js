const shortNumber = new Intl.NumberFormat("zh-CN", {
  notation: "compact",
  maximumFractionDigits: 1,
});

export const timeLabel = (value) => value.slice(5, 16).replace("T", " ");

export function drawChart(chart, series, end, methodId, quantile, range) {
  const ctx = chart.getContext("2d");
  const width = chart.clientWidth;
  const height = chart.clientHeight;
  if (width < 80 || height < 70) return null;
  const ratio = window.devicePixelRatio || 1;
  chart.width = Math.round(width * ratio);
  chart.height = Math.round(height * ratio);
  ctx.scale(ratio, ratio);
  const small = width < 430;
  const box = {
    left: small ? 43 : 58,
    right: width - 15,
    top: 14,
    bottom: height - 31,
  };
  const count = range === "all" ? series.y.length : Number(range);
  const start = Math.max(0, end - count + 1);
  const method = series.methods[methodId];
  const band = method.bands[quantile];
  const low = Math.min(
    ...band.lo.slice(start, end + 1),
    ...series.y.slice(start, end + 1),
  );
  const high = Math.max(
    ...band.hi.slice(start, end + 1),
    ...series.y.slice(start, end + 1),
  );
  const padding = (high - low || high || 1) * 0.08;
  const min = Math.max(0, low - padding);
  const max = high + padding;
  const leftEpoch = series.epochs[start];
  const rightEpoch = series.epochs[end];
  const plotWidth = box.right - box.left;
  const scaleX = (epoch) =>
    box.left +
    ((epoch - leftEpoch) / Math.max(1, rightEpoch - leftEpoch)) * plotWidth;
  const x = (i) => (start === end ? box.right : scaleX(series.epochs[i]));
  const y = (v) =>
    box.bottom - ((v - min) / (max - min)) * (box.bottom - box.top);

  ctx.font = "11px system-ui, sans-serif";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (let tick = 0; tick <= 4; tick++) {
    const value = min + ((max - min) * tick) / 4;
    ctx.strokeStyle = "#29374c";
    ctx.beginPath();
    ctx.moveTo(box.left, y(value));
    ctx.lineTo(box.right, y(value));
    ctx.stroke();
    ctx.fillStyle = "#a0b0c4";
    ctx.fillText(shortNumber.format(value), box.left - 7, y(value));
  }
  ctx.save();
  ctx.beginPath();
  ctx.rect(box.left, box.top, plotWidth, box.bottom - box.top);
  ctx.clip();
  ctx.fillStyle = "#ff839229";
  for (const [left, right] of series.windows) {
    const from = Math.max(box.left, scaleX(Date.parse(left)));
    const to = Math.min(box.right, scaleX(Date.parse(right)));
    if (to > from) ctx.fillRect(from, box.top, to - from, box.bottom - box.top);
  }
  ctx.fillStyle = "#8a86f037";
  ctx.beginPath();
  ctx.moveTo(x(start), y(band.hi[start]));
  for (let i = start + 1; i <= end; i++) ctx.lineTo(x(i), y(band.hi[i]));
  for (let i = end; i >= start; i--) ctx.lineTo(x(i), y(band.lo[i]));
  ctx.closePath();
  ctx.fill();
  function line(values, color, dashed) {
    ctx.strokeStyle = color;
    ctx.lineWidth = dashed ? 1.35 : 1.8;
    ctx.setLineDash(dashed ? [5, 4] : []);
    ctx.beginPath();
    ctx.moveTo(x(start), y(values[start]));
    for (let i = start + 1; i <= end; i++) ctx.lineTo(x(i), y(values[i]));
    ctx.stroke();
  }
  line(method.expected, "#aaa8ff", true);
  line(series.y, "#64e5ca", false);
  ctx.fillStyle = "#ff8392";
  for (const point of band.alerts) {
    if (point < start || point > end) continue;
    ctx.beginPath();
    ctx.arc(x(point), y(series.y[point]), 3.1, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
  ctx.fillStyle = "#a0b0c4";
  const ticks = small ? 3 : 5;
  for (let n = 0; n < ticks; n++) {
    const tick = Math.round(start + ((end - start) * n) / (ticks - 1));
    if (start === end && n !== ticks - 1) continue;
    ctx.textAlign = n === 0 ? "left" : n === ticks - 1 ? "right" : "center";
    ctx.fillText(timeLabel(series.t[tick]), x(tick), height - 10);
  }
  return { start, end, box, x, method, band };
}
