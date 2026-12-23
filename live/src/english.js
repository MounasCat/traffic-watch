import { publicHost } from "./challenge-score.js";
import { fetchSnapshot } from "./challenge-fetch.js";

const dates = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeZone: "UTC",
});

const sources = {
  "fr-publishers": "French publishers",
  "us-federal": "US federal sites",
  "small-sites": "Small content sites",
  "prior-month": "Previous daily counts",
};
const reasons = {
  "outside-coverage": "This domain is outside the historical snapshot.",
  "insufficient-signals": "There is too little evidence for an estimate.",
  "group-only": "Only a multi-domain total is available.",
};

function section(doc, row) {
  const el = doc.createElement("section");
  const append = (tag, text, klass = "") => {
    const node = doc.createElement(tag);
    node.className = klass;
    node.textContent = text;
    el.append(node);
    return node;
  };
  const format = (value) => value.toLocaleString("en-US");
  const { start, end, kind } = row.period;
  const scope =
    kind === "calendar-month" ? "Calendar month" : "Rolling 30 days";
  const measured = Array.isArray(row.hosts);
  append("h2", measured ? "Observed pageviews" : "Estimated pageviews");
  append(
    "p",
    row.value === null ? "Range only" : format(row.value) + " PV",
    "reading",
  );
  append(
    "p",
    scope + " · " + dates.formatRange(new Date(start), new Date(end)),
  );
  if (measured) {
    if (row.source === "DAP") append("p", "US Digital Analytics Program");
    if (row.source === "ACPM") append("p", "ACPM · French publishers");
    append("p", "Includes " + row.hosts.join(", "));
  } else {
    append(
      "p",
      "Reference range " + format(row.low) + " – " + format(row.high) + " PV",
    );
    append(
      "p",
      "Reference group · " +
        (sources[row.basis] ?? row.basis) +
        " · " +
        row.model,
    );
    if (row.flags.includes("atypical"))
      append("p", "The signals are unusual for this group. Use caution.");
    if (row.model === "prior-weekday")
      append(
        "p",
        "Based on the last four weeks of daily counts in October. No complete November measurement.",
      );
    else if (row.model === "home-structure")
      append(
        "p",
        row.flags.includes("no-sitemap")
          ? "Estimated from a December homepage snapshot. No usable sitemap was available."
          : "Estimated from a December snapshot of this homepage and its sitemap.",
      );
    else if (row.model !== "sitemap")
      append("p", "Domain signals may include subdomains.");
  }
  if (row.sourceUrl && /^https?:\/\//i.test(row.sourceUrl)) {
    append(
      "a",
      measured ||
        row.model === "prior-weekday" ||
        row.model === "home-structure"
        ? "View public source"
        : "View sitemap",
    ).href = row.sourceUrl;
  }
  return el;
}

export function setupEnglish(doc, load = fetchSnapshot) {
  const form = doc.querySelector("#lookup");
  const input = doc.querySelector("#domain");
  const notice = doc.querySelector("#notice");
  const reports = doc.querySelector("#reports");
  const sample = doc.querySelector("#sample");
  const verify = doc.querySelector("#verify");
  const checkPath = verify.getAttribute("href");
  const live = doc.querySelector("#live-reports");
  const dashboardPath = live?.getAttribute("href");
  // Keep transfers between the two English tools local to the browser until
  // the user confirms each request. Offline pages have no dashboard link.
  if (live && doc.location?.hash?.startsWith("#domain=")) {
    try {
      input.value = publicHost(
        new URLSearchParams(doc.location.hash.slice(1)).get("domain"),
      );
    } catch {
      // Ignore invalid or private addresses.
    }
  }
  // An edited field invalidates any pending request as well as visible results.
  let revision = 0;
  function clear() {
    sample.hidden = false;
    verify.hidden = true;
    verify.setAttribute("href", checkPath);
    if (live) {
      live.hidden = true;
      live.setAttribute("href", dashboardPath);
    }
    reports.replaceChildren();
    notice.textContent = "";
    revision++;
  }
  async function lookup() {
    clear();
    const current = revision;
    let host;
    try {
      host = publicHost(input.value);
    } catch {
      notice.textContent =
        "Enter a public domain without a page path, query or credentials.";
      return;
    }
    sample.hidden = true;
    notice.textContent = "Checking " + host + "…";
    try {
      const data = await load(host);
      if (current !== revision) return;
      notice.textContent =
        host +
        " · " +
        (data.status === "unavailable"
          ? (reasons[data.reason] ?? "No data available.")
          : "Historical snapshot");
      const rows = data.observation ? [data.observation] : data.estimates;
      reports.replaceChildren(...rows.map((row) => section(doc, row)));
      if (live) {
        live.setAttribute(
          "href",
          dashboardPath + "#domain=" + encodeURIComponent(host),
        );
        live.hidden = false;
      }
      if (data.status === "estimated" && rows.length) {
        verify.setAttribute(
          "href",
          checkPath + "#domain=" + encodeURIComponent(host),
        );
        verify.hidden = false;
      }
    } catch {
      if (current === revision)
        notice.textContent = "The lookup failed. Wait a minute and try again.";
    }
  }
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    lookup();
  });
  input.addEventListener("input", clear);
  for (const option of doc.querySelectorAll("[data-host]")) {
    option.addEventListener("click", () => {
      input.value = option.dataset.host;
      if (sample.contains(option)) input.focus();
      lookup();
    });
  }
}
if (typeof document !== "undefined") setupEnglish(document);
