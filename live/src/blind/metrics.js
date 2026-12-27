// Only the hosted page loads this module. The offline file contains no
// transport or campaign code. Never read the address, count or CSV here.
import { actionCounter, channel } from "../quiz/metrics.js";
import { installCaseSharing } from "./sharing.js";

installCaseSharing(document, window);

const via = channel(window.location.search);
if (via !== "other") {
  const en = document.documentElement.lang === "en";
  const count = actionCounter(window, en);
  const link = document.getElementById("language");
  link.href = link.getAttribute("href") + "?via=" + via;
  document.getElementById("attribution").hidden = false;
  document.getElementById("lookup").addEventListener("submit", (event) => {
    if (!document.getElementById("result").hidden) count(event, "blind");
  });
  for (const button of document.querySelectorAll("#examples button"))
    button.addEventListener("click", (event) => count(event, "example"));
  const repo = "https://github.com/MounasCat/traffic-watch";
  for (const anchor of document.querySelectorAll("a"))
    if (anchor.getAttribute("href") === repo)
      anchor.addEventListener("click", (event) => count(event, "repo"));
}
