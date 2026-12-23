import { reportTerm } from "./report-copy.js";
import { ui } from "./locale.js";
import { sourceUrl } from "./disclosures.js";

export function add(parent, tag, text, cls) {
  const node = parent.ownerDocument.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  parent.append(node);
  return node;
}
export function link(parent, row) {
  const a = add(
    parent,
    "a",
    reportTerm(row.kind) +
      (row.page ? ui(" · 第 ") + row.page + ui(" 页") : "") +
      " ↗",
  );
  a.href = sourceUrl(row);
  a.target = "_blank";
  a.rel = "noopener noreferrer";
}
export function choices(parent, label, items) {
  const select = add(parent, "select");
  select.setAttribute("aria-label", label);
  for (const [key, text] of items) add(select, "option", text).value = key;
  return select;
}
