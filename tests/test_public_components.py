"""Public configuration must identify both the installed script and a visible share."""

import html
import json
import unittest

from traffic_watch.public_month import dashboard, discover, hosted_dashboard, measure


class ComponentTests(unittest.TestCase):
    host = "site.example"
    endpoint = "https://stats.site.example"
    tracker = "abcdef"

    def test_explicit_metadata(self):
        settings = dict(
            enabled=True,
            baseUrl=self.endpoint,
            scriptUrl=self.endpoint + "/script.js",
            shareUrl=self.endpoint + "/share/public",
            websiteId=self.tracker,
            shareId="public",
        )

        def raw(**patch):
            config = html.escape(json.dumps(settings | patch))
            return (
                f'<head><meta name="tea-umami-config" content="{config}">'
                f'<script data-website-id="{self.tracker}" src="{settings["scriptUrl"]}"></script></head>'
            ).encode()

        self.assertEqual(dashboard(raw(), self.host)[1:3], ("public", self.tracker))
        self.assertIsNone(dashboard(raw(), self.host, components=False))
        for bad in (
            dict(enabled=False),
            dict(websiteId="other"),
            dict(shareId="other"),
            dict(shareUrl="https://other.example/share/public"),
            dict(scriptUrl=self.endpoint + "/unbound.js"),
            dict(baseUrl="https://other.example"),
        ):
            self.assertIsNone(dashboard(raw(**bad), self.host))
        self.assertIsNone(dashboard(raw().replace(b"data-website-id", b"other"), self.host))

    def test_next_preload_plus_literal_matching_props(self):
        src = self.endpoint + "/client"
        defaults = {
            "src": src,
            "strategy": "afterInteractive",
            "data-website-id": self.tracker,
            "data-domains": self.host,
        }

        def raw(overrides=None):
            props = defaults | (overrides or {})
            record = "1b:" + json.dumps(["$", "$L1a", None, props]) + "\n"
            return (
                f'<head><link href="{src}" rel="preload" as="script"></head>'
                f'<body><a href="{self.endpoint}/share/public">Analytics</a>'
                f"<script>self.__next_f.push({json.dumps([1, record])})</script></body>"
            ).encode()

        match = discover(self.host, raw(), self.fail)
        self.assertEqual(match[1:3], ("public", self.tracker))
        self.assertIsNone(discover(self.host, raw(), self.fail, components=False))
        for bad in (
            raw({"src": self.endpoint + "/other"}),
            raw({"data-domains": "other.example"}),
            raw({"data-auto-track": "false"}),
            raw({"data-host-url": "https://other.example"}),
            raw().replace(b"self.__next_f", b"other"),
            raw().replace(b"preload", b"prefetch"),
            raw().replace(b")</script>", b");run()</script>"),
        ):
            self.assertIsNone(discover(self.host, bad, self.fail))
        async_script = raw({"strategy": None, "async": True, "defer": True, "data-domains": None})
        self.assertEqual(discover(self.host, async_script, self.fail), match)
        self.assertIsNone(discover("another.example", async_script, self.fail))

    def test_next_official_hosted_share(self):
        origin = "https://cloud.umami.is"
        src = origin + "/script.js"
        ref = f"{origin}/share/public/{self.host}"

        def raw(**overrides):
            props = {"src": src, "async": True, "defer": True, "data-website-id": self.tracker}
            record = "10:" + json.dumps(["$", "$L1a", None, props | overrides]) + "\n"
            return (
                f'<head><link href="{src}" rel="preload" as="script"></head>'
                f'<body><a href="{ref}">Analytics</a>'
                f"<script>self.__next_f.push({json.dumps([1, record])})</script></body>"
            ).encode()

        self.assertIsNone(discover(self.host, raw(), self.fail))
        self.assertEqual(
            hosted_dashboard(self.host, raw()), ("cloud.umami.is", "public", self.tracker, ref)
        )
        for bad in (
            raw(defer=1),
            raw(**{"data-auto-track": False}),
            raw(**{"data-host-url": origin}),
            raw().replace(b"preload", b"prefetch"),
            raw().replace(b"script.js", b"client.js"),
            raw().replace(b"<a ", b'<a rel="ugc" '),
            raw().replace(b"<a ", b"<template><a ").replace(b"</a>", b"</a></template>"),
            raw().replace(b"<head>", b'<head><meta name="robots" content="nofollow">'),
            raw() + raw(**{"data-website-id": "another"}),
            raw() + raw().replace(b"/share/public", b"/share/second"),
            raw() + b'<script data-website-id="other"></script>',
        ):
            self.assertIsNone(hosted_dashboard(self.host, bad))

        def wrong_host(url):
            self.assertTrue(url.endswith("/api/share/public"))
            return json.dumps(dict(websiteId=self.tracker, domain="other.example"))

        self.assertIsNone(measure(self.host, raw(), wrong_host, prior_only=True))
