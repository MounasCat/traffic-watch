// Shared by the local CLI and the dashboard. Export missing results as a
// blank PV with an explicit reason, so a spreadsheet never reads them as 0.
export function historyRows(data) {
  return [
    [
      "host",
      "scope",
      "covered_hosts",
      "status",
      "month",
      "pv",
      "approximate",
      "time_zone",
      "source",
      "source_url",
      "reason",
      ...(data.scope === "counter-project" ? ["positive_days"] : []),
      ...(data.attribution ? ["attribution", "terms_url"] : []),
    ],
    ...(data.months.length ? data.months : [null]).map((row) => [
      new URL(data.url).hostname,
      data.scope,
      data.hosts.join(" "),
      data.status,
      row?.month ?? data.requestedMonth,
      row?.value,
      row?.approximate,
      data.timeZone,
      data.source,
      row?.sourceUrl,
      data.reason,
      ...(data.scope === "counter-project" ? [row?.positiveDays] : []),
      ...(data.attribution ? [data.attribution, data.termsUrl] : []),
    ]),
  ];
}
