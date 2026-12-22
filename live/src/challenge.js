import { fetchSnapshot } from "./challenge-fetch.js";
import { compareViews, parseViews, publicHost } from "./challenge-score.js";
import { challengeText } from "./challenge-text.js";

export function setupChallenge(
  doc,
  load = fetchSnapshot,
  clipboard = navigator.clipboard,
) {
  const language = doc.documentElement.lang === "en" ? "en" : "zh-CN";
  const text = challengeText(language);
  const { copy, number } = text;
  const byId = (id) => doc.getElementById(id);
  const domain = byId("domain");
  const actual = byId("actual");
  const match = byId("match");
  const message = byId("message");
  const snapshot = byId("snapshot");
  const scenarios = byId("scenarios");
  const source = byId("source");
  const summary = byId("summary");
  // A link from the checker may suggest a domain. Never request it until
  // the user submits, and ignore invalid or private-looking fragments.
  const hash = doc.location?.hash;
  if (hash?.startsWith("#domain=")) {
    try {
      domain.value = publicHost(
        new URLSearchParams(hash.slice(1)).get("domain"),
      );
    } catch {
      domain.value = "";
    }
  }
  let selected = null;
  let revision = 0;

  function clearScore() {
    byId("comparison").hidden = true;
    byId("outcome").textContent = "";
    byId("explanation").textContent = "";
    byId("input-error").textContent = "";
    byId("copied").textContent = "";
    summary.value = "";
  }

  function clearEntry() {
    selected = null;
    byId("measure").hidden = true;
    actual.value = "";
    match.checked = false;
    clearScore();
  }

  function reset() {
    revision++;
    clearEntry();
    message.textContent = "";
    delete message.dataset.error;
    snapshot.hidden = true;
    byId("worked").hidden = false;
    scenarios.replaceChildren();
    source.removeAttribute("href");
    source.hidden = true;
  }

  function reading(label, point, bounds, context, link) {
    byId("period").textContent = label;
    byId("point").textContent = point;
    byId("bounds").textContent = bounds;
    byId("context").textContent = context;
    source.hidden = !link;
    if (link) source.href = link;
    else source.removeAttribute("href");
  }

  function selectEstimate(row, host, button) {
    if (selected === row) return;
    // Switching the reference period invalidates both the count and consent.
    clearEntry();
    selected = row;
    for (const option of scenarios.children) {
      option.setAttribute("aria-pressed", String(option === button));
    }
    reading(
      text.periodLabel(row.period),
      row.value === null
        ? copy.noPoint
        : copy.estimate + " " + number(row.value) + " PV",
      copy.range + " " + number(row.low) + " – " + number(row.high) + " PV",
      text.estimateNote(row),
      row.sourceUrl,
    );
    byId("measure").hidden = false;
    byId("scope").textContent = text.scopeHint(row, host);
  }

  function display(data) {
    const time = new Date().toLocaleString(language, { hour12: false });
    byId("target").textContent = data.domain;
    byId("captured").textContent = copy.captured + " " + time;
    if (data.status === "measured") {
      const row = data.observation;
      reading(
        text.periodLabel(row.period),
        copy.count + " " + number(row.value) + " PV",
        text.sourceLabel(row),
        copy.measured,
        row.sourceUrl,
      );
    } else if (data.status === "estimated" && data.estimates.length) {
      if (data.estimates.length > 1) {
        for (const row of data.estimates) {
          const button = doc.createElement("button");
          button.type = "button";
          button.textContent = copy.periods[row.period.kind];
          button.addEventListener("click", () =>
            selectEstimate(row, data.domain, button),
          );
          scenarios.append(button);
        }
      }
      selectEstimate(
        data.estimates[0],
        data.domain,
        scenarios.firstElementChild,
      );
    } else {
      reading(copy.coverage, copy.unavailable, "", text.missing(data.reason));
    }
    byId("worked").hidden = true;
    snapshot.hidden = false;
    byId("target").focus();
  }

  async function lookup() {
    reset();
    const current = revision;
    let host;
    try {
      host = publicHost(domain.value);
    } catch (error) {
      message.dataset.error = "";
      message.textContent =
        language === "en" ? copy.invalidDomain : error.message;
      return;
    }
    message.textContent = copy.loading;
    try {
      const data = await load(host);
      // Typing or starting a second lookup supersedes any earlier response.
      if (current !== revision) return;
      message.textContent = "";
      display(data);
    } catch (error) {
      if (current !== revision) return;
      reset();
      message.dataset.error = "";
      message.textContent =
        language === "en" ? copy.loadError : error.message || copy.loadError;
    }
  }

  domain.addEventListener("input", reset);
  byId("lookup").addEventListener("submit", (event) => {
    event.preventDefault();
    lookup();
  });
  for (const button of doc.querySelectorAll("[data-site]")) {
    button.addEventListener("click", () => {
      domain.value = button.dataset.site;
      lookup();
    });
  }
  byId("reset").addEventListener("click", () => {
    reset();
    domain.value = "";
    domain.focus();
  });

  actual.addEventListener("input", clearScore);
  match.addEventListener("change", clearScore);
  byId("measure").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!selected || !match.checked) return;
    clearScore();
    let views;
    try {
      views = parseViews(actual.value);
    } catch {
      byId("input-error").textContent = copy.invalidCount;
      actual.focus();
      return;
    }
    const score = compareViews(selected, views, copy.directions);
    const direction = score.direction ? score.direction + " · " : "";
    byId("outcome").textContent = direction + text.interval(score.inside);
    byId("explanation").textContent = text.explainScore(score);
    summary.value = text.feedbackText(selected, score);
    byId("comparison").hidden = false;
    byId("outcome").focus();
  });

  byId("copy").addEventListener("click", async () => {
    const redacted = summary.value;
    if (!redacted) return;
    try {
      await clipboard.writeText(redacted);
      if (summary.value === redacted) byId("copied").textContent = copy.copied;
    } catch {
      if (summary.value !== redacted) return;
      summary.focus();
      summary.select();
      byId("copied").textContent = copy.manualCopy;
    }
  });
}

if (typeof document !== "undefined") setupChallenge(document);
