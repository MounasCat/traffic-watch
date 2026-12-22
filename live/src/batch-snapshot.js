import { normalizeTarget, Problem } from "./public-url.js";

// Use exact hostnames as the cache key. The HTTP scheme and fragments do not
// identify a different monthly count. The www host and a bare host might.
export function batchHosts(values, maximum = 20) {
  if (!Array.isArray(values) || !values.length || values.length > maximum)
    throw new Problem(
      `请提供 1 至 ${maximum} 个域名或首页。 / Expected 1–${maximum} homepages.`,
    );
  return values.map((input, index) => {
    if (typeof input === "string" && input.length <= 512) {
      try {
        const url = normalizeTarget(input.trim().split(/[?#]/u, 1)[0]);
        if (url.pathname === "/") return url.hostname;
      } catch (error) {
        if (!(error instanceof Problem)) throw error;
      }
    }
    // The rejected value could be a credential or a private path.
    throw new Problem(
      `第 ${index + 1} 项不是公开域名或首页。 / Invalid public homepage at position ${index + 1}.`,
    );
  });
}

export function comparisons(items) {
  const groups = new Map();
  function include(index, identity, basis, model, period, value) {
    const status = items[index].status;
    const key = JSON.stringify([
      status,
      basis,
      model,
      period.kind,
      period.start,
      period.end,
    ]);
    if (!groups.has(key))
      groups.set(key, { status, basis, model, period, bySite: new Map() });
    const { bySite } = groups.get(key);
    // The same publisher may answer to two host aliases. Keep both lookup
    // results but give the publisher only its first position in a comparison.
    if (!bySite.has(identity)) bySite.set(identity, { index, value });
  }
  items.forEach(({ domain, observation, estimates }, index) => {
    if (observation) {
      const { hosts, source, period, value } = observation;
      if (hosts.length === 1)
        include(index, hosts[0], source, null, period, value);
      return;
    }
    for (const row of estimates) {
      // A point with scope or quality warnings is still visible on its own
      // terms. It cannot silently become a position in a list of peers.
      if (row.value !== null && row.flags.length === 0)
        include(index, domain, row.basis, row.model, row.period, row.value);
    }
  });
  return [...groups.values()]
    .filter((g) => g.bySite.size >= 2)
    .map(({ bySite, ...group }) => ({
      ...group,
      entries: [...bySite.values()].sort(
        (a, b) => b.value - a.value || a.index - b.index,
      ),
    }));
}

export function batchReport(hosts, snapshot) {
  const cache = new Map();
  const counts = { measured: 0, estimated: 0, unavailable: 0 };
  const items = hosts.map((host) => {
    if (!cache.has(host)) {
      const item = snapshot(new URL("https://" + host + "/"));
      cache.set(host, item);
      counts[item.status]++;
    }
    return cache.get(host);
  });
  return {
    requested: hosts.length,
    uniqueHosts: cache.size,
    counts,
    items,
    comparisons: comparisons(items),
  };
}
