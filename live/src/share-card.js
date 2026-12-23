import {
  publisherName,
  reportTerm,
  reportedValue,
  sourceLabel,
} from "./report-copy.js";
import { ui, locale } from "./locale.js";
// Build a small, public-only view of the report. Never capture the DOM, raw
// URLs, provider messages, API credentials or values entered for calibration.
import { evidenceFor } from "./disclosures.js";
import { campusReport } from "./campus.js";
import { normalizeTarget } from "./public-url.js";

const count = (n) => Number.isSafeInteger(n) && n >= 0;
const format = (n) => n.toLocaleString(locale);
const day = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s);

function hostname(value) {
  try {
    return normalizeTarget(value?.split(/[?#]/, 1)[0]).hostname;
  } catch {
    return null;
  }
}

function estimate(host, source, period, scope, value, low, high) {
  if (!host || !count(low) || !count(high) || high < low) return null;
  if (value != null && (!count(value) || value < low || value > high))
    return null;
  const bounds = format(low) + " – " + format(high) + " PV";
  return {
    host,
    source,
    period,
    scope,
    label: value == null ? ui("浏览量参考区间") : ui("浏览量估算"),
    value: value == null ? bounds : format(value) + " PV",
    detail:
      value == null
        ? ui("仅提供区间，无法可靠估算单点")
        : ui("参考区间  ") + bounds,
  };
}

// Reference groups use different dates. Keep the two scenarios separate and
// apply the same point suppression as showReach and the public snapshot API.
function reachCards(reach) {
  if (!reach) return [];
  const host = hostname(reach.domain);
  if (reach.prior) {
    const { estimate: point, low, high } = reach.prior;
    return [
      estimate(
        host,
        ui("上月逐日计数"),
        "2026-11",
        ui("根据 10 月最后四周估算，11 月无完整实测"),
        point,
        low,
        high,
      ),
    ];
  }
  if (reach.smallSite) {
    const { estimate: point, low, high, caution } = reach.smallSite;
    return [
      estimate(
        host,
        ui("小型内容站 · 首页结构"),
        "2026-11",
        caution === "no-map"
          ? ui("未取得可用的站点地图，仅参考首页信号。")
          : caution === "extrapolation"
            ? ui("部分特征明显超出参考站范围，估算误差可能较大。")
            : ui("按 12 月公开快照回看 11 月，仅含该主机"),
        point,
        low,
        high,
      ),
    ];
  }
  const r = reach.sitemap;
  if (r)
    return [
      estimate(
        host,
        ui("站点地图 · 小型内容站模型"),
        "2026-11",
        ui("按小站自然月计数拟合 · 地图采集晚于目标月"),
        r.estimate,
        r.low,
        r.high,
      ),
    ];
  return (reach.scenarios ?? []).map((row) => {
    const us = row.key === "us";
    return estimate(
      host,
      us ? ui("美国联邦站 · DAP 参考组") : ui("法国出版站 · ACPM 参考组"),
      us ? ui("2026-11-11 至 2026-12-10") : "2026-11",
      ui("含子域信号 · ") +
        (row.atypical
          ? ui("信号组合少见，误差可能很大")
          : ui("跨站模型推算，实际流量可能超出区间")),
      row.wide || row.key === "regional" ? null : row.estimate,
      row.low,
      row.high,
    );
  });
}

function reportCard(report, forecast) {
  if (report.status !== "ready") return null;
  const { metric, source, periodStart, asOf, listing, facts, bucket } = report;
  const host = hostname(report.measuredHost ?? report.url);
  if (!host) return null;
  const item = (label, value, period, detail, scope, origin) => ({
    host,
    label,
    value,
    period,
    detail,
    scope,
    source: sourceLabel(origin),
  });
  if (metric === "disclosure") {
    const row = evidenceFor(new URL("https://" + host)).find(
      (r) => r.hosts?.includes(host) && count(r.monthlyPv),
    );
    if (!row) return null;
    return item(
      ui("月浏览量实测"),
      format(row.monthlyPv) + " PV",
      reportTerm(row.period),
      row.hosts.join(" + "),
      ui("北京时间自然月 · 仅含安装公开计数器的页面"),
      row.kind,
    );
  }
  if (metric === "campus-annual") {
    const row = campusReport(new URL("https://" + host))?.disclosures[0];
    if (!row) return null;
    return item(
      reportTerm(row.metric),
      reportedValue(row.value),
      reportTerm(row.period),
      publisherName(row.name + " · " + row.scope),
      ui("沿用学校年报原始统计口径，未换算为全站 PV"),
      ui("高校信息公开年报"),
    );
  }
  if (
    metric === "rank" &&
    day(listing?.date) &&
    count(listing.rank) &&
    listing.rank > 0
  ) {
    return item(
      ui("域名排名"),
      ui`第 ${format(listing.rank)} 名`,
      listing.date,
      ui("Tranco 全球域名榜单"),
      ui("域名相对热度 · 不能直接换算访问量或 PV"),
      "Tranco",
    );
  }
  if (day(periodStart) && day(asOf) && periodStart <= asOf) {
    const period = periodStart + ui(" 至 ") + asOf;
    if (metric === "annual-estimate" && forecast) {
      return estimate(
        host,
        ui("政务门户模型"),
        period,
        ui("年度浏览量 · 不可按月均分"),
        forecast.estimate,
        forecast.lower,
        forecast.upper,
      );
    }
    const pv = facts?.find((f) => f.unit === "PV")?.value;
    if (count(pv)) {
      if (metric === "annual-pv")
        return item(
          ui("年度浏览量"),
          format(pv) + " PV",
          period,
          ui("政务网站 · 全站披露"),
          ui("自然年统计 · 不代表当前月份或单个页面"),
          ui("中国政府网站年报"),
        );
      if (metric === "audited-month")
        return item(
          ui("认证月浏览量"),
          format(pv) + " PV",
          period,
          ui("单域名网站 · 自然月"),
          ui("固定快照 · 不含应用流量"),
          ui("ACPM 月度认证"),
        );
      if (metric === "visits" && source === "美国 DAP")
        return item(
          ui("30 天浏览量"),
          format(pv) + " PV",
          period,
          ui("美国联邦网站 · 单主机"),
          ui("滚动 30 天 · 仅覆盖参与 DAP 的页面"),
          source,
        );
      if (metric === "pageviews" && source === "Wikimedia · 30 天快照")
        return item(
          ui("30 天浏览量"),
          format(pv) + " PV",
          period,
          ui("维基项目 · 用户浏览"),
          ui("30 天实测合计 · 固定快照"),
          source,
        );
    }
  }
  // A partial hour is not a complete measurement. Use last, never nearest.
  const point = report.summary?.last;
  if (!count(point?.views) || !count(point.time) || point.time > 8.64e15)
    return null;
  const stamp = new Date(point.time).toISOString();
  if (metric === "estimated-visits" && source === "Similarweb API")
    return item(
      ui("月访问次数估算"),
      format(point.views) + ui(" 次"),
      stamp.slice(0, 7),
      ui("自然月 · 主域名"),
      ui("访问次数与页面浏览量 PV 分别统计"),
      source,
    );
  if (metric !== "pageviews" || !["day", "hour"].includes(bucket)) return null;
  if (
    ![
      "站点授权 · 页面浏览事件",
      "本看板 · 服务端页面请求",
      "Wikimedia Pageviews",
      "Simple Analytics",
      "百度统计",
    ].includes(source)
  )
    return null;
  const hour = bucket === "hour";
  const article = source === "Wikimedia Pageviews" && !hour;
  return item(
    hour ? ui("小时浏览量") : ui("日浏览量"),
    format(point.views) + " PV",
    hour ? stamp.slice(0, 16).replace("T", " ") + " UTC" : stamp.slice(0, 10),
    article
      ? ui("维基单篇词条 · 标题已隐藏")
      : ui("站点统计 · ") + (hour ? ui("整点起 1 小时") : ui("来源统计日")),
    article ? ui("仅含该词条的用户浏览量") : ui("按来源实际覆盖页面统计"),
    source,
  );
}

export function shareCards(data, active, reach) {
  const reports = [
    active,
    ...(data.reports ?? []).filter((r) => r.source !== active.source),
  ];
  return [
    ...reports.map((r) => reportCard(r, data.profile?.forecast)),
    ...reachCards(reach),
  ].filter(Boolean);
}

const font =
  'system-ui, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif';
const blue = "#0066cc";
const ink = "#1d1d1f";
const muted = "#465772";

export function paintShareCard(canvas, card) {
  // A fixed 2× backing store gives the same high-resolution PNG on phones
  // and desktops, independent of the preview's CSS dimensions.
  canvas.width = 1800;
  canvas.height = 1080;
  const ctx = canvas.getContext("2d");
  ctx.scale(2, 2);
  const wash = ctx.createLinearGradient(0, 0, 900, 540);
  wash.addColorStop(0, "#ffffff");
  wash.addColorStop(1, "#e6f3ff");
  ctx.fillStyle = wash;
  ctx.fillRect(0, 0, 900, 540);
  // A crop of a globe in the corner is decoration, never a simulated trend.
  ctx.strokeStyle = "#0066cc1f";
  ctx.lineWidth = 1.6;
  for (let i = -4; i <= 4; i++) {
    ctx.beginPath();
    ctx.ellipse(855, 255, 30 + Math.abs(i) * 39, 186, i * 0.14, 0, 2 * Math.PI);
    ctx.stroke();
  }
  ctx.strokeStyle = blue;
  ctx.lineWidth = 6;
  ctx.lineCap = "round";
  for (const [i, h] of [9, 23, 31, 17].entries()) {
    ctx.beginPath();
    ctx.moveTo(56 + i * 11, 69);
    ctx.lineTo(56 + i * 11, 69 - h);
    ctx.stroke();
  }
  function text(value, x, y, size, weight = 500, color = ink, width = 796) {
    ctx.fillStyle = color;
    ctx.font = weight + " " + size + "px " + font;
    while (size > 23 && ctx.measureText(value).width > width)
      ctx.font = weight + " " + --size + "px " + font;
    // Preserve the domain suffix even on unusually long hostnames.
    if (ctx.measureText(value).width > width && value === card.host) {
      let n = 1;
      while (
        n < value.length / 2 &&
        ctx.measureText(value.slice(0, n) + "…" + value.slice(-n)).width < width
      )
        n++;
      value = value.slice(0, n - 1) + "…" + value.slice(1 - n);
    }
    ctx.fillText(value, x, y, width);
  }
  text(ui("流量观察   Traffic Watch"), 110, 66, 26, 700, ink, 346);
  ctx.textAlign = "right";
  text(card.period, 848, 65, 24, 550, muted, 370);
  ctx.textAlign = "left";
  text(card.host, 52, 148, 43, 700);
  text(card.label, 52, 212, 27, 650, blue);
  text(card.value, 48, 314, 88, 750, ink);
  text(card.detail, 52, 369, 29, 600, blue);
  text(card.scope, 52, 414, 24, 500, muted);
  ctx.fillStyle = "#b9cde3";
  ctx.fillRect(52, 450, 796, 1);
  text(ui("来源  ") + card.source, 52, 501, 22, 570, muted, 422);
  ctx.textAlign = "right";
  text("github.com/MounasCat/traffic-watch", 848, 501, 19, 550, muted, 364);
  canvas.setAttribute(
    "aria-label",
    [
      card.host,
      card.period,
      card.label,
      card.value,
      card.detail,
      card.scope,
      card.source,
    ].join(ui("，")),
  );
}

export function setupShareCard(doc) {
  const get = (id) => doc.getElementById(id);
  const open = get("share-report");
  const panel = get("share-card");
  const select = get("card-source");
  const canvas = get("card-preview");
  const status = get("card-status");
  const save = get("save-card");
  const send = get("send-card");
  const nav = doc.defaultView.navigator;
  let cards = [];
  let revision = 0;
  let image;

  function close() {
    revision++;
    image = null;
    panel.hidden = true;
    open.setAttribute("aria-expanded", "false");
  }

  // Prepare the PNG before the user taps Share. Native share() must run in
  // the click's activation window, even on a slower device.
  async function preview() {
    const version = ++revision;
    const card = cards[select.selectedIndex] ?? cards[0];
    image = null;
    canvas.hidden = true;
    save.disabled = true;
    send.hidden = true;
    status.textContent = ui("正在生成图片…");
    try {
      await doc.fonts?.ready;
      if (version !== revision) return;
      paintShareCard(canvas, card);
      canvas.hidden = false;
      const blob = await new Promise((resolve) =>
        canvas.toBlob(resolve, "image/png"),
      );
      if (version !== revision) return;
      if (!blob) throw Error("PNG encoding failed");
      image = {
        blob,
        name: "traffic-watch-" + card.host.slice(0, 80) + ".png",
      };
      save.disabled = false;
      status.textContent = ui(
        "图片只在本机生成，已省略网址路径和手动输入的数据。",
      );
    } catch {
      if (version === revision)
        status.textContent = ui("无法生成图片，请使用新版浏览器重试。");
      return;
    }
    try {
      if (nav.share && nav.canShare) {
        const file = new File([image.blob], image.name, { type: "image/png" });
        if (nav.canShare({ files: [file] })) {
          image.file = file;
          send.hidden = false;
        }
      }
    } catch {
      // Some embedded browsers disallow file sharing but support downloads.
    }
  }
  open.addEventListener("click", () => {
    if (!panel.hidden || !cards.length) return close();
    select.replaceChildren(
      ...cards.map((card) => {
        const option = doc.createElement("option");
        option.textContent = card.source + " · " + card.label;
        return option;
      }),
    );
    select.hidden = cards.length < 2;
    panel.hidden = false;
    open.setAttribute("aria-expanded", "true");
    preview();
  });
  select.addEventListener("change", preview);
  save.addEventListener("click", () => {
    if (!image) return;
    try {
      const link = doc.createElement("a");
      link.download = image.name;
      link.href = URL.createObjectURL(image.blob);
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      link.click();
    } catch {
      status.textContent = ui("下载不可用，请尝试长按预览保存。");
    }
  });
  send.addEventListener("click", async () => {
    if (!image?.file) return;
    const version = revision;
    try {
      await nav.share({ files: [image.file] });
    } catch (error) {
      if (version === revision && error.name !== "AbortError")
        status.textContent = ui("系统分享不可用，请下载图片后分享。");
    }
  });
  return (data, active, reach) => {
    close();
    cards = shareCards(data, active, reach);
    open.hidden = !cards.length;
  };
}
