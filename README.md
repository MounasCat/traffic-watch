<div align="center">

# Traffic Watch

English · [简体中文](README.zh-CN.md)

**An open-source website traffic checker for public pageviews and estimates.**

[![Checks](https://github.com/MounasCat/traffic-watch/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MounasCat/traffic-watch/actions/workflows/ci.yml)
[![License MIT](https://img.shields.io/badge/code-MIT-24735c)](LICENSE)
[![OpenAPI 3.1](https://img.shields.io/badge/OpenAPI-3.1-3867a6)](live/src/server/openapi.json)
[![GitHub release](https://img.shields.io/github/v/release/MounasCat/traffic-watch)](https://github.com/MounasCat/traffic-watch/releases/latest)

[Open dashboard](https://traffic-watch.verdantelm2048.chatgpt.site/en?via=github) · [Check an estimate](https://traffic-watch.verdantelm2048.chatgpt.site/en/blind?via=github) · [Run locally](#run-locally) · [API & MCP](#query-the-api) · [Self-host](#self-hosting)

</div>

Enter a domain to see how many pages people viewed, which hosts the count includes and who published it. When public counts are missing, Traffic Watch shows an estimated range or explains why the evidence is too limited. You can check your own site without uploading private analytics.

## One model, two very different errors

A publisher reported 2,018 pageviews for November 2026. The model estimated 2,316. A software site with just 11 URLs in its sitemap reported 206,215 pageviews. The same model estimated 101.

[**Check both cases in your browser**](https://traffic-watch.verdantelm2048.chatgpt.site/en/blind?via=github) · [See the original predictions and reports](docs/v40.md) · [Compare 16 earlier sites](https://traffic-watch.verdantelm2048.chatgpt.site/en/benchmark?via=github)

[![The two reported counts compared to URL-only estimates for November 2026](live/src/blind-en.jpg)](https://traffic-watch.verdantelm2048.chatgpt.site/en/blind?via=github)

| What you have | Where to start |
| --- | --- |
| A domain | [Search the dashboard](https://traffic-watch.verdantelm2048.chatgpt.site/en?via=github) for public records, estimates and source links. |
| Your own monthly PV | [Download the offline checker](https://traffic-watch.verdantelm2048.chatgpt.site/traffic-watch-check-v40.html) and compare a total or 30 days of CSV locally. It includes 564 host records, including abstentions. |
| A site outside the snapshot | [Get the Python app](https://github.com/MounasCat/traffic-watch/releases/download/v42/traffic-watch-url-v42.pyz) and [check its dependencies and usage](docs/v40.md#how-to-check-your-own-site). The app reads permitted public HTML and sitemaps from your machine. |
| An MCP client | [Install the offline package](https://github.com/MounasCat/traffic-watch/releases/download/v42/traffic-watch-v42.mcpb) to check, compare and trace historical numbers. [Setup](docs/mcp.md) requires Node.js 24 or later. |

**Help measure the error.** We saved 169 estimates and eight abstentions for 177 mainland candidates. No eligible private reports have been matched yet. [Volunteer a public homepage](https://github.com/MounasCat/traffic-watch/issues/23) before disclosing any counts. Keep private data and credentials out of the issue.

[Traffic guide](https://traffic-watch.verdantelm2048.chatgpt.site/en/guide) · [Owner tools](https://traffic-watch.verdantelm2048.chatgpt.site/en/lab) · [Sitemap experiment](docs/v39.md) · [Release checksums](https://github.com/MounasCat/traffic-watch/releases/download/v42/SHA256SUMS)

## How to read a report

Try these domains in the [snapshot checker](https://traffic-watch.verdantelm2048.chatgpt.site/en/check). The historical snapshot keeps the examples reproducible.

| Domain | What the result means |
| --- | --- |
| [www.nasa.gov](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/estimates?url=www.nasa.gov) | The US Digital Analytics Program reported **223,443 pageviews** for this host from November 11 through December 10, 2026. |
| [pengs.top](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/estimates?url=pengs.top) | A public counter recorded **2,301 pageviews** in November 2026 across the root domain and www. |
| [blog.diqigan.cn](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/estimates?url=blog.diqigan.cn) | A sitemap model estimates **3,269 pageviews** for November 2026. The wide range of 524 to 11,862 shows how uncertain the result is. |

A visitor can make several visits and load many pages. Compare pageviews for the same dates and hosts. The [English guide](https://traffic-watch.verdantelm2048.chatgpt.site/en/guide) walks through a real annual report and a rolling 30-day window.

The [English dashboard](https://traffic-watch.verdantelm2048.chatgpt.site/en) and [Chinese dashboard](https://traffic-watch.verdantelm2048.chatgpt.site/?lang=zh) share the same charts, examples and controls. Explore [hourly trends](https://traffic-watch.verdantelm2048.chatgpt.site/en/lookup/zh.wikipedia.org), [annual reports](https://traffic-watch.verdantelm2048.chatgpt.site/en#annual), [watchlists](https://traffic-watch.verdantelm2048.chatgpt.site/en#watch) and [model tests](https://traffic-watch.verdantelm2048.chatgpt.site/en#models). Switch languages in the header to keep the current public report or shared comparison.

**Explore monthly pageviews.** Open [35 months of Chinese Wikipedia](https://traffic-watch.verdantelm2048.chatgpt.site/en/lookup/zh.wikipedia.org) or [a counter with gaps](https://traffic-watch.verdantelm2048.chatgpt.site/en/lookup/www.moecard.app). Select a bar to compare with the preceding month and the same month a year earlier. Download the full series and source links as CSV. The [V36 archive](docs/v36.md#what-entered-the-monthly-archive) and [history API](docs/api.md) cover 28,633 monthly observations across 1,108 reporting units. A missing month stays unknown.

**Check a list or forecast next month.** Use [owner tools](https://traffic-watch.verdantelm2048.chatgpt.site/en/lab) to check up to 20 sites against your analytics and export CSV. Only the hostnames go to the snapshot service. For a [monthly forecast](https://traffic-watch.verdantelm2048.chatgpt.site/en/lab#forecast), enter a completed month of daily pageviews. The forecast and optional historical backtest run locally. [Try a real month](docs/v30.md#try-a-real-historical-forecast)

[Compare up to four sites](https://traffic-watch.verdantelm2048.chatgpt.site/en#compare) by metric and date. To reopen previously saved searches, use [Saved comparisons](https://traffic-watch.verdantelm2048.chatgpt.site/en/compare). It starts with an archived Wikipedia example. Choose **US agencies** and select **Analyze** to compare two host reports and export a CSV. [How comparisons handle gaps and aliases](docs/v28.md)

## Run locally

Use Node.js 24.x (24.5 or later). Basic queries need no API keys. The development server sets up a local D1 database.

```sh
git clone https://github.com/MounasCat/traffic-watch.git
cd traffic-watch
npm --prefix live ci
npm run dev
```

Wait for `Ready at`, then open the [English dashboard](http://127.0.0.1:3000/en), [Chinese dashboard](http://127.0.0.1:3000/?lang=zh) or [snapshot checker](http://127.0.0.1:3000/en/check). Reports with supported metrics can be exported as PNG cards with their date, scope and source. The hosted demo and release archives may lag behind this branch.

**Check your own site.** Open the [English self-check](https://traffic-watch.verdantelm2048.chatgpt.site/en/challenge), look up your domain and select the same dates and hosts in your analytics. The hosted service receives the domain. Your actual pageview count stays in your browser. Review the redacted summary before [sharing feedback](https://github.com/MounasCat/traffic-watch/issues/new?template=site-check-en.yml).

**Work offline.** Download the `traffic-watch-check-v*.zip` file from the [latest release](https://github.com/MounasCat/traffic-watch/releases/latest) or run `npm --prefix live run build:check`. Keep the HTML files in the same folder. Open `traffic-watch-en.html` for a single search, `traffic-watch-check-en.html` for a self-check or `traffic-watch-batch-en.html` for batch checks and forecasts. Open `traffic-watch-check-url.html` to reconcile November 2026 reports and explore how the cutoff changes the historical score. Your domain and counts stay on your device.

## Query the API

In a second terminal, try a measured count, a model estimate, and a report with sources.

```sh
BASE=http://127.0.0.1:3000
curl -fsS "$BASE/api/v1/estimates?url=pengs.top"
curl -fsS "$BASE/api/v1/structure?url=ameow.xyz"
curl -fsS "$BASE/api/v1/estimates?url=blog.diqigan.cn"
curl -fsS "$BASE/api/v1/traffic" -H 'Content-Type: application/json' \
  --data '{"url":"www.suzhou.gov.cn","scope":"traffic"}'
```

The first request returns **2,301 pageviews** for November 2026 across `pengs.top` and `www.pengs.top`. The second returns an estimate of **3,269**, with a range of **524–11,862**. Both use a fixed snapshot. Always read the reporting period, and preserve missing values as unknown.

| Endpoint | What it does |
| --- | --- |
| `GET` or `POST /api/v1/estimates` | Looks up a domain or homepage in the bundled snapshot without contacting third parties. Calendar months and rolling 30-day windows are labeled separately. |
| `POST /api/v1/estimates/batch` | [Compare up to 20 homepages](docs/v29.md) in one snapshot request. Matching periods and sources are grouped separately. |
| `GET` or `POST /api/v1/history` | [Complete calendar months](docs/v31.md) with sources, host scope and time zone. Filter by `month=YYYY-MM` or omit it for all available months. |
| `GET` or `POST /api/v1/structure` | Read a saved URL-only estimate for one exact host. Missing or insufficient evidence is explicit. The original point and later comparisons have distinct fields. |
| `GET` or `POST /api/v1/traffic` | Returns reports by source, including time series, rankings, annual disclosures, and anomaly flags. This query may contact upstream providers. |
| `GET /api/v1/openapi.json` | Returns the [OpenAPI 3.1 definition](live/src/server/openapi.json) for the running service. |
| `POST /mcp` | Use `query_traffic` for live reports, `compare_pageviews` for lists, `monthly_pageviews` for calendar months and `estimate_from_structure` for archived URL-only estimates. |

Use only public URLs. The dashboard, HTTP API, and MCP share a budget of 60 units per client and 600 per deployment per UTC minute. Each distinct hostname in a batch costs one unit. On HTTP 429, wait for the number of seconds in `Retry-After`. See the [HTTP examples](docs/api.md) and [MCP handshake](docs/mcp.md).

To process a private list, run the [local batch client](docs/v29.md#work-offline) after installing the live dependencies. It makes no network requests.

```sh
printf '%s\n' www.nasa.gov www.nih.gov blog.diqigan.cn | node live/scripts/batch.mjs --csv
```

## How accurate are URL-only estimates?

**[V42 paired test](docs/v42.md)** compares four ways to estimate an unfamiliar homepage. In the checker open the 45-site replay, choose **Hide target sitemaps**, then **Already missing a map**. See how much of the apparent gain survives on those six hosts.

**[V41 for sites without a sitemap](docs/v41.md)** uses archive links on the same homepage. Try `--inventory-check` locally. With maps hidden, 16 of 45 estimates came within 1.8×, up from 14. On the six sites originally missing a map both methods scored 3/6.

**[V40 research results](docs/v40-activity.md).** We tried multiple formulas on the same 45 historical sites. The selected formula came within 1.8× on 30. Holding out an entire source before choosing a formula brought this to 24/45. Five estimates in the first check missed by at least 5×. The V37 point remains primary. [Change the cutoff and compare models](https://traffic-watch.verdantelm2048.chatgpt.site/en/blind?via=github#replay).

[Does the same estimate work in other months?](https://traffic-watch.verdantelm2048.chatgpt.site/en/stability?via=github) In 38 sites with repeated measurements, 13 changed too much for a single daily rate to stay below 1.8× every month. We also checked 16 public leads. None supplied a new eligible calendar. [Reproduce the study](docs/v40-validation.md).

**V36 results.** Page structure alone came within a factor of 1.8 on 5 of 16 new sites. A separate test of the full URL workflow could use a public counter for the previous month. It hit the target on 3 of 4 sites and missed the fourth by 12.28×. [Read the evaluation](docs/v36.md) or [compare the same four sites](https://traffic-watch.verdantelm2048.chatgpt.site/en/benchmark?method=automatic&paired=1&via=github).

[Follow-up on low-traffic sites](docs/v36-validation.md) · See how the CLI handles missing dates and compare predictions with 42 historical months from a Chinese campus wiki. [Check how much a single week can change the forecast](docs/v36-weeks.md). These checks are separate from the four-site test.

For each held-out website, we divide the larger of its estimated and measured PV counts by the smaller. A perfect match scores 1. The table counts errors **strictly below 1.8×** for November 2026.

| Study | Total sites | Eligible for an estimate | Below 1.8× |
| --- | ---: | ---: | ---: |
| [French publishers, five folds by domain](docs/v32.md) | 171 | 161 under the dashboard's display rules | 142 |
| [Small Chinese-language sites, one site held out at a time](docs/monthly.md) | 12 | 8 with usable sitemap evidence | 8 |
| [New Chinese-language sites, all held out](docs/v26.md#english-summary) | 12 | 9 with usable sitemap evidence | 2 |
| [16 new Chinese-language sites, first structural rule](docs/v36.md) | 16 | 16 | 5 |
| [URL and any discoverable prior, overlapping subset](docs/v36.md#november-2026-results) | 4 | 4 | 3 |

The [V32 market model](docs/v32.md) reduced median error from 1.280× to 1.254× and P90 from 1.918× to 1.861× on the same 161 publishers. When applied to a different population of US federal sites, the count below 1.8× dropped from 92 to 90 out of 181. The US scenario keeps its separate calibration.

In the two early sitemap studies, counting missing estimates as misses on the original sample gives **8 out of 12**. On the new sites it gives **2 out of 12**. We kept the original model because the candidate increased median error from 2.31× to 2.45×. Some features were collected after the target month. The original samples informed model selection.

The [V26 source audit](docs/v26.md#english-summary) covers 43 complete site-months across 15 new hosts. With [five campus and product observations](docs/v30-evidence.md#english-summary) and [45 earlier months](docs/v33.md), the public counter library covers **172 complete site-months across 30 sites**. Replaying frozen forecasts for six external sites gave 8 of 18 earlier months below 1.8×. These months repeat domains. The campus guide and robotics team subsite each have their own scope. University-wide traffic remains unknown. When an exact public measurement is available, it takes priority and is excluded from model scores. The [annual government audit](docs/v25.md#english-summary) covers a different period and population. [More studies and limitations](docs/studies.md)

The [US federal study](docs/v27.md) uses a rolling 30-day window. In a separate research check across 181 domains, 106 estimates were below 1.8×, up from 99. After calibration, 164 intervals covered the reported PV. Every interval returned by the display model in this test was too wide to show a single estimate. On 18 additional domains with weaker matching evidence, only one estimate met the threshold.

## Self-hosting

Use a Cloudflare account with Workers and D1 access. Check your plan's Worker size and database limits before deploying. For a **new deployment**, open a separate terminal in the repository root after installing the dependencies above.

```sh
cd live
cp -n wrangler.example.toml wrangler.toml
npx wrangler login
npx wrangler d1 create traffic-watch
```

Set `database_id` in the existing `[[d1_databases]]` block in `wrangler.toml` to the returned ID. Keep the binding named `DB`. For an existing deployment, skip the setup above and use your existing configuration and database. Run the following from `live/` to apply migrations and publish.

```sh
npx wrangler d1 migrations apply DB --remote
npx wrangler deploy
```

After deployment, run `node scripts/check-deployment.mjs https://your-domain.example` from `live/` with your own HTTPS origin. This checks OpenAPI, ten public pages, their language links, the sitemap, both social images, dashboard and owner tools assets, two monthly archives, two individual snapshots and a batch comparison. It uses six quota units and needs no credentials.

The [template](live/wrangler.example.toml) enables a scheduled check every ten minutes. Visit `/api/updates/status` on your deployment to inspect refresh activity. Keep optional provider credentials in server-side secrets and enable only data you have permission to display publicly. Review the [deployment guide](live/README.md) and [security notes](SECURITY.md).

## Reproduce and contribute

- **Rebuild optional training environments** in a fresh Python 3.12 virtual environment when upgrading to V24.1. Update pip, then follow the [annual](docs/china.md) or [precision](docs/precision.md) steps. Optional training libraries are unnecessary for normal lookups, offline checks and replay. See the [dependency notes](docs/v24.md#可选训练环境升级).
- **Replay recorded data** with Python 3.12. Download the `traffic-watch-v*.zip` asset from [Releases](https://github.com/MounasCat/traffic-watch/releases/latest), extract it, and run `python -m traffic_watch serve --port 3001` from the project root. GitHub's automatic source archives omit the replay data.
- **Explore the code** in the [Worker routes](live/src/worker.js), [estimate adapter](live/src/server/estimates.js), [domain models](live/src/reach.js), and [Python and Spark pipeline](traffic_watch/).
- **Contribute** via a feature branch and pull request. From the repository root with both sets of dependencies installed (`npm ci` and `npm --prefix live ci`), run `npm run verify`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the Python 3.12 and Java 21 tests. Report security concerns [privately](SECURITY.md).

Original code and accompanying software documentation are [MIT licensed](LICENSE). Retain the copyright and license notice when redistributing them. Datasets, snapshots, and third-party materials have their own terms, which may restrict commercial use. Check the [data sources](docs/data-sources.md) and [copyright notice](COPYRIGHT.md) before reuse.
