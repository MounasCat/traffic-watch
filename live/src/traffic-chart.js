export function paintChart(
  chart,
  points,
  {
    selectedPoint = null,
    overlay = false,
    selectedTime,
    ratio,
    formatTime,
    formatNumber,
    dark = false,
    rank = false,
    lines = null,
    colors = [],
    interval = Infinity,
  },
) {
  if (!points.length || chart.clientWidth < 90) return null;
  const width = chart.clientWidth;
  const height = chart.clientHeight;
  chart.width = Math.round(width * ratio);
  chart.height = Math.round(height * ratio);
  const ctx = chart.getContext("2d");
  const ink = dark ? "#a1a1ad" : "#45475c";
  const grid = dark ? "#2b3445" : "#ecf0f6";
  const accent = dark ? "#81b3ff" : "#3467ee";
  ctx.scale(ratio, ratio);
  const left = rank ? 64 : width < 530 ? 49 : 60;
  const right = width - 12,
    top = 14,
    bottom = height - 34;
  const values = points.map(({ views }) => views);
  const minimum = rank ? Math.max(1, Math.min(...values) - 1) : 0;
  const maximum = rank
    ? Math.max(minimum + 4, Math.max(...values) + 1)
    : Math.max(5, ...values) * 1.1;
  const first = points[0].time;
  const duration = Math.max(1, points.at(-1).time - first);
  const x = (time) =>
    points[0].time === points.at(-1).time
      ? (left + right) / 2
      : left + ((right - left) * (time - first)) / duration;
  const y = (value) => {
    const distance = ((bottom - top) * (value - minimum)) / (maximum - minimum);
    return rank ? top + distance : bottom - distance;
  };
  ctx.font = "12px system-ui";
  ctx.textBaseline = "middle";
  ctx.textAlign = "right";
  ctx.fillStyle = ink;
  ctx.strokeStyle = grid;
  for (let tick = 0; tick <= 4; tick++) {
    const value = minimum + ((maximum - minimum) * tick) / 4;
    ctx.beginPath();
    ctx.moveTo(left, y(value));
    ctx.lineTo(right, y(value));
    ctx.stroke();
    ctx.fillText(formatNumber(Math.round(value)), left - 6, y(value));
  }
  if (lines && Number.isFinite(selectedTime)) {
    ctx.strokeStyle = dark ? "#727f99" : "#9ba7bf";
    ctx.beginPath();
    ctx.moveTo(x(selectedTime), top);
    ctx.lineTo(x(selectedTime), bottom);
    ctx.stroke();
  }
  for (const [lineIndex, line] of (lines ?? [points]).entries()) {
    const color = colors[lineIndex] ?? accent;
    const segments = [];
    for (const point of line) {
      const last = segments.at(-1)?.at(-1);
      if (!last || point.time - last.time > interval) segments.push([]);
      segments.at(-1).push(point);
    }
    if (line.length > 1 && !lines) {
      const fade = ctx.createLinearGradient(0, top, 0, bottom);
      fade.addColorStop(0, dark ? "#8f9bff42" : "#437aff38");
      fade.addColorStop(1, dark ? "#8f9bff05" : "#6571e705");
      ctx.beginPath();
      for (const group of segments) {
        ctx.moveTo(x(group[0].time), bottom);
        for (const point of group) ctx.lineTo(x(point.time), y(point.views));
        ctx.lineTo(x(group.at(-1).time), bottom);
        ctx.closePath();
      }
      ctx.fillStyle = fade;
      ctx.fill();
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.3;
    ctx.beginPath();
    for (const group of segments) {
      const first = group[0];
      ctx.moveTo(x(first.time), y(first.views));
      if (group.length === 1)
        ctx.arc(x(first.time), y(first.views), 1.5, 0, Math.PI * 2);
      for (const point of group.slice(1))
        ctx.lineTo(x(point.time), y(point.views));
    }
    ctx.stroke();
    const end =
      lines &&
      (selectedTime == null
        ? line.at(-1)
        : line.find((p) => p.time === selectedTime));
    if (end) {
      ctx.beginPath();
      ctx.arc(x(end.time), y(end.views), 3.5, 0, 2 * Math.PI);
      ctx.fillStyle = color;
      ctx.fill();
    }
  }
  if (!lines && !overlay) {
    ctx.fillStyle = accent;
    const marker = points[selectedPoint] ?? points.at(-1);
    if (selectedPoint !== null) {
      ctx.strokeStyle = dark ? "#7f87dc" : "#8993d9";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x(marker.time), top);
      ctx.lineTo(x(marker.time), bottom);
      ctx.stroke();
    }
    ctx.beginPath();
    ctx.arc(x(marker.time), y(marker.views), 4, 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.fillStyle = ink;
  ctx.textAlign = "left";
  ctx.fillText(formatTime(first), left, height - 11);
  if (points[0].time !== points.at(-1).time) {
    ctx.textAlign = "right";
    ctx.fillText(formatTime(points.at(-1).time), right, height - 11);
  }
  return { left, right, top, bottom, width, x, y };
}
