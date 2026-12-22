// Only the bare homepage adapts to the browser. A shared report, tab, guide
// or self-check is an explicit destination, even on a first visit.
const key = "traffic-watch-language";

export function landingPage(location, saved, browserLanguage) {
  if (location.pathname !== "/" || location.hash || location.search)
    return null;
  if (saved === "zh-CN") return null;
  if (saved === "en") return "/en";
  return browserLanguage && !/^zh(?:-|$)/i.test(browserLanguage) ? "/en" : null;
}

export function setupLanguage(doc, win) {
  let saved;
  try {
    saved = win.localStorage.getItem(key);
  } catch {
    // Browser settings can disable storage, including on the first read.
  }
  const target = landingPage(win.location, saved, win.navigator.language);
  if (target) {
    win.location.replace(target);
    return;
  }
  for (const link of doc.querySelectorAll("a[data-language]")) {
    link.addEventListener("click", () => {
      try {
        win.localStorage.setItem(key, link.dataset.language);
      } catch {
        // The Chinese home link has an explicit query to avoid bouncing back.
      }
    });
  }
}
if (typeof document !== "undefined") setupLanguage(document, window);
