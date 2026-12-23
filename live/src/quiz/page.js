// The only inputs to the markup are this fixed, audited dataset, a locale
// selected by the route and the in-memory round number. No URL is interpolated.
export const rounds = [
  {
    sites: [
      [
        "lilith.xtower.site",
        10,
        34787,
        "Game stats tool",
        "游戏成绩查询工具",
        "tool",
      ],
      ["geekswg.js.cool", 334, 6535, "Tech blog", "技术博客", "pen"],
    ],
    why: [
      "A tool can serve many repeat lookups on the same few pages. Sitemap size misses that demand.",
      "查询工具的一页可以被反复使用。站点地图看不出这种需求。",
    ],
  },
  {
    sites: [
      ["blog.storia.ren", 103, 389, "Personal blog", "个人博客", "pen"],
      ["leehenry.top", 92, 1908, "Personal blog", "个人博客", "pen"],
    ],
    why: [
      "Two blogs can have similar archives and very different readership. Links and recent updates offer more clues.",
      "文章数量相近的博客，读者规模也会相差很大。首页链接和更新日期能多提供一些线索。",
    ],
  },
  {
    sites: [
      [
        "kubeinfo.cn",
        143,
        505,
        "Cloud computing guides",
        "云原生技术指南",
        "book",
      ],
      [
        "survive-hfut.cc",
        143,
        3293,
        "Student handbook",
        "校园生活指南",
        "book",
      ],
    ],
    why: [
      "Even identical URL counts can hide a sixfold gap. The intended audience and season matter.",
      "网址数量一模一样，浏览量却差了六倍多。读者群体和访问季节也有影响。",
    ],
  },
];
export const shapes = {
  tool: '<path d="M13 26c1-6 5-8 11-8h16c6 0 10 2 11 8l5 18c1.5 7-6 10-10 5l-6-7H24l-6 7c-4 5-11.5 2-10-5Z"/><path d="M19 30h10m-5-5v10m17-2h.1m5-6h.1"/>',
  pen: '<path d="M13 40 42 11a5 5 0 0 1 7 0l4 4a5 5 0 0 1 0 7L24 51l-14 3 3-14Zm25-25 11 11M13 40l11 11m11 2h18"/>',
  book: '<path d="M32 51c-6-5-14-6-23-5V14c8-1 16 0 23 5 7-5 15-6 23-5v32c-9-1-17 0-23 5Zm0-32v32M16 24l8 2m16 0 8-2m-32 9 8 2m16 0 8-2"/>',
};
const tFor = (en) => (eng, zh) => (en ? eng : zh);
const link = (en) => (en ? "/en" : "/?lang=zh");

export function winner(index) {
  const [a, b] = rounds[index].sites;
  return a[2] > b[2] ? 0 : 1;
}
export function stage(en, index, choice, score) {
  const t = tFor(en);
  const { sites, why } = rounds[index];
  const shown = choice !== null;
  const answer = winner(index);
  const last = index === rounds.length - 1;
  const factor = (sites[answer][2] / sites[1 - answer][2]).toFixed(1);
  const name = t("Which site had more pageviews?", "哪个网站的月浏览量更高？");
  const caption = t("November 2026 · Full month", "2026 年 11 月 · 完整自然月");
  const subtitle = t(
    "Pick a site. The number is its sitemap URL count.",
    "选一个网站，卡片上的数字是站点地图中的网址数。",
  );
  const action = (i) =>
    shown
      ? i === answer
        ? t("More views", "浏览量更高")
        : t("Fewer views", "浏览量更低")
      : t("Choose", "选这个");
  const tile = ([host, urls, pv, eng, zh, art], i) => {
    const letter = i === 0 ? "A" : "B";
    const mark = shown ? (answer === i ? "best" : "other") : "";
    return `<button type="button" data-choice="${i}" class="pick ${mark}" ${shown ? "disabled" : ""}>
  <span class="art" aria-hidden="true"><svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">${shapes[art]}</svg></span>
  <span class="name">${t(eng, zh)}</span><span class="domain">${host}</span>
  <span class="big">${shown ? pv.toLocaleString("en-US") : urls} <small>${shown ? t("PV", "次 PV") : t("URLs", "个网址")}</small></span>
  <span class="choose">${action(i)} ${shown ? "" : letter}${shown && i === choice ? t(" · Your pick", " · 你的选择") : ""}</span>
 </button>`;
  };
  return `<div class="pace"><span>${t("Round", "第")} ${index + 1} / ${rounds.length} ${t("", "题")}</span><span>${caption}</span></div>
 <div class="progress" aria-hidden="true">${rounds.map((_, i) => `<i class="${i <= index ? "active" : ""}"></i>`).join("")}</div>
 <h1 tabindex="-1">${shown ? (choice === answer ? t("You got it!", "猜对了！") : t("A surprise result", "这次猜反了")) : name}</h1>
 <p class="lead">${shown ? t(`Site ${answer ? "B" : "A"} had ${factor}× as many pageviews.`, `${answer ? "B" : "A"} 站的月浏览量是另一站的 ${factor} 倍。`) : subtitle}</p>
 <div class="choices">${sites.map(tile).join("")}</div>
 ${
   shown
     ? `<div class="answer">
  <p>${t(...why)}</p>
  <div class="actions"><strong>${last ? t(`Final score  ${score} / ${rounds.length}`, `最终答对 ${score} / ${rounds.length} 题`) : t(`Score  ${score} / ${index + 1}`, `已答对 ${score} / ${index + 1} 题`)}</strong>
  <button type="button" class="primary" id="next">${last ? t("Play again", "再玩一次") : t("Next pair →", "下一题 →")}</button>
  </div>
  <p class="sources">${t("View the monthly records for", "核对公开月报")} ${sites.map(([host], i) => `<a href="${en ? "/en" : ""}/lookup/${host}" data-action="record" target="_blank" rel="noopener">${i ? "B" : "A"} · ${host}</a>`).join(" / ")}</p>
 </div>`
     : ""
 }`;
}

export function quizPage(en) {
  const t = tFor(en);
  const other = t("zh-CN", "en");
  return `<!doctype html>
 <html lang="${t("en", "zh-CN")}">
 <head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
 <meta name="theme-color" content="#f5f5f7">
 <!-- metadata -->
 <script src="/theme.js"></script>
 <link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/quiz.css">
 <script src="/language.js" defer></script><script src="/quiz.js" defer></script>
 </head>
 <body><header><a href="${link(en)}" data-action="dashboard"><img src="/brand.svg" width="32" height="32" alt="">${t("Traffic Watch", "流量观察")}</a>
 <a data-language="${other}" hreflang="${other}" lang="${other}" href="${t("/quiz", "/en/quiz")}">${t("中文", "English")}</a></header>
 <main>
 <section id="stage" aria-live="polite">${stage(en, 0, null, 0)}</section>
 <noscript>${t("Enable JavaScript to reveal the counts, or open the dashboard.", "启用 JavaScript 即可查看答案，也可以直接打开看板。")}</noscript>
 <div class="actions links"><a href="${link(en)}" data-action="dashboard">${t("Check a website →", "查查你的网站 →")}</a>
 <button type="button" id="invite">${t("Copy quiz link", "复制挑战链接")}</button></div>
 <p id="copied" role="status" dir="auto"></p>
 <footer>
 <p>${t("Each answer uses one site's public Umami counter, summed over all recorded paths in Shanghai time. PV counts repeat views. Blocking and incomplete tracking can affect totals.", "答案来自各站公开的 Umami 计数器，按北京时间汇总该主机所有已记录页面。PV 包括重复浏览，拦截和漏埋点会影响计数。")}</p>
 <p>${t("Your choices and score stay in this tab. We count arrivals and actions by day, language and link category without a visitor ID.", "选项和分数留在当前标签页。本站仅按日期、语言和链接类别汇总主动打开和互动次数，不为访客分配标识。")}
 <a href="${en ? "/en" : ""}/benchmark">${t("How accurate are estimates?", "估算能有多准？")}</a> ·\n <a href="https://github.com/MounasCat/traffic-watch/blob/main/docs/v34.md">${t("Method and sources", "方法与来源")}</a></p>
 </footer>
 </main></body></html>`;
}
