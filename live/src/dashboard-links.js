import { publicHost } from "./challenge-score.js";
import { dashboardPath, isEnglishPath } from "./dashboard-path.js";
import { english } from "./locale.js";
import { readSharedTarget, sharePath } from "./navigation.js";
import { pageFor } from "./view-router.js";
import { comparisonPath, readComparison } from "./workspace/links.js";

export const reportLink = (value) => sharePath(value, english);

// The snapshot checker sends a draft, never an instruction to run a query.
export function draftDomain({ hash }) {
  if (!hash.startsWith("#domain=")) return "";
  try {
    return publicHost(new URLSearchParams(hash.slice(1)).get("domain"));
  } catch {
    return "";
  }
}

// Only carry public, validated report state across languages. Do not copy
// a raw query string, an unrelated fragment or unpublished form values.
export function otherLanguagePath(location) {
  const en = !isEnglishPath(location.pathname);
  const home = en ? "/en" : "/?lang=zh";
  const view = pageFor(location);
  const tab = dashboardPath("/#" + view, en);
  try {
    if (view === "compare") {
      const comparison = readComparison(location.hash);
      if (comparison)
        return comparisonPath(
          comparison.urls,
          comparison.metric,
          comparison.time,
          en,
        );
    }
    if (view !== "overview") return tab;
    const target = readSharedTarget(location);
    if (target) return sharePath(target, en);
    const draft = draftDomain(location);
    if (draft)
      return dashboardPath("/#domain=" + encodeURIComponent(draft), en);
  } catch {
    // Invalid or private targets are intentionally dropped.
    if (view !== "overview") return tab;
  }
  return home;
}
