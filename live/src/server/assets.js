import { crawlerAsset, metadata } from "./discovery.js";
import { trafficResponse } from "./reports.js";
import { wikiMonth } from "../wiki-month.js";
import panel from "../data/wiki-month.json" with { type: "json" };
import portable from "../../dist/web/portable.html";
import blind from "../../dist/web/blind.html";
import enBlind from "../../dist/web/blind.en.html";
import blindCss from "../../dist/web/blind.style.txt";
import blindJs from "../../dist/web/blind.script.txt";
import blindMetrics from "../../dist/web/blind-metrics.bundle.txt";
import { stabilityPage } from "../stability/page.js";
import stabilityCss from "../stability/stability.css";
import stabilityJs from "../../dist/web/stability.bundle.txt";
import stabilityCover from "../stability.jpg";
import englishStabilityCover from "../stability-en.jpg";
import { benchmarkPage } from "../benchmark/page.js";
import benchmarkCss from "../benchmark.css";
import benchmarkJs from "../../dist/web/benchmark.bundle.txt";
import { quizPage } from "../quiz/page.js";
import quizCss from "../quiz.css";
import quizJs from "../../dist/web/quiz.bundle.txt";
import { labPage } from "../lab/page.js";
import labCss from "../lab.css";
import labJs from "../../dist/web/lab.bundle.txt";
import dashboard from "../dashboard.html";
import dashboardCss from "../dashboard.css";
import dashboardJs from "../../dist/web/dashboard.bundle.txt";
import cardStyles from "../share-card.css";
import challenge from "../challenge.html";
import challengeCss from "../challenge.css";
import challengeJs from "../../dist/web/challenge.bundle.txt";
import language from "../../dist/web/language.bundle.txt";
import englishGuide from "../guide.en.html";
import englishCheck from "../challenge.en.html";
import english from "../english.html";
import englishJs from "../../dist/web/english.bundle.txt";
import guide from "../guide.html";
import learn from "../learn.css";
import logo from "../brand.svg";
import blindCover from "../blind.jpg";
import englishBlindCover from "../blind-en.jpg";
import englishCover from "../social-en.jpg";
import quizCover from "../quiz.jpg";
import englishQuizCover from "../quiz-en.jpg";
import cover from "../social.jpg";
import { response } from "./http.js";
import { isEnglishPath, lookupHost } from "../dashboard-path.js";
import feedback from "../showcase/feedback.css";
import motion from "../showcase/motion.css";
import showroom from "../showcase/experience.css";
import html from "../../dist/web/traffic.html";
import englishDashboard from "../../dist/web/traffic.en.html";
import commonCss from "../style.css";
import css from "../traffic.css";
import historyStyles from "../history.css";
import reach from "../reach.css";
import horizons from "../horizons.css";
import precision from "../precision.css";
import domestic from "../domestic.css";
import sectors from "../sector-study.css";
import signals from "../signal-study.css";
import theme from "../theme-init.js.txt";
import client from "../../dist/web/traffic.bundle.txt";
import tracker from "../tracker.js.txt";

const styles = [
  css,
  showroom,
  motion,
  feedback,
  cardStyles,
  signals,
  sectors,
  domestic,
  precision,
  reach,
  horizons,
  historyStyles,
].join("\n");
// The initial comparison contains two frozen reports from the same panel
// as the API. No browser lookup or provider call is needed to open the page.
const sample = ["fr.wikipedia.org", "de.wikipedia.org"].flatMap((host) => {
  const url = new URL("https://" + host);
  const report = wikiMonth(url, Date.parse(panel.end) + 86_400_000);
  if (!report) return [];
  const result = {
    targetUrl: url.href,
    reports: [report],
    sources: [{ source: report.source, status: "ready" }],
  };
  return [{ url: url.href, data: trafficResponse(result, "traffic") }];
});
const dashboardPage = dashboard.replace("{{DashboardExample}}", () =>
  JSON.stringify(sample).replaceAll("<", "\\u003c"),
);
const documents = new Map([
  ["/", html],
  ["/blind", blind],
  ["/en/blind", enBlind],
  ["/stability", stabilityPage(false)],
  ["/en/stability", stabilityPage(true)],
  ["/benchmark", benchmarkPage(false)],
  ["/en/benchmark", benchmarkPage(true)],
  ["/quiz", quizPage(false)],
  ["/en/quiz", quizPage(true)],
  ["/lab", labPage("zh-CN")],
  ["/en/lab", labPage("en")],
  ["/en", englishDashboard],
  ["/en/dashboard", englishDashboard],
  ["/en/check", english],
  ["/en/compare", dashboardPage],
  ["/en/guide", englishGuide],
  ["/en/challenge", englishCheck],
  ["/challenge", challenge],
  ["/guide", guide],
]);
const assets = new Map([
  ["/blind.js", [blindJs, "text/javascript"]],
  ["/blind.css", [blindCss, "text/css"]],
  ["/blind-metrics.js", [blindMetrics, "text/javascript"]],
  ["/stability.js", [stabilityJs, "text/javascript"]],
  ["/stability.css", [stabilityCss, "text/css"]],
  ["/benchmark.js", [benchmarkJs, "text/javascript"]],
  ["/benchmark.css", [benchmarkCss, "text/css"]],
  ["/quiz.js", [quizJs, "text/javascript"]],
  ["/quiz.css", [quizCss, "text/css"]],
  ["/lab.js", [labJs, "text/javascript"]],
  ["/lab.css", [labCss, "text/css"]],
  ["/challenge.js", [challengeJs, "text/javascript"]],
  ["/challenge.css", [challengeCss, "text/css"]],
  ["/language.js", [language, "text/javascript"]],
  ["/english.js", [englishJs, "text/javascript"]],
  ["/dashboard.js", [dashboardJs, "text/javascript"]],
  ["/dashboard.css", [dashboardCss, "text/css"]],
  ["/learn.css", [learn, "text/css"]],
  ["/brand.svg", [logo, "image/svg+xml"]],
  ["/style.css", [commonCss, "text/css"]],
  ["/traffic.css", [styles, "text/css"]],
  ["/theme.js", [theme, "text/javascript"]],
  ["/traffic.js", [client, "text/javascript"]],
  ["/tracker.js", [tracker, "text/javascript"]],
]);

export function servePage(url, method) {
  const page = lookupHost(url.pathname)
    ? isEnglishPath(url.pathname)
      ? englishDashboard
      : html
    : documents.get(url.pathname);
  if (!page) return null;
  const body =
    method === "HEAD"
      ? null
      : page.replace("<!-- metadata -->", () => metadata(url));
  const reply = response(body, "text/html; charset=utf-8");
  if (
    url.pathname.endsWith("/lab") ||
    url.pathname.endsWith("/blind") ||
    url.pathname.endsWith("/stability")
  ) {
    // These forms are local. A native submission must never transmit data
    // even if JavaScript fails to load or a field later gains a name.
    reply.headers.set(
      "Content-Security-Policy",
      "default-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'self'; form-action 'none'",
    );
  }
  return reply;
}

const covers = new Map([
  ["/social.jpg", cover],
  ["/social-en.jpg", englishCover],
  ["/blind.jpg", blindCover],
  ["/blind-en.jpg", englishBlindCover],
  ["/stability.jpg", stabilityCover],
  ["/stability-en.jpg", englishStabilityCover],
  ["/quiz.jpg", quizCover],
  ["/quiz-en.jpg", englishQuizCover],
]);

export function serveAsset(url, method) {
  const path = url.pathname;
  if (path === "/favicon.ico") return new Response(null, { status: 204 });
  // The original hosted URL remains a compatibility alias. Release archives
  // retain the exact V40 file, independent of this maintained download.
  if (
    path === "/traffic-watch-check-v40.html" ||
    path === "/traffic-watch-check-url.html"
  ) {
    const file = response(
      method === "HEAD" ? null : portable,
      "text/html; charset=utf-8",
    );
    file.headers.set(
      "Content-Disposition",
      `attachment; filename="${path.slice(1)}"`,
    );
    file.headers.set("X-Robots-Tag", "noindex");
    return file;
  }
  const card = covers.get(path);
  if (card) {
    const res = response(method === "HEAD" ? null : card, "image/jpeg");
    res.headers.set("Cache-Control", "public, max-age=86400");
    return res;
  }
  const asset = assets.get(path) ?? crawlerAsset(url);
  if (!asset) return null;
  const [content, type] = asset;
  return response(method === "HEAD" ? null : content, type + "; charset=utf-8");
}
