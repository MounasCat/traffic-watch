// These static contours are decorative lighting, independent of measured data.
export function drawWaves(canvas) {
  const width = canvas.clientWidth,
    height = canvas.clientHeight;
  if (!width || !height) return;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  // Initial mount and ResizeObserver can both request the same static lighting.
  if (
    canvas.width === Math.round(width * ratio) &&
    canvas.height === Math.round(height * ratio) &&
    canvas.dataset.painted
  )
    return;
  canvas.dataset.painted = "true";
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const halo = ctx.createRadialGradient(
    width * 0.5,
    height * 0.68,
    1,
    width * 0.5,
    height * 0.68,
    width * 0.58,
  );
  halo.addColorStop(0, "#156bcb");
  halo.addColorStop(0.52, "#0d458599");
  halo.addColorStop(1, "#00000000");
  ctx.save();
  ctx.translate(0, height * 0.68);
  ctx.scale(1, (height / width) * 0.51);
  ctx.translate(0, -height * 0.68);
  ctx.fillStyle = halo;
  ctx.fillRect(0, -width, width, width * 2 + height);
  ctx.restore();
  for (const side of [0, 1]) {
    ctx.save();
    if (side) {
      ctx.translate(width, 0);
      ctx.scale(-1, 1);
    }
    const glow = ctx.createLinearGradient(0, 0, width * 0.43, 0);
    glow.addColorStop(0, "#1952da");
    glow.addColorStop(0.39, "#47bbff");
    glow.addColorStop(1, "#0848cc");
    ctx.strokeStyle = glow;
    ctx.lineWidth = 0.9;
    for (let i = 0; i < 68; i++) {
      const f = i / 67;
      ctx.globalAlpha = 0.12 + 0.49 * (1 - f) ** 3;
      ctx.beginPath();
      ctx.moveTo(-2, height * ((side ? 0.55 : 0.39) + 0.28 * f));
      ctx.bezierCurveTo(
        width * 0.14,
        height * ((side ? 0.34 : 0.71) + 0.13 * f),
        width * 0.245,
        height * ((side ? 0.94 : 0.26) + 0.58 * f),
        width * 0.49,
        height * 0.76,
      );
      ctx.stroke();
    }
    ctx.restore();
  }
}
