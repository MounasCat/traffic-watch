// Translate reviewed source vocabulary for display only. Keep publisher
// names and quotes verbatim when there is no reviewed English name.
import { english, ui } from "./locale.js";
import terms from "./locales/reports.en.json" with { type: "json" };
import {
  disclosureValue,
  explanation,
  factParts,
  labelFor,
  scopeText,
  sourceName,
} from "./dashboard/labels.js";

export function reportTerm(value) {
  if (!english || !value || typeof value !== "string") return value;
  if (Object.hasOwn(terms, value)) return terms[value];
  return ui(labelFor(scopeText(value)));
}

export function publisherName(value) {
  if (!english || !value) return value;
  const parts = value.split(" · ");
  return [reportTerm(parts.shift()), reportTerm(parts.join(" · "))]
    .filter(Boolean)
    .join(" · ");
}

export function sourceLabel(value) {
  return english && value ? reportTerm(sourceName(value)) : value;
}

export function reportedValue(value) {
  return english ? disclosureValue(value) : value;
}

export function displayFact(entry, metric) {
  if (!english || !entry) return entry;
  const fact = factParts(entry, metric);
  if (entry.label === "统计范围") fact.value = publisherName(fact.value);
  if (entry.unit === "页 / 次") fact.unit = "pages per visit";
  return fact;
}

export function reportNote(report) {
  if (!english || !report.note || !/\p{Script=Han}/u.test(report.note))
    return report.note;
  const note = explanation(report);
  if (report.metric === "annual-pv" && report.years?.length) {
    const [, , , , , id, name, sector] = report.years[0];
    const subject = [name, id && "Site ID " + id, reportTerm(sector)]
      .filter(Boolean)
      .join(" · ");
    const scope = report.note.includes("无法据此判断当前页面")
      ? "Sitewide total only. "
      : "";
    return [subject, scope + (note ?? "")].filter(Boolean).join(" · ");
  }
  if (report.metric === "forum-counts") {
    const limited = report.note.includes("仅限学生协会论坛")
      ? " Only the student association forum is covered."
      : "";
    return (
      "Dec 22, 2026 snapshot (Beijing time). Active accounts cover 30 days. Cumulative views cover only sampled topics posted from Nov 21 to Dec 20. Sitewide monthly PV is unknown." +
      limited
    );
  }
  if (report.periodStart && report.asOf && note) {
    const period = report.periodStart + " to " + report.asOf;
    const latest =
      report.datasetEnd && report.datasetEnd > report.asOf
        ? " The release ending " +
          report.datasetEnd +
          " did not include this host. Showing its last available period."
        : "";
    return [report.measuredHost, period, note + latest]
      .filter(Boolean)
      .join(" · ");
  }
  return note ?? reportTerm(report.note);
}

export function profileEvidence(value) {
  if (!english || !value) return value;
  const label = value
    .replace(" 年报 · ", " annual report · ")
    .replace("站长之家分类目录 · ", "Chinaz directory · ")
    .replace(" 域名后缀 · 初步判断", " domain suffix · provisional")
    .replace(
      /^(.+)目录与行政区划匹配$/,
      (_, name) =>
        reportTerm(name) + " directory and administrative region match",
    );
  return reportTerm(label);
}
