import { channel } from "./metrics.js";
import { rounds, stage, winner } from "./page.js";

export function setupQuiz(doc, win) {
  const en = doc.documentElement.lang === "en";
  const main = doc.querySelector("#stage");
  let index = 0,
    choice = null,
    score = 0;
  const sent = new Set();
  const via = channel(win.location.search);
  function count(event, action) {
    if (
      !event.isTrusted ||
      sent.has(action) ||
      win.navigator.globalPrivacyControl ||
      win.navigator.doNotTrack === "1"
    )
      return;
    sent.add(action);
    // Failure to count an action must not block a choice or navigation.
    void win
      .fetch("/events/quiz", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ via, action, lang: en ? "en" : "zh" }),
        keepalive: true,
        credentials: "omit",
        referrerPolicy: "origin",
      })
      .catch(() => {});
  }
  function render() {
    main.innerHTML = stage(en, index, choice, score);
    main.querySelector("h1").focus();
  }
  main.addEventListener("click", (e) => {
    const picked = e.target.closest("[data-choice]");
    if (picked && choice === null) {
      choice = Number(picked.dataset.choice);
      if (winner(index) === choice) score++;
      if (index === 0) count(e, "start");
      if (index === rounds.length - 1) count(e, "finish");
      render();
    } else if (choice !== null && e.target.closest("#next")) {
      index = (index + 1) % rounds.length;
      choice = null;
      if (!index) score = 0;
      render();
    }
  });
  doc.addEventListener("click", (e) => {
    const anchor = e.target.closest("a[data-action]");
    if (anchor) count(e, anchor.dataset.action);
  });
  doc.querySelector("#invite").addEventListener("click", async (e) => {
    // Build a fresh public link, never copy incoming tags, fragments or query data.
    const url =
      win.location.origin + (en ? "/en/quiz" : "/quiz") + "?via=friend";
    const status = doc.querySelector("#copied");
    try {
      await win.navigator.clipboard.writeText(url);
      status.textContent = en ? "Quiz link copied." : "已复制挑战链接。";
      count(e, "copy");
    } catch {
      status.textContent = url;
    }
  });
}

if (typeof document !== "undefined") setupQuiz(document, window);
