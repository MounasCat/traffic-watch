const priority = {
  pageviews: 10,
  "annual-pv": 15,
  visits: 20,
  "question-views": 25,
  "public-counter": 30,
  "estimated-visits": 40,
  downloads: 45,
  model: 50,
  repository: 55,
  rank: 70,
  popularity: 75,
  "origin-rank": 72,
  backlinks: 76,
  experience: 80,
  references: 85,
  archive: 90,
  registration: 95,
};

export function selectReports(meta, candidates) {
  const visible = [
    ...new Map(
      candidates.filter(Boolean).map((report) => [report.source, report]),
    ).values(),
  ].sort((a, b) => (priority[a.metric] ?? 100) - (priority[b.metric] ?? 100));
  if (!visible.length) return { ...meta, reports: [] };
  return {
    ...visible[0],
    sources: meta.sources,
    targetUrl: meta.targetUrl,
    externalEstimateUrl: meta.externalEstimateUrl,
    reports: visible,
  };
}
