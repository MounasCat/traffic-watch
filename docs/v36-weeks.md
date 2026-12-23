# V36 · How much does a single busy week matter?

[URL benchmark](v36.md) · [Incomplete reports](v36-validation.md)

## Method fixed before the cross-provider comparison

Only a complete prior month with a positive pageview count for each
calendar day qualifies. Repeat each of its last four weeks for the length
of the next month, respecting weekdays. Average the resulting totals with
weights 1, 1, 2 and 4, oldest to newest. Round the result to the nearest
integer with ties to even. This is the original weekday prediction.

For the experiment, keep the closest integer to that prediction whose
error is **strictly below 1.8×** for all four hypothetical totals. If
none exists, retain the original forecast for scoring. A conflict never
removes a row. No future daily value, hostname, provider, ICP flag or
structural input enters either forecast. This rule was explored on
already published Umami observations. Keep every original score.

Before scoring a separate group, fix these controls to the three other
publisher series listed below with daily numbers in the repository.
Use the publishers’ calendars. Plausible and Simple Analytics use UTC+8.
The original protocol incorrectly said that all three shared that zone.
Baidu's reporting zone was never disclosed. Keep the three named
properties and rule unchanged. Use all adjacent months with positive counts on every
date in both calendars. Xuanwo uses Plausible, CUGER uses Baidu Tongji
and GiWiFi uses Simple Analytics. Check monthly totals and calendar
lengths. Never bridge a gap. Report counts below the threshold, median,
P90 and maximum by property, with a combined row for context. Ties at
1.8× miss. Repeated months are dependent. These are known properties
and the observations are already public, so the comparison cannot
establish how accurately the product handles a new URL. Do not promote
the experiment to the default based on this comparison.
