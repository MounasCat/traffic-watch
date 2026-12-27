// A short, closed vocabulary shared by the client and Worker. We never
// persist referring URLs, free text, hostnames, answers, scores or user IDs.
export const channels = [
  "github",
  "release",
  "directory",
  "friend",
  "community",
  "registry",
  "other",
];
export const actions = [
  "start",
  "finish",
  "record",
  "dashboard",
  "copy",
  "lookup",
  "compare",
  "evidence",
  "blind",
  "repo",
  "example",
];

// The dashboard and benchmark collect no interaction counts for untagged visits.
export function needsChannel(action) {
  const tagged = ["lookup", "compare", "evidence", "blind", "repo", "example"];
  return tagged.includes(action);
}

export function channel(search) {
  const params = new URLSearchParams(search);
  const tags = params.getAll("via");
  // Some public directories strip the landing path and set their own tag.
  // Only an exact known label can supply a category. Never parse referrer URLs.
  const refs = params.getAll("ref");
  if (tags.length === 0 && refs.length === 1 && refs[0] === "realrank.lol")
    return "directory";
  return tags.length === 1 && channels.includes(tags[0]) ? tags[0] : "other";
}

// Count one trusted interaction of each kind per document. The caller never
// passes a URL, query, choice, report or user identifier to the counter.
export function actionCounter(win, en) {
  const sent = new Set();
  const via = channel(win.location.search);
  return function count(event, action) {
    if (
      !event?.isTrusted ||
      !actions.includes(action) ||
      (needsChannel(action) && via === "other") ||
      sent.has(action) ||
      win.navigator?.globalPrivacyControl ||
      win.navigator?.doNotTrack === "1" ||
      typeof win.fetch !== "function"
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
  };
}
