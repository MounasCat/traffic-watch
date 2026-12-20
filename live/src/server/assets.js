import { response } from "./http.js";
import { studyPage } from "../dap.js";
import feedback from "../showcase/feedback.css";
import { showcase } from "../showcase/page.js";
import motion from "../showcase/motion.css";
import showroom from "../showcase/experience.css";
import template from "../traffic.html";
import commonCss from "../style.css";
import css from "../traffic.css";
import reach from "../reach.css";
import horizons from "../horizons.css";
import precision from "../precision.css";
import domestic from "../domestic.css";
import sectors from "../sector-study.css";
import signals from "../signal-study.css";
import theme from "../theme-init.js.txt";
import client from "../../dist/web/traffic.bundle.txt";
import tracker from "../tracker.js.txt";

const html = studyPage(showcase(template));
const styles = [
  css,
  showroom,
  motion,
  feedback,
  signals,
  sectors,
  domestic,
  precision,
  reach,
  horizons,
].join("\n");
const assets = new Map([
  ["/style.css", [commonCss, "text/css"]],
  ["/traffic.css", [styles, "text/css"]],
  ["/theme.js", [theme, "text/javascript"]],
  ["/traffic.js", [client, "text/javascript"]],
  ["/tracker.js", [tracker, "text/javascript"]],
]);

export function servePage(method) {
  return response(method === "HEAD" ? null : html, "text/html; charset=utf-8");
}

export function serveAsset(path, method) {
  if (path === "/favicon.ico") return new Response(null, { status: 204 });
  const asset = assets.get(path);
  if (!asset) return null;
  const [content, type] = asset;
  return response(method === "HEAD" ? null : content, type + "; charset=utf-8");
}
