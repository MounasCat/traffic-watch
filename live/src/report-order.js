const priority = {
  pageviews: 10,
  "audited-month": 13,
  "annual-pv": 15,
  "campus-annual": 16,
  disclosure: 32,
  "forum-counts": 31,
  visits: 20,
  "question-views": 25,
  "public-counter": 30,
  "estimated-visits": 40,
  "annual-estimate": 42,
  "counter-days": 43,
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
    ...(meta.reach ? { reach: meta.reach } : {}),
    ...(meta.profile ? { profile: meta.profile } : {}),
    ...(meta.monthlyHistory ? { monthlyHistory: meta.monthlyHistory } : {}),
    sources: meta.sources,
    targetUrl: meta.targetUrl,
    externalEstimateUrl: meta.externalEstimateUrl,
    reports: visible,
  };
}
