"""Verify selected site-level and domain-level 51.LA observations.

Only use a publisher's anonymous share and aggregate reports. The CLI never
takes a site ID, credential or target URL. The November numbers describe
instrumented pages, with separate notes on coverage. No analytics timezone
has been independently established for either site.
"""

import argparse
import calendar
import json
import re
import time
from datetime import date
from hashlib import sha256
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1] / "data/studies"
REPORTS = ROOT / "public-51.json"
MANIFEST_SHA256 = "7a6bf91a7866939e131918985db3d8ce4a0b523f179bd9ac2e318737f9a16ed3"
PUBLIC = {
    "byr.wiki": ("北邮人导航", "https://v6.51.la/s/jad3qpc7hrRIDA4"),
    "webgis.negiao.cn": ("WebGIS", "https://v6.51.la/s/mgk5Bj40SftrO77"),
}
LAST_MONTH = "2026-11"
START = {"byr.wiki": "2025-01", "webgis.negiao.cn": "2026-01"}
ROOT_51 = "https://v6.51.la/api/"
UA = "TrafficWatch/1.0 (public aggregate verification; github.com/MounasCat/traffic-watch)"
ALLOWED = {
    "share/site/info",
    "share/check",
    "report/trend/month/twoYearsTotal",
    "report/content/domainList",
    "report/content/domainHistoryList",
    "report/trend/list",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def integer(n, minimum=0):
    return type(n) is int and n >= minimum


def month_dates(month):
    first = date.fromisoformat(month + "-01")
    n = calendar.monthrange(first.year, first.month)[1]
    return [f"{month}-{d:02}" for d in range(1, n + 1)]


def months_for(host):
    return [
        f"{y}-{m:02}"
        for y in (2025, 2026)
        for m in range(1, 13)
        if START[host] <= f"{y}-{m:02}" <= LAST_MONTH
    ]


def month_totals(rows, host):
    found = {}
    for row in rows:
        key = row["time"]
        require(
            re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", key) and key not in found and integer(row["pv"]),
            "Invalid or duplicate month",
        )
        if key in months_for(host):
            found[key] = row["pv"]
    return dict(sorted(found.items()))


def report_days(records, dates, host=None):
    numbers = {}
    for item in records:
        stamp = item["time"]
        require(
            stamp in dates and stamp not in numbers and integer(item["pv"]),
            "Invalid or duplicate date or count",
        )
        if host and item.get("domain"):
            require(item["domain"] == host, "Domain history included another hostname")
        numbers[stamp] = item["pv"]
    require(sorted(numbers) == dates, "Incomplete series. Never impute a missing date as zero")
    return dict(sorted(numbers.items()))


def select_domain(response, host):
    rows = response["data"]
    total = response["total"]
    require(integer(total, 1) and len(rows) == min(100, total), "Incomplete first domain page")
    require(
        all(isinstance(r.get("domain"), str) and integer(r.get("pv")) for r in rows),
        "Invalid domain row",
    )
    require(len({r["domain"] for r in rows}) == len(rows), "Duplicate domain")
    named = [r["pv"] for r in rows if r["domain"] == host]
    require(len(named) == 1, "Expected the exact domain. Never group www or other aliases")
    return {
        "domainPv": named[0],
        "listedDomainsPv": sum(r["pv"] for r in rows),
        "listedDomainCount": len(rows),
        "domainReportPv": response["bean"]["pv"],
        "totalDomainCount": total,
    }


def summarize(evidence):
    host = evidence["host"]
    month = evidence["month"]
    require(host in PUBLIC and month in months_for(host), "Unrecognized site or period")
    return reconcile(evidence)


def reconcile(evidence):
    """Check one exact-host table against its calendar, independently of project totals.

    The caller must establish the identity of the host and reporting period.
    This check needs no network access or dashboard link.
    """
    host, month = evidence["host"], evidence["month"]
    fields = (
        "domainPv",
        "listedDomainsPv",
        "listedDomainCount",
        "wholePropertyPv",
        "domainReportPv",
        "totalDomainCount",
    )
    require(all(integer(evidence[k]) for k in fields), "Expected integer aggregates")
    n = evidence["totalDomainCount"]
    require(
        n > 0 and evidence["listedDomainCount"] == min(100, n), "Inconsistent domain page length"
    )
    dsum = evidence["listedDomainsPv"]
    require(
        evidence["domainPv"] <= dsum <= evidence["domainReportPv"], "Inconsistent listed totals"
    )
    if n == 1:
        require(
            evidence["domainPv"] == dsum == evidence["domainReportPv"],
            "Inconsistent sole-domain evidence",
        )
    dates = month_dates(month)
    domain = evidence["daily"]
    whole = evidence["propertyDaily"]
    for series, key in ((domain, "domainPv"), (whole, "wholePropertyPv")):
        require(
            sorted(series) == dates and all(integer(v) for v in series.values()),
            "Incomplete day labels or invalid counts",
        )
        require(
            sum(series.values()) == evidence[key],
            "Sum of daily observations disagrees with its own panel",
        )
    # Keep discrepancies intact. The provider's domain and project reports
    # need not agree even when the domain table lists just one host.
    delta = {k: domain[k] - whole[k] for k in dates if domain[k] != whole[k]} if n == 1 else None
    return {
        "month": month,
        "hostPageviews": evidence["domainPv"],
        "projectPageviews": evidence["wholePropertyPv"],
        "allDomainsPageviews": evidence["domainReportPv"],
        "domains": n,
        "days": len(dates),
        "zeroDays": [k for k in dates if domain[k] == 0],
        "projectZeroDays": [k for k in dates if whole[k] == 0],
        "hostMinusProjectByDayWhenSingleDomain": delta,
        "dailyProjectionSha256": digest(
            {"host": host, "month": month, "daily": domain, "propertyDaily": whole}
        ),
    }


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("A report moved. Review its publisher reference before proceeding")


class PublicReader:
    """Use the report viewer's public flow and discard cookies after this run."""

    def __init__(self, host):
        self.host = host
        self.name, self.url = PUBLIC[host]
        self.opener = build_opener(RejectRedirect(), HTTPCookieProcessor(CookieJar()))
        self.last_call = None

    def _post(self, path, params):
        require(path in ALLOWED, "Only predefined aggregate report routes are allowed")
        if self.last_call is not None:
            time.sleep(max(0, 4 - (time.monotonic() - self.last_call)))
        request = Request(
            ROOT_51 + path,
            data=urlencode(params).encode(),
            headers={"User-Agent": UA, "Referer": self.url},
        )
        with self.opener.open(request, timeout=30) as response:
            require(
                response.status == 200
                and response.headers.get_content_type() == "application/json",
                "Report is no longer available anonymously",
            )
            raw = response.read(2_000_001)
        self.last_call = time.monotonic()
        require(len(raw) <= 2_000_000, "Oversized aggregate response")
        body = json.loads(raw)
        require(body.get("success") is True, "Public viewer denied this report")
        return body

    def open(self):
        code = self.url.split("/")[-1]
        meta = self._post("share/site/info", {"shareCode": code})["bean"]
        require(
            meta.get("isEncrypt") == 0
            and meta.get("isOwn") == 0
            and meta.get("siteName") == self.name,
            "This is not the expected public anonymous dashboard",
        )
        self.site = meta["comId"]
        self._post("share/check", {"comId": self.site, "shareCode": code, "password": ""})

    def months(self):
        r = self._post(
            "report/trend/month/twoYearsTotal", {"comId": self.site, "pageNum": 1, "pageSize": 24}
        )
        return month_totals(r["data"], self.host)

    def _report(self, kind, dates, **extra):
        return self._post(
            "report/" + kind,
            {
                "comId": self.site,
                "startDate": dates[0],
                "endDate": dates[-1],
                "curPage": 1,
                "pageSize": 100,
                **extra,
            },
        )

    def series(self, months, project):
        dates = [day for month in months for day in month_dates(month)]
        require(
            0 < len(dates) <= 100 and all(m in project for m in months), "Unavailable report dates"
        )
        host = self.host
        monthsums = {
            m: select_domain(self._report("content/domainList", month_dates(m)), host)
            for m in months
        }
        domain = report_days(
            self._report("content/domainHistoryList", dates, domain=host)["data"], dates, host
        )
        whole = report_days(self._report("trend/list", dates)["data"], dates)
        result = []
        for month in months:
            labels = month_dates(month)
            data = {
                "host": host,
                "month": month,
                "wholePropertyPv": project[month],
                **monthsums[month],
                "daily": {d: domain[d] for d in labels},
                "propertyDaily": {d: whole[d] for d in labels},
            }
            summarize(data)
            result.append(data)
        return result


def read_manifest():
    raw = REPORTS.read_bytes()
    require(sha256(raw).hexdigest() == MANIFEST_SHA256, "Frozen report manifest changed")
    data = json.loads(raw)
    require(set(data["sites"]) == set(PUBLIC), "Unexpected site")
    for host, item in data["sites"].items():
        require(
            item["share"] == PUBLIC[host][1]
            and item["countingTimeZone"] is None
            and item["verifiedAllPages"] is False,
            "Invalid provenance or coverage label",
        )
        months = item["projectMonths"]
        require(
            list(months) == months_for(host) and all(integer(v) for v in months.values()),
            "Missing project-level months",
        )
        require(
            item["projectSha256"] == digest({"host": host, "projectMonths": months}),
            "Project checksum mismatch",
        )
        for month, record in item["auditedMonths"].items():
            require(
                record["month"] == month
                and months[month] == record["projectPageviews"]
                and record["days"] == len(month_dates(month)),
                "Summary is inconsistent",
            )
    return data


def repeat_one(host, month, item):
    require(month in item["auditedMonths"], "No frozen domain evidence for this month")
    reader = PublicReader(host)
    reader.open()
    chart = reader.months()
    require(month in chart, "Month has rolled out of the provider's live chart")
    require(all(item["projectMonths"][k] == v for k, v in chart.items()), "Monthly panel changed")
    (observation,) = reader.series([month], chart)
    require(
        summarize(observation) == item["auditedMonths"][month], "Daily or domain report changed"
    )
    print(host, month, "domain and project aggregates reproduced")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", choices=sorted(PUBLIC), help="Replay one public month")
    parser.add_argument("--month", default=LAST_MONTH)
    args = parser.parse_args()
    manifest = read_manifest()
    for host, entry in manifest["sites"].items():
        print(
            host,
            len(entry["projectMonths"]),
            "project months,",
            len(entry["auditedMonths"]),
            "audited domain months",
        )
    if args.download:
        repeat_one(args.download, args.month, manifest["sites"][args.download])
