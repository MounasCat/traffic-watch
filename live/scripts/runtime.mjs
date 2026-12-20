// Both the development server and integration tests run the same Worker format.
import { readFileSync } from "node:fs";
import { Miniflare } from "miniflare";
export { Response } from "miniflare";

export function runtime(
  database,
  { databaseOnly = false, variables = {}, outboundService, ...instance } = {},
) {
  const mainModule = "worker.mjs";
  const contents = databaseOnly
    ? "export default { fetch() { return new Response() } }"
    : readFileSync(new URL("../dist/server/index.js", import.meta.url), "utf8");
  const env = Object.fromEntries(
    Object.entries(variables).map(([key, value]) => [
      key,
      { type: "text", value },
    ]),
  );
  return new Miniflare({
    ...instance,
    cf: false,
    enableDevRegistry: false,
    telemetry: { enabled: false },
    workers: [
      {
        config: {
          name: "traffic-watch",
          compatibilityDate: "2025-06-17",
          env: { ...env, DB: { type: "d1", id: database } },
          exports: {},
          manifest: {
            mainModule,
            modulesRoot: process.cwd(),
            modules: { [mainModule]: { type: "esm", contents } },
          },
        },
        dev: {
          rootPath: process.cwd(),
          stripCfConnectingIp: true,
          outboundService: outboundService && {
            type: "fetcher",
            handler: outboundService,
          },
        },
      },
    ],
  });
}
