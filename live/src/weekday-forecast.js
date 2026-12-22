// Local calendar-month replay of traffic_watch.cn_months.previous_case.
// Inputs stay in memory. There are no provider, browser storage or DOM calls.

const messages = {
  month: [
    "Select a calendar month in YYYY-MM format.",
    "请选择自然月，格式为 YYYY-MM。",
  ],
  incomplete: [
    "Use a completed calendar month. This month and future months are unavailable.",
    "请使用已经结束的完整自然月，不能使用当月或未来月份。",
  ],
  format: [
    "Use one count per line, one comma-separated line, or a date,pv CSV. Remove blank rows and extra columns.",
    "请用每行一个数、单行逗号分隔或 date,pv 双列 CSV，去掉空行和多余列。",
  ],
  length: [
    "Provide exactly one count for every day of the selected month.",
    "请填写所选月份每一天的浏览量，每天一个数。",
  ],
  date: [
    "Dates must start on day 1 and follow in order without gaps or duplicates.",
    "请从所选月份的 1 日开始，按日期连续填写，不可缺日或重复。",
  ],
  value: [
    "Daily pageviews must be non-negative whole numbers without thousands separators.",
    "每日浏览量必须是非负整数，请勿使用千位分隔符。",
  ],
  overflow: [
    "The counts or forecast exceed the safe numeric range.",
    "浏览量或预测结果超出可安全计算的数值范围。",
  ],
};

export function weekdayError(error, locale = "en") {
  const zh = /^zh(?:[-_]|$)/i.test(locale);
  const code = Object.hasOwn(messages, error?.code) ? error.code : "format";
  const message = messages[code][zh ? 1 : 0];
  if (code === "length" && Number.isInteger(error.expected))
    return zh
      ? "所选月份有 " + error.expected + " 天，请按日期逐日填写浏览量。"
      : "The selected month has " +
          error.expected +
          " days. Provide one count for each day.";
  if (
    code === "date" &&
    Number.isInteger(error.line) &&
    /^\d{4}-\d{2}-\d{2}$/.test(error.expected)
  )
    return zh
      ? "第 " +
          error.line +
          " 行的日期应为 " +
          error.expected +
          "，请检查缺日或重复日期。"
      : "Line " +
          error.line +
          " should have date " +
          error.expected +
          ". Check for gaps or duplicates.";
  if (Number.isInteger(error?.line))
    return (
      (zh ? "第 " + error.line + " 行。" : "Line " + error.line + ". ") +
      message
    );
  return message;
}

function fail(code, details = {}) {
  const error = Object.assign(new RangeError(), { code, ...details });
  error.message = weekdayError(error);
  throw error;
}

const pad = (n) => String(n).padStart(2, "0");

function monthDays(year, month) {
  if (month === 2) {
    const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
    return leap ? 29 : 28;
  }
  return [4, 6, 9, 11].includes(month) ? 30 : 31;
}

function calendar(month, now) {
  if (typeof month !== "string" || !/^\d{4}-(?:0[1-9]|1[0-2])$/.test(month))
    fail("month");
  const [y, m] = month.split("-").map(Number);
  const current = new Date(now);
  if (!y || !Number.isFinite(current.getTime()) || month === "9999-12")
    fail("month");
  // Only the completion check depends on local time. Never add 24 hours to
  // local midnight to enumerate days across a daylight saving transition.
  if (y * 12 + m >= current.getFullYear() * 12 + current.getMonth() + 1)
    fail("incomplete");
  const nextYear = m === 12 ? y + 1 : y;
  const nextMonth = m === 12 ? 1 : m + 1;
  return {
    length: monthDays(y, m),
    month: String(nextYear).padStart(4, "0") + "-" + pad(nextMonth),
    days: monthDays(nextYear, nextMonth),
  };
}

const max = BigInt(Number.MAX_SAFE_INTEGER);
function baseline(daily, length) {
  if (!Array.isArray(daily) || daily.length !== length)
    fail("length", { expected: length });
  let sum = 0n;
  // An array with holes has a length but is still incomplete.
  for (let i = 0; i < length; i++) {
    const value = daily[i];
    if (!Object.hasOwn(daily, i) || !Number.isInteger(value) || value < 0)
      fail("value", { day: i + 1 });
    if (!Number.isSafeInteger(value)) fail("overflow", { day: i + 1 });
    sum += BigInt(value);
  }
  if (sum > max) fail("overflow");
  return Number(sum);
}

function cell(raw, line) {
  const value = raw.trim();
  if (!value || value === '""') fail("format", { line });
  if (!value.includes('"')) return value;
  // Dates and ungrouped decimal counts never need embedded commas or quotes.
  if (!/^"[^"]+"$/.test(value)) fail("format", { line });
  return value.slice(1, -1);
}

function count(value, line) {
  if (!/^\d+$/.test(value)) fail("value", { line });
  const number = Number(value);
  if (!Number.isSafeInteger(number)) fail("overflow", { line });
  return number;
}

/** Parse a full month of PV. Keep genuine zeroes and reject missing cells. */
export function parseDaily(text, month, now = Date.now()) {
  const { length } = calendar(month, now);
  if (typeof text !== "string" || !text.length) fail("format");
  // One optional header and one terminating newline are valid. Limit splits
  // so that accidentally pasting a large spreadsheet cannot allocate all rows.
  const lines = text.replace(/^\uFEFF/, "").split(/\r\n?|\n/, length + 3);
  if (lines.at(-1) === "") lines.pop();
  if (!lines.length) fail("format");
  let daily;
  if (lines.length === 1) {
    daily = lines[0]
      .split(",", length + 1)
      .map((value) => count(cell(value, 1), 1));
  } else if (!lines.some((row) => row.includes(","))) {
    daily = lines.map((row, i) => count(cell(row, i + 1), i + 1));
  } else {
    daily = [];
    for (const [i, row] of lines.entries()) {
      const fields = row.split(",", 3);
      if (fields.length !== 2) fail("format", { line: i + 1 });
      const [date, value] = fields.map((field) => cell(field, i + 1));
      if (
        i === 0 &&
        date.toLowerCase() === "date" &&
        value.toLowerCase() === "pv"
      )
        continue;
      if (daily.length >= length) fail("length", { expected: length });
      const expected = month + "-" + pad(daily.length + 1);
      if (date !== expected) fail("date", { line: i + 1, expected });
      daily.push(count(value, i + 1));
    }
  }
  baseline(daily, length);
  return daily;
}

// Python round() uses the nearest even integer at a half. Keep exact eighths
// through the final sum, including when intermediate weighted counts exceed
// Number.MAX_SAFE_INTEGER. Never round individual days before calculating it.
function roundEighths(total) {
  const whole = total / 8n;
  const remainder = total % 8n;
  const up = remainder > 4n || (remainder === 4n && whole % 2n === 1n);
  return Number(up ? whole + 1n : whole);
}

/** Predict the next calendar month using only the preceding full month. */
export function forecastMonth(sourceMonth, daily, now = Date.now()) {
  const { length, month, days } = calendar(sourceMonth, now);
  const prior = baseline(daily, length);
  // The first retained observation is exactly 28 days before the first
  // forecast day. Matching weekday positions therefore need no date offset.
  const history = daily.slice(-28).map(BigInt);
  const week = Array.from(
    { length: 7 },
    (_, i) =>
      history[i] + history[i + 7] + 2n * history[i + 14] + 4n * history[i + 21],
  );
  let total = 0n;
  const forecast = Array.from({ length: days }, (_, i) => {
    const eighths = week[i % 7];
    total += eighths;
    const value = Number(eighths);
    if (BigInt(value) !== eighths) fail("overflow");
    return value / 8;
  });
  if (total > max * 8n) fail("overflow");
  return {
    sourceMonth,
    month,
    days,
    baseline: prior,
    estimate: roundEighths(total),
    daily: forecast,
  };
}
