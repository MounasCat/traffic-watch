import { getDocumentProxy } from "unpdf";
import indexes from "./data/cn-indexes.json" with { type: "json" };
import { annualIndex, sectorFor } from "./cn-reports.js";

const base = annualIndex();
const key = (host) => host.replace(/^www\./, "");
const hosts = new Set(
  [...indexes, ...base.map((r) => r.url)].map((x) => new URL(x).hostname),
);
const departmentSourceHosts = new Set(
  base
    .filter((r) => r.sector !== "政府门户")
    .map((r) => new URL(r.url).hostname),
);
const archived = new Map(base.map((r) => [r.url, r.year]));
const excluded =
  /监管|局|委员会|中心|信用中国|数据开放|公共资源|政务服务平台|政务服务网|开发区|试验区|街道|管理区|示范区|高新区|工业园区/;

export function reportYear(now) {
  return new Date(now + 8 * 3600000).getUTCFullYear() - 1;
}

export function directories(now) {
  const year = reportYear(now);
  return [
    ...new Set(
      indexes
        .map((x) => x.replaceAll("2025", String(year)))
        .concat([
          "https://www.yn.gov.cn/zwgk/zfxxgk/wzndbb/",
          "https://www.nx.gov.cn/ztsj/zt/nbsy/",
          "https://www.gd.gov.cn/zwgk/zfwzgzbb/index.html",
        ]),
    ),
  ];
}

function clean(html) {
  return html
    .replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi, "")
    .replace(/<[^>]{0,2048}>/g, "")
    .replace(/&#(?:9745|x2611);/gi, "☑")
    .replace(/&(?:nbsp|ensp|emsp|#160);/gi, "")
    .replace(/\s/g, "");
}

export function decodeReport(bytes) {
  const header = new TextDecoder().decode(bytes.subarray(0, 4096));
  const legacy =
    /<meta\s[^>]{0,500}charset\s*=\s*["']?gb(?:2312|k|18030)\b/i.test(header);
  return new TextDecoder(legacy ? "gb18030" : "utf-8").decode(bytes);
}

const benxiArticle =
  /^https:\/\/www\.benxi\.gov\.cn\/zw\/zfwzjggz\/ndbb\/content_\d+$/;
export function discoverReports(html, url, depth, now) {
  const links = new Set();
  const year = reportYear(now);
  let covered = false;
  function include(target) {
    if (!archived.has(target)) links.add(target);
    else if (archived.get(target) === year) covered = true;
  }
  // Benxi embeds the report in a PDF widget on a numbered article page.
  const benxi = "https://www.benxi.gov.cn/zw/zfwzjggz/ndbb";
  if (depth === 1 && benxiArticle.test(url)) {
    for (const match of html.matchAll(
      /<img\s[^>]{0,1000}?\bdata-powerurl=["'](\/Upload\/main\/ContentManage\/Article\/File\/\d{4}\/\d{2}\/\d{2}\/report_tb_\d{10}(?:\(\d+\))*\.pdf)["']/gi,
    )) {
      const target = new URL(match[1], url).href;
      include(target);
      if (links.size === 90) break;
    }
    return { links: [...links], covered };
  }
  for (const match of html.matchAll(
    /<a\s[^>]{0,1000}?\bhref\s*=\s*["']([^"'<>]{1,500})["'][^>]{0,1000}>([\s\S]{0,500}?)<\/a>/gi,
  )) {
    const label = clean(match[2]);
    const dept =
      /局|委员会|厅|教育|财政|交通|文旅|公安|人社|医保|民政|税务|国资|商务|科技|司法|卫健|发展改革/.test(
        label,
      ) && departmentSourceHosts.has(new URL(url).hostname);
    if (
      /监管年度|监管年报|信息公开(?:工作)?年(?:度)?报/.test(label) ||
      (excluded.test(label) && !dept)
    )
      continue;
    const years = label.match(/20\d{2}(?=年)/g) ?? [];
    if (years.some((y) => +y !== year)) continue;
    let target;
    try {
      target = new URL(match[1].replaceAll("&amp;", "&"), url);
    } catch {
      continue;
    }
    target.hash = "";
    if (target.protocol === "http:") target.protocol = "https:";
    if (
      target.protocol !== "https:" ||
      !hosts.has(target.hostname) ||
      target.port ||
      target.username ||
      target.password ||
      target.search ||
      (target.hostname === "www.yn.gov.cn" &&
        !dept &&
        /\/(szbmwzgzbb|yns\d{4}ndzfwzjgbb)/i.test(target.pathname)) ||
      target.href === url ||
      target.href.length > 600
    )
      continue;
    const pdf = /\.pdf$/i.test(target.pathname);
    // Jinzhou places links to its entire annual archive alongside the PDFs.
    if (url.startsWith("https://www.jz.gov.cn/zwgk/zfwzndbb1/") && !pdf)
      continue;
    const title =
      /(?:网站|政府网).{0,14}(?:年报|年度|工作报表)|年度报表|门户网站工作/.test(
        label,
      );
    if (
      !(
        dept &&
        (pdf || /(?:wznb|ndbb|wzgzbb|ndgzbb)/i.test(target.pathname))
      ) &&
      !title &&
      !(pdf && (depth > 0 || /政府|[县区州市]$/.test(label))) &&
      !(/(?:ndbb|wzgzbb)/i.test(target.pathname) && /[县区州市]$/.test(label))
    )
      continue;
    const article =
      url === benxi &&
      depth === 0 &&
      benxiArticle.test(target.href) &&
      label.includes(year + "年度") &&
      label.includes("人民政府网站");
    // Some city directories link to another directory before the annual
    // article. Allow one same-host hop for a dated report, never another index.
    const finalReport =
      depth === 2 &&
      title &&
      years.includes(String(year)) &&
      target.hostname === new URL(url).hostname &&
      /\/(?:post_|t)?\d{5,}(?:_\d+)?\.s?html?$/i.test(target.pathname);
    if (
      !article &&
      !pdf &&
      ((depth >= 2 && !finalReport) || !/\/$|\.s?html?$/i.test(target.pathname))
    )
      continue;
    include(target.href);
    if (links.size === 90) break;
  }
  return { links: [...links], covered };
}

export function discover(html, url, depth, now) {
  return discoverReports(html, url, depth, now).links;
}

export async function firstPage(bytes) {
  const doc = await getDocumentProxy(bytes, {
    useWorkerFetch: false,
    disableFontFace: true,
    maxImageSize: 0,
    isEvalSupported: false,
  });
  try {
    const page = await doc.getPage(1);
    return (await page.getTextContent()).items
      .map((i) => (i.str ?? "") + (i.hasEOL ? "\n" : ""))
      .join("");
  } finally {
    await doc.destroy();
  }
}

export function parsePortal(text, url, now) {
  const separated = text
    .normalize("NFKC")
    .replace(
      /(网站标识码[ \t:]*(?:\d{10}))[ \t]*\r?\n(?=[ \t]*\d{11}\s*ICP\s*备案号)/g,
      "$1|",
    );
  const s = clean(separated);
  const parts = s.split("独立用户访问");
  if (parts.length !== 2) return null;
  const header = parts[0].slice(-710);
  const start = header.lastIndexOf("网站名称");
  if (start < 0 || header.length - start > 450) return null;
  const info = header.slice(start);
  // A year selector immediately before the disclosure navigation is not a report title.
  const prefix = header
    .slice(Math.max(0, start - 240), start)
    .replace(/(?:20\d{2}年){3,}(?=依申请信息公开)/g, "");
  const years = new Set(
    [...prefix.matchAll(/(20\d{2})年(?:度|(?=.{0,22}网站))/g)].map((m) =>
      Number(m[1]),
    ),
  );
  const year = reportYear(now);
  if (years.size !== 1 || !years.has(year)) return null;
  const kind = info.match(/网站类型(.+?)标识码/)?.[1] ?? "";
  const selected = Array.from(
    kind.matchAll(/[☑■√Rþ\uf052\uf0fe]□?(政府门户|部门|专项)网站/g),
    (m) => m[1],
  );
  const choices = selected.length
    ? selected
    : Array.from(kind.matchAll(/(政府门户|部门|专项)网站/g), (m) => m[1]);
  if (choices.length !== 1 || choices[0] === "专项") return null;
  const dept = choices[0] === "部门";
  const name = info.match(/网站名称:?(.{2,50}?)首页网址/)?.[1];
  const host = info
    .match(
      /首页网址:?(?:https?:\/\/)?([a-z0-9.-]+\.gov\.cn)(?=\/|主办单位)/i,
    )?.[1]
    .toLowerCase();
  const site = info.match(/网站标识码:?(\d{10})(?!\d)/)?.[1];
  if (
    !site ||
    !name ||
    (!dept && excluded.test(name)) ||
    !host ||
    !/^[a-z0-9-]+(?:\.[a-z0-9-]+)*\.gov\.cn$/.test(host)
  )
    return null;
  const known = base.filter(
    (r) => key(r.host) === key(host) || r.site === site,
  );
  if (dept !== (sectorFor(site) !== "政府门户")) return null;
  // New department IDs need review. Only trust reports from a source host
  // previously used for this exact department, with a standalone homepage.
  if (
    dept &&
    (!known.some((r) => new URL(r.url).hostname === new URL(url).hostname) ||
      !/首页网址:?(?:https?:\/\/)?[a-z0-9.-]+\.gov\.cn(?:\/(?:index\.(?:s?html?|jsp))?)?主办单位/i.test(
        info,
      ))
  )
    return null;
  if (known.some((r) => key(r.host) !== key(host) || r.site !== site))
    return null;
  if (!known.length && key(host) !== key(new URL(url).hostname)) return null;
  const totals = parts[1].slice(0, 170).replace(/\(单位:[次个条]\)|,/g, "");
  const numbers = totals.match(
    /^总量?(\d{1,12})量?网站总访问量?(\d{1,12})量?(?=信息发布|总数)/,
  );
  if (!numbers || +numbers[1] <= 0 || +numbers[1] > +numbers[2]) return null;
  const posts = totals
    .slice(numbers[0].length)
    .match(/^(?:信息发布)?总数(\d{1,8})(?:信息发布|概况)/)?.[1];
  return {
    year,
    site,
    name,
    host: known[0]?.host ?? host,
    uv: +numbers[1],
    pv: +numbers[2],
    posts: posts ? +posts : null,
    url,
  };
}

export async function savePortal(db, row) {
  const { year, site, name, host, uv, pv, posts, url } = row;
  const fixed = base.find((r) => r.site === site && r.year === year);
  if (fixed)
    return fixed.pv === pv && fixed.uv === uv ? "verified" : "conflict";
  const saved = await db
    .prepare(
      `INSERT OR IGNORE INTO cn_extra(site,year,host,name,url,pv,uv,posts)
    SELECT ?,?,?,?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM cn_extra
    WHERE (site=? AND host<>?) OR (host=? AND site<>?)) RETURNING site`,
    )
    .bind(site, year, host, name, url, pv, uv, posts, site, host, host, site)
    .first();
  if (saved) return "added";
  const old = await db
    .prepare("SELECT * FROM cn_extra WHERE site=? AND year=?")
    .bind(site, year)
    .first();
  return old?.pv === pv && old.uv === uv && old.host === host
    ? "verified"
    : "conflict";
}
