import { displayFact, reportNote, sourceLabel } from "./report-copy.js";
import { actionCounter, channel } from "./quiz/metrics.js";
import { english, errorMessage, ui, locale } from "./locale.js";
import { setupShareCard } from "./share-card.js";
import { showSiteCheck } from "./cn-sites-view.js";
import { setupTransfer } from "./transfer-view.js";
import {
  setupDisclosures,
  showDisclosures,
  setupDepth,
} from "./disclosure-view.js";
import { showReach, setupReach } from "./reach-view.js";
import { setupHorizons, renderOutlook } from "./horizon-view.js";
import { setupPrecision } from "./precision-view.js";
import { renderProfile, setupDomesticStudy } from "./domestic-view.js";
import { setupSectorStudy } from "./sector-study.js";
import { relatedPublisher, publication } from "./sector-report.js";
import { setupSignals, showEvidence } from "./signal-study.js";
import { setupFeedback } from "./showcase/feedback.js";
import { setDigits } from "./showcase/digits.js";
import { createRouter } from "./view-router.js";
import { renderRolling } from "./rolling.js";
import { setupAnnual, showYears, showCampus } from "./cn-client.js";
import { setupPageviews } from "./pv-panel.js";
import { setupHistory } from "./history-view.js";
import { setupWorkspace } from "./workspace.js";
import { createMotion } from "./showcase/motion.js";
import { setupShowcase } from "./showcase/client.js";
import { loadReports } from "./progressive.js";
import { setupBenchmark } from "./benchmark.js";
import { catalog } from "./source-catalog.js";
import { initTheme } from "./theme.js";
import { createProbe } from "./chart-probe.js";
import { paintChart } from "./traffic-chart.js";
import { browserPublicTraffic } from "./browser-sources.js";
import {
  reportLink as sharePath,
  otherLanguagePath,
  draftDomain,
} from "./dashboard-links.js";
import { readJsonResponse, readSharedTarget } from "./navigation.js";

import { comparePeriods, rankSeries } from "./comparison.js";

const byId = (id) => document.getElementById(id);
const setText = (id, content) => {
  if (
    [
      "recent-views",
      "total-views",
      "rank-number",
      "bucket-count",
      "found-count",
      "last-views",
    ].includes(id)
  )
    setDigits(byId(id), content);
  else byId(id).textContent = content;
};
const pvPanel = setupPageviews();
const historyPanel = setupHistory(document);
const updateShareCard = setupShareCard(document);
const loadAnnual = setupAnnual();
const input = byId("traffic-url");
const form = byId("traffic-form");
const report = byId("traffic-report");
const chart = byId("traffic-chart");
const number = new Intl.NumberFormat(locale);
const shortNumber = new Intl.NumberFormat(locale, {
  notation: "compact",
  maximumFractionDigits: 1,
});
const beijingTime = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Asia/Shanghai",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});
const timeLabel = (time, bucket = current?.bucket) =>
  bucket === "hour"
    ? beijingTime.format(time)
    : new Date(time).toISOString().slice(0, bucket === "month" ? 7 : 10);
let current;
let dataset;
let chosenSource;
let setup;
let sequence = 0;

function decodePath(path) {
  try {
    return decodeURIComponent(path);
  } catch {
    return path;
  }
}

function status(text, error = false) {
  const message = byId("message");
  message.textContent = text;
  message.dataset.error = String(error);
}

async function ask(path, data) {
  const response = await fetch(
    path,
    data && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    },
  );
  return readJsonResponse(response);
}

const probe = createProbe({
  doc: document,
  win: window,
  describe: (point) => ({
    stamp: timeLabel(point.time),
    amount: number.format(point.views) + " " + unitsFor(current.metric).unit,
  }),
});
function draw() {
  if (!current || report.hidden || byId("trend-pane").hidden) return;
  const bounds = paintChart(chart, current.points, {
    overlay: true,
    ratio: window.devicePixelRatio || 1,
    rank: current.metric === "rank",
    interval: { hour: 3600000, day: 86400000 }[current.bucket],
    formatTime: timeLabel,
    formatNumber: (value) =>
      current.metric === "rank" ? String(value) : shortNumber.format(value),
    dark: isDark(),
  });
  probe.attach(bounds, current.points);
}

const darkPreference = window.matchMedia?.("(prefers-color-scheme: dark)");
const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)");
const motion = createMotion(document, reducedMotion);
const kind = {
  pageviews: [ui("页面浏览量"), "PV"],
  "audited-month": [ui("认证月度浏览量"), "PV"],
  "counter-days": [ui("计数器日浏览量"), "PV"],
  "annual-estimate": [ui("年度浏览量估算"), "PV"],
  "annual-pv": [ui("年度浏览量"), "PV"],
  "campus-annual": [ui("高校年报披露"), ""],
  disclosure: [ui("网站历史披露"), ""],
  "forum-counts": [ui("社区公开统计"), ""],
  visits: [ui("访问次数"), ui("次")],
  "visit-study": [ui("访问量估算实验"), ui("次")],
  "estimated-visits": [ui("估算访问次数"), ui("次")],
  downloads: [ui("下载次数"), english ? "downloads" : "次"],
  "question-views": [ui("问题累计浏览"), english ? "views" : "次"],
  "public-counter": [ui("累计公开计数"), english ? "events" : "次"],
  model: [ui("模型分发"), ""],
  repository: [ui("仓库活跃度"), ""],
  rank: [ui("域名排名"), ui("名")],
  popularity: [ui("域名流行度"), ""],
  experience: [ui("访问体验"), ""],
  backlinks: [ui("外链影响力"), ""],
  "origin-rank": [ui("浏览热度分组"), ""],
  references: [ui("百科引用"), ""],
  archive: [ui("网页存档"), ""],
  registration: [ui("域名登记"), ""],
};
function unitsFor(metric) {
  const [label, unit] = kind[metric] ?? [ui("统计数据"), ""];
  return { label, unit };
}
const valueText = (entry) =>
  typeof entry.value === "number" ? number.format(entry.value) : entry.value;
function make(tag, className, content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content !== undefined) node.textContent = content;
  return node;
}
function renderCatalog() {
  byId("source-catalog").replaceChildren(
    ...catalog.map(([name, category, description, access, href]) => {
      const item = make("article", "catalog-entry");
      const link = make("a", "", ui("来源文档"));
      link.href = href === "#connect" ? "#how" : href;
      if (href.startsWith("https:")) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
      item.append(
        make("span", "source-label", access),
        make("h3", "", name),
        make("p", "dim", category + " · " + description),
        link,
      );
      return item;
    }),
  );
}
const hasTrafficData = ({ metric }) =>
  [
    "pageviews",
    "audited-month",
    "annual-pv",
    "annual-estimate",
    "counter-days",
    "campus-annual",
    "disclosure",
    "visits",
    "estimated-visits",
    "public-counter",
    "question-views",
  ].includes(metric);
function renderReportCards(reports, active) {
  byId("found-panel").hidden = !reports.length;
  setText("found-count", ui`${reports.length} 个来源`);
  const hasTraffic = reports.some(hasTrafficData);
  setText(
    "traffic-coverage",
    hasTraffic
      ? ""
      : ui("本次查询暂无可显示的访问量。以下来源可供参考，各项指标独立统计。"),
  );
  byId("traffic-coverage").hidden =
    hasTraffic || reports.some((r) => r.pvReference);
  byId("available-reports").replaceChildren(
    ...reports.map((entry) => {
      const card = make("button", "report-card");
      card.type = "button";
      card.setAttribute("aria-pressed", String(entry.source === active));
      const label = unitsFor(entry.metric).label;
      const firstFact = displayFact(entry.facts?.[0], entry.metric);
      const monthly =
        entry.metric === "pageviews" && entry.periodStart && firstFact;
      const summary = monthly
        ? number.format(firstFact.value)
        : entry.listing
          ? ui`第 ${number.format(entry.listing.rank)} 名`
          : entry.summary
            ? number.format(entry.summary.recent ?? 0)
            : firstFact
              ? `${valueText(firstFact)} ${firstFact.unit}`.trim()
              : label;
      card.append(
        make("span", "", sourceLabel(entry.source)),
        make("strong", "", summary),
        make(
          "small",
          "",
          monthly
            ? firstFact.label + " · " + entry.asOf
            : entry.summary
              ? (entry.bucket === "hour"
                  ? ui("最近可见 24 小时 · ")
                  : ui("最新周期 · ")) + label
              : (firstFact?.label ?? label),
        ),
      );
      card.addEventListener("click", () => {
        if (entry.source === current?.source) return;
        chosenSource = entry.source;
        const restoreFocus = document.activeElement === card;
        showDataset(dataset, true);
        if (restoreFocus)
          byId("available-reports")
            .querySelector('[aria-pressed="true"]')
            ?.focus({ preventScroll: true });
      });
      return card;
    }),
  );
}
function showDataset(data, animate = false) {
  const first = report.hidden;
  byId("lookup-placeholder").hidden = true;
  dataset = data;
  const reports = data.reports ?? (data.status === "ready" ? [data] : []);
  const chosen = reports.find(({ source }) => source === chosenSource);
  const target = data.targetUrl ?? data.url;
  render(
    chosen
      ? {
          ...chosen,
          targetUrl: target,
          sources: data.sources,
          externalEstimateUrl: data.externalEstimateUrl,
        }
      : data,
  );
  historyPanel.show(data.monthlyHistory);
  renderProfile(document, data.profile);
  showSiteCheck(
    document,
    new URL(target),
    reports.find((r) => r.metric === "forum-counts"),
  );
  const measured =
    publication(new URL(target)) ||
    reports.some((r) =>
      [
        "annual-pv",
        "annual-estimate",
        "pageviews",
        "counter-days",
        "forum-counts",
        "audited-month",
        "campus-annual",
        "disclosure",
      ].includes(r.metric),
    ) ||
    !!data.profile?.forecast;
  showReach(document, data.reach, measured);
  updateShareCard(
    data,
    current,
    measured && !data.reach?.prior ? null : data.reach,
  );
  renderReportCards(reports, current.source);
  workspace.updateStar(target);
  syncOverviewLink();
  if (animate) motion.revealReport(report, first);
}

function render(data) {
  const rank = data.status === "ready" && data.metric === "rank";
  if (rank)
    data = { ...data, bucket: "day", points: rankSeries(data.listing.history) };
  current = data;
  probe.reset();
  report.hidden = false;
  const ready = data.status === "ready";
  const trend = ready && Boolean(data.points?.length);
  showYears(data.years);
  renderRolling(data);
  renderOutlook(byId("hz-report"), data);
  const facts = ready
    ? (data.facts ?? []).map((entry) => displayFact(entry, data.metric))
    : [];
  byId("traffic-metrics").hidden = !trend || rank;
  byId("trend-pane").hidden = !trend || (rank && data.points.length < 2);
  byId("rank-pane").hidden = !rank;
  byId("facts-pane").hidden = !facts.length;
  setText("facts-title", unitsFor(data.metric).label);
  setText("facts-note", reportNote(data) ?? "");
  byId("facts-grid").replaceChildren(
    ...facts.map((entry) => {
      const card = make("article", "metric");
      card.append(
        make("span", "", entry.label),
        make("strong", "", valueText(entry)),
        make("small", "", entry.unit),
      );
      return card;
    }),
  );
  byId("report-empty").hidden = ready;
  if (data.status === "unconnected") byId("connect").hidden = false;
  const target = new URL(data.targetUrl ?? data.url);
  showCampus(target, data.disclosures);
  showDisclosures(document, target);
  showEvidence(target);
  relatedPublisher(target, document);
  setText(
    "report-title",
    target.hostname +
      (target.pathname === "/" ? "" : decodePath(target.pathname)),
  );
  setText("result-kind", ready ? unitsFor(data.metric).label : ui("数据查询"));
  setText("report-source", sourceLabel(data.source) || ui("来源查询"));
  const sourceLink = byId("report-source-link");
  sourceLink.hidden = !data.sourceUrl;
  if (data.sourceUrl) {
    sourceLink.href = data.sourceUrl;
    sourceLink.textContent = rank
      ? ui("查看 Tranco 榜单")
      : ui("查看原始数据来源");
  }
  const estimates = byId("external-estimate");
  estimates.hidden =
    !data.externalEstimateUrl ||
    data.metric === "estimated-visits" ||
    data.sourceKind === "wiki";
  if (data.externalEstimateUrl) estimates.href = data.externalEstimateUrl;
  const labels = {
    ready: ui("有数据"),
    missing: ui("没有公开数据"),
    unavailable: ui("暂不可用"),
    disabled: ui("未配置 API"),
    unconnected: ui("未接入"),
    waiting: ui("等首条记录"),
    "out-of-coverage": ui("来源未覆盖"),
  };
  byId("source-checks").replaceChildren(
    ...(data.sources ?? []).map(({ source, status }) => {
      const row = document.createElement("li");
      row.textContent = `${sourceLabel(source)} · ${labels[status] ?? status}`;
      row.dataset.state = status;
      return row;
    }),
  );
  const timeZone =
    ui(data.sourceTimezone) ?? (data.bucket === "hour" ? ui("北京时间") : "");
  setText(
    "report-time",
    rank
      ? ui`榜单日期 ${data.listing.date}`
      : data.summary?.nearest
        ? ui`数据更新至 ${timeLabel(data.summary.nearest.time)} ${timeZone}`.trim()
        : data.asOf
          ? ui`数据日期 ${data.asOf}`
          : data.measuredHost
            ? ui`统计对象 ${data.measuredHost}`
            : "",
  );
  if (rank) {
    setText("rank-number", ui`第 ${number.format(data.listing.rank)} 名`);
    setText("rank-domain", data.measuredHost);
    setText("rank-date", data.listing.date);
    setText("rank-axis-end", ui`第 ${number.format(data.listing.coverage)} 名`);
    byId("rank-position").max = data.listing.coverage;
    byId("rank-position").value = data.listing.rank;
    const originLabel = {
      api: ui("在线榜单"),
      cache: ui("近期缓存"),
      stale: ui("更新暂不可用，显示上次记录"),
    };
    setText(
      "rank-scope",
      data.measuredHost +
        " · " +
        (originLabel[data.listing.origin] ?? ui("本地快照")),
    );
    const delta = data.points[0]?.views - data.listing.rank;
    const movement =
      delta === 0
        ? ui("持平")
        : (delta > 0 ? ui("上升") : ui("下降")) +
          number.format(Math.abs(delta)) +
          ui(" 名");
    setText(
      "rank-change",
      data.points.length > 1
        ? ui("较 ") + timeLabel(data.points[0].time) + " " + movement
        : ui("当前只有一个榜单日期"),
    );
  }
  if (!ready) {
    const copy = {
      unconnected: ui(
        "已查询的来源里暂无数据。站点所有者可以在下方接入自己的统计。",
      ),
      waiting: ui(
        "已验证域名，正在等待首条页面浏览记录。请确认网站已安装采集脚本。",
      ),
      missing: ui("该时段暂无 Wikimedia 浏览量，也未找到其他可显示的数据。"),
      retry: ui("部分来源暂时不可用。请稍后再试。"),
    };
    setText("report-empty", copy[data.status]);
    if (data.status === "unconnected") byId("setup-url").value = data.host;
    return;
  }
  if (!trend) return;
  const { summary, points, bucket } = data;
  const { label, unit } = unitsFor(data.metric);
  const cursor = byId("chart-cursor");
  cursor.max = String(points.length - 1);
  cursor.value = cursor.max;
  const lastPoint = points.at(-1);
  cursor.setAttribute(
    "aria-valuetext",
    `${timeLabel(lastPoint.time)} · ${number.format(lastPoint.views)}`,
  );
  const daily = bucket === "day";
  const monthly = bucket === "month";
  const started = timeLabel(points[0].time),
    ended = timeLabel(points.at(-1).time);
  setText(
    "trend-title",
    rank ? ui("排名趋势 · 越靠上名次越高") : label + ui("趋势"),
  );
  chart.setAttribute("aria-label", label + ui("随时间的变化"));
  setText("metric-column", label);
  const comparison = !rank && comparePeriods(points, bucket, summary.last);
  byId("comparison").hidden = !comparison;
  if (comparison) {
    const window = daily ? ui("7 天") : ui("24 小时");
    const pct = comparison.percent;
    const variation =
      pct === null
        ? ui("上期为 0")
        : pct === 0
          ? ui("持平")
          : (pct > 0 ? ui("上升 ") : ui("下降 ")) +
            Math.abs(pct).toFixed(1) +
            "%";
    setText(
      "comparison",
      ui`截至 ${timeLabel(comparison.end)}，最近完整 ${window}共 ${number.format(comparison.current)} ${unit}，此前 ${window}为 ${number.format(comparison.previous)} ${unit}，${variation}。`,
    );
  }
  if (!rank) {
    setText(
      "recent-label",
      monthly
        ? ui("最新月份")
        : daily
          ? ui("最新统计日")
          : ui("最近可见 24 小时"),
    );
    setText("recent-views", number.format(summary.recent ?? 0));
    setText(
      "recent-note",
      monthly
        ? ui`访问次数 · ${data.measuredHost}`
        : daily
          ? label
          : ui`${points.filter(({ time }) => time > summary.nearest.time - 86400000).length} 个小时记录`,
    );
    setText("total-views", number.format(summary.total));
    setText("bucket-count", ui`${points.length} 个统计周期`);
    setText(
      "last-views",
      summary.last ? number.format(summary.last.views) : ui("采集中"),
    );
    setText(
      "last-time",
      summary.last
        ? `${timeLabel(summary.last.time)} ${timeZone}`.trim()
        : ui("当前小时尚未结束"),
    );
    const compare = data.metric === "pageviews";
    setText("signal-label", compare ? ui("流量异常") : ui("统计口径"));
    const signal = summary.anomaly;
    setText(
      "traffic-signal",
      !compare
        ? label
        : signal
          ? {
              up: ui("流量突增"),
              down: ui("流量骤降"),
              normal: ui("正常范围"),
            }[signal.direction]
          : ui("样本不足"),
    );
    byId("traffic-signal").dataset.state = signal
      ? signal.direction === "normal"
        ? "ok"
        : "bad"
      : "";
    setText(
      "expected-range",
      !compare
        ? (reportNote(data) ?? ui`每周期按 ${unit} 统计`)
        : signal
          ? ui`${number.format(signal.lower)} 至 ${number.format(signal.upper)} PV`
          : ui("积累同周期记录后评估"),
    );
  }
  setText(
    "granularity",
    monthly ? ui("按月") : daily ? ui("按日") : ui("按小时"),
  );
  setText(
    "trend-span",
    ui`${started} 至 ${ended}${timeZone ? ui`（${timeZone}）` : ""}`,
  );
  setText("record-label", rank ? ui("查看逐日排名") : ui("查看最近 24 条"));
  byId("traffic-rows").replaceChildren(
    ...points
      .slice(rank ? -90 : -24)
      .reverse()
      .map(({ time, views }) => {
        const row = document.createElement("tr");
        for (const value of [timeLabel(time), number.format(views)]) {
          const cell = document.createElement("td");
          cell.textContent = value;
          row.appendChild(cell);
        }
        return row;
      }),
  );
  draw();
}

function resultMode(enabled, direct = false) {
  const change = () => {
    byId("overview").classList?.toggle("showing-results", enabled);
    byId("showcase").hidden = enabled;
    if (enabled) window.scrollTo({ top: 0, behavior: "instant" });
  };
  if (direct) change();
  else motion.relocate(byId("query-tools"), change);
}
function busy(pending) {
  byId("traffic-submit").disabled = pending;
  byId("share-report").disabled = pending;
  form.setAttribute("aria-busy", String(pending));
  byId("lookup-placeholder").hidden = !pending;
}
async function lookup(direct = false) {
  resultMode(true, direct);
  const request = ++sequence;
  chosenSource = null;
  report.hidden = true;
  probe.reset();
  current = null;
  dataset = null;
  pvPanel.reset();
  historyPanel.reset();
  busy(true);
  byId("connect").hidden = true;
  byId("enable-setup").hidden = true;
  byId("setup-instructions").hidden = true;
  byId("setup-consent").checked = false;
  setText("setup-message", "");
  status(ui("正在查询可用数据源…"));
  try {
    let shown = false;
    const server = await loadReports(ask, input.value, (partial) => {
      if (request !== sequence || shown) return;
      shown = true;
      showDataset(partial, true);
      byId("copy-report").disabled = true;
      setText("traffic-coverage", ui("正在汇总其他来源…"));
      byId("traffic-coverage").hidden = false;
    });
    if (request !== sequence) return;
    input.value = server.targetUrl ?? server.url;
    const section = document.querySelector('[data-view="overview"]').hidden;
    const path = sharePath(input.value);
    if (!section) router.replace(path);
    byId("copy-report").disabled = false;
    if (server.status === "ready") showDataset(server, !shown);
    const result = await browserPublicTraffic(server);
    if (request !== sequence) return;
    if (result !== server || server.status !== "ready")
      showDataset(result, server.status !== "ready");
    pvPanel.show(result.reports);
    const setupAllowed =
      result.sources.some(
        (row) => row.source === "站点授权统计" && row.status === "unconnected",
      ) &&
      !result.sources.some((row) => row.source === "Wikimedia Pageviews") &&
      !result.reports.some(hasTrafficData);
    if (setupAllowed && result.status !== "unconnected") {
      byId("enable-setup").hidden = false;
      byId("setup-url").value = new URL(input.value).hostname;
    }
    const partial = result.sources.some(
      (source) => source.status === "unavailable",
    );
    status(
      result.status === "ready"
        ? partial
          ? ui("已显示可用数据，部分来源暂时无法读取。")
          : ui("查询完成。")
        : "",
    );
  } catch (error) {
    if (request === sequence) {
      status(errorMessage(error), true);
      if (!dataset) resultMode(false);
    }
  } finally {
    if (request === sequence) busy(false);
  }
}

// Only an explicitly tagged entry may contribute a lookup event. Saved
// links, refreshes, automatic lookups and untagged visits never send one.
const countEntry = actionCounter(window, english);
const notice = byId("campaign-note");
const via = channel(window.location.search);
if (notice && via !== "other") {
  // Preserve just the closed channel on a voluntary benchmark visit, even
  // when a directory strips the original path. Never forward query data.
  for (const link of document.querySelectorAll(
    'a[href="/benchmark"],a[href="/en/benchmark"],a[href="/blind"],a[href="/en/blind"]',
  ))
    link.href = link.getAttribute("href") + "?via=" + via;
  notice.textContent = ui(
    "推广链接按日期、来源类别和语言汇总主动打开与首次查询次数，不记录查询内容。",
  );
  notice.hidden = false;
}

function querySite(value, event) {
  let path;
  try {
    path = sharePath(value);
  } catch {
    // Let the normal validation path display a localized error.
    input.value = value;
    lookup();
    return;
  }
  countEntry(event, "lookup");
  router.go(path, { inline: !byId("overview").hidden, force: true });
}
form.addEventListener("submit", (event) => {
  event.preventDefault();
  querySite(input.value, event);
});
document
  .querySelectorAll("[data-source]")
  .forEach((button) =>
    button.addEventListener("click", (event) =>
      querySite(
        button.dataset.source === "local"
          ? location.origin
          : button.dataset.source,
        event,
      ),
    ),
  );
byId("copy-report").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(
      new URL(sharePath(dataset.targetUrl ?? dataset.url), location.origin)
        .href,
    );
    status(ui("查询链接已复制。"));
  } catch {
    status(ui("可复制地址栏中的查询链接。"));
  }
});

byId("enable-setup").addEventListener("click", () => {
  byId("connect").hidden = false;
  byId("enable-setup").hidden = true;
  byId("setup-url").focus();
});

function config(data) {
  setup = data;
  byId("setup-instructions").hidden = false;
  setText("dns-name", data.record);
  setText("dns-value", data.value);
  setText("snippet", data.snippet);
  byId("verify-dns").disabled = data.verified;
  byId("verify-dns").textContent = data.verified
    ? ui("已验证")
    : ui("验证域名");
}

byId("setup-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const request = sequence;
  const button = byId("setup-submit");
  button.disabled = true;
  try {
    const data = await ask("/api/traffic/setup", {
      url: byId("setup-url").value,
      public: byId("setup-consent").checked,
    });
    if (request !== sequence) return;
    config(data);
    setText(
      "setup-message",
      data.verified ? ui("域名已验证。") : ui("接入配置已生成。"),
    );
  } catch (error) {
    if (request === sequence) setText("setup-message", errorMessage(error));
  } finally {
    button.disabled = false;
  }
});
byId("verify-dns").addEventListener("click", async () => {
  const request = sequence;
  const button = byId("verify-dns");
  button.disabled = true;
  try {
    const data = await ask("/api/traffic/verify", {
      url: setup.host,
      public: true,
    });
    if (request !== sequence) return;
    config(data);
    setText("setup-message", ui("域名已验证，安装脚本后开始采集。"));
  } catch (error) {
    if (request === sequence) setText("setup-message", errorMessage(error));
    button.disabled = false;
  }
});
setInterval(async () => {
  if (
    document.hidden ||
    document.querySelector('[data-view="overview"]').hidden ||
    current?.sourceKind !== "first-party" ||
    byId("traffic-submit").disabled
  )
    return;
  const query = sequence;
  try {
    const data = await ask("/api/traffic", {
      url: current.targetUrl ?? current.url,
      includeHistory: true,
    });
    if (query === sequence) showDataset(data);
  } catch {
    /* Keep the last successful sample until the next refresh. */
  }
}, 60000);
renderCatalog();
setupBenchmark();
setupSignals(document);
setupSectorStudy(document);
setupDomesticStudy(document);
setupHorizons(document);
setupReach(document);
setupDepth(document);
setupTransfer(document);
setupDisclosures(document);
setupPrecision(document);
let storage;
try {
  storage = window.localStorage;
} catch {}
const isDark = () => document.documentElement.dataset.palette === "dark";
const workspace = setupWorkspace({
  ask,
  storage,
  lookup: querySite,
  navigate: (path) => router.go(path),
  replace: (path) => router.replace(path),
  active: () => dataset,
  dark: isDark,
});
function redraw() {
  draw();
  if (!byId("compare").hidden) workspace.renderComparison();
}
const presentation = setupShowcase(motion);
initTheme(
  document.documentElement,
  document.querySelectorAll("[data-theme-choice]"),
  {
    storage,
    darkPreference,
    reducedMotion,
    onChange: (palette) => {
      document
        .querySelector('meta[name="theme-color"]')
        ?.setAttribute("content", palette === "dark" ? "#000000" : "#f5f5f7");
      // Include the new chart colors in the same frame as the page.
      redraw();
    },
  },
);
new ResizeObserver(draw).observe(chart.parentElement);
// The brand always starts a fresh query. The overview tab can resume an
// existing report from another view, without discarding its selected source.
function syncOverviewLink() {
  const link = document.querySelector('a[data-page="overview"]');
  if (!link) return;
  const address = dataset?.targetUrl ?? dataset?.url;
  link.href =
    byId("overview").hidden && address ? sharePath(address) : "#overview";
}
function loadOverview({ initial, inline, force }) {
  const target =
    location.hash === "#overview" ? null : readSharedTarget(location);
  if (!target) {
    sequence++;
    current = null;
    dataset = null;
    report.hidden = true;
    probe.reset();
    busy(false);
    byId("connect").hidden = true;
    input.value = draftDomain(location);
    status("");
    resultMode(false, initial || !inline);
    requestAnimationFrame(presentation);
    return;
  }
  const loaded = dataset?.targetUrl ?? dataset?.url;
  let same = false;
  if (loaded && !force) {
    try {
      same = sharePath(target) === sharePath(loaded);
    } catch {}
  }
  if (!same) {
    input.value = target;
    lookup(!inline);
  } else {
    input.value = loaded;
    resultMode(true, true);
    redraw();
  }
}
const router = createRouter({
  doc: document,
  win: window,
  location,
  history,
  motion,
  reduce: reducedMotion,
  onAddressChange(address) {
    const switcher = document.querySelector("#masthead [data-language]");
    if (switcher) switcher.setAttribute("href", otherLanguagePath(address));
  },
  render(view, options) {
    workspace.route(view);
    syncOverviewLink();
    if (view === "overview") loadOverview(options);
    else if (view === "annual") loadAnnual();
  },
});

setupFeedback(document, window, reducedMotion);
