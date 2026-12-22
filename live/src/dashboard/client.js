import { download } from "../export.js";
import { initTheme } from "../theme.js";
import { append, button } from "./dom.js";
import {
  displayAddress,
  limit,
  loadSearch,
  publicAddress,
  readSearches,
  sameSearch,
  setSearch,
} from "./io.js";
import { renderReports } from "./reports.js";

const examples = {
  wiki: ["fr.wikipedia.org", "de.wikipedia.org"],
  dap: ["www.nasa.gov", "www.cdc.gov"],
  publishers: ["lemonde.fr", "lequipe.fr"],
  cities: ["www.suzhou.gov.cn", "www.xa.gov.cn"],
};

function setupSaved(doc, storage, fill) {
  const get = (id) => doc.getElementById(id);
  const box = get("saved"),
    save = get("save"),
    list = get("saved-list");
  let searches = readSearches(storage),
    current = null,
    local = true;
  function mark() {
    save.hidden = !current;
    if (!current) return;
    const added = searches.some((row) => sameSearch(row, current));
    save.textContent = added
      ? local
        ? "Saved on this device"
        : "Saved in this tab"
      : "Save search";
    save.disabled = added;
  }
  function update(entry, enabled) {
    const { next, persisted } = setSearch(storage, searches, entry, enabled);
    searches = next;
    local = persisted;
    refresh();
    get("saved-note").textContent = persisted
      ? enabled
        ? "Addresses saved in this browser."
        : "Search removed from this browser."
      : "Storage unavailable. This change applies only in this tab.";
    if (!enabled || save.disabled)
      (box.hidden ? get("add") : get("saved-count")).focus();
  }
  function refresh() {
    mark();
    box.hidden = !searches.length;
    get("saved-count").textContent = "Saved searches (" + searches.length + ")";
    list.replaceChildren();
    for (const entry of searches) {
      const item = append(list, "li");
      const description = entry.urls.map(displayAddress).join(" · ");
      const scope = get("scope").querySelector(
        '[value="' + entry.scope + '"]',
      ).textContent;
      button(
        item,
        description + " · " + scope,
        () => {
          box.open = false;
          fill(entry);
        },
        "quiet-button",
      );
      button(item, "Remove", () => update(entry, false)).setAttribute(
        "aria-label",
        "Remove " + description,
      );
    }
  }
  refresh();
  save.addEventListener("click", () => {
    if (current) update(current, true);
  });
  return (search) => {
    current = search;
    get("saved-note").textContent = "";
    mark();
  };
}

export function setupDashboard(
  doc,
  {
    request = globalThis.fetch,
    exportFile = download,
    win = doc.defaultView,
  } = {},
) {
  const get = (id) => doc.getElementById(id);
  const form = get("search"),
    scope = get("scope"),
    targets = get("targets"),
    add = get("add");
  const message = get("message"),
    results = get("results");
  let active = null,
    storage;
  try {
    storage = win.localStorage;
  } catch {
    /* Storage may be blocked. */
  }
  initTheme(doc.documentElement, doc.querySelectorAll("[data-theme-choice]"), {
    storage,
    darkPreference: win.matchMedia?.("(prefers-color-scheme: dark)"),
    reducedMotion: win.matchMedia?.("(prefers-reduced-motion: reduce)"),
    onChange: (palette) =>
      doc
        .querySelector('meta[name="theme-color"]')
        .setAttribute("content", palette === "dark" ? "#000000" : "#f5f5f7"),
  });
  const current = setupSaved(doc, storage, fill);
  const preview = JSON.parse(get("sample").textContent);
  const inputs = () => [...targets.querySelectorAll("input")];
  const setStatus = (text = "", error = false) => {
    message.textContent = text;
    message.classList.toggle("problem", error);
  };
  function busy(value) {
    const show = get(value ? "cancel" : "run");
    const hide = get(value ? "run" : "cancel");
    const focused = hide === doc.activeElement;
    show.hidden = false;
    hide.hidden = true;
    if (focused) show.focus();
    results.setAttribute("aria-busy", String(value));
  }
  function reset() {
    active?.abort();
    active = null;
    busy(false);
    current(null);
    get("reset").hidden = false;
    setStatus();
    results.replaceChildren();
    for (const field of inputs()) field.removeAttribute("aria-invalid");
  }
  function field(value = "") {
    const row = append(targets, "div", null, "site-field");
    append(row, "label");
    const input = append(row, "input");
    input.type = "text";
    input.placeholder = "example.org";
    input.value = value;
    input.maxLength = 512;
    input.setAttribute("inputmode", "url");
    input.setAttribute("autocapitalize", "none");
    input.setAttribute("spellcheck", "false");
    input.setAttribute("aria-describedby", "privacy message");
    if (targets.children.length > 1) {
      button(row, "Remove", () => {
        reset();
        row.remove();
        numberFields();
        inputs().at(-1).focus();
      });
    }
    input.addEventListener("input", reset);
    return input;
  }
  function numberFields() {
    const rows = [...targets.children];
    rows.forEach((row, i) => {
      const label = row.querySelector("label");
      const input = row.querySelector("input");
      input.id = "site-" + (i + 1);
      label.setAttribute("for", input.id);
      label.textContent =
        i === 0 ? "Website or public page" : "Compare with site " + (i + 1);
      row
        .querySelector("button")
        ?.setAttribute("aria-label", "Remove site " + (i + 1));
    });
    add.disabled = rows.length >= limit;
  }
  function fill({ urls, scope: mode = "traffic" }) {
    reset();
    targets.replaceChildren();
    urls.forEach((url) => field(url));
    numberFields();
    scope.querySelector('[value="' + mode + '"]').selected = true;
    inputs()[0].focus();
    setStatus("Review the addresses and select Analyze to request reports.");
  }

  add.addEventListener("click", () => {
    if (targets.children.length >= limit) return;
    reset();
    const added = field();
    numberFields();
    added.focus();
  });
  for (const option of doc.querySelectorAll("[data-preset]")) {
    option.addEventListener("click", () =>
      fill({ urls: examples[option.dataset.preset] }),
    );
  }
  scope.addEventListener("change", reset);
  get("reset").addEventListener("click", () => {
    reset();
    targets.replaceChildren();
    scope.querySelector('[value="traffic"]').selected = true;
    example();
    inputs()[0].focus();
  });
  get("cancel").addEventListener("click", () => {
    reset();
    setStatus("Search canceled.");
    get("run").focus();
  });

  function example() {
    field();
    numberFields();
    get("reset").hidden = true;
    if (preview.length)
      renderReports(results, preview, { sample: true, exportFile });
  }
  function validate() {
    const urls = [];
    for (const input of inputs()) {
      let error;
      try {
        const url = publicAddress(input.value);
        if (urls.includes(url))
          error = "This address is already in the comparison.";
        else urls.push(url);
      } catch {
        error =
          "Enter a public domain or URL without credentials, query parameters or fragments.";
      }
      if (error) {
        input.setAttribute("aria-invalid", "true");
        input.focus();
        setStatus(error, true);
        return null;
      }
    }
    return { urls, scope: scope.value };
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (active) return;
    reset();
    const search = validate();
    if (!search) return;
    const controller = new AbortController();
    active = controller;
    busy(true);
    const progress = (done) => {
      if (active === controller)
        setStatus(
          "Checking public sources… " +
            done +
            " of " +
            search.urls.length +
            " complete.",
        );
    };
    progress(0);
    // A canceled/edited form owns no pending UI updates, even if an old
    // request finishes after AbortController was signaled.
    const timeout = setTimeout(() => controller.abort(), 35000);
    try {
      const response = await loadSearch(
        search,
        controller.signal,
        progress,
        request,
      );
      if (active !== controller) return;
      const count = response.filter((row) => row.data?.reports.length).length;
      if (controller.signal.aborted)
        setStatus("The search timed out. Showing all completed reports.", true);
      else
        setStatus(
          count
            ? "Reports available for " +
                count +
                " of " +
                response.length +
                " addresses."
            : "No reports returned. Check the source details below.",
        );
      renderReports(results, response, { exportFile });
      current(search);
    } catch {
      if (active === controller) {
        results.replaceChildren();
        setStatus(
          "Could not display the reports. Check the addresses and try again.",
          true,
        );
      }
    } finally {
      clearTimeout(timeout);
      if (active === controller) {
        active = null;
        busy(false);
      }
    }
  });

  // A fragment from the historical checker can prefill one domain. Do not
  // run lookups from a link, a saved search or an example button.
  if (doc.location?.hash?.startsWith("#domain=")) {
    try {
      const url = new URL(
        publicAddress(
          new URLSearchParams(doc.location.hash.slice(1)).get("domain"),
        ),
      );
      if (url.pathname === "/") {
        fill({ urls: [url.hostname] });
        return;
      }
    } catch {
      /* Ignore invalid suggestions. */
    }
  }
  example();
}

if (typeof document !== "undefined") setupDashboard(document);
