import { actionCounter } from "../quiz/metrics.js";
import { results } from "./page.js";
import { csv, options, query } from "./score.js";

export function setup(doc, win) {
  const get = (id) => doc.getElementById(id);
  const en = doc.documentElement.lang === "en";
  const count = actionCounter(win, en);
  // Only the fixed action name is sent. Neither the selected filters nor
  // the clicked website is included. The results table is re-rendered.
  get("methods").addEventListener("click", (event) => {
    if (event.target.closest("button[data-method]")) count(event, "compare");
  });
  get("choices").addEventListener("change", (event) => count(event, "compare"));
  get("scores").addEventListener("click", (event) => {
    if (event.target.closest("a.host")) count(event, "evidence");
  });
  let selection = options(win.location.search);
  const buttons = [...get("methods").querySelectorAll("button")];
  const other = en ? "/benchmark" : "/en/benchmark";
  function draw(changed = false) {
    const search = query(selection);
    get("scores").innerHTML = results(en, selection);
    get("other-language").href = other + search;
    get("message").textContent = "";
    for (const button of buttons)
      button.setAttribute(
        "aria-pressed",
        String(button.dataset.method === selection.method),
      );
    get("filing").checked = selection.filing;
    get("paired").checked = selection.paired;
    for (const opt of get("limit").querySelectorAll("option"))
      opt.selected = Number(opt.value) === selection.tenths;
    if (changed)
      win.history.replaceState(null, "", win.location.pathname + search);
  }
  for (const button of buttons)
    button.addEventListener("click", () => {
      selection.method = button.dataset.method;
      draw(true);
    });
  get("paired").addEventListener("change", () => {
    selection.paired = get("paired").checked;
    draw(true);
  });
  get("filing").addEventListener("change", () => {
    selection.filing = get("filing").checked;
    draw(true);
  });
  get("limit").addEventListener("change", () => {
    selection.tenths = Number(get("limit").value);
    draw(true);
  });
  get("download").addEventListener("click", () => {
    const link = doc.createElement("a");
    const data = new Blob([csv(selection)], { type: "text/csv;charset=utf-8" });
    link.href = win.URL.createObjectURL(data);
    link.download = `traffic-watch-2026-11-${selection.method}.csv`;
    doc.body.append(link);
    link.click();
    link.remove();
    win.setTimeout(() => win.URL.revokeObjectURL(link.href), 1000);
  });
  get("share").addEventListener("click", async () => {
    const url = new URL(
      win.location.pathname + query(selection),
      win.location.origin,
    );
    url.searchParams.set("via", "friend");
    try {
      await win.navigator.clipboard.writeText(url.href);
      get("message").textContent = en ? "Link copied" : "已复制链接";
    } catch {
      get("message").textContent = url.href;
    }
  });
  draw();
  get("choices").hidden = false;
  get("actions").hidden = false;
}
if (typeof document !== "undefined") setup(document, window);
