import { ui, locale } from "../locale.js";
export const number = new Intl.NumberFormat(locale);
export const get = (id) => document.getElementById(id);

export function labelFor(row) {
  const url = new URL(row.url);
  return row.name + (url.pathname === "/" ? "" : url.pathname);
}
export const node = (tag, text) => {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
};
export function changeLabel(delta, rank) {
  if (delta == null) return ui("样本不足");
  if (delta === 0) return ui("持平");
  return (
    (delta > 0 ? ui("上升 ") : ui("下降 ")) +
    (rank
      ? number.format(Math.abs(delta)) + ui(" 名")
      : Math.abs(delta).toFixed(1) + "%")
  );
}
