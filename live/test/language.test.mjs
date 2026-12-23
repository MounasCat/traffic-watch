import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import { landingPage, setupLanguage } from "../src/language.js";

test("only the home with no explicit destination follows saved choice, then browser language", () => {
  const locate = (path) => new URL(path, "https://example.org");
  for (const locale of ["zh", "zh-CN", "zh-Hant", "zh-TW", "zh-HK", ""]) {
    assert.equal(landingPage(locate("/"), null, locale), null);
  }
  for (const locale of ["en-GB", "fr", "es-ES", "ja"]) {
    assert.equal(landingPage(locate("/"), null, locale), "/en");
    assert.equal(landingPage(locate("/"), "zh-CN", locale), null);
  }
  assert.equal(landingPage(locate("/"), "en", "zh"), "/en");
  for (const tag of ["?ref=realrank.lol", "?via=directory"]) {
    assert.equal(landingPage(locate("/" + tag), null, "en-US"), "/en" + tag);
    assert.equal(landingPage(locate("/" + tag), "zh-CN", "en-US"), null);
  }
  for (const path of [
    "/?lang=zh",
    "/?ref=realrank.lol&lang=zh",
    "/?via=directory&url=example.org",
    "/?ref=realrank.lol#compare",
    "/en?ref=realrank.lol",
    "/#compare",
    "/#site=example.org",
    "/?url=example.org",
    "/lookup/example.org",
    "/challenge",
    "/guide",
    "/en",
    "/en/dashboard",
    "/en/guide",
    "/en/challenge",
  ]) {
    assert.equal(landingPage(locate(path), "en", "en-US"), null, path);
  }
});

test("explicit language choices work even if storage is blocked", () => {
  const { document, window } = parseHTML(
    '<html><body><a href="/?lang=zh" data-language="zh-CN">中文</a></body></html>',
  );
  const storage = new Map();
  const win = {
    localStorage: {
      getItem: (key) => storage.get(key),
      setItem: (key, value) => storage.set(key, value),
    },
    location: new URL("https://example.org/en"),
    navigator: { language: "en-US" },
  };
  setupLanguage(document, win);
  const click = () =>
    document.querySelector("a").dispatchEvent(new window.Event("click"));
  click();
  assert.deepEqual([...storage.values()], ["zh-CN"]);
  Object.defineProperty(win, "localStorage", {
    get() {
      throw new Error("Blocked");
    },
  });
  setupLanguage(document, win);
  click();
  assert.equal(
    landingPage(
      new URL(document.querySelector("a").href, win.location),
      null,
      "en-US",
    ),
    null,
  );
});
