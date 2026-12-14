// Compare by place value, not character offset. Commas, signs and units are
// static. The ones column of 999 must correspond to the last zero of 1,000.
const numberPart = /\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?/g;
const changedAt = new WeakMap();
const preferences = new WeakMap();
function prefersStill(win) {
  if (!preferences.has(win))
    preferences.set(win, win.matchMedia?.("(prefers-reduced-motion: reduce)"));
  return preferences.get(win)?.matches;
}

export function digitPlan(before, after) {
  const old = before.match(numberPart) ?? [];
  const parts = [];
  let start = 0,
    index = 0;
  for (const match of after.matchAll(numberPart)) {
    const token = match[0];
    const prev = old[index++] ?? "";
    const offset = token.indexOf(".") < 0 ? token.length : token.indexOf(".");
    const prevOffset = prev.indexOf(".") < 0 ? prev.length : prev.indexOf(".");
    if (match.index > start)
      parts.push({ text: after.slice(start, match.index) });
    const delta = prevOffset - offset;
    // A removed leading digit has no new text. Its visual layer can recede
    // without contaminating selections, clipboard data or screen reader output.
    if (delta > 0)
      parts.push({ text: "", from: prev.slice(0, delta), removed: true });
    for (let i = 0; i < token.length; i++) {
      const from = prev[i + delta] ?? "";
      const text = token[i];
      if (from === text || ((text === "." || text === ",") && from))
        parts.push({ text });
      else parts.push({ text, from });
    }
    start = match.index + token.length;
  }
  if (start < after.length) parts.push({ text: after.slice(start) });
  return parts;
}

export function setDigits(node, value) {
  const next = String(value ?? "");
  const before = String(node.textContent ?? "");
  if (before === next) return;
  const doc = node.ownerDocument;
  const win = doc?.defaultView;
  if (
    !win ||
    doc.hidden ||
    !/\d/.test(before) ||
    !/\d/.test(next) ||
    prefersStill(win) ||
    node.closest?.("[hidden]")
  ) {
    node.textContent = next;
    return;
  }
  const now = win.performance?.now() ?? Date.now();
  const rapid = now - (changedAt.get(node) ?? -Infinity) < 85;
  changedAt.set(node, now);
  // While scrubbing, never restart a long fade on every pointer event.
  // Every frame must contain a legible, actual sample.
  if (rapid) {
    node.textContent = next;
    return;
  }
  const fragment = doc.createDocumentFragment();
  let plain = "";
  const flush = () => {
    if (plain) fragment.append(doc.createTextNode(plain));
    plain = "";
  };
  for (const { text, from, removed } of digitPlan(before, next)) {
    if (from === undefined) {
      plain += text;
      continue;
    }
    flush();
    const cell = doc.createElement("span");
    cell.className = "roll-digit";
    if (removed) {
      cell.classList.add("roll-removed");
      const digits = from.replaceAll(",", "").length;
      cell.style.setProperty(
        "--span",
        "calc(" + digits + "ch + " + (from.length - digits) * 0.28 + "em)",
      );
    }
    if (from) {
      const ghost = doc.createElement("span");
      ghost.setAttribute("aria-hidden", "true");
      ghost.className = "roll-old";
      ghost.dataset.previous = from;
      cell.append(ghost);
    }
    if (text) {
      const digit = doc.createElement("span");
      digit.textContent = text;
      digit.className = "roll-new";
      cell.append(digit);
      if (!from) {
        cell.classList.add("roll-added");
        if (text === "," || text === ".")
          cell.style.setProperty("--span", ".28em");
      }
    }
    fragment.append(cell);
  }
  flush();
  node.replaceChildren(fragment);
}

// Keep rows with the same statistical meaning mounted. Don't animate between
// different models just because they happen to occupy the same table row.
export function setMetricRows(table, rows, doc) {
  const previous = Array.from(table.children);
  const next = rows.map(([label, ...metrics], index) => {
    const row = previous[index];
    if (
      row?.children[0]?.textContent === label &&
      row.children.length === metrics.length + 1
    ) {
      metrics.forEach((value, i) => setDigits(row.children[i + 1], value));
      return row;
    }
    const item = doc.createElement("tr");
    for (const value of [label, ...metrics]) {
      const cell = doc.createElement("td");
      cell.textContent = value;
      item.append(cell);
    }
    return item;
  });
  if (
    next.length !== previous.length ||
    next.some((row, i) => row !== previous[i])
  )
    table.replaceChildren(...next);
}
