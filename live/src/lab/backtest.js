import { comparePoint, parseViews } from "../challenge-score.js";

// This form is created only after a past month's prediction has been made.
// The model never receives the observed target or any reference to this form.
export function attachBacktest(root, { month, baseline, estimate }, save) {
  const doc = root.ownerDocument;
  const en = doc.documentElement.lang === "en";
  const t = (a, b) => (en ? a : b);
  const create = (tag, text) => {
    const node = doc.createElement(tag);
    if (text) node.textContent = text;
    return node;
  };
  const form = create("form");
  form.className = "backtest";
  form.id = "backtest-form";
  form.setAttribute("autocomplete", "off");
  const title = create(
    "h3",
    t("Check this historical forecast", "回测这次历史预测"),
  );
  const help = create(
    "p",
    t(
      "Optional. Compare both methods against the same full month and host coverage. This count stays on your device.",
      "可选。请使用相同统计范围的整月实测 PV，比较两种方法。实测值只在本地使用。",
    ),
  );
  const label = create("label", month + " · " + t("Actual PV", "实际 PV"));
  const input = create("input");
  input.type = "text";
  input.id = "backtest-pv";
  input.inputMode = "numeric";
  input.maxLength = 32;
  label.setAttribute("for", input.id);
  const check = create("button", t("Compare errors", "比较误差"));
  check.type = "submit";
  const download = create("button", t("Save scores as CSV", "导出回测 CSV"));
  download.type = "button";
  download.hidden = true;
  const controls = create("div");
  controls.className = "actions";
  controls.append(input, check, download);
  const result = create("div");
  result.setAttribute("role", "status");
  result.setAttribute("aria-live", "polite");
  let rows = null;
  function reset() {
    rows = null;
    download.hidden = true;
    result.replaceChildren();
  }
  input.addEventListener("input", reset);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    reset();
    let actual;
    try {
      actual = parseViews(input.value);
    } catch {
      result.textContent = t(
        "Enter a non-negative whole pageview count.",
        "请填写非负整数 PV。",
      );
      return;
    }
    rows = [
      [
        "month",
        "method",
        "predicted_pv",
        "actual_pv",
        "factor",
        "direction",
        "strict_under_1.8",
      ],
    ];
    for (const [method, name, prediction] of [
      ["weekday", t("Weekday forecast", "星期加权预测"), estimate],
      ["previous", t("Previous month total", "沿用上月总数"), baseline],
    ]) {
      const { factor, direction, hit } = comparePoint(prediction, actual);
      const label = {
        high: t("High", "高估"),
        low: t("Low", "低估"),
        equal: t("Exact", "相符"),
      }[direction];
      const ratio =
        factor === null
          ? t("No ratio for zero", "零值不算倍数")
          : factor.toFixed(3) +
            "× · " +
            (hit
              ? t("Below 1.8×", "小于 1.8 倍")
              : t("1.8× or higher", "大于或等于 1.8 倍"));
      result.append(
        create("p", [name, prediction + " PV", label, ratio].join(" · ")),
      );
      rows.push([month, method, prediction, actual, factor, direction, hit]);
    }
    download.hidden = false;
  });
  download.addEventListener("click", () => {
    if (!rows) return;
    try {
      save(rows, "traffic-watch-backtest");
    } catch {
      result.append(create("p", t("CSV download failed.", "CSV 下载失败。")));
    }
  });
  form.append(title, help, label, controls, result);
  root.append(form);
}
