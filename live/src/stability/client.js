import { actionCounter, channel } from "../quiz/metrics.js";
import {
  bestPoint,
  csv,
  findSite,
  fragment,
  limit,
  months,
  presets,
  selection,
} from "./model.js";
import { modeNote } from "./page.js";
import { breakdown, detail, pv, words } from "./view.js";

export function setup(doc, win) {
  const one = (id) => doc.getElementById(id);
  const en = doc.documentElement.lang === "en";
  const t = words(en);
  const via = channel(win.location.search);
  const count = actionCounter(win, en);
  const slider = one("slider"),
    point = one("point"),
    select = one("sample");
  const buttons = Array.from(one("monthButtons").querySelectorAll("button"));
  const models = Array.from(one("choices").querySelectorAll("button"));
  let { site, mode } = selection(win.location.hash);
  let current,
    value,
    focus = months.length - 1;
  const changeMonth = (i) => {
    focus = i;
    for (const [index, b] of buttons.entries())
      b.setAttribute("aria-pressed", String(index === focus));
    one("focus").innerHTML = detail(en, current.rows[focus], focus);
  };

  function markInput(message) {
    one("notice").textContent = message;
    point.setAttribute("aria-invalid", String(Boolean(message)));
    one("download").disabled = Boolean(message);
  }

  function draw(next, selected) {
    markInput("");
    mode = selected;
    value = next;
    // Inputs from the address bar are mapped to known hosts and named
    // presets. The editable number is never placed in navigation links.
    current = breakdown(en, site, value);
    select.value = site.host;
    point.max = slider.max = String(limit(site));
    if (point.value !== String(value)) point.value = String(value);
    slider.value = String(value);
    one("kind").textContent = current.kind;
    one("hits").textContent = String(current.hits);
    one("total").textContent = String(current.count);
    one("announcement").textContent = current.summary;
    one("explain").textContent = modeNote(en, mode);
    for (const b of models)
      b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
    one("ticks").innerHTML = current.graphic.axis;
    one("plot").innerHTML = current.graphic.shapes;
    buttons.forEach((b, i) =>
      b.setAttribute("aria-label", current.graphic.labels[i]),
    );
    changeMonth(focus);
    one("measurements").innerHTML = current.body;
    one("caption").textContent =
      site.host +
      " · " +
      t("30-day base", "30 天估值") +
      " " +
      pv(value) +
      " PV";
    one("other").href =
      t("/stability", "/en/stability") +
      (via === "other" ? "" : "?via=" + via) +
      fragment(site, mode);
    one("source").href = (en ? "/en" : "") + "/lookup/" + site.host;
    one("copied").textContent = "";
  }

  function choose(next) {
    if (!presets.includes(next)) return;
    draw(next === "best" ? bestPoint(site) : site[next], next);
  }
  select.addEventListener("change", (e) => {
    const next = findSite(select.value);
    if (!next) return;
    site = next;
    focus = months.length - 1;
    choose(mode === "custom" ? "primary" : mode);
    count(e, "compare");
  });
  for (const b of models)
    b.addEventListener("click", (e) => {
      choose(b.dataset.mode);
      count(e, "compare");
    });
  buttons.forEach((b, i) =>
    b.addEventListener("click", (e) => {
      changeMonth(i);
      count(e, "compare");
    }),
  );
  slider.addEventListener("input", (e) => {
    draw(Number(slider.value), "custom");
    count(e, "compare");
  });
  point.addEventListener("input", (e) => {
    if (
      !/^[1-9][0-9]*$/.test(point.value) ||
      Number(point.value) > limit(site)
    ) {
      markInput(
        t(
          `Enter 1–${pv(limit(site))} as a whole number. Chart unchanged.`,
          `请输入 1 到 ${pv(limit(site))} 的整数。图表保留上次结果。`,
        ),
      );
      return;
    }
    draw(Number(point.value), "custom");
    count(e, "compare");
  });
  one("download").addEventListener("click", () => {
    const link = doc.createElement("a");
    const blob = new win.Blob(["\uFEFF", csv(site, value)], {
      type: "text/csv;charset=utf-8",
    });
    const url = win.URL.createObjectURL(blob);
    link.href = url;
    link.download = "traffic-watch-" + site.host + "-" + mode + ".csv";
    link.click();
    win.setTimeout(() => win.URL.revokeObjectURL(url), 1000);
  });
  one("copy").addEventListener("click", async () => {
    const url =
      win.location.origin +
      (en ? "/en" : "") +
      "/stability?via=friend" +
      fragment(site, mode);
    const feedback = one("copied");
    const original = value;
    const then = site;
    try {
      await win.navigator.clipboard.writeText(url);
      if (then === site && original === value)
        feedback.textContent =
          mode === "custom"
            ? t(
                "Primary example copied. Your number stays private.",
                "已复制主估值示例，不含你的输入。",
              )
            : t("Public example copied.", "已复制公开案例。");
    } catch {
      if (then === site && original === value) feedback.textContent = url;
    }
  });
  for (const link of doc.querySelectorAll("a.git"))
    link.addEventListener("click", (e) => count(e, "repo"));
  win.addEventListener("hashchange", () => {
    ({ site, mode } = selection(win.location.hash));
    focus = months.length - 1;
    choose(mode);
  });
  choose(mode);
}
if (typeof document !== "undefined") setup(document, window);
