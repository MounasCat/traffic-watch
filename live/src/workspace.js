import { setupComparison } from "./workspace/compare.js";
import { setupFavorites } from "./workspace/favorites.js";
import { siteSummary } from "./workspace/metrics.js";

// Preserve the module's public API for integrations and unit tests.
export { csvText } from "./export.js";
export {
  weekDelta,
  siteSummary,
  watchReading,
  dropAlert,
} from "./workspace/metrics.js";
export {
  normalizeSites,
  comparisonPath,
  readComparison,
} from "./workspace/links.js";

export function setupWorkspace(options) {
  const { ask } = options;
  const collect = async (urls) =>
    Promise.all(
      urls.map(async (url) => {
        try {
          return siteSummary(url, await ask("/api/traffic", { url }));
        } catch {
          return siteSummary(url, null);
        }
      }),
    );

  const comparison = setupComparison({ ...options, collect });
  const favorites = setupFavorites({ ...options, collect });
  function route(view) {
    for (const area of document.querySelectorAll("[data-view]"))
      area.hidden = area.dataset.view !== view;
    for (const link of document.querySelectorAll("[data-page]"))
      link.setAttribute(
        "aria-current",
        link.dataset.page === view ? "page" : "false",
      );

    if (view === "compare") comparison.open();
    if (view === "watch") favorites.refreshWatch();
  }
  return {
    updateStar: favorites.updateStar,
    renderComparison: comparison.renderComparison,
    route,
  };
}
