const replayPath = /^series\/[a-zA-Z0-9_.-]+-[a-f0-9]{16}\.json$/;

export function readManifest(manifest) {
  if (manifest?.schema_version !== 2) {
    throw new Error("看板数据版本不匹配。请重新生成回放数据。");
  }
  const { benchmark, series, sources, default_series: initial } = manifest;
  if (
    !Array.isArray(series) ||
    !sources ||
    !series.some((item) => item.id === initial) ||
    series.some(
      (item) =>
        !replayPath.test(item.file) || !Object.hasOwn(sources, item.source),
    ) ||
    !benchmark?.methods?.[benchmark.default_method] ||
    !benchmark.thresholds?.includes(benchmark.operating_point)
  ) {
    throw new Error("回放文件清单不完整。请重新生成数据。");
  }
  return manifest;
}

export function readReplay(series, descriptor, benchmark) {
  const length = series?.y?.length;
  if (
    series?.id !== descriptor.id ||
    series.source !== descriptor.source ||
    !length ||
    series.t?.length !== length ||
    !Array.isArray(series.windows) ||
    Object.keys(benchmark.methods).some((method) => {
      const { expected, bands } = series.methods?.[method] ?? {};
      return (
        expected?.length !== length ||
        benchmark.thresholds.some((q) => {
          const { lo, hi, alerts } = bands?.[q] ?? {};
          return (
            lo?.length !== length ||
            hi?.length !== length ||
            !Array.isArray(alerts)
          );
        })
      );
    })
  ) {
    throw new Error(`回放文件格式有误 ${descriptor.id}`);
  }
  return series;
}
