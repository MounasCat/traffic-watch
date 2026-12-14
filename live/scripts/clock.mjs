// Runs in the same process as the website. Align ticks to the wall clock,
// even after suspension, and catch up on startup before the first visitor.
export function startClock(
  dispatch,
  { now = Date.now, interval = 600000, log = console } = {},
) {
  let running,
    timer,
    stopped = false;
  async function tick() {
    try {
      running = dispatch({ scheduledTime: now(), cron: "*/10 * * * *" });
      const event = await running;
      if (event?.outcome && event.outcome !== "ok")
        log.error("Clock event failed", event.outcome);
    } catch (error) {
      log.error("Clock event unavailable", error.message);
    } finally {
      running = undefined;
      if (!stopped) timer = setTimeout(tick, interval - (now() % interval));
    }
  }
  void tick();
  return async () => {
    stopped = true;
    clearTimeout(timer);
    await running?.catch(() => {});
  };
}
