// A shared link must be reproducible without copying any form or URL data.
// Use a fixed route and one of three public case names, even for private checks.
const examples = ["publisher", "download", "abstain"];

export function installCaseSharing(doc, win) {
  const byId = (id) => doc.getElementById(id);
  const en = doc.documentElement.lang === "en";
  const feedback = byId("shareFeedback");
  const first = win.location.hash.slice(1);
  let current = examples.includes(first) ? first : "download";
  let version = 0;

  // Do this before installing metrics. Opening a link is not a case click.
  if (current !== "download") byId(current).click();
  function select(name) {
    version++;
    current = name;
    feedback.textContent = "";
  }
  for (const name of examples)
    byId(name).addEventListener("click", () => select(name));
  for (const [id, event] of [
    ["lookup", "submit"],
    ["host", "input"],
    ["reset", "click"],
    ["pv", "input"],
    ["csv", "change"],
  ])
    byId(id).addEventListener(event, () => select("download"));

  byId("shareCase").addEventListener("click", async () => {
    const route = en ? "/en/blind" : "/blind";
    const url = win.location.origin + route + "?via=friend#" + current;
    const active = ++version;
    try {
      await win.navigator.clipboard.writeText(url);
      if (active === version)
        feedback.textContent = en
          ? "Public example copied. Your inputs stay private."
          : "已复制公开案例链接，不含你的输入。";
    } catch {
      // Some browsers restrict clipboard access. Offer the same clean URL.
      if (active === version) feedback.textContent = url;
    }
  });
}
