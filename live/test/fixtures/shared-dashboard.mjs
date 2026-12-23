import { runInNewContext } from "node:vm";
import { setImmediate } from "node:timers/promises";
import { parseHTML } from "linkedom";
import worker from "../../dist/server/index.js";

export const origin = "https://watch.example.org";
export async function asset(path) {
  const DB = { prepare: () => ({ bind: () => ({ run: async () => ({}) }) }) };
  const response = await worker.fetch(
    new Request(origin + path),
    { DB },
    { waitUntil() {} },
  );
  if (!response.ok) throw Error(path + " " + response.status);
  return response.text();
}

// Linkedom does not implement HTMLSelectElement.value assignment, the first
// default option or add(). Model just those behaviors for the built client.
function selects(window) {
  const select = window.HTMLSelectElement.prototype;
  if (select.add) return;
  select.add = function (option) {
    this.append(option);
  };
  Object.defineProperty(select, "value", {
    get() {
      const option =
        this.querySelector("option[selected]") ?? this.querySelector("option");
      return option?.value ?? "";
    },
    set(value) {
      for (const option of this.querySelectorAll("option"))
        option.toggleAttribute("selected", option.value === String(value));
    },
  });
}

// Execute the shipped bundle against a fresh Worker document, using only
// in-memory history, storage and fixture responses. No browser network calls.
export async function dashboard(path, respond, mobile = false) {
  const { document, window: dom } = parseHTML(await asset(path));
  selects(dom);
  const location = new URL(path, origin);
  const history = {
    state: null,
    replaceState(state, _, url) {
      this.state = state;
      location.href = new URL(url, location).href;
    },
    pushState(...args) {
      this.replaceState(...args);
    },
  };
  const records = new Map();
  const calls = [];
  const clipboard = [];
  const downloads = [];
  const window = Object.assign(new dom.EventTarget(), {
    location,
    history,
    scrollTo() {},
    matchMedia(query) {
      return Object.assign(new dom.EventTarget(), {
        matches:
          query.includes("reduced-motion") ||
          (mobile && query.includes("max-width")),
      });
    },
    localStorage: {
      setItem(k, v) {
        records.set(k, v);
      },
      getItem(k) {
        return records.get(k) ?? null;
      },
      removeItem(k) {
        records.delete(k);
      },
    },
    navigator: {
      language: document.documentElement.lang,
      clipboard: {
        async writeText(value) {
          clipboard.push(value);
        },
      },
    },
  });
  for (const canvas of document.querySelectorAll("canvas"))
    canvas.clientWidth = 0;
  const get = (id) => document.getElementById(id);
  const fire = (target, type) => {
    const event = new dom.Event(type, { bubbles: true, cancelable: true });
    if (type === "click") event.button = 0;
    target.dispatchEvent(event);
    return event;
  };
  const env = {
    document,
    window,
    history,
    location,
    navigator: window.navigator,
    console,
    Blob,
    URL: class extends URL {
      static createObjectURL(blob) {
        downloads.push(blob);
        return "blob:" + origin + "/" + downloads.length;
      }
      static revokeObjectURL() {}
    },
    URLSearchParams,
    crypto,
    TextDecoder,
    TextEncoder,
    AbortController,
    structuredClone,
    atob,
    btoa,
    ResizeObserver: class {
      observe() {}
    },
    requestAnimationFrame: (callback) => callback(0),
    setInterval() {},
    setTimeout,
    clearTimeout,
    Option: function (text, value) {
      const option = document.createElement("option");
      option.value = String(value);
      option.textContent = text;
      return option;
    },
    async fetch(url, init) {
      const payload = init?.body ? JSON.parse(init.body) : undefined;
      calls.push([url, payload]);
      const result = await respond?.(url, payload);
      if (result === undefined) throw Error("Unexpected request " + url);
      return result instanceof Response ? result : Response.json(result);
    },
  };
  for (const file of ["/language.js", "/traffic.js"])
    runInNewContext(await asset(file), env, {
      filename: file,
      timeout: 10000,
      displayErrors: false,
    });
  await setImmediate();
  return {
    document,
    get,
    fire,
    location,
    calls,
    clipboard,
    records,
    downloads,
  };
}
