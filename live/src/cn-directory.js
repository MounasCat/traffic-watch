import { reportLink as lookupLink } from "./dashboard-links.js";
import { publisherName, reportTerm, reportedValue } from "./report-copy.js";
import { english, ui, locale } from "./locale.js";
import { campuses, campusValue, campusLink, campusBranches } from "./campus.js";
import { setDigits } from "./showcase/digits.js";
import { withYearChange, signedPercent } from "./periods.js";
import { download } from "./export.js";
const get = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat(locale);
function make(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}
function source(url) {
  const a = make("a", ui("年报原文"));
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
        reportTerm(row.name) +
          " · " +
          reportTerm(row.period) +
          ui("，") +
          reportTerm(row.scope) +
          ui("，") +
          reportTerm(row.metric) +
          (english ? " " : "") +
          reportedValue(row.value) +
          ui("。不能单独归给主站。"),
      ),
      reportLink(row),
    );
  }
  if (branches.length) {
    related.append(
      make(
        "p",
        ui("该校年报另有分站数据。以下记录只覆盖各自分站，不能计入主站总量。"),
      ),
    );
    for (const [host, label] of branches) {
      const a = make("a", publisherName(label) + " ›");
      a.href = lookupLink(host);
      related.append(a);
    }
  }
  const series = get("campus-series");
  series.hidden = !rows.length;
  series.replaceChildren(
    ...rows.map((r) => {
      const row = make("div");
      row.append(
        make("span", reportTerm(r.period)),
        make("strong", reportedValue(campusValue(r))),
        reportLink(r),
      );
      return row;
    }),
  );
}

function reportLink(r) {
  const a = source(campusLink(r));
  if (r.page) a.textContent = ui("原文第 ") + r.page + ui(" 页");
  return a;
}
export function selectRecords(data, year, query, sector = "") {
  const term = query.trim().toLowerCase();
  return data
    .filter(
      (r) =>
        (!year || String(r.year) === year) &&
        (!sector || sector === (r.sector ?? r.name)) &&
        [
          r.name,
          r.host,
          r.site,
          r.scope,
          r.sector,
          ...(english ? [r.name, r.scope, r.sector].map(reportTerm) : []),
        ]
          .join(" ")
          .toLowerCase()
          .includes(term),
    )
    .sort((a, b) => b.year - a.year || (b.pv ?? 0) - (a.pv ?? 0));
}

const academicHead = [
  ui("学校"),
  ui("统计范围"),
  ui("报告期"),
  ui("指标"),
  ui("披露值"),
  ui("来源"),
];
const govHead = [
  ui("政务网站"),
  ui("年份"),
  ui("年度 PV"),
  ui("PV 同比"),
  ui("独立用户访问总量"),
  ui("信息发布量"),
  ui("来源"),
];
const governmentExport = [
  ui("政务网站"),
  ui("域名"),
  ui("网站类别"),
  ui("网站标识码"),
  ui("年份"),
  ui("年度 PV"),
  ui("上年 PV"),
  ui("PV 同比 (%)"),
  ui("独立用户访问总量"),
  ui("信息发布量"),
  ui("年报来源"),
];
export function exportAnnual(rows, academic) {
  return academic
    ? [
        [...academicHead, ui("域名"), ui("PDF 页码"), ui("原文摘录"), "SHA256"],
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
    a = make("a", academic ? reportTerm(r.name) : r.name),
    foot = make("td");
  a.href = lookupLink(r.host);
  head.append(
    a,
    make("small", academic ? r.host : reportTerm(r.sector) + " · " + r.host),
  );
  foot.append(academic ? reportLink(r) : source(r.url));
  const fields = academic
    ? [
        reportTerm(r.scope),
        reportTerm(r.period),
        reportTerm(r.metric),
        reportedValue(campusValue(r)),
      ]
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
          ? ui("正在加载年报…")
          : ui("政务年报加载失败，请刷新重试。")
        : rows.length
          ? (english ? "" : ui("第 ")) +
            (offset + 1) +
            "–" +
            Math.min(offset + size, rows.length) +
            ui(" 条，共 ") +
            rows.length +
            ui(" 条")
          : ui("没有匹配记录，请更换筛选条件。"),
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
        ui(" 条披露 · ") +
        new Set(rows.map((r) => r.name)).size +
        ui(" 所高校 · 按原单位展示")
      : government
        ? fmt.format(rows.length) +
          ui(" 条年报 · ") +
          new Set(rows.map((r) => r.site)).size +
          ui(" 个网站 · ") +
          new Set(rows.map((r) => r.site.slice(0, 2))).size +
          ui(" 个省级地区")
        : "";
    if (clear) search.value = "";
    search.placeholder = academic
      ? ui("搜索学校、部门或域名")
      : ui("搜索网站名称、域名或标识码");
    search.setAttribute("aria-label", search.placeholder);
    get("cn-header").replaceChildren(
      ...(academic ? academicHead : govHead).map((x) => make("th", x)),
    );
    sector.setAttribute("aria-label", academic ? ui("学校") : ui("网站类别"));
    sector.replaceChildren(
      new Option(academic ? ui("全部学校") : ui("全部类别"), ""),
    );
    const categories = [
      ...new Set(rows.map((r) => (academic ? r.name : r.sector))),
    ].sort((a, b) => reportTerm(a).localeCompare(reportTerm(b), locale));
    for (const label of categories)
      sector.add(new Option(reportTerm(label), label));
    year.replaceChildren(
      new Option(academic ? ui("全部报告期") : ui("全部年份"), ""),
    );
    for (const y of [...new Set(rows.map((r) => r.year))].sort((a, b) => b - a))
      year.add(
        new Option(y + (academic ? ui(" 年结束") : ui(" 年")), String(y)),
      );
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
      label.textContent = ui("等待首次自动检查");
      return;
    }
    const at = new Intl.DateTimeFormat(locale, {
      timeZone: "Asia/Shanghai",
      dateStyle: "medium",
      timeStyle: "short",
    }).format(annual.checked);
    label.textContent = ui("最近检查 ") + at + ui("（北京时间）");
    const details = [];
    if (scheduler?.mode)
      details.push(
        scheduler.mode === "native" ? ui("站内定时更新") : ui("外部触发更新"),
      );
    if (Number.isInteger(annual.records))
      details.push(
        ui("年报库 ") + annual.records.toLocaleString(locale) + ui(" 条"),
      );
    details.push(ui("自动收录 ") + annual.added + ui(" 条"));
    if (annual.verified) details.push(annual.verified + ui(" 份已比对原文"));
    if (annual.failed)
      details.push(
        annual.failed +
          ui(" 个链接待重试") +
          (annual.httpErrors
            ? ui("（含 ") + annual.httpErrors + ui(" 个 HTTP 错误）")
            : ""),
      );
    if (annual.review)
      details.push(
        annual.review +
          ui(" 个任务待核实") +
          (annual.conflicts
            ? ui("（含 ") + annual.conflicts + ui(" 个冲突）")
            : ""),
      );
    get("cn-maintenance").textContent = details.join(" · ");
  } catch {
    label.textContent = ui("暂时无法读取自动检查时间");
  }
}
