// The homepage can carry a directory tag in place of an explicit locale.
// Shared reports, language choices, tabs and self-checks are never redirected.
const key = "traffic-watch-language";

export function landingPage(location, saved, browserLanguage) {
  if (location.pathname !== "/" || location.hash) return null;
  const search = location.search || "";
  if (search && !["?ref=realrank.lol", "?via=directory"].includes(search))
    return null;
  if (saved === "zh-CN") return null;
  const english =
    saved === "en" || (browserLanguage && !/^zh(?:-|$)/i.test(browserLanguage));
  return english ? "/en" + search : null;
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
