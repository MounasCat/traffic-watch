// Leave the active shape on the parent. Updating labels or replacing report
// cards must not throw away its old geometry while a transition is running.
export function positionIndicator(group) {
  const selected = group.querySelector(
    '[aria-pressed="true"], [aria-current="page"]',
  );
  if (!selected || !selected.offsetWidth) {
    delete group.dataset.gliding;
    return;
  }
  const box = [
    selected.offsetLeft,
    selected.offsetTop,
    selected.offsetWidth,
    selected.offsetHeight,
  ];
  for (const [i, key] of ["x", "y", "w", "h"].entries()) {
    const name = "--choice-" + key;
    const value = box[i] + "px";
    if (group.style.getPropertyValue(name) !== value)
      group.style.setProperty(name, value);
  }
  group.dataset.gliding = "";
}

function setupIndicators(doc, win) {
  if (!win.MutationObserver || !win.ResizeObserver) return;
  const groups = doc.querySelectorAll(
    ".page-tabs,.theme-switch,.filters,#available-reports,.examples",
  );
  for (const group of groups) {
    const measure = () => positionIndicator(group);
    const size = new win.ResizeObserver(measure);
    const observe = () => {
      size.disconnect();
      size.observe(group);
      for (const child of group.children) size.observe(child);
      measure();
    };
    const changes = new win.MutationObserver((records) => {
      if (records.some((record) => record.type === "childList")) observe();
      else measure();
    });
    changes.observe(group, {
      attributes: true,
      subtree: true,
      childList: true,
      attributeFilter: ["aria-current", "aria-pressed"],
    });
    observe();
  }
}

// Old engines cannot interpolate ::details-content. Keep native <summary>
// semantics, measure both intrinsic heights and allow reversal mid-flight.
export function setupDisclosure(details, reduce) {
  const summary = details.querySelector("summary");
  if (!summary || !details.animate) return;
  let active = null;
  function settle() {
    if (!active) return;
    const { animation, open } = active;
    active = null;
    animation.cancel();
    details.open = open;
    delete details.dataset.folding;
  }
  reduce?.addEventListener?.("change", () => {
    if (reduce.matches) settle();
  });
  summary.addEventListener("click", (event) => {
    if (
      event.defaultPrevented ||
      reduce?.matches ||
      event.target.closest?.("a,button,input")
    )
      return;
    event.preventDefault();
    const open = !(active?.open ?? details.open);
    const height = details.offsetHeight;
    active?.animation.cancel();
    details.open = open;
    const end = details.offsetHeight;
    details.open = true;
    details.dataset.folding = open ? "open" : "close";
    const animation = details.animate(
      [{ height: height + "px" }, { height: end + "px" }],
      {
        duration: open ? 330 : 270,
        easing: "cubic-bezier(.2,.85,.25,1)",
        fill: "both",
      },
    );
    active = { animation, open };
    animation.onfinish = () => {
      if (active?.animation === animation) settle();
    };
  });
  return settle;
}

// Only the thin rim of the masthead responds to a nearby light. Coalesce
// pointer input, never sample the background or run an idle animation loop.
export function setupRimLight(bar, win, reduce) {
  if (!bar || !win.requestAnimationFrame) return;
  const flat = win.matchMedia?.(
    "(prefers-reduced-transparency: reduce), (prefers-contrast: more), (forced-colors: active)",
  );
  let frame = null;
  let x, y;
  function clear() {
    if (frame !== null) win.cancelAnimationFrame(frame);
    frame = null;
    delete bar.dataset.lit;
  }
  function draw() {
    frame = null;
    const rect = bar.getBoundingClientRect();
    const left = Math.round(x - rect.left);
    const top = Math.round(y - rect.top);
    // The mobile menu is a fixed descendant outside the bar.
    if (left < 0 || top < 0 || left > rect.width || top > rect.height)
      return clear();
    bar.style.setProperty("--light-origin", left + "px " + top + "px");
    bar.dataset.lit = "";
  }
  function track(event) {
    if (reduce?.matches || flat?.matches) return;
    x = event.clientX;
    y = event.clientY;
    if (frame === null) frame = win.requestAnimationFrame(draw);
  }
  bar.addEventListener("pointerdown", track);
  bar.addEventListener("pointermove", track);
  bar.addEventListener("pointerup", (event) => {
    if (event.pointerType !== "mouse") clear();
  });
  bar.addEventListener("pointerleave", clear);
  bar.addEventListener("pointercancel", clear);
  win.addEventListener?.("blur", clear);
  reduce?.addEventListener?.("change", clear);
  flat?.addEventListener?.("change", clear);
}

export function setupFeedback(doc, win, reduce) {
  setupIndicators(doc, win);
  setupRimLight(doc.getElementById("masthead"), win, reduce);
  if (
    !win.CSS?.supports?.(
      "(interpolate-size: allow-keywords) and selector(details::details-content) and (transition-behavior: allow-discrete)",
    )
  ) {
    for (const details of doc.querySelectorAll("details"))
      setupDisclosure(details, reduce);
  }
}

// Keep the native range for touch, keyboard, value and accessibility. Only the
// visual track eases between inputs. Forced-colors users keep native rendering.
export function syncRange(input) {
  const track = input.parentElement;
  if (!track?.classList?.contains("scrubber")) return;
  const min = Number(input.min),
    span = Number(input.max) - min;
  const fraction = span > 0 ? (Number(input.value) - min) / span : 0;
  track.hidden = input.hidden;
  track.style.setProperty(
    "--fraction",
    String(Math.max(0, Math.min(1, fraction))),
  );
}
