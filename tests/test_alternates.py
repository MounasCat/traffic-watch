import unittest
from math import sqrt

from traffic_watch.cn_months import INPUT, OUTPUT, earlier_cases, summary
from traffic_watch.signal_sources import PUBLIC, load
from traffic_watch.sitemap_month import (
    fit_structure,
    forecast,
    lookup,
    read_maps,
    structure,
    training,
    without_alternates,
)

HOST = "blog.example.org"
ROOT = f"https://{HOST}/"
ENTRY = ROOT + "sitemap.xml"
A, B, C = (ROOT + path for path in ("post/a", "zh/post/a", "fr/post/a"))


def sitemap(entries):
    body = []
    for page, siblings in entries.items():
        links = "".join(
            f'<x:link rel="alternate" hreflang="{lang}" href="{href}"/>' for href, lang in siblings
        )
        body.append(f"<url><loc>{page}</loc>{links}</url>")
    return (
        '<urlset xmlns:x="http://www.w3.org/1999/xhtml">' + "".join(body) + "</urlset>"
    ).encode()


def pool():
    return training(
        load(INPUT)["sites"], load(PUBLIC / "sparse-month.json")["hosts"], structured=True
    )


class AlternatesTest(unittest.TestCase):
    def test_reciprocal_siblings_across_child_maps_are_folded_without_fetching_pages(self):
        children = [ROOT + f"sitemap-{i}.xml" for i in range(3)]
        index = "".join(f"<sitemap><loc>{u}</loc></sitemap>" for u in children)
        links = [(A, "en"), (B, "zh-Hant"), (C, "fr-FR")]
        for order in ((A, B, C), (C, B, A)):
            docs = {ENTRY: f"<sitemapindex>{index}</sitemapindex>".encode()}
            for url, page in zip(children, order, strict=True):
                docs[url] = sitemap({page: links, ROOT + "post/b": []})
            row = read_maps(HOST, ENTRY, docs.pop)
            self.assertFalse(docs)
            self.assertEqual((row["pages"], row["content"], row["directories"]), (4, 4, 3))
            self.assertEqual((row["topics"], row["parents"]), (2, 1))

    def test_unilateral_unlisted_alias_and_conflicting_groups_have_no_effect(self):
        for url in (
            B.replace(HOST, "other.org"),
            B.replace(HOST, "www." + HOST),
            B.replace(HOST, HOST + ".other.org"),
            B.replace(HOST, HOST + "@other.org"),
            B + "/",
            B + "#fragment",
            B + "?lang=zh",
            C,
        ):
            raw = sitemap({A: [(url, "zh")], B: [(A, "en")]})
            self.assertNotIn("topics", read_maps(HOST, ENTRY, {ENTRY: raw}.pop))
        for entries in (
            {A: [(B, "zh")], B: []},
            {A: [(B, "zh")], B: [(A, "x-default")]},
            {A: [(B, "zh")], B: [(A, "zh")]},
            {A: [(B, "zh")], B: [(A, "en"), (B, "fr")]},
            {A: [(B, "zh")], B: [(A, "en"), (C, "fr")], C: [(B, "zh")]},
        ):
            raw = sitemap(entries)
            self.assertNotIn("topics", read_maps(HOST, ENTRY, {ENTRY: raw}.pop))

    def test_alternate_features_only_affect_query_and_are_checked(self):
        records = pool()
        host, (snapshot, _) = next((h, v) for h, v in records.items() if "topics" in v[0])
        rows = [v for h, v in records.items() if h != host]
        raw = without_alternates(snapshot)
        distinct = dict(raw, content=snapshot["topics"], directories=snapshot["parents"])
        estimate = sqrt(fit_structure(rows, raw) * fit_structure(rows, distinct))
        self.assertAlmostEqual(fit_structure(rows, snapshot), estimate)
        stripped = [(without_alternates(s), pv) for s, pv in records.values()]
        self.assertEqual(fit_structure(list(records.values()), raw), fit_structure(stripped, raw))
        result = forecast(records, host, snapshot)
        records[host] = (snapshot, 1_000_000)
        self.assertEqual(forecast(records, "www." + host, snapshot), result)
        self.assertEqual(result["estimate"], round(estimate))
        self.assertEqual(result["unadjusted"], round(fit_structure(rows, raw)))
        for bad in (
            dict(topics=1),
            dict(parents=0),
            dict(topics=0, parents=0),
            dict(topics=True, parents=0),
            dict(topics=snapshot["content"] + 1, parents=0),
            dict(topics=1, parents=2),
        ):
            with self.assertRaises(ValueError):
                structure(raw | bad)

    def test_lookup_and_replay_match_the_production_forecast(self):
        entries = {ROOT + f"post/{i}": [] for i in range(40)}
        entries.update({A: [(B, "zh")], B: [(A, "en")]})
        docs = {ROOT: b'<a href="/post/a"></a>', ENTRY: sitemap(entries)}
        _, result = lookup(HOST, docs.pop)
        self.assertFalse(docs)
        self.assertEqual((result["pages"], result["topics"]), (42, 41))
        self.assertIn("unadjusted", result)
        data, output = load(INPUT), load(OUTPUT)
        cases = output["cases"]
        records = pool()
        for row in cases["eligible"]:
            host = row["host"]
            prediction = forecast(records, host, records[host][0])
            for key, value in prediction.items():
                if key != "sites":
                    self.assertEqual(row[key], value)
        for key in ("structure", "eligible", "earlier"):
            legacy = cases["legacy" + key.title()]
            for old, new in zip(legacy, cases[key], strict=True):
                for field in ("host", "month", "actual", "baseline", "support"):
                    self.assertEqual(old[field], new[field])
                self.assertEqual(old["estimate"], new.get("unadjusted", new["estimate"]))
        rows = earlier_cases(data["sites"], data["supplement"]["keys"], cases["legacyStructure"])
        self.assertEqual(rows, cases["legacyEarlier"])
        self.assertEqual(summary(rows), output["checks"]["legacyEarlier"])
