import { normalizeTarget } from "../public-url.js";

// API responses can contain third-party strings. Write them as text and only
// expose public HTTP links. This is also used for source links in exports.
export function publicLink(value) {
  try {
    const url = new URL(value);
    if (
      url.username ||
      url.password ||
      !["https:", "http:"].includes(url.protocol)
    )
      return null;
    normalizeTarget(url.origin);
    return url.href;
  } catch {
    return null;
  }
}

export function append(parent, tag, text, className) {
  const element = parent.ownerDocument.createElement(tag);
  if (className) element.className = className;
  if (text != null) element.textContent = text;
  parent.append(element);
  return element;
}

export function button(parent, text, action, className = "") {
  const node = append(parent, "button", text, className);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}

export function external(parent, text, url) {
  const href = publicLink(url);
  if (!href) return;
  const link = append(parent, "a", text);
  link.href = href;
  link.rel = "noreferrer noopener";
  link.target = "_blank";
}

export function select(parent, label, choices, onChange) {
  const wrap = append(parent, "label", null, "selector");
  append(wrap, "span", label, "visually-hidden");
  const control = append(wrap, "select");
  for (const [value, text] of choices)
    append(control, "option", text).value = value;
  control.addEventListener("change", () => onChange(control.value));
  return control;
}
