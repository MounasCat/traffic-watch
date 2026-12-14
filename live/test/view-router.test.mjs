import assert from "node:assert/strict";
import { test } from "node:test";
import { parseHTML } from "linkedom";
import { createRouter, internalPath, pageFor } from "../src/view-router.js";

function fixture({ transition = true, reduced = false, path = "/" } = {}) {
  const { document: doc, window: win } = parseHTML(
    '<html><body><main><div id="overview"></div><section id="watch"></section><section id="compare"></section><section id="annual"></section><section id="models"></section></main></body></html>',
  );
  const location = new URL(path, "https://test.example");
  const entries = [{ url: location.href, state: null }];
  let index = 0;
  const history = {
    scrollRestoration: "auto",
    get state() {
      return entries[index].state;
    },
    replaceState(state, _, path) {
      location.href = new URL(path, location).href;
      entries[index] = { state, url: location.href };
    },
    pushState(state, _, path) {
      entries.splice(++index);
      this.replaceState(state, _, path);
    },
    traverse(step) {
      index += step;
      location.href = entries[index].url;
      for (const name of ["popstate", "hashchange"])
        win.dispatchEvent(new win.Event(name));
    },
  };
  const rendered = [],
    flights = [],
    fallback = [];
  if (transition)
    doc.startViewTransition = (commit) => {
      let resolve;
      const effect = {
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
      flights.push(effect);
      return effect;
    };
  const reduce = new win.EventTarget();
  reduce.matches = reduced;
  win.scrollTo = ({ top }) => {
    win.scrollY = top;
  };
  const router = createRouter({
    doc,
    win,
    history,
    location,
    reduce,
    motion: { play: (node) => fallback.push(node.id) },
    render: (page, opts) => rendered.push([page, opts]),
  });
  const click = (href, props = {}) => {
    const a = doc.createElement("a");
    a.setAttribute("href", href);
    a.innerHTML = "<span>link</span>";
    doc.body.append(a);
    const event = Object.assign(
      new win.Event("click", { bubbles: true, cancelable: true }),
      { button: 0, ...props },
    );
    a.firstChild.dispatchEvent(event);
    return event.defaultPrevented;
  };
  return {
    doc,
    win,
    history,
    location,
    router,
    rendered,
    flights,
    fallback,
    reduce,
    click,
    entries,
  };
}

test("same-document links include dynamic report links and shared comparisons, never external or modified clicks", () => {
  const f = fixture({ path: "/lookup/suda.edu.cn", reduced: true });
  assert.ok(f.click("#annual"));
  assert.equal(f.location.pathname, "/");
  assert.equal(f.location.hash, "#annual");
  assert.ok(f.click("/lookup/www.suzhou.gov.cn"));
  assert.equal(f.location.pathname, "/lookup/www.suzhou.gov.cn");
  assert.ok(f.click("/#compare?site=a.cn&site=b.cn&metric=years"));
  assert.equal(pageFor(f.location), "compare");
  for (const prop of ["altKey", "shiftKey", "ctrlKey", "metaKey"])
    assert.equal(f.click("#models", { [prop]: true }), false);
  for (const href of [
    "https://gov.cn/",
    "mailto:a@example.com",
    "/api/traffic",
    "#cn-list",
    "/private",
    "/lookup/foo/path",
  ])
    assert.equal(f.click(href), false);
  for (const attr of ["target", "download"]) {
    const a = f.doc.createElement("a");
    a.setAttribute("href", "/lookup/a.org");
    a.setAttribute(attr, "_blank");
    assert.equal(internalPath({ target: a, button: 0 }, f.location), null);
  }
  assert.equal(f.entries.length, 4);
  assert.equal(f.flights.length, 0);
  assert.deepEqual(
    f.rendered.map((row) => row[0]),
    ["overview", "annual", "overview", "compare"],
  );
});

test("the outgoing view stays mounted until commit, fast tab changes only render the final choice", async () => {
  const f = fixture();
  f.click("#annual");
  assert.equal(f.rendered.length, 1);
  f.click("#models");
  const [first, next] = f.flights;
  assert.ok(first.skipped);
  next.commit();
  first.commit();
  await first.finished;
  assert.equal(f.doc.documentElement.dataset.paging, "forward");
  assert.deepEqual(
    f.rendered.map((row) => row[0]),
    ["overview", "models"],
  );
  next.end();
  await next.finished;
  assert.equal(f.doc.documentElement.dataset.paging, undefined);
  assert.equal(f.doc.documentElement.dataset.navigated, "");
});

test("each history entry restores its own scroll position, with a single render per back/forward step", async () => {
  const f = fixture();
  const finish = async (i) => {
    const t = f.flights[i];
    t.commit();
    t.end();
    await t.finished;
  };
  assert.equal(f.history.scrollRestoration, "manual");
  f.win.scrollY = 810;
  f.click("#annual");
  await finish(0);
  f.win.scrollY = 416;
  f.click("/lookup/a.cn");
  await finish(1);
  f.win.scrollY = 96;
  f.history.traverse(-1);
  await finish(2);
  assert.equal(f.win.scrollY, 416);
  f.history.traverse(-1);
  await finish(3);
  assert.equal(f.win.scrollY, 810);
  f.history.traverse(1);
  await finish(4);
  assert.equal(f.win.scrollY, 416);
  f.history.traverse(1);
  await finish(5);
  assert.equal(f.win.scrollY, 96);
  assert.equal(f.flights.length, 6);
  assert.equal(f.rendered.length, 7);
});

test("a stale lookup cannot overwrite a pending route; unavailable snapshots and reduced motion still navigate", async () => {
  const f = fixture({ path: "/lookup/a.cn" });
  f.click("#watch");
  f.router.replace("/lookup/other.cn");
  assert.equal(f.location.hash, "#watch");
  f.reduce.matches = true;
  f.reduce.dispatchEvent(new f.win.Event("change"));
  await f.flights[0].finished;
  assert.equal(f.rendered.at(-1)[0], "watch");
  f.reduce.matches = false;
  f.doc.startViewTransition = () => {
    throw new Error("snapshot unavailable");
  };
  f.click("#models");
  assert.equal(f.rendered.at(-1)[0], "models");
  assert.equal(f.doc.documentElement.dataset.paging, undefined);
  const simple = fixture({ transition: false });
  simple.click("#annual");
  assert.deepEqual(simple.fallback, ["annual"]);
  simple.router.go("/lookup/abc.com", { inline: true });
  assert.equal(simple.fallback.length, 1);
});

test("reselecting the active page keeps it mounted and preserves copy-link state", () => {
  const f = fixture({ reduced: true });
  f.click("#compare");
  f.router.replace("/#compare?site=suda.edu.cn&site=nju.edu.cn");
  f.click("/#compare?site=suda.edu.cn&site=nju.edu.cn");
  assert.equal(f.entries.length, 2);
  assert.equal(f.rendered.length, 2);
});
