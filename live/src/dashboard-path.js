// The two public dashboards own the same views. /en/dashboard is a
// compatibility entry point. New English report links always start at /en.
export function isEnglishPath(path) {
  return path === "/en" || path.startsWith("/en/");
}

export function dashboardPath(path, english) {
  if (!english || isEnglishPath(path) || path.startsWith("/en#")) return path;
  if (path === "/") return "/en";
  if (path.startsWith("/#")) return "/en" + path.slice(1);
  return "/en" + path;
}

export function lookupHost(path) {
  return /^\/(?:en\/)?lookup\/([a-z0-9.-]+)\/?$/i.exec(path)?.[1] ?? null;
}
