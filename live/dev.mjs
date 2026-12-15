import { startClock } from "./scripts/clock.mjs";
import { readFile, readdir } from "node:fs/promises";
import { parseArgs } from "node:util";
import { runtime } from "./scripts/runtime.mjs";

const { values } = parseArgs({
  options: {
    clock: { type: "boolean", default: false },
    host: { type: "string" },
    port: { type: "string" },
    strictPort: { type: "boolean" },
  },
});
const instance = runtime(
  values.clock ? "traffic-watch-clock" : "traffic-watch-dev",
  {
    host: values.host ?? "127.0.0.1",
    port: Number(values.port ?? process.env.PORT ?? 3000),
    resourcePersistencePath: values.clock ? ".local/clock" : ".local",
    variables: {
      UPDATE_MODE: values.clock ? "native" : "http",
      SIMILARWEB_API_KEY: process.env.SIMILARWEB_API_KEY ?? "",
    },
  },
);
const db = await instance.getD1Database("DB");
for (const file of (await readdir("drizzle"))
  .filter((name) => name.endsWith(".sql"))
  .sort()) {
  const migration = await readFile(`drizzle/${file}`, "utf8");
  for (const sql of migration.split("--> statement-breakpoint")) {
    await db
      .prepare(sql.replace(/CREATE TABLE |CREATE INDEX /g, "$&IF NOT EXISTS "))
      .run();
  }
}
// Direct D1 access keeps long-running batches independent of inbound HTTP
// and lets Node respect the server's outbound proxy settings.
let stop;
if (values.clock) {
  const { scheduled } = await import("./src/scheduler.js");
  stop = startClock((event) =>
    scheduled(event, { DB: db, UPDATE_MODE: "native" }),
  );
}
console.log(`Ready at ${await instance.ready}`);
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.once(signal, async () => {
    await stop?.();
    await instance.dispose();
    process.exit();
  });
}
