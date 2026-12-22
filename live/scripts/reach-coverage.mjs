import snapshot from "../src/data/reach-index.json" with { type: "json" };
import { domainReach } from "../src/reach.js";
let counts = {};
for (const host of Object.keys(snapshot.rows)) {
  const d = domainReach(new URL("https://" + host));
  if (!d || d.domain !== host) throw Error(host);
  const label = d.scenarios?.map((s) => s.key).join(" ") || "signals";
  const federal = d.scenarios?.find((s) => s.key === "us");
  for (const type of [
    "all",
    ...(host.endsWith(".cn") ? ["cn"] : []),
    ...(host.endsWith(".edu.cn") ? ["edu"] : []),
  ]) {
    const c = (counts[type] ??= { usRegional: 0, usFallback: 0, usPoints: 0 });
    if (federal) {
      c[federal.original ? "usFallback" : "usRegional"]++;
      if (!federal.wide && federal.estimate != null) c.usPoints++;
    }
    c[label] = (c[label] || 0) + 1;
    c.point =
      (c.point || 0) +
      Number(d.scenarios?.some((r) => !r.wide && r.estimate != null) ?? false);
  }
}
console.log(JSON.stringify(counts, null, 2));
