import messages from "./locales/messages.en.json" with { type: "json" };

// Only presentation code calls ui(). Reports, source IDs, filter keys, and
// saved queries keep the same values in both languages.
export const english = globalThis.document?.documentElement?.lang === "en";
export const locale = english ? "en-US" : "zh-CN";

// Templates have stable numbered slots so a translation can change word
// order. Insert values once, after lookup: never translate a URL, number or
// user-provided value as part of a sentence.
export function ui(parts, ...values) {
  const template = Array.isArray(parts);
  if (!template && (typeof parts !== "string" || !english)) return parts;
  const key = template
    ? parts.reduce((s, part, i) => s + "{" + (i - 1) + "}" + part)
    : parts;
  const copy = english && Object.hasOwn(messages, key) ? messages[key] : key;
  return template
    ? copy.replace(/\{(\d+)\}/g, (_, i) => String(values[i]))
    : copy;
}

// Keep API errors in their original language on the wire. Only messages
// displayed by the dashboard are localized, including the retry delay.
export function errorMessage(error) {
  const message = error.message;
  if (!english) return message;
  const retry = /^请求过于频繁，请在 (\d+) 秒后重试。$/.exec(message);
  if (retry) return "Too many requests. Try again in " + retry[1] + " seconds.";
  return ui(message);
}
