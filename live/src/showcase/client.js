import { ui } from "../locale.js";
import { createMotion } from "./motion.js";
import { setupPreview } from "./preview.js";
import { drawWaves } from "../aurora.js";
const get = (id) => document.getElementById(id);
const all = (selector) => Array.from(document.querySelectorAll(selector));
const listen = (el, on, fn) => el.addEventListener(on, fn);
function setupMenu(mobile) {
  const toggle = get("menu-toggle");
  const nav = get("global-nav");
  const body = document.body;
  function change(open) {
    body.classList.toggle("menu-open", open);
    nav.inert = mobile.matches && !open;
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? ui("关闭导航") : ui("打开导航"));
    for (const area of all("main, footer")) area.inert = open;
    if (open) {
      const current =
        nav.querySelector('[aria-current="page"]') ?? nav.querySelector("a");
      current.focus();
    }
  }
  listen(toggle, "click", () => change(!body.classList.contains("menu-open")));
  listen(document.querySelector(".brand"), "click", () => change(false));
  listen(nav, "click", (event) => {
    if (mobile.matches && event.target.closest("a")) change(false);
  });
  listen(document, "keydown", (event) => {
    if (event.key === "Escape" && body.classList.contains("menu-open")) {
      change(false);
      toggle.focus();
    }
  });
  const sync = () => {
    change(false);
    for (const item of all("footer details")) {
      item.open = !mobile.matches;
      item.querySelector("summary").tabIndex = mobile.matches ? 0 : -1;
    }
  };
  for (const summary of all("footer summary"))
    listen(summary, "click", (e) => {
      if (!mobile.matches) e.preventDefault();
    });
  listen(mobile, "change", sync);
  sync();
  listen(window, "hashchange", () => change(false));
  listen(window, "popstate", () => change(false));
}
function setupLineup(behavior, motion) {
  listen(get("discover"), "click", () => {
    get("lineup-title").focus({ preventScroll: true });
    get("lineup-title").scrollIntoView({
      block: "start",
      behavior: behavior(),
    });
  });
  const filters = all("[data-filter]");
  const products = all(".product");
  const track = get("lineup-track");
  for (const choice of filters)
    listen(choice, "click", () => {
      if (choice.getAttribute("aria-pressed") === "true") return;
      const animate = behavior() === "smooth";
      // Capture the visible positions first, including partially finished moves.
      const before = new Map();
      if (animate)
        for (const card of products)
          if (!card.hidden) before.set(card, card.getBoundingClientRect());
      for (const card of products) motion.stop(card);
      for (const option of filters)
        option.setAttribute("aria-pressed", String(choice === option));
      for (const card of products)
        card.hidden =
          choice.dataset.filter !== "全部" &&
          card.dataset.category !== choice.dataset.filter;
      track.scrollLeft = 0;
      if (!animate) return;
      const visible = products.filter((card) => !card.hidden);
      const positions = visible.map((card) => card.getBoundingClientRect());
      visible.forEach((card, index) => {
        const prev = before.get(card);
        const next = positions[index];
        const dx = prev ? prev.left - next.left : 0;
        const dy = prev ? prev.top - next.top : 12;
        if (prev && Math.abs(dx) < 1 && Math.abs(dy) < 1) return;
        motion.play(
          card,
          [
            { opacity: prev ? 1 : 0, translate: dx + "px " + dy + "px" },
            { opacity: 1, translate: "0 0" },
          ],
          380,
        );
      });
    });
}
function setupGallery(behavior) {
  const lane = get("stories");
  const arrows = all("[data-step]");
  const update = () => {
    arrows[0].disabled = lane.scrollLeft <= 2;
    arrows[1].disabled =
      lane.scrollLeft + lane.clientWidth >= lane.scrollWidth - 2;
  };
  function move(dir) {
    const [a, b] = lane.children;
    lane.scrollBy({
      left: (b.offsetLeft - a.offsetLeft) * dir,
      behavior: behavior(),
    });
  }
  for (const button of arrows)
    listen(button, "click", () => move(Number(button.dataset.step)));
  listen(lane, "scroll", update);
  new ResizeObserver(update).observe(lane);
  listen(lane, "keydown", (e) => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      move(e.key === "ArrowLeft" ? -1 : 1);
    }
  });
  let drag = null;
  listen(lane, "pointerdown", (e) => {
    if (
      e.pointerType !== "mouse" ||
      e.button !== 0 ||
      e.target.closest("button")
    )
      return;
    drag = { x: e.clientX, initial: lane.scrollLeft };
    lane.setPointerCapture(e.pointerId);
    lane.classList.add("dragging");
  });
  listen(lane, "pointermove", (e) => {
    if (drag) lane.scrollLeft = drag.initial + drag.x - e.clientX;
  });
  const end = () => {
    drag = null;
    lane.classList.remove("dragging");
  };
  listen(lane, "lostpointercapture", end);
  // Native horizontal wheel / Shift+wheel respects inertia and lets the
  // vertical scroll continue through this section without trapping the page.
  for (const button of all("[data-story]")) {
    const dialog = get("story-" + button.dataset.story);
    listen(button, "click", () => {
      if (behavior() === "smooth") {
        // Scale about the point on the dialog nearest its launcher.
        const rect = button.getBoundingClientRect();
        dialog.style.setProperty(
          "--from-x",
          rect.left + rect.width / 2 - window.innerWidth / 2 + "px",
        );
        dialog.style.setProperty(
          "--from-y",
          rect.top + rect.height / 2 - window.innerHeight / 2 + "px",
        );
      }
      dialog.showModal();
    });
    listen(dialog, "click", (e) => {
      if (e.target.closest("[data-dismiss],a")) dialog.close();
      else if (e.target === dialog) {
        const box = dialog.getBoundingClientRect();
        if (
          e.clientX < box.left ||
          e.clientX > box.right ||
          e.clientY < box.top ||
          e.clientY > box.bottom
        )
          dialog.close();
      }
    });
    listen(window, "hashchange", () => {
      if (dialog.open) dialog.close();
    });
  }
  update();
}
export function setupShowcase(motion) {
  const mobile = window.matchMedia?.("(max-width: 734px)");
  if (!mobile) return () => {};
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  const behavior = () => (reduce.matches ? "instant" : "smooth");
  setupMenu(mobile);
  setupPreview(document);
  motion ??= createMotion(document, reduce);
  setupLineup(behavior, motion);
  setupGallery(behavior);
  // Never leave content hidden waiting for an observer callback. Observe
  // each tile once, even if it is later detached or re-filtered.
  if ("IntersectionObserver" in window && !reduce.matches) {
    const observer = new IntersectionObserver(
      (entries) => {
        let index = 0;
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const node = entry.target;
          observer.unobserve(node);
          if (
            motion.active(node) ||
            node.contains(document.activeElement) ||
            entry.boundingClientRect.top < 0
          )
            continue;
          motion.play(
            node,
            [
              { opacity: 0, translate: "0 18px" },
              { opacity: 1, translate: "0 0" },
            ],
            420,
            Math.min(index++, 3) * 45,
          );
        }
      },
      { rootMargin: "0px 0px 40px 0px" },
    );
    for (const node of all(".section-top,.product,.reveal,.story"))
      observer.observe(node);
    listen(reduce, "change", () => {
      if (reduce.matches) observer.disconnect();
    });
  }
  const canvas = get("waves");
  const redraw = () => drawWaves(canvas);
  new ResizeObserver(redraw).observe(canvas);
  return redraw;
}
