import { ui } from "./locale.js";
import { selectReports } from "./report-order.js";

// Either half can succeed even if the other request times out.
export async function loadReports(ask, url, onPartial) {
  const load = async (scope) => {
    const data = await ask("/api/traffic", {
      url,
      scope,
      ...(scope === "traffic" ? { includeHistory: true } : {}),
    });
    if (data.status === "ready") onPartial(data);
    return data;
  };
  const [main, refs] = await Promise.allSettled([
    load("traffic"),
    load("references"),
  ]);
  if (main.status === "rejected" && refs.status === "rejected")
    throw main.reason;
  const data = main.value ?? refs.value;
  const sources = [
    ...(main.value?.sources ?? [
      { source: ui("流量查询"), status: "unavailable" },
    ]),
    ...(refs.value?.sources ?? [
      { source: ui("参考数据"), status: "unavailable" },
    ]),
  ];
  const retry = sources.some((row) => row.status === "unavailable");
  return selectReports(
    { ...data, sources, status: retry ? "retry" : data.status },
    [...(main.value?.reports ?? []), ...(refs.value?.reports ?? [])],
  );
}
