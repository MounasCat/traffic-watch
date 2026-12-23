// Limit localization to known vocabulary in Traffic Watch. Keep the exact text
// from each publisher available alongside the English explanation.
const sources = new Map(
  Object.entries({
    站点授权统计: "Site analytics",
    "本看板 · 服务端页面请求": "Traffic Watch server requests",
    "站点授权 · 页面浏览事件": "Verified site analytics",
    "Wikimedia · 30 天快照": "Wikimedia archive",
    "美国 DAP": "US Digital Analytics Program",
    跨域估算实验: "US government visit study",
    "ACPM · 月度认证": "ACPM audited traffic",
    中国政府网站年报: "Chinese government annual reports",
    高校信息公开年报: "University disclosures",
    政务门户模型: "Government portal model",
    "网站自述 · 口径待核对": "Conflicting site disclosures",
    "TOPlist · 关联计数器": "TOPlist counter",
    百度统计: "Baidu Analytics",
    "Wikipedia 外链索引": "Wikipedia link index",
    "注册局 RDAP": "Domain registry (RDAP)",
    "CrUX 月度榜单": "Chrome UX Report rankings",
  }),
);

export function sourceName(source) {
  if (sources.has(source)) return sources.get(source);
  if (source.endsWith(" · Umami 公开统计")) return "Umami public counter";
  if (source.endsWith(" · 社区公开统计")) return "Public forum statistics";
  if (source.endsWith(" · 学校年报")) return "University report";
  if (source.endsWith(" · 网站自述")) return "Site disclosure";
  if (source.includes(" · SEC 文件 · ")) return "SEC filing";
  return source;
}

const labels = new Map(
  Object.entries({
    pageviews: "Pageviews",
    "annual-pv": "Annual pageviews",
    "audited-month": "Monthly traffic",
    "campus-annual": "University figures",
    disclosure: "Published figures",
    "forum-counts": "Forum activity",
    visits: "Visits",
    "visit-study": "Visits experiment",
    "question-views": "Question activity",
    "public-counter": "Public counter",
    "estimated-visits": "Estimated visits",
    "annual-estimate": "Annual estimate",
    "counter-days": "Daily counter",
    downloads: "Package downloads",
    model: "Model activity",
    repository: "Repository activity",
    rank: "Domain rank",
    popularity: "Domain popularity",
    "origin-rank": "Origin rank",
    backlinks: "Backlinks",
    experience: "Page experience",
    references: "Referring articles",
    archive: "Archived pages",
    registration: "Domain registration",
    "30 天访问次数": "Visits in 30 days",
    "30 天浏览量": "Pageviews in 30 days",
    模型估算: "Estimated visits",
    实测访问次数: "Observed visits",
    区间下限: "Lower bound",
    区间上限: "Upper bound",
    参考下限: "Lower bound",
    参考上限: "Upper bound",
    "30 天实测": "Observed in 30 days",
    期初预测: "Forecast at start",
    访问次数: "Visits",
    平均浏览深度: "Pages per visit",
    统计范围: "Coverage",
    估算浏览量: "Estimated pageviews",
    独立用户访问总量: "Reported visitors",
    信息发布量: "Items published",
    "30 天活跃用户": "Active accounts in 30 days",
    公开新主题样本: "Public topics sampled",
    样本累计浏览: "Total views of sampled topics",
    累计公开计数: "Cumulative count",
    问题累计浏览: "Question views",
    回答: "Answers",
    得分: "Score",
    Star: "Stars",
    Fork: "Forks",
    订阅: "Subscribers",
    关注: "Followers",
    开放议题: "Open issues",
    近月模型下载: "Recent model downloads",
    点赞: "Likes",
    最新完整日访客: "Visitors on last full day",
    全球排名: "Global rank",
    全球排名分组: "Global rank band",
    统计月份: "Reporting month",
    "最大内容绘制 P75": "Largest Contentful Paint (p75)",
    "交互响应 P75": "Interaction to Next Paint (p75)",
    "布局偏移 P75": "Cumulative Layout Shift (p75)",
    移动端性能: "Mobile performance",
    全球外链排名: "Global backlink rank",
    同顶级域名排名: "Rank within top-level domain",
    引用子网: "Referring subnets",
    "引用 IP": "Referring IPs",
    近期可见快照: "Recent snapshot",
    早期可见快照: "Earlier snapshot",
    中文条目样本: "Chinese articles sampled",
    英文条目样本: "English articles sampled",
    注册日期: "Registered",
    登记更新: "Registration updated",
    登记到期: "Registration expires",
    访问量: "Reported traffic",
    累计访问量: "Cumulative traffic",
    总访问量: "Total reported traffic",
    全年访问量: "Annual traffic",
    网站年访问量: "Annual website traffic",
    学年访问量: "Academic year traffic",
    截至报告时访问量: "Traffic at report date",
    日均访问量: "Average daily traffic",
    网站浏览总次数: "Total website views",
    主页浏览量: "Homepage views",
    栏目访问量: "Section traffic",
    点击量: "Clicks",
    首页信息浏览量: "Homepage item views",
    文章访问次数: "Article traffic",
    日均页面浏览量: "Average daily pageviews",
    单日页面浏览量: "One day of pageviews",
    单日访问量: "One day of traffic",
    日均浏览量: "Average daily views",
    "每日 PV": "Daily pageviews",
    日均独立访客: "Average daily visitors",
    日均页面访问量: "Average daily page traffic",
    "日均 PV": "Average daily pageviews",
    "日均 UV": "Average daily visitors",
    "月度 PV": "Monthly pageviews",
    "网页应用月度 PV": "Monthly web app PV",
    "按主机统计的 GA4 浏览量": "GA4 views by hostname",
    "Statcounter 项目月度 PV": "Statcounter project monthly PV",
    "Cloudflare 浏览器月度 PV（约）": "Approximate monthly browser pageviews",
    "方拓工作室月度 PV": "Fangtuo monthly PV",
    "Plausible 月度 PV": "Plausible monthly PV",
    "百度统计月度 PV": "Baidu Tongji monthly PV",
    "Cloudflare 区域月度 PV": "Cloudflare zone monthly PV",
    "站主披露月度 PV": "Monthly PV reported by the site owner",
    "门户月度 PV": "Monthly portal PV",
    "月度 UV": "Monthly visitors",
  }),
);

export const labelFor = (name) => labels.get(name) ?? name;

const units = new Map(
  Object.entries({
    次: "",
    个: "",
    条: "",
    篇: "",
    账号: "",
    人: "",
    名: "",
    "篇（有后续记录）": "(sample only)",
    "页 / 次": "",
    未注明统计期: "(period unspecified)",
  }),
);
const monthFormat = new Intl.DateTimeFormat("en-US", {
  year: "numeric",
  month: "short",
  timeZone: "UTC",
});
const dayFormat = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeZone: "UTC",
});
const hourFormat = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "UTC",
});
export const formatNumber = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 3,
}).format;
export const formatValue = (value) =>
  value == null
    ? "—"
    : typeof value === "number"
      ? formatNumber(value)
      : String(value);
export const formatTimezone = (timezone) =>
  timezone === "北京时间" ? "Asia/Shanghai" : timezone;

export function dateLabel(cadence, time) {
  if (cadence === "hour")
    return dayFormat.format(time) + " · " + hourFormat.format(time) + " UTC";
  if (cadence === "rolling")
    return dayFormat.formatRange(time - 29 * 86400000, time);
  if (cadence === "year") return String(new Date(time).getUTCFullYear());
  if (cadence === "month") return monthFormat.format(time);
  return dayFormat.format(time);
}

// Only these scopes appear in the reviewed annual reports and disclosures.
// A new scope stays verbatim, even when the metric itself is recognizable.
const scopeNames = new Map(
  Object.entries({
    人力资源处: "Human Resources",
    官方网站: "Official website",
    中文主站: "Chinese main website",
    中英文主页合计: "Chinese and English homepages combined",
    英俄文网站合计: "English and Russian websites combined",
    信息公开网: "Information disclosure site",
    财务处: "Finance Office",
    官网主页: "Official homepage",
    "信息公开网 · 仅学校基本信息栏目": "Basic information section only",
    学校主页与常青藤新闻网合计: "University homepage and Ivy News combined",
    "学校门户、学院与部门等网站新闻公告合计":
      "News and notices across the university and department sites",
    中文主页: "Chinese homepage",
    校园网主页: "Campus network homepage",
    教务处主页: "Academic Affairs homepage",
    教务处: "Academic Affairs",
    本科招生网: "Undergraduate admissions site",
    本科招生办: "Undergraduate Admissions",
    "保卫处 · 仅安全信息文章": "Campus safety articles only",
    招生办公室: "Admissions Office",
    "PC 端 · 网站简介": "Desktop · site description",
    "PC 端 · 广告页": "Desktop · advertising page",
    网站: "Website",
    "网站 · 广告页": "Website · advertising page",
    "网站 · 艾瑞监测": "Website · iResearch",
    "视频分站 · 网页，非视频播放量": "Video site · web pages only",
    移动网站: "Mobile website",
    "PC 端 · 艾瑞监测": "Desktop · iResearch",
    "ifeng.com 网站": "ifeng.com",
    凤凰视频: "Phoenix Video",
    "M18.com 电商网站全站": "M18.com · entire online store",
    "Sogua.com 全站 · 百万级约数":
      "Sogua.com · entire site, rounded to millions",
    备案个人站: "Registered personal site",
    "中文个人站（境内归属未核实）":
      "Chinese-language personal site · location unverified",
    高校学生社区独立站: "Independent student site",
    "中文个人站 · 境内归属未核实":
      "Chinese-language personal site · location unverified",
    "英文个人站 · 境内归属未核实":
      "English-language personal site · location unverified",
    "中文个人站 · 首页展示备案号":
      "Chinese-language personal site · registration number on homepage",
    "中文内容站 · 境内归属未核实":
      "Chinese-language content site · location unverified",
    "中文工具站 · 境内归属未核实":
      "Chinese-language tools site · location unverified",
    "商业产品网站（不含应用） · 境内归属未核实":
      "Product website only · location unverified",
    "校园手册独立项目 · 源码绑定":
      "Independent campus guide · verified through source code",
    "Vinci 机器人队分站": "Vinci robotics team subsite",
  }),
);

export function scopeText(scope) {
  const academic = scope.match(/^(\d{4}–\d{4}) 学年$/);
  if (academic) return academic[1] + " academic year";
  const year = scope.match(/^(\d{4}–\d{4}) 年度$/);
  if (year) return year[1] + " reporting year";
  const reported = scope.match(/^(\d{4}) 年（报告所列）$/);
  if (reported) return reported[1] + " as reported";
  const end = scope.match(/^截至 (\d{4}-\d{2}-\d{2})$/);
  if (end) return "as of " + end[1];
  const month = scope.match(/^(\d{4}) 年 ([1-9]|1[012]) 月$/);
  if (month)
    return monthFormat.format(
      Date.UTC(Number(month[1]), Number(month[2]) - 1, 1),
    );
  return scopeNames.get(scope) ?? scope;
}

// Text-only presentation of familiar published quantities. Preserve qualifiers
// such as "about" and "over". These figures never enter the numeric chart.
export function disclosureValue(value) {
  if (typeof value !== "string") return value;
  if (value === "超百万") return "Over 1 million";
  const match = value.match(
    /^(近|约|超过|突破)?(\d+(?:\.\d+)?|\d{1,3}(?:,\d{3})+)(余万|多万|万余|万以上|万|亿)?(人次|页次|次)?$/,
  );
  if (!match || !(match[1] || match[3] || match[4])) return value;
  const [, prefix, quantity, magnitude, suffix] = match;
  const multiplier = !magnitude ? 1 : magnitude === "亿" ? 1e8 : 1e4;
  const count = Number(quantity.replaceAll(",", "")) * multiplier;
  if (
    !Number.isSafeInteger(Math.round(count)) ||
    Math.abs(Math.round(count) - count) > 1e-5
  )
    return value;
  const qualifier =
    prefix === "近"
      ? "Nearly "
      : prefix === "约"
        ? "About "
        : magnitude === "万以上"
          ? "At least "
          : prefix || /余|多/.test(magnitude)
            ? "Over "
            : "";
  const unit =
    suffix === "人次"
      ? " person-visits"
      : suffix === "页次"
        ? " pageviews"
        : "";
  return qualifier + formatNumber(Math.round(count)) + unit;
}

export function factParts({ label, value, unit = "" }, metric) {
  let name = labelFor(label);
  const period = label.match(/^(\d{4}) 年(?: ([1-9]|1[012]) 月)?浏览量$/);
  if (period) {
    const [, year, month] = period;
    name =
      (month
        ? monthFormat.format(Date.UTC(Number(year), Number(month) - 1, 1))
        : year) + " pageviews";
  } else if (/^\d{4}-\d\d-\d\d · 浏览量$/.test(label)) {
    name = label.slice(0, 10) + " pageviews";
  } else if (label.includes(" · ")) {
    const parts = label.split(" · ");
    const kind = parts.pop();
    if (labels.has(kind))
      name = labelFor(kind) + " · " + scopeText(parts.join(" · "));
  }
  if (label === "全球排名分组" && /^前 [0-9,]+$/.test(value))
    value = "Top " + value.slice(2);
  if (metric === "disclosure" || metric === "campus-annual") {
    value = disclosureValue(value);
    if (label === "统计范围" && typeof value === "string") {
      const [publisher, ...scope] = value.split(" · ");
      if (scope.length)
        value = publisher + " · " + scopeText(scope.join(" · "));
    }
  }
  const suffix = units.get(unit) ?? scopeText(unit);
  return { label: name, value, unit: suffix };
}

export function factText(entry, metric) {
  const { label, value, unit } = factParts(entry, metric);
  return [
    label,
    formatValue(value) + (unit && value != null ? " " + unit : ""),
  ];
}

export const statusNames = new Map(
  Object.entries({
    ready: "Available",
    partial: "Some sources unavailable",
    empty: "No matching reports",
    unavailable: "Temporarily unavailable",
    disabled: "Not configured",
    missing: "No matching record",
    waiting: "Waiting for first event",
    unconnected: "No verified connection",
    "out-of-coverage": "Outside coverage",
  }),
);

const descriptions = new Map(
  Object.entries({
    "ACPM · 月度认证":
      "Audited website total for a single domain. Apps are excluded.",
    "美国 DAP":
      "Only participating pages on the named host are included. Neighboring 30-day windows can overlap.",
    跨域估算实验:
      "Historical test with same-period pageviews as an input. A visit can include many pageviews.",
    中国政府网站年报:
      "Annual website totals. Visitor counts use daily deduplication. Coverage may vary by year.",
    高校信息公开年报:
      "The institution defines its reporting period and coverage. Person-visits may count one visitor multiple times.",
    政务门户模型:
      "A model estimate for the full year. Use the reported bounds when judging uncertainty.",
    "Wikimedia · 30 天快照":
      "Frozen 30-day archive of user pageviews. Forecasts are listed separately from the observed total.",
    "Wikimedia Pageviews":
      "User pageviews for a Wikimedia project or the named article.",
    "TOPlist · 关联计数器":
      "Daily counts use local Czech dates. A counter may cover part of one site or several websites.",
    域名流量排名: "Domain popularity only.",
    Tranco:
      "Lower numbers indicate higher popularity. A missing date gives no evidence of zero traffic.",
    "Similarweb API":
      "Estimated visits for the main domain in closed calendar months. Visits can include multiple pages.",
    "Majestic Million":
      "Ranked by independent linking subnets. Source data from Majestic under CC BY 3.0.",
    "CrUX 月度榜单":
      "A popularity band for this origin, based on eligible Chrome page loads.",
    "Wikipedia 外链索引":
      "Up to 50 HTTPS link records per language, deduplicated by article. Includes subdomains.",
    "注册局 RDAP": "Registry dates for the domain.",
    "Internet Archive":
      "Dates of accessible Wayback captures. Earlier pages may exist.",
    "本看板 · 服务端页面请求":
      "Server requests for this dashboard. Automated requests may be included.",
    "站点授权 · 页面浏览事件":
      "Browser events on a verified website. Blockers may suppress some events.",
    百度统计: "Site analytics shared by the site owner.",
    Matomo: "Public Matomo demo showing visits per day.",
    GoatCounter: "The counter owner defines the reporting window and coverage.",
    "PyPI Stats": "Package downloads excluding mirrors.",
    npm: "Package downloads reported by the npm registry.",
    "Stack Exchange": "Cumulative activity for this question.",
    "Hugging Face": "Downloads and likes on the model page.",
    "Simple Analytics":
      "Pageviews from a publicly shared dashboard. The owner controls coverage.",
    "Cloudflare Radar": "Domain popularity based on DNS activity.",
    "Chrome UX Report": "Real user experience over a 28-day period.",
    "PageSpeed Insights": "Lighthouse mobile lab measurement.",
  }),
);

function counterScope(note = "") {
  if (note?.includes("学生运营"))
    return " An independent student community runs this site.";
  if (note?.includes("面板登记的是根域"))
    return " The dashboard is registered to the apex. Only the named host is included.";
  if (note?.includes("登记裸域名"))
    return " The dashboard is registered to the apex. This count is filtered to the www host.";
  if (note?.includes("未能访问首页"))
    return " The homepage was unreachable. A published configuration and dashboard link identify this independent campus guide. It cannot represent university-wide traffic.";
  if (note?.includes("机器人队分站"))
    return " Only the robotics team subsite is covered. University-wide traffic is unknown.";
  if (note?.includes("不含应用内"))
    return " This product website count excludes in-app activity.";
  return "";
}

export function explanation(report) {
  if (descriptions.has(report.source)) return descriptions.get(report.source);
  if (report.metric === "forum-counts")
    return "Cumulative views cover the sampled public topics only. Active accounts cover a different period.";
  if (report.metric === "disclosure") {
    if (report.source === "Statcounter")
      return "Sum of daily Statcounter pageviews. A project can cover multiple hosts. The time zone is unknown and zeros may reflect tracking outages.";
    if (report.source === "Cloudflare Web Analytics")
      return "UTC page loads on instrumented pages. Sampling and cross-host tracking are possible. The publisher excludes groups without a country name. This is a personal site, unrelated to institution-wide counts.";
    if (report.source === "Fangtuo")
      return "The daily total agrees with the change in the publisher’s cumulative count between month starts in UTC+8. Only instrumented pages are counted, without a hostname filter.";
    if (report.source === "Plausible")
      return "Native Plausible pageviews in UTC+8, with no imported data or hostname filter.";
    if (report.source === "CUGER · Baidu Tongji")
      return "Daily counts agree with the 2023 monthly Baidu Tongji totals. The publisher did not specify the time zone or host filters.";
    if (report.source === "PGSTY · GA4")
      return "GA4 screenPageViews by hostname. The reporting time zone and daily figures are unavailable. PGSTY · CC BY 4.0. Selected complete months and regrouped by hostname.";
    if (report.source === "Nextfield · Cloudflare")
      return "UTC pageviews across the entire Cloudflare zone. Other hosts and bots may be included.";
    if (report.source === "Heo")
      return "The site owner publishes monthly totals. The time zone, daily coverage and exact host scope could not be verified.";
    if (report.source === "Playlist Out")
      return "UTC loads of the entire web application, without a hostname filter.";
    if (["GovHK", "MOI"].includes(report.source)) return report.note;
    if (report.source.endsWith(" · Umami 公开统计"))
      return (
        "Public counter in Beijing time. Tracking coverage, blockers and bots can affect the count." +
        counterScope(report.note)
      );
    if (!report.sourceUrl)
      return "The published figures conflict. Check the original disclosures before reusing them.";
    if (report.source.includes(" · SEC 文件 · "))
      return "Figures from a historical filing. Ownership and coverage may have changed since publication.";
    if (report.source.endsWith(" · 学校年报"))
      return "These figures apply only to the named page or section. Person-visits may count one visitor multiple times.";
    return "The publisher defines the units and scope. Check the original report before using historical figures.";
  }
  if (report.metric === "repository")
    return "Activity on this public repository. Website visits require separate analytics.";
  return null;
}
