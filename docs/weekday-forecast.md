# Estimate next month's pageviews from a full month of daily counts

[Run the forecast](https://traffic-watch.verdantelm2048.chatgpt.site/en/lab#forecast) · [Replay a real month](v30.md#try-a-real-historical-forecast) · [中文说明](v30.md#中文使用说明)

Use this local forecast if you already have daily pageviews (PV) for a
complete calendar month. The model uses the last four weeks of that month.
It cannot estimate an unfamiliar site from its URL. No domain, account,
API key or target-month data is required. The module reads no files, makes no
network requests and writes nothing to browser storage.

## Prepare the input

Choose the month **covered by the daily readings**. Use one consistent
time zone and the same host and page coverage for every day. Include a
real zero as \`0\`. If a day is missing, obtain that reading before forecasting.

| Accepted layout | Rules |
| --- | --- |
| One count per line | Start on day 1 and end on the final calendar day. |
| One comma-separated line | Each comma begins a new day. Omit thousands separators. |
| Two-column CSV | Use \`YYYY-MM-DD,PV\` in ascending order. An optional first line can be \`date,pv\`. |

Counts must be non-negative decimal integers. Blank rows, extra columns,
mixed layouts, fractional values, duplicate dates and skipped days are
rejected. Undated lists can only be checked for length and numeric validity.
Use dated CSV to detect missing or repeated dates. The device's local
calendar determines whether the source month has ended.

## Calculation

The day 28 days before the first forecast date falls on the same weekday.
Starting at that position, each successive group of seven input days
receives a weight of 1, 1, 2 and 4, oldest to newest. For a weekday with
four counts \`a, b, c, d\`, the prediction is \`(a + b + 2c + 4d) / 8\`.
Repeat the resulting week until the end of the next calendar month.
Earlier input days still count in the full-month baseline.

The monthly total is rounded once to the nearest integer. An exact half
goes to the even integer, matching Python's \`round\`. For example, 318.5
becomes 318 and 4635.5 becomes 4636. Daily predictions retain eighths of a
pageview. Rounding each displayed day before adding can change the result.

The forecast assumes recent weekday patterns will continue. Holidays,
campaigns, school breaks, changes to tracking and one-off spikes can
break that assumption. It provides no calibrated interval or guaranteed
error threshold.

## Browser module

\`\`\`js
import { forecastMonth, parseDaily, weekdayError } from "./weekday-forecast.js";

const sourceMonth = "2024-02";
const text = Array(29).fill("100").join(",");
const result = forecastMonth(sourceMonth, parseDaily(text, sourceMonth));
// result.month === "2024-03"
// result.days === 31
// result.baseline === 2900
// result.estimate === 3100
// result.daily contains 31 predictions of 100 PV each.
\`\`\`

Both functions accept a third argument, a local \`Date\` or epoch milliseconds,
to fix the clock for a replay. The output includes \`sourceMonth\`. The input
array is never changed. Internal integer arithmetic preserves weighted
eighths. Inputs, monthly totals or daily results outside the safe numeric
range cause an error.

Validation raises a \`RangeError\` with a stable \`code\` and, when available,
a one-based \`line\` or \`day\` and an \`expected\` count or date. Pass it to
\`weekdayError(error, "en")\` or \`weekdayError(error, "zh-CN")\` for a message
that omits the submitted values. The codes are \`month\`, \`incomplete\`,
\`format\`, \`length\`, \`date\`, \`value\` and \`overflow\`.

## Historical replay

The browser module reproduces the [Python rule](../traffic_watch/cn_months.py)
on the original 63 eligible month pairs and on the 27 independent-panel
pairs collected in [V26](v26.md). The latter are repeated observations
from 10 sites. Each forecast uses only the immediately preceding month.

| V26 comparison | Error below 1.8× | Median error | Largest error |
| --- | ---: | ---: | ---: |
| Carry forward the previous total | 20 / 27 | 1.2644× | 3.5939× |
| Weight the last four weeks by weekday | 22 / 27 | 1.1697× | 4.1306× |

Error is the larger value divided by the smaller. The weighted approach
improved the median on this sample and had a larger worst miss. These
results require observed daily counts and belong outside URL-only accuracy
figures. Run \`node --test live/test/weekday-forecast.test.mjs\` from the
repository root to check the frozen observations and boundary cases.
