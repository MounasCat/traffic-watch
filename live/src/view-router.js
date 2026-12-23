import { dashboardPath, isEnglishPath, lookupHost } from "./dashboard-path.js";

// Keep actual links for sharing, open-in-new-tab and non-scripted navigation.
// Only routes that this document owns may opt into same-document transitions.
const pages = [
  "overview",
  "annual",
  "compare",
  "watch",
  "models",
  "catalog",
  "how",
];
export function pageFor(url) {
  const name = url.hash.slice(1);
  return name.startsWith("compare?")
    ? "compare"
    : pages.includes(name)
      ? name
      : "overview";
}

export function internalPath(event, location) {
  if (
    event.defaultPrevented ||
    event.button !== 0 ||
    event.metaKey ||
    event.ctrlKey ||
    event.altKey ||
    event.shiftKey
  )
    return null;
  const a = event.target.closest?.("a[href]");
  if (
    !a ||
    a.hasAttribute("download") ||
    a.hasAttribute("data-language") ||
    (a.target && a.target !== "_self") ||
    a.relList?.contains("external")
  )
    return null;
  const href = a.getAttribute("href");
  if (!href) return null;
  let to;
  try {
    to = new URL(href, location.href);
  } catch {
    return null;
  }
  if (to.origin !== location.origin || (to.search && !href.startsWith("#")))
    return null;
  const english = isEnglishPath(location.pathname);
  if (english !== isEnglishPath(to.pathname)) return null;
  const home = dashboardPath("/", english);
  if (!to.hash && lookupHost(to.pathname)) return to.pathname;
  if (!href.startsWith("#") && to.pathname !== home) return null;
  const hash = to.hash;
  if (hash === "#overview" || !hash) return home;
  if (pages.includes(hash.slice(1)) || /^#(compare\?|site=)/.test(hash))
    return home + hash;
  return null;
}

export function createRouter({
  doc,
  win,
  history,
  location,
  render,
  onAddressChange,
  reduce,
  motion,
}) {
  const root = doc.documentElement;
  const positions = new Map();
  let active,
    pending,
    version = 0,
    current,
    serial = 0;
  const path = () => location.pathname + location.search + location.hash;
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  // History entries receive distinct keys even when two links have the same URL.
  const session = Date.now().toString(36);
  function entry() {
    return session + "-" + ++serial;
  }
  function replace(url) {
    // Don't let a just-finished lookup overwrite the address of a newer transition.
    if (
      path() !== current.path ||
      (path() === url && history.state?.trafficEntry)
    )
      return;
    history.replaceState(
      { ...history.state, trafficEntry: current.key },
      "",
      url,
    );
    current.path = path();
    onAddressChange?.(location);
  }
  function remember() {
    if (!current) return;
    positions.set(current.key, win.scrollY || 0);
    if (positions.size > 100) positions.delete(positions.keys().next().value);
  }

  function apply({
    initial = false,
    back = false,
    inline = false,
    force = false,
  } = {}) {
    const key = history.state?.trafficEntry ?? entry();
    const view = pageFor(location);
    const prev = current;
    const next = { key, view, path: path() };
    pending = next;
    const token = ++version;
    active?.skipTransition();
    active = null;
    delete root.dataset.paging;
    let done = false;
    const commit = () => {
      if (done || token !== version) return;
      done = true;
      current = next;
      if (!initial) root.dataset.navigated = "";
      pending = null;
      if (!history.state?.trafficEntry || location.hash === "#overview") {
        replace(
          location.hash === "#overview"
            ? dashboardPath("/", isEnglishPath(location.pathname))
            : next.path,
        );
      } else onAddressChange?.(location);
      const target = doc.getElementById(view);
      const old = doc.activeElement;
      render(view, { initial, inline, force });
      if (!inline)
        win.scrollTo({
          top: back ? (positions.get(key) ?? 0) : 0,
          behavior: "instant",
        });
      if (
        !initial &&
        !inline &&
        old &&
        (old.closest?.("main,footer") || old.closest?.("[inert]"))
      ) {
        target.setAttribute("tabindex", "-1");
        target.focus({ preventScroll: true });
      }
    };
    if (
      initial ||
      inline ||
      reduce?.matches ||
      doc.hidden ||
      root.dataset.switching !== undefined
    ) {
      commit();
      return;
    }
    if (!doc.startViewTransition) {
      commit();
      motion.play(
        doc.getElementById(view),
        [
          { opacity: 0.9, translate: "0 4px" },
          { opacity: 1, translate: "0 0" },
        ],
        200,
      );
      return;
    }
    // Snapshot only the hand-off; data fetching never holds the old page open.
    root.dataset.paging =
      pages.indexOf(view) < pages.indexOf(prev.view) ? "back" : "forward";
    const finish = () => {
      if (token !== version) return;
      active = null;
      delete root.dataset.paging;
      if (!done) commit();
    };
    try {
      active = doc.startViewTransition(commit);
      active.finished.then(finish, finish);
    } catch {
      finish();
    }
  }
  function go(url, { inline = false, force = false } = {}) {
    if (url === path() && !force) {
      if (active) return;
      win.scrollTo({
        top: 0,
        behavior: reduce?.matches ? "instant" : "smooth",
      });
      return;
    }
    remember();
    if (url !== path()) history.pushState({ trafficEntry: entry() }, "", url);
    apply({ inline, force });
  }
  function historyChanged() {
    // A hash history traversal can fire both popstate and hashchange.
    const last = pending ?? current;
    if (
      last?.path === path() &&
      (!history.state?.trafficEntry || history.state.trafficEntry === last.key)
    )
      return;
    remember();
    apply({ back: true });
  }
  doc.addEventListener?.("click", (e) => {
    const url = internalPath(e, location);
    if (url === null) return;
    e.preventDefault();
    go(url);
  });
  win.addEventListener("popstate", historyChanged);
  win.addEventListener("hashchange", historyChanged);
  reduce?.addEventListener?.("change", () => {
    if (reduce.matches) active?.skipTransition();
  });
  apply({ initial: true });
  return { go, replace };
}
