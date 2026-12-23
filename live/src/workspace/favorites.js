import { errorMessage, ui } from "../locale.js";
import { trafficTarget } from "../traffic.js";
import { isCurrent } from "../periods.js";
import { download } from "../export.js";
import { comparisonPath } from "./links.js";
import { watchReading, weekDelta, dropAlert } from "./metrics.js";
import { get, number, node, changeLabel, labelFor } from "./presentation.js";

export function setupFavorites({
  ask,
  storage,
  lookup,
  active,
  navigate,
  collect,
}) {
  let watchGeneration = 0;
  const savedKey = "traffic-watch.favorites.v1";
  let favorites = [];
  try {
    const saved = JSON.parse(storage?.getItem(savedKey) ?? "[]");
    favorites = saved
      .filter((row) => trafficTarget(row.url).href === row.url)
      .slice(0, 12);
  } catch {}
  const persist = () => storage?.setItem(savedKey, JSON.stringify(favorites));
  function updateStar(url) {
    const saved = favorites.some((row) => row.url === url);
    get("star").setAttribute("aria-pressed", String(saved));
    get("star").textContent = saved ? ui("已关注") : ui("关注");
  }
  async function remove(item) {
    if (item.expires) await ask("/api/watch", { id: item.id, remove: true });
    favorites = favorites.filter((row) => row.id !== item.id);
    persist();
  }
  get("star").onclick = async () => {
    const data = active();
    if (!data) return;
    const url = data.targetUrl ?? data.url;
    const button = get("star");
    button.disabled = true;
    try {
      const saved = favorites.find((row) => row.url === url);
      if (saved) await remove(saved);
      else {
        if (!storage) throw new Error(ui("请启用浏览器本地存储。"));
        if (favorites.length >= 12)
          throw new Error(ui("最多可关注 12 个网址。"));
        const item = { url, id: crypto.randomUUID() };
        const rank = data.reports.find((r) => r.listing);
        if (rank?.listing.history?.length) {
          try {
            Object.assign(item, await ask("/api/watch", { id: item.id, url }));
          } catch {}
        }
        favorites.push(item);
        persist();
      }
      updateStar(active()?.targetUrl ?? active()?.url);
      get("message").textContent = saved
        ? ui("已取消关注。")
        : ui("已加入本机的关注列表。");
    } catch (error) {
      get("message").textContent = errorMessage(error);
    } finally {
      button.disabled = false;
    }
  };
  const threshold = get("watch-limit");
  const pvLimit = get("watch-pv-limit");
  try {
    pvLimit.value = storage?.getItem("pv-limit") || "20";
    threshold.value = storage?.getItem("rank-limit") || "500";
  } catch {}
  let weekly = [];
  const chosen = new Set();
  function updateSelection() {
    get("compare-watch").disabled = chosen.size < 2 || chosen.size > 4;
    get("compare-watch").textContent = chosen.size
      ? ui("对比已选网站（") + chosen.size + ui("）")
      : ui("对比已选网站");
  }
  get("compare-watch").onclick = () => {
    navigate(comparisonPath([...chosen]));
  };
  async function refreshWatch() {
    const request = ++watchGeneration;
    const entries = [...favorites];
    for (const url of chosen)
      if (!entries.some((item) => item.url === url)) chosen.delete(url);
    updateSelection();
    get("watch-status").textContent = entries.length
      ? ui("正在更新…")
      : ui("查询网站后点击「关注」，在这里查看每周变化。");
    // Commit all refreshed rows together. Leave the last complete list in place.
    const cards = [];
    get("export-week").disabled = true;
    let failures = 0,
      alerts = 0;
    weekly = [
      [
        ui("网址"),
        ui("指标"),
        ui("结束日"),
        ui("最新值"),
        ui("变化"),
        ui("对比周期"),
        ui("下降阈值"),
        ui("单位"),
        ui("提醒"),
        ui("来源"),
      ],
    ];
    for (let i = 0; i < entries.length; i += 3) {
      const rows = await collect(entries.slice(i, i + 3).map((row) => row.url));
      if (request !== watchGeneration) return;
      rows.forEach((row, index) => {
        const item = entries[i + index];
        const delta = weekDelta(row.history, true);
        const freshRank = isCurrent(Date.parse(row.date), Date.now());
        const alert = dropAlert(delta, threshold.value, freshRank);
        const reading = watchReading(row);
        const pvAlert = dropAlert(
          reading?.change,
          pvLimit.value,
          reading?.fresh,
        );
        if (row.failed) failures++;
        if (alert || pvAlert) alerts++;
        const card = node("article", "");
        card.className = "panel watch-card";
        const title = node("button", labelFor(row));
        title.onclick = () => lookup(row.url);
        const change = node(
          "strong",
          row.rank
            ? ui("第 ") +
                number.format(row.rank) +
                ui(" 名 · ") +
                changeLabel(delta, true)
            : ui("无排名记录"),
        );
        if (alert) {
          change.className = "negative";
          change.textContent += ui(" · 触发提醒");
        }
        if (row.rank && !freshRank) change.textContent += ui(" · 历史记录");
        if (alert || pvAlert) card.className += " needs-attention";
        const until =
          item.expires > Date.now()
            ? ui("排名跟踪至 ") +
              new Date(item.expires).toISOString().slice(0, 10)
            : ui("打开列表时更新");
        const cancel = node("button", ui("取消关注"));
        cancel.onclick = async () => {
          try {
            await remove(item);
            updateStar(active()?.targetUrl);
            refreshWatch();
          } catch (e) {
            get("watch-status").textContent = errorMessage(e);
          }
        };
        card.append(title);
        if (reading) {
          const value = node(
            "strong",
            number.format(reading.value) + " " + reading.label,
          );
          const difference = node(
            "p",
            reading.basis +
              " · " +
              changeLabel(reading.change, false) +
              (pvAlert ? ui(" · 触发提醒") : ""),
          );
          if (pvAlert) difference.className = "negative";
          card.append(
            value,
            difference,
            node(
              "small",
              reading.source +
                ui(" · 截至 ") +
                reading.end +
                (reading.fresh ? "" : ui(" · 历史记录")),
            ),
          );
          weekly.push([
            row.url,
            reading.label,
            reading.end,
            reading.value,
            changeLabel(reading.change, false),
            reading.basis,
            pvLimit.value,
            "%",
            pvAlert
              ? ui("已触发")
              : !reading.fresh
                ? ui("历史记录")
                : reading.change == null
                  ? ui("样本不足")
                  : ui("未触发"),
            reading.source,
          ]);
        } else {
          card.append(
            node(
              "p",
              row.failed
                ? ui("本次查询失败，请稍后重试。")
                : ui("暂无公开 PV 数据"),
            ),
          );
        }
        if (row.rank) {
          if (reading) change.className += " secondary-rank";
          card.append(
            change,
            node("small", "Tranco · " + row.date + " · " + until),
          );
          weekly.push([
            row.url,
            ui("全球排名"),
            row.date,
            row.rank,
            changeLabel(delta, true),
            ui("较 7 天前"),
            threshold.value,
            ui("名"),
            alert
              ? ui("已触发")
              : !freshRank
                ? ui("历史记录")
                : delta == null
                  ? ui("样本不足")
                  : ui("未触发"),
            "Tranco",
          ]);
        } else if (!reading)
          weekly.push([
            row.url,
            row.failed ? ui("查询失败") : ui("暂无可比数据"),
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
          ]);
        const label = node("label", "");
        label.className = "watch-choice";
        const box = node("input", "");
        box.type = "checkbox";
        box.checked = chosen.has(row.url);
        box.setAttribute("aria-label", ui("对比 ") + labelFor(row));
        box.onchange = () => {
          if (box.checked && chosen.size === 4) {
            box.checked = false;
            get("watch-status").textContent = ui("最多同时对比 4 个网站。");
            return;
          }
          if (box.checked) chosen.add(row.url);
          else chosen.delete(row.url);
          updateSelection();
        };
        label.append(box, node("span", ui("选入对比")));
        card.append(label, cancel);
        cards.push(card);
      });
    }
    get("watch-list").replaceChildren(...cards);
    if (entries.length)
      get("watch-status").textContent =
        ui("已查询 ") +
        entries.length +
        ui(" 个网址 · ") +
        alerts +
        ui(" 个触发提醒") +
        (failures ? " · " + failures + ui(" 个查询异常") : "") +
        ui("。提醒仅在此页面显示。");
    get("export-week").disabled = !entries.length;
  }
  get("export-week").onclick = () => download(weekly, "weekly-report");
  get("refresh-watch").onclick = refreshWatch;
  threshold.onchange = pvLimit.onchange = () => {
    if (!threshold.reportValidity() || !pvLimit.reportValidity()) return;
    try {
      storage?.setItem("rank-limit", threshold.value);
      storage?.setItem("pv-limit", pvLimit.value);
    } catch {}
    refreshWatch();
  };

  return { updateStar, refreshWatch };
}
