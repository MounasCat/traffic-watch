# Traffic Watch

[English documentation](README.md) · [简体中文](README.zh-CN.md)

[Try V40 on two real cases](https://traffic-watch.verdantelm2048.chatgpt.site/en/blind?via=github) · [Check a monthly total offline](https://traffic-watch.verdantelm2048.chatgpt.site/traffic-watch-check-v40.html) · [Estimate a new URL](docs/v40.md) · [Volunteer a domain](https://github.com/MounasCat/traffic-watch/issues/23)

The same model missed by 1.15× on a publisher and 2,041.73× on a download site. Read [the source audit](docs/v40-portal.md) and [how holding out a whole collection source affected model selection](docs/v40-activity.md). The smaller errors on historical data do not establish performance on sites with private traffic reports.

[Check 238 historical site-months and 16 follow-up leads](docs/v40-validation.md). The historical replay covers 45 hosts and counts repeated months separately. [Try one estimate across 13 months](https://traffic-watch.verdantelm2048.chatgpt.site/en/stability?via=github).

[Download the offline MCP package](https://github.com/MounasCat/traffic-watch/releases/download/v40/traffic-watch-v40.mcpb) · [Use the HTTP API](docs/api.md) · [Verify the downloads](https://github.com/MounasCat/traffic-watch/releases/download/v40/SHA256SUMS)

Explore public pageviews, trends, [annual reports](https://traffic-watch.verdantelm2048.chatgpt.site/en#annual) and [model tests](https://traffic-watch.verdantelm2048.chatgpt.site/en#models) in the [English dashboard](https://traffic-watch.verdantelm2048.chatgpt.site/en). [Compare up to four sites](https://traffic-watch.verdantelm2048.chatgpt.site/en#compare), reopen [saved comparisons](https://traffic-watch.verdantelm2048.chatgpt.site/en/compare) or use the [snapshot checker](https://traffic-watch.verdantelm2048.chatgpt.site/en/check). Read the [traffic guide](https://traffic-watch.verdantelm2048.chatgpt.site/en/guide) or [check your estimate](https://traffic-watch.verdantelm2048.chatgpt.site/en/challenge) against your own analytics.

[Owner tools](https://traffic-watch.verdantelm2048.chatgpt.site/en/lab) check up to 20 public sites in one batch. The [forecast tool](https://traffic-watch.verdantelm2048.chatgpt.site/en/lab#forecast) uses a complete month of daily pageviews and runs locally. [Try an example or use the offline package](docs/v30.md).

[Test the estimates on 16 small sites](https://traffic-watch.verdantelm2048.chatgpt.site/en/benchmark?via=github) or [try the three-question quiz](https://traffic-watch.verdantelm2048.chatgpt.site/en/quiz?via=github). Review the [V36 measurements and limitations](docs/v36.md) and [offline MCP tools](docs/mcp.md).

[Follow-up on incomplete reports](docs/v36-validation.md) · [How a single week affects an estimate](docs/v36-weeks.md)

## Run locally

See [installation and offline use](README.md#run-locally).

## Query the API

See the [HTTP API and MCP examples](README.md#query-the-api).

## How accurate are URL-only estimates?

Read the [benchmarks and limitations](README.md#how-accurate-are-url-only-estimates).

## Self-hosting

Follow the [Cloudflare Workers and D1 instructions](README.md#self-hosting).

## Reproduce and contribute

See [development and contributions](README.md#reproduce-and-contribute).
