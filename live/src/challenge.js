import { fetchSnapshot } from "./challenge-fetch.js";
import {
  compareViews,
  feedbackText,
  groups,
  intervalLabel,
  models,
  parseViews,
  periodLabel,
  periods,
  publicHost,
} from "./challenge-score.js";

const number = new Intl.NumberFormat("zh-CN").format;
const missing = {
  "outside-coverage": "当前历史快照未收录这个网站。",
  "insufficient-signals": "可用的域名信号不足，暂时无法可靠估算。",
  "group-only": "公开总量覆盖多个域名，不能分配给单个网站。",
};

function scopeHint(row, domain) {
  const scope =
    row.model === "sitemap"
      ? "仅核对该主机下的全部页面。"
      : "域名信号包含子域，请核对全站范围。";
  const period =
    row.period.kind === "rolling-30d"
      ? "请按上方日期选择完整的 30 天，不能用自然月替代。"
      : "请核对上方完整自然月。";
  return domain + " · " + scope + period;
}

function estimateNote(row) {
  const notes = [groups[row.basis] + " · " + models[row.model] + "模型。"];
  if (row.model === "sitemap") notes.push("地图采集晚于统计月，仅供历史对照。");
  else notes.push("跨行业或国家使用时可能有较大偏差。");
  if (row.flags.includes("atypical")) notes.push("该信号组合较少见。");
  if (row.value === null) {
    if (row.flags.includes("wide-interval")) notes.push("参考区间过宽。");
    notes.push("只能检验区间是否覆盖实测值，不计算误差倍数。");
  }
  return notes.join("");
}

function explainScore(score) {
  if (score.factor === null)
    return score.direction === null
      ? "模型未提供单点估值。"
      : "有一项为零，无法计算误差倍数。";
  const threshold = score.hit ? "低于 1.8 倍" : "达到或超过 1.8 倍";
  return (
    "误差约 " + number(score.factor) + " 倍，按原值判断" + threshold + "。"
  );
}

export function setupChallenge(
  doc,
  load = fetchSnapshot,
  clipboard = navigator.clipboard,
) {
  const byId = (id) => doc.getElementById(id);
  const domain = byId("domain");
  const actual = byId("actual");
  const match = byId("match");
  const message = byId("message");
  const snapshot = byId("snapshot");
  const scenarios = byId("scenarios");
  const source = byId("source");
  const summary = byId("summary");
  let selected = null;
  let revision = 0;

  function clearScore() {
    byId("comparison").hidden = true;
    byId("outcome").textContent = "";
    byId("explanation").textContent = "";
    byId("input-error").textContent = "";
    byId("copied").textContent = "";
    summary.value = "";
  }

  function clearEntry() {
    selected = null;
    byId("measure").hidden = true;
    actual.value = "";
    match.checked = false;
    clearScore();
  }

  function reset() {
    revision++;
    clearEntry();
    message.textContent = "";
    delete message.dataset.error;
    snapshot.hidden = true;
    byId("worked").hidden = false;
    scenarios.replaceChildren();
    source.removeAttribute("href");
    source.hidden = true;
  }

  function reading(label, point, bounds, context, link) {
    byId("period").textContent = label;
    byId("point").textContent = point;
    byId("bounds").textContent = bounds;
    byId("context").textContent = context;
    source.hidden = !link;
    if (link) source.href = link;
    else source.removeAttribute("href");
  }

  function selectEstimate(row, host, button) {
    if (selected === row) return;
    // Switching the reference period invalidates both the count and consent.
    clearEntry();
    selected = row;
    for (const option of scenarios.children) {
      option.setAttribute("aria-pressed", String(option === button));
    }
    reading(
      periodLabel(row.period),
      row.value === null
        ? "仅提供参考区间"
        : "估算 " + number(row.value) + " PV",
      "参考区间 " + number(row.low) + " – " + number(row.high) + " PV",
      estimateNote(row),
      row.sourceUrl,
    );
    byId("measure").hidden = false;
    byId("scope").textContent = scopeHint(row, host);
  }

  function display(data) {
    const time = new Date().toLocaleString("zh-CN", { hour12: false });
    byId("target").textContent = data.domain;
    byId("captured").textContent = "快照读取时间（本机） " + time;
    if (data.status === "measured") {
      const row = data.observation;
      reading(
        periodLabel(row.period),
        "公开计数 " + number(row.value) + " PV",
        row.source + " · " + row.hosts.join("、"),
        "已有公开实测值，没有独立估算可供核对。本次不计算模型误差。",
        row.sourceUrl,
      );
    } else if (data.status === "estimated" && data.estimates.length) {
      if (data.estimates.length > 1) {
        for (const row of data.estimates) {
          const button = doc.createElement("button");
          button.type = "button";
          button.textContent = periods[row.period.kind];
          button.addEventListener("click", () =>
            selectEstimate(row, data.domain, button),
          );
          scenarios.append(button);
        }
      }
      selectEstimate(
        data.estimates[0],
        data.domain,
        scenarios.firstElementChild,
      );
    } else {
      reading(
        "覆盖范围",
        "暂无可核对的估算",
        "",
        (missing[data.reason] ?? "缺少匹配的模型。") +
          "这不表示流量为零。请换一个域名，或试试小型博客示例。",
      );
    }
    byId("worked").hidden = true;
    snapshot.hidden = false;
    byId("target").focus();
  }

  async function lookup() {
    reset();
    const current = revision;
    message.textContent = "正在读取历史快照…";
    try {
      const data = await load(publicHost(domain.value));
      // Typing or starting a second lookup supersedes any earlier response.
      if (current !== revision) return;
      message.textContent = "";
      display(data);
    } catch (error) {
      if (current !== revision) return;
      reset();
      message.dataset.error = "";
      message.textContent = error.message || "无法读取快照，请稍后再试。";
    }
  }

  domain.addEventListener("input", reset);
  byId("lookup").addEventListener("submit", (event) => {
    event.preventDefault();
    lookup();
  });
  for (const button of doc.querySelectorAll("[data-site]")) {
    button.addEventListener("click", () => {
      domain.value = button.dataset.site;
      lookup();
    });
  }
  byId("reset").addEventListener("click", () => {
    reset();
    domain.value = "";
    domain.focus();
  });

  actual.addEventListener("input", clearScore);
  match.addEventListener("change", clearScore);
  byId("measure").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!selected || !match.checked) return;
    clearScore();
    let views;
    try {
      views = parseViews(actual.value);
    } catch (error) {
      byId("input-error").textContent = error.message;
      actual.focus();
      return;
    }
    const score = compareViews(selected, views);
    const direction = score.direction ? score.direction + " · " : "";
    byId("outcome").textContent =
      direction + "实测值" + intervalLabel(score.inside);
    byId("explanation").textContent = explainScore(score);
    summary.value = feedbackText(selected, score);
    byId("comparison").hidden = false;
    byId("outcome").focus();
  });

  byId("copy").addEventListener("click", async () => {
    const text = summary.value;
    if (!text) return;
    try {
      await clipboard.writeText(text);
      if (summary.value === text) byId("copied").textContent = "已复制脱敏摘要";
    } catch {
      if (summary.value !== text) return;
      summary.focus();
      summary.select();
      byId("copied").textContent = "请手动复制已选文字";
    }
  });
}

if (typeof document !== "undefined") setupChallenge(document);
