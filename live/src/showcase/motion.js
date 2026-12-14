// One owner per surface. Interruptions start from the visible position.
// Request completion and focus management never depend on an animation event.
const ease = "cubic-bezier(.16,1,.3,1)";
export function createMotion(doc, reduce) {
  const flights = new Map();
  const canMove = () => !reduce?.matches && !doc.hidden;
  function stop(node) {
    flights.get(node)?.cancel();
    flights.delete(node);
  }
  function stopAll() {
    for (const node of flights.keys()) stop(node);
  }
  reduce?.addEventListener?.("change", () => {
    if (reduce.matches) stopAll();
  });
  doc.addEventListener?.("visibilitychange", () => {
    if (doc.hidden) stopAll();
  });
  function play(node, frames, duration, delay = 0) {
    stop(node);
    if (!canMove() || !node?.animate) return;
    const flight = node.animate(frames, {
      duration,
      delay,
      easing: ease,
      fill: "backwards",
    });
    flights.set(node, flight);
    const done = () => {
      if (flights.get(node) === flight) flights.delete(node);
    };
    flight.onfinish = flight.oncancel = done;
  }

  function relocate(node, change) {
    if (!canMove() || !node?.animate) return change();
    const first = node.getBoundingClientRect();
    stop(node);
    change();
    const last = node.getBoundingClientRect();
    if (
      !first.width ||
      !last.width ||
      first.bottom <= 0 ||
      first.top >= doc.documentElement.clientHeight
    )
      return;
    const dx = first.left - last.left;
    const dy = first.top - last.top;
    if (Math.abs(dx) + Math.abs(dy) < 1) return;
    play(
      node,
      [{ translate: dx + "px " + dy + "px" }, { translate: "0 0" }],
      440,
    );
  }
  function revealReport(report, first) {
    if (!canMove() || !report.querySelectorAll) return;
    const targets = report.querySelectorAll(
      first
        ? ".report-header, #report-panel > :not([hidden])"
        : "#report-panel > :not([hidden])",
    );
    const visible = Array.from(targets).filter((node) => {
      const box = node.getBoundingClientRect();
      return (
        box.width &&
        box.bottom > 0 &&
        box.top < doc.documentElement.clientHeight + 80
      );
    });
    let step = 0;
    for (const node of visible) {
      play(
        node,
        [
          { opacity: 0, translate: "0 12px" },
          { opacity: 1, translate: "0 0" },
        ],
        360,
        Math.min(step++, 3) * 44,
      );
    }
  }
  return {
    play,
    stop,
    active: (node) => flights.has(node),
    relocate,
    revealReport,
  };
}
