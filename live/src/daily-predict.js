import { ui } from "./locale.js";
import model from "./data/daily-model.json" with { type: "json" };

export const sectors = {
  business: ui("企业与财经"),
  education: ui("教育"),
  motor: ui("汽车"),
  news: ui("新闻与媒体"),
  science: ui("科技"),
  shop: ui("电商"),
  town: ui("地方门户"),
};
export const example = (group) =>
  Object.hasOwn(model.examples, group) ? model.examples[group] : null;

export function dailyForecast(group, days) {
  if (
    !model.groups.includes(group) ||
    !Array.isArray(days) ||
    days.length !== 3 ||
    !days.every(
      (row) =>
        Array.isArray(row) &&
        row.length === 2 &&
        row.every((n) => Number.isSafeInteger(n) && n > 0) &&
        row[0] <= row[1],
    )
  )
    return {
      error: ui("请填写连续三天的正整数，每天的 PV 不能少于访问次数。"),
    };
  if (days.some((row) => row.some((n, i) => n > model.limits[group][i])))
    return { error: ui("输入超过该行业训练样本的规模范围，暂不外推。") };
  const v = days.map((r) => Math.log(r[0])),
    p = days.map((r) => Math.log(r[1]));
  const x = [
    p[2],
    p[1],
    p[0],
    ...v,
    ...p.map((value, i) => value - v[i]),
    p[2] - p[1],
    p[1] - p[0],
    ...model.groups.map((g) => Number(g === group)),
  ].map(Math.fround);
  let sum = 0;
  for (const [splits, leaves] of model.trees) {
    let index = 0;
    for (let i = 0; i < splits.length; i++) {
      const [column, border] = splits[i];
      if (x[column] > border) index |= 1 << i;
    }
    sum += leaves[index];
  }
  const estimate = Math.max(
    1,
    Math.round(days[2][1] * Math.exp(model.bias + model.scale * sum)),
  );
  return { estimate };
}
