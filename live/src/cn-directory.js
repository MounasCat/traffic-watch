import { campuses, campusValue, campusLink, campusBranches } from "./campus.js";
import { setDigits } from "./showcase/digits.js";
import { withYearChange, signedPercent } from "./periods.js";
import { download } from "./export.js";
const get = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat("zh-CN");
function make(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}
function source(url) {
  const a = make("a", "年报原文");
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
export function showCampus(target, rows = []) {
  const related = get("campus-related");
  const branches =
    target.pathname === "/" ? campusBranches(target.hostname) : [];
  const joint =
    target.pathname === "/"
      ? campuses.filter(
          (r) =>
            r.joint &&
            r.host.replace(/^www\./, "") ===
              target.hostname.replace(/^www\./, ""),
        )
      : [];
  related.hidden = !branches.length && !joint.length;
  related.replaceChildren();
  for (const row of joint) {
    related.append(
      make(
        "p",
        row.name +
          " · " +
          row.period +
          "，" +
          row.scope +
          "，" +
          row.metric +
          row.value +
          "。不能单独归给主站。",
      ),
      reportLink(row),
    );
  }
  if (branches.length) {
    related.append(
      make(
        "p",
        "该校年报另有分站数据。以下记录只覆盖各自分站，不能计入主站总量。",
      ),
    );
    for (const [host, label] of branches) {
      const a = make("a", label + " ›");
      a.href = "/lookup/" + host;
      related.append(a);
    }
  }
  const series = get("campus-series");
  series.hidden = !rows.length;
  series.replaceChildren(
    ...rows.map((r) => {
      const row = make("div");
      row.append(
        make("span", r.period),
        make("strong", campusValue(r)),
        reportLink(r),
      );
      return row;
    }),
  );
}

function reportLink(r) {
  const a = source(campusLink(r));
  if (r.page) a.textContent = "原文第 " + r.page + " 页";
  return a;
}
export function selectRecords(data, year, query, sector = "") {
  const term = query.trim().toLowerCase();
  return data
    .filter(
      (r) =>
        (!year || String(r.year) === year) &&
        (!sector || sector === (r.sector ?? r.name)) &&
        [r.name, r.host, r.site, r.scope, r.sector]
          .join(" ")
          .toLowerCase()
          .includes(term),
    )
    .sort((a, b) => b.year - a.year || (b.pv ?? 0) - (a.pv ?? 0));
}

const academicHead = ["学校", "统计范围", "报告期", "指标", "披露值", "来源"];
const govHead = [
  "政务网站",
  "年份",
  "年度 PV",
  "PV 同比",
  "独立用户访问总量",
  "信息发布量",
  "来源",
];
const governmentExport = [
  "政务网站",
  "域名",
  "网站类别",
  "网站标识码",
  "年份",
  "年度 PV",
  "上年 PV",
  "PV 同比 (%)",
  "独立用户访问总量",
  "信息发布量",
  "年报来源",
];
export function exportAnnual(rows, academic) {
  return academic
    ? [
        [...academicHead, "域名", "PDF 页码", "原文摘录", "SHA256"],
        ...rows.map((r) => [
          r.name,
          r.scope,
          r.period,
          r.metric,
          r.value,
          r.url,
          r.host,
          r.page,
          r.quote,
          r.sha256,
        ]),
      ]
    : [
        governmentExport,
        ...rows.map((r) => [
          r.name,
          r.host,
          r.sector,
          r.site,
          r.year,
          r.pv,
          r.previous,
          r.change == null ? null : Number(r.change.toFixed(2)),
          r.uv,
          r.posts,
          r.url,
        ]),
      ];
}

function recordRow(r, academic) {
  const tr = make("tr"),
    head = make("td"),
    a = make("a", r.name),
    foot = make("td");
  a.href = "/lookup/" + r.host;
  head.append(a, make("small", academic ? r.host : r.sector + " · " + r.host));
  foot.append(academic ? reportLink(r) : source(r.url));
  const fields = academic
    ? [r.scope, r.period, r.metric, campusValue(r)]
    : [
        r.year,
        fmt.format(r.pv),
        signedPercent(r.change),
        fmt.format(r.uv),
        r.posts == null ? "—" : fmt.format(r.posts),
      ];
  const columns = academic ? academicHead : govHead;
  const values = fields.map((x, i) => {
    const td = make("td", x);
    td.dataset.label = columns[i + 1];
    if (i === (academic ? 3 : 1)) td.className = "annual-total";
    return td;
  });
  tr.append(head, ...values, foot);
  return tr;
}

export function setupDirectory() {
  let government = null,
    offset = 0,
    busy = false,
    academic = false;
  const search = get("cn-search"),
    year = get("cn-year"),
    sector = get("cn-sector"),
    size = 15;
  function render() {
    const data = academic ? campuses : government;
    const rows = selectRecords(
      data ?? [],
      year.value,
      search.value,
      sector.value,
    );
    setDigits(
      get("cn-status"),
      !data
        ? busy
          ? "正在加载年报…"
          : "政务年报加载失败，请刷新重试。"
        : rows.length
          ? "第 " +
            (offset + 1) +
            "–" +
            Math.min(offset + size, rows.length) +
            " 条，共 " +
            rows.length +
            " 条"
          : "没有匹配记录，请更换筛选条件。",
    );
    get("cn-export").disabled = !rows.length;
    get("cn-export").onclick = () =>
      download(
        exportAnnual(rows, academic),
        (academic ? "china-campus-" : "china-government-") +
          (year.value || "all"),
      );
    get("cn-back").disabled = !offset;
    get("cn-more").disabled = offset + size >= rows.length;
    get("cn-list").replaceChildren(
      ...rows.slice(offset, offset + size).map((r) => recordRow(r, academic)),
    );
  }
  function reset() {
    offset = 0;
    render();
  }
  function populate(clear = false) {
    const rows = academic ? campuses : (government ?? []);
    get("cn-government").setAttribute("aria-pressed", String(!academic));
    get("cn-university").setAttribute("aria-pressed", String(academic));
    get("cn-campus-note").hidden = !academic;
    get("cn-government-note").hidden = academic;
    get("cn-refresh").hidden = academic;
    get("cn-count").textContent = academic
      ? rows.length +
        " 条披露 · " +
        new Set(rows.map((r) => r.name)).size +
        " 所高校 · 按原单位展示"
      : government
        ? fmt.format(rows.length) +
          " 条年报 · " +
          new Set(rows.map((r) => r.site)).size +
          " 个网站 · " +
          new Set(rows.map((r) => r.site.slice(0, 2))).size +
          " 个省级地区"
        : "";
    if (clear) search.value = "";
    search.placeholder = academic
      ? "搜索学校、部门或域名"
      : "搜索网站名称、域名或标识码";
    search.setAttribute("aria-label", search.placeholder);
    get("cn-header").replaceChildren(
      ...(academic ? academicHead : govHead).map((x) => make("th", x)),
    );
    sector.setAttribute("aria-label", academic ? "学校" : "网站类别");
    sector.replaceChildren(new Option(academic ? "全部学校" : "全部类别", ""));
    const categories = [
      ...new Set(rows.map((r) => (academic ? r.name : r.sector))),
    ].sort((a, b) => a.localeCompare(b, "zh-CN"));
    for (const label of categories) sector.add(new Option(label, label));
    year.replaceChildren(new Option(academic ? "全部报告期" : "全部年份", ""));
    for (const y of [...new Set(rows.map((r) => r.year))].sort((a, b) => b - a))
      year.add(new Option(y + (academic ? " 年结束" : " 年"), String(y)));
    reset();
  }
  async function load() {
    if (location.hash !== "#annual" || government || busy) return;
    busy = true;
    try {
      const res = await fetch("/api/annual");
      if (!res.ok) throw Error();
      const rows = await res.json();
      if (!Array.isArray(rows)) throw Error();
      government = withYearChange(rows);
      showFreshness();
    } catch {
      government = null;
    } finally {
      busy = false;
      if (!academic) populate();
    }
  }
  for (const [id, value] of [
    ["cn-government", false],
    ["cn-university", true],
  ]) {
    get(id).addEventListener("click", () => {
      if (academic === value) return;
      academic = value;
      populate(true);
      if (!academic) load();
    });
  }
  year.addEventListener("change", reset);
  sector.addEventListener("change", reset);
  search.addEventListener("input", reset);
  get("cn-more").addEventListener("click", () => {
    offset += size;
    render();
  });
  get("cn-back").addEventListener("click", () => {
    offset = Math.max(0, offset - size);
    render();
  });
  return load;
}
async function showFreshness() {
  const label = get("cn-refresh");
  try {
    const res = await fetch("/api/updates/status");
    if (!res.ok) throw Error();
    const { annual, scheduler } = await res.json();
    if (!annual.checked) {
      label.textContent = "等待首次自动检查";
      return;
    }
    const at = new Intl.DateTimeFormat("zh-CN", {
      timeZone: "Asia/Shanghai",
      dateStyle: "medium",
      timeStyle: "short",
    }).format(annual.checked);
    label.textContent = "最近检查 " + at + "（北京时间）";
    const details = [];
    if (scheduler?.mode)
      details.push(
        scheduler.mode === "native" ? "站内定时更新" : "外部触发更新",
      );
    if (Number.isInteger(annual.records))
      details.push("年报库 " + annual.records.toLocaleString("zh-CN") + " 条");
    details.push("自动收录 " + annual.added + " 条");
    if (annual.verified) details.push(annual.verified + " 份已比对原文");
    if (annual.failed)
      details.push(
        annual.failed +
          " 个链接待重试" +
          (annual.httpErrors
            ? "（含 " + annual.httpErrors + " 个 HTTP 错误）"
            : ""),
      );
    if (annual.review)
      details.push(
        annual.review +
          " 个任务待核实" +
          (annual.conflicts ? "（含 " + annual.conflicts + " 个冲突）" : ""),
      );
    get("cn-maintenance").textContent = details.join(" · ");
  } catch {
    label.textContent = "暂时无法读取自动检查时间";
  }
}
