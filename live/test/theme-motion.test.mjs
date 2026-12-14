import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { runInNewContext } from "node:vm";
import { parseHTML } from "linkedom";
import { initTheme } from "../src/theme.js";

const boot = readFileSync(
  new URL("../src/theme-init.js.txt", import.meta.url),
  "utf8",
);
function fixture({ saved, dark = false, reduce = false, enabled = true } = {}) {
  const choices = ["system", "light", "dark"];
  const { document, window } = parseHTML(
    "<html><body>" +
      choices
        .map((c) => '<button data-theme-choice="' + c + '"></button>')
        .join("") +
      "</body></html>",
  );
  const root = document.documentElement;
  const media = (matches) =>
    Object.assign(new window.EventTarget(), {
      matches,
      set(value) {
        this.matches = value;
        this.dispatchEvent(new window.Event("change"));
      },
    });
  const darkPreference = media(dark);
  const reducedMotion = media(reduce);
  const changes = [];
  const transitions = [];
  const storage = {
    getItem: () => saved,
    setItem: (_, value) => {
      saved = value;
    },
  };
  runInNewContext(boot, {
    document,
    window: { matchMedia: () => darkPreference },
    localStorage: storage,
  });
  const initial = root.dataset.palette;
  if (enabled)
    document.startViewTransition = (commit) => {
      let resolve;
      const transition = {
        commit,
        finished: new Promise((r) => {
          resolve = r;
        }),
        end() {
          resolve();
        },
        skipTransition() {
          this.skipped = true;
          resolve();
        },
      };
      transitions.push(transition);
      return transition;
    };
  initTheme(root, document.querySelectorAll("button"), {
    darkPreference,
    reducedMotion,
    storage,
    onChange: (palette) => changes.push(palette),
  });
  return {
    root,
    initial,
    transitions,
    changes,
    darkPreference,
    reducedMotion,
    saved: () => saved,
    choose: (choice) =>
      document.querySelector('[data-theme-choice="' + choice + '"]').click(),
    current: () =>
      document.querySelector('button[aria-pressed="true"]').dataset.themeChoice,
  };
}

test("first paint uses the saved palette, and equivalent choices only move the thumb", () => {
  const f = fixture({ saved: "light" });
  assert.equal(f.initial, "light");
  f.choose("system");
  f.choose("system");
  assert.equal(f.current(), "system");
  assert.equal(f.root.dataset.theme, undefined);
  assert.equal(f.transitions.length, 0);
  assert.deepEqual(f.changes, ["light", "light"]);
});

test("system changes update the palette and chart in one callback unless overridden", async () => {
  const f = fixture({ dark: true });
  assert.equal(f.initial, "dark");
  f.darkPreference.set(false);
  const [t] = f.transitions;
  assert.equal(f.root.dataset.palette, "dark");
  t.commit();
  assert.deepEqual(f.changes, ["dark", "light"]);
  assert.equal(f.root.dataset.palette, "light");
  assert.equal(f.current(), "system");
  t.end();
  await t.finished;
  assert.equal(f.root.dataset.switching, undefined);
  f.choose("light");
  f.darkPreference.set(true);
  assert.equal(f.root.dataset.palette, "light");
  assert.equal(f.transitions.length, 1);
});

test("a skipped update callback cannot overwrite the latest click or clear a newer transition", async () => {
  const f = fixture({ saved: "dark" });
  f.choose("light");
  f.choose("dark");
  f.choose("system");
  const [old, latest] = f.transitions;
  assert.ok(old.skipped);
  latest.commit();
  old.commit();
  await old.finished;
  assert.equal(f.root.dataset.switching, "");
  assert.equal(f.current(), "system");
  assert.equal(f.saved(), "system");
  assert.equal(f.root.dataset.palette, "light");
  latest.end();
  await latest.finished;
  assert.equal(f.root.dataset.switching, undefined);
});

test("reduced motion, missing support and snapshot failures never block theme selection", () => {
  for (const options of [
    { reduce: true },
    { enabled: false },
    {},
    { hidden: true },
  ]) {
    const f = fixture(options);
    if (!Object.keys(options).length)
      f.root.ownerDocument.startViewTransition = () => {
        throw Error("unavailable");
      };
    if (options.hidden) f.root.ownerDocument.hidden = true;
    f.choose("dark");
    assert.equal(f.root.dataset.palette, "dark");
    assert.equal(f.saved(), "dark");
    assert.equal(f.transitions.length, 0);
    assert.equal(f.root.dataset.switching, undefined);
  }
});

test("enabling reduced motion while switching finishes the requested change", async () => {
  const f = fixture();
  f.choose("dark");
  const [t] = f.transitions;
  f.reducedMotion.set(true);
  await t.finished;
  t.commit();
  assert.ok(t.skipped);
  assert.deepEqual(f.changes, ["light", "dark"]);
  assert.equal(f.root.dataset.switching, undefined);
});
