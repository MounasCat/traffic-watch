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
export const actions = ["start", "finish", "record", "dashboard", "copy"];
export function channel(search) {
  const tags = new URLSearchParams(search).getAll("via");
  return tags.length === 1 && channels.includes(tags[0]) ? tags[0] : "other";
}
