import { download } from "../export.js";
import {
  forecastMonth,
  parseDaily,
  weekdayError,
} from "../weekday-forecast.js";
import { analyze, auditCSV, maxFileBytes, parseAudit } from "./analysis.js";
import { attachBacktest } from "./backtest.js";
import { lookupHosts } from "./lookup.js";
import { renderAudit, renderForecast, forecastCSV } from "./render.js";

const example = [
  "host,start,end,pv",
  "blog.diqigan.cn,2026-11-01,2026-11-30,3000",
  "www.nasa.gov,2026-11-11,2026-12-10,220000",
  "www.nih.gov,2026-11-11,2026-12-10,4000",
  "example.org,2026-11-01,2026-11-30,8000",
].join("\n");

function previousMonth(now) {
  const d = new Date(now);
  const end = new Date(d.getFullYear(), d.getMonth(), 0);
  const month =
    end.getFullYear() + "-" + String(end.getMonth() + 1).padStart(2, "0");
  return { month, days: end.getDate() };
}

function sampleDays({ month, days }) {
  const rows = ["date,pv"];
  for (let i = 1; i <= days; i++) {
    const date = month + "-" + String(i).padStart(2, "0");
    const day = new Date(date).getUTCDay();
    rows.push(date + "," + (day === 0 || day === 6 ? 76 + i : 145 + i * 2));
  }
  return rows.join("\n");
}

// Message codes never reflect a filename, untrusted CSV cell or response body.
function message(error, t) {
  const messages = {
    format: t(
      "Use one host per line or four columns in the order host,start,end,pv.",
      "每行一个域名，或按 host,start,end,pv 填写四列。",
    ),
    size: t(
      "Use a UTF-8 file or text up to 64 KiB.",
      "请使用不超过 64 KiB 的 UTF-8 文件或文本。",
    ),
    file: t(
      "Unable to read this file. Choose a UTF-8 CSV or text file.",
      "读取失败，请选择 UTF-8 编码的 CSV 或文本文件。",
    ),
    limit: t("Check at most 20 sites at a time.", "一次最多核验 20 个网站。"),
    host: t(
      "Use a public hostname or homepage without a path, query or login.",
      "请填写公网域名或首页，去掉路径、参数和登录信息。",
    ),
    duplicate: t(
      "This host already appears above. Keep one row per host.",
      "域名与前面的行重复，每个主机只保留一行。",
    ),
    dates: t(
      "Use valid inclusive dates in YYYY-MM-DD order, with the start first.",
      "请按 YYYY-MM-DD 填写有效日期，起始日期不得晚于结束日期。",
    ),
    pv: t(
      "Use a non-negative integer. Quote counts that include a comma.",
      "请填写非负整数，含逗号的数字请用英文双引号括起。",
    ),
    empty: t("Enter at least one public hostname.", "请至少填写一个公开域名。"),
    response: t(
      "The snapshot could not be verified. Try again after refreshing.",
      "快照校验失败，请刷新页面重试。",
    ),
    batchSize: t(
      "This list exceeds 4 KiB of hostnames. Try a smaller batch.",
      "域名请求超过 4 KiB，请分批核验。",
    ),
    limitTime: t(
      "The lookup quota is full. Try again later or use the offline download.",
      "已达到查询限额，请稍后重试或使用离线工具。",
    ),
    network: t(
      "Lookup failed. Retry or download the offline tools.",
      "查询失败，请重试或使用离线工具。",
    ),
    save: t(
      "Unable to download CSV. Check your browser settings.",
      "CSV 下载失败，请检查浏览器设置。",
    ),
  };
  const line = Number.isInteger(error?.line)
    ? t("Line " + error.line + ". ", "第 " + error.line + " 行。")
    : "";
  return (
    line +
    (Object.hasOwn(messages, error?.code)
      ? messages[error.code]
      : messages.network)
  );
}

export function setupLab(
  doc,
  { lookup = lookupHosts, save = download, now = Date.now } = {},
) {
  const language = doc.documentElement.lang;
  const t = (en, zh) => (language === "en" ? en : zh);
  const get = (id) => doc.getElementById(id);
  const win = doc.defaultView;
  const other = get("other-language");
  const translation = other.getAttribute("href");
  const keys = ["audit", "forecast"];
  const month = get("forecast-month");
  month.value = previousMonth(now()).month;
  month.max = month.value;
  function show(mode, update = false) {
    const hash = mode === "forecast" ? "#forecast" : "";
    for (const k of keys) {
      get(k).hidden = k !== mode;
      get(k + "-tab").setAttribute("aria-pressed", String(k === mode));
    }
    other.setAttribute("href", translation + hash);
    // Only the tool name belongs in a link. No form state is serialized.
    if (update && win?.location) {
      try {
        win.history.replaceState(
          null,
          "",
          hash || win.location.pathname + win.location.search,
        );
      } catch {
        /* Some browsers restrict history changes on file URLs. */
      }
    }
  }
  const fromHash = () =>
    show(win?.location?.hash === "#forecast" ? "forecast" : "audit");
  win?.addEventListener("hashchange", fromHash);
  fromHash();
  for (const key of keys) {
    const audit = key === "audit";
    const el = (name) => get(key + "-" + name);
    const form = el("form"),
      input = el("text"),
      file = el("file"),
      run = el("run");
    const output = el("content"),
      results = el("results"),
      feedback = el("message");
    const cancel = audit ? el("cancel") : null;
    let pending = null,
      generation = 0,
      csv = null;
    const notify = (text, problem = false) => {
      feedback.textContent = text;
      feedback.classList.toggle("error", problem);
    };
    const busy = (value, canCancel = false) => {
      run.disabled = value;
      form.setAttribute("aria-busy", String(value));
      if (cancel) cancel.hidden = !canCancel;
    };
    // Invalidating also covers local file reads, which lack AbortSignal.
    // Never re-enable an export or show results from a previous edit.
    function reset() {
      generation++;
      pending?.abort();
      pending = null;
      busy(false);
      csv = null;
      output.replaceChildren();
      results.hidden = true;
      notify("");
    }
    el("tab").addEventListener("click", () => show(key, true));
    input.addEventListener("input", reset);
    if (!audit) month.addEventListener("input", reset);
    el("clear").addEventListener("click", () => {
      reset();
      input.value = "";
      file.value = "";
      el("example").hidden = true;
      input.focus();
    });
    el("sample").addEventListener("click", () => {
      reset();
      const previous = previousMonth(now());
      if (!audit) month.value = previous.month;
      input.value = audit ? example : sampleDays(previous);
      el("example").hidden = false;
      input.focus();
    });
    cancel?.addEventListener("click", () => {
      reset();
      notify(t("Check canceled.", "已取消核验。"));
      run.focus();
    });
    file.addEventListener("change", async () => {
      const selected = file.files?.[0];
      if (!selected) return;
      reset();
      const token = generation;
      file.value = "";
      if (selected.size > maxFileBytes) {
        notify(message({ code: "size" }, t), true);
        return;
      }
      busy(true);
      notify(t("Reading file locally…", "正在本地读取文件…"));
      try {
        const data = await selected.arrayBuffer();
        if (token !== generation) return;
        input.value = new TextDecoder("utf-8", { fatal: true }).decode(data);
        el("example").hidden = true;
        notify(
          t(
            "File loaded. Check the entries before running.",
            "文件已读取，请检查内容后再运行。",
          ),
        );
      } catch {
        if (token === generation) notify(message({ code: "file" }, t), true);
      } finally {
        if (token === generation) busy(false);
      }
    });
    el("export").addEventListener("click", () => {
      if (!csv) return;
      try {
        save(csv, "traffic-watch-" + key);
      } catch {
        notify(message({ code: "save" }, t), true);
      }
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (run.disabled) return;
      reset();
      const token = generation;
      try {
        if (new TextEncoder().encode(input.value).length > maxFileBytes)
          throw Object.assign(new Error(), { code: "size" });
        if (audit) {
          const rows = parseAudit(input.value);
          pending = new AbortController();
          busy(true, true);
          notify(t("Checking snapshots…", "正在核验快照…"));
          const items = await lookup(
            rows.map((r) => r.host),
            pending.signal,
          );
          if (token !== generation) return;
          const report = analyze(rows, items);
          renderAudit(output, report);
          csv = auditCSV(report.records);
          notify(
            t(
              rows.length === 1
                ? "Checked one site."
                : "Checked " + rows.length + " sites.",
              "已核验 " + rows.length + " 个网站。",
            ),
          );
        } else {
          const instant = now();
          const daily = parseDaily(input.value, month.value, instant);
          const forecast = forecastMonth(month.value, daily, instant);
          renderForecast(output, forecast);
          if (forecast.month <= previousMonth(instant).month)
            attachBacktest(output, forecast, save);
          csv = forecastCSV(forecast);
          notify(
            t("Forecast ready for ", "已完成预测 ") +
              forecast.month +
              " · " +
              forecast.estimate +
              " PV",
          );
        }
        results.hidden = false;
        if (!get(key).hidden) el("title").focus();
      } catch (error) {
        if (token !== generation) return;
        const msg =
          audit || error?.code === "size"
            ? message(error, t)
            : weekdayError(error, language);
        notify(msg, true);
      } finally {
        if (token === generation) {
          pending = null;
          busy(false);
        }
      }
    });
  }
}
if (typeof document !== "undefined") setupLab(document);
