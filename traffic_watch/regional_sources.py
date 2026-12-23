"""Build public, label-free origin and DNS aggregates for the November 2026 snapshot."""

import argparse
import gzip
import re
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from .io import write_json
from .reach_sources import CHROME, DIGESTS, INDEX, verified
from .signal_sources import PUBLIC, STUDIES, load

REGIONAL = PUBLIC / "regional.json"
COUNTERS = STUDIES / "counter-signals.json"
COUNTRY = (
    "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/country/{}/202611.csv.gz"
)
DNS = "https://s3-us-west-1.amazonaws.com/umbrella-static/top-1m-2026-11-15.csv.zip"
DNS_SHA = "059fe0a5f4af10c24e1806ef8e72a0e80130a8685fe8feaa710e37dde72657f4"
DIGEST = {
    "au": "cf40dec753f89cf0d20532c6c8a3a170ca5965302a0f91b6595e4d2e7cc04622",
    "be": "c1f726108c32a40ca5710e23dcc2fa62e86a306415d06af9a6e8f74d8ba833b3",
    "br": "4c7692c6cc8c155e7f7a232db10dab031a19cd3bf549dd86350eaa8da91c2b3b",
    "ca": "76a683d149d7861386313e237e6f09bdc58955fe2d8b8a3b1541d453b0ee8906",
    "ch": "ceea59b25a0eb5097db388e7442e61fc6cd56ac2f1bbac34a838792253cf42f2",
    "cn": "e4fde1b99b44b25052550e75d4775bee1f4f42c2013e2f1ac02c8b05a02d29b0",
    "cz": "39077d3ba5f46f45eb658a4b671edc0a0337c39e991620377fbadde5ea95471f",
    "de": "923174a9b80d4b49394dc74cc71a4e97a524193aa1235424db19034e93e5df97",
    "es": "4cf53688d92dd57705d06bb1185b129199b5fe9bae0c341b9a93baebb863b0bc",
    "fr": "3b4a666844575027e620e1955cc3e4cabd6f984909ade9c7cc9ea19633ad2b58",
    "gb": "ad7fbbc262cb161eebd77d2c9aa4ff91ac406c582f1ced5844fc8dc535f7e5c6",
    "hk": "5778fa477ddef716097ea90d2fb2bd1152218f7de27ea1eefa469bb4bf6755c8",
    "id": "badf7d6af59d8e88c7aa564bafae8190f1684177dde6aad20ee4e5ead36ff3f9",
    "in": "e7b7429d6b252fe7ef89c6137f958896b96cabeebdc54651694b4bde967d98e0",
    "it": "88e232109fa20f0605db9afec10802a00e6ab7ddd2b0c91748b879a721220535",
    "jp": "9b2b89f615b8c0a6af4f12a269238a47b55f2b8f351dde1ce27645e5e015acf6",
    "kr": "e4a17244c674f6498a81e4fc79c46d2ccebcc26834b97e711122dc5b705b09f8",
    "mx": "25e1d96ee585df681b534071d9f91e9e2f1cbb10818fefdd24a929c98d49e01a",
    "nl": "0c274035c828a77977fa3e676ee3822c815d96913e851b5bf96b95220633581f",
    "pl": "b0a621e4ddd6a536486d7b0061a2841f3eab9d24e77dd15cbf259992ab5e8846",
    "ru": "7fd4fbf2ef1cbe95f7eaa85359848f6787e73156eb17bfc92a26156229c80a42",
    "sk": "3f6032bc69131d710a31071710768fe657277d0b7f5dff3128ce313e80416915",
    "tw": "6162ba3ecbf51192bdb51fa64a01db0dfd3ed831eea86a7b8c21ebcaf3072da3",
    "us": "6aacc92148be4c4fea484a67d4f2fe2a4824efeb2e01bb307e45c1c0786c8f1f",
}


def matches(host, names):
    while "." in host:
        if host in names:
            yield host
        host = host.partition(".")[2]


def chrome(lines, names):
    if next(lines).strip() != "origin,rank":
        raise ValueError("Unknown CrUX format")
    rows = defaultdict(lambda: [0, 0, 0, 0, 0])
    for line in lines:
        origin, rank = line.strip().rsplit(",", 1)
        host = origin.partition("://")[2].partition(":")[0]
        bucket = int(rank)
        if not host or bucket not in (1000, 5000, 10000, 50000, 100000, 500000, 1000000):
            raise ValueError("Unexpected origin or rank")
        for name in matches(host, names):
            v = rows[name]
            weight = 1_000_000 // bucket
            v[0] += 1
            v[1] += weight
            v[2] = min(v[2] or bucket, bucket)
            if host in (name, "www." + name):
                v[3] += weight
                v[4] = min(v[4] or bucket, bucket)
    return rows


def dns_rows(lines, names):
    rows = defaultdict(lambda: [0, 0])
    for number, line in enumerate(lines, 1):
        raw, host = line.strip().split(b",", 1)
        if int(raw) != number:
            raise ValueError("Unordered Umbrella snapshot")
        if not re.fullmatch(rb"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host):
            continue
        host = host.decode("ascii")
        for name in matches(host, names):
            row = rows[name]
            row[0] += 1
            if not row[1] and host in (name, "www." + name):
                row[1] = number
    return rows


CN_MONTHS = {
    202606: "ab20c78b4f044b3e9c6ee773f911d2607dce5f8b2e9f115c56b63b7ce825fcd7",
    202607: "370c664096e7604df99795693373d86cfc929a16edb36711d50a871e89625afe",
    202608: "f49fc217deb67cf003333f1eb2b88c158c3999e4f78ab42b6357db6c6a8e64e0",
    202609: "3eac41c8f8ad175fead491e1dce5c8aa1d1a016996e172ce421455b6a269e348",
    202610: "5a70a0fd91523cd01c4a8292d8eebd2bbf05989a3954414497597e87cc0fc4bf",
}


def china_tiers(folder, regions, names):
    # Only root and www. A portal login or library is not a school homepage.
    schools = {h: [] for h in names}
    for month, digest in CN_MONTHS.items():
        url = COUNTRY.format("cn").replace("202611", str(month))
        path = verified(folder / f"cn{month}.gz", url, digest)
        with gzip.open(path, "rt", encoding="utf8") as lines:
            hits = chrome(lines, schools)
        for h, values in schools.items():
            values.append(hits[h][4] or None)
    for h, values in schools.items():
        values.append(regions.get(h, [0] * 12)[10] or None)
    return {h: v for h, v in schools.items() if any(v)}


def campus_tiers(folder, regions):
    return china_tiers(folder, regions, [h for h in load(INDEX)["rows"] if h.endswith(".edu.cn")])


def single_market(folder, regions):
    # Restrict extrapolation to the observed single-market range. Require repeated
    # matches to the homepage, not just a burst of activity from a subdomain.
    index = load(INDEX)["rows"]
    names = [
        h
        for h, r in regions.items()
        if not index[h][9]
        and r[3] == 1
        and r[10]
        and 2 <= r[1] <= 21
        and 2 <= r[2] <= 20
        and r[0] <= 3
        and not h.endswith(".gov.cn")
    ]
    panel = china_tiers(folder, regions, names)
    return {h: v for h, v in panel.items() if sum(map(bool, v)) >= 4 and v.count(v[-1]) >= 3}


def collect(folder):
    index = load(INDEX)["rows"]
    counters = {r["host"] for r in load(STUDIES / "counter-days.json")["rows"]}
    names = index.keys() | counters
    country = {h: [0] * 12 for h in index}
    counter = {h: [] for h in sorted(counters)}
    for key in ["world", *DIGEST]:
        world = key == "world"
        url = CHROME.format("202611") if world else COUNTRY.format(key)
        digest = DIGESTS["202611"] if world else DIGEST[key]
        path = verified(folder / f"{key}.gz", url, digest)
        with gzip.open(path, "rt", encoding="utf8") as lines:
            signals = chrome(lines, names)
        if key in ("world", "cz", "sk"):
            for h, row in counter.items():
                n, w, _, main, _ = signals.get(h, [0] * 5)
                row.extend([n, w, main])
        for h, row in country.items():
            n, w, best, main, tier = signals.get(h, [0] * 5)
            if world:
                v = index[h]
                if [n, w, best] != [v[10], v[9], v[11] or 0]:
                    raise ValueError(f"Global signal mismatch for {h}")
                row[6] = main
                continue
            row[0] += n
            row[1] += w
            row[2] += main
            row[3] += int(n > 0)
            row[4] += int(w >= 10)
            row[5] = max(w, row[5])
            # Same market, different scope. The largest domain weight may
            # include login or service subdomains that never serve a homepage.
            row[11] = max(row[11], main)
            if key == "cn":
                row[9:11] = n, tier
    with ZipFile(verified(folder / "cisco.zip", DNS, DNS_SHA)) as z, z.open("top-1m.csv") as lines:
        dns = dns_rows(lines, index)
    for h, row in country.items():
        row[7:9] = dns.get(h, [0, 0])
    return dict(
        month="2026-11",
        markets=list(DIGEST),
        fields=[
            "origins",
            "weight",
            "homeWeight",
            "markets",
            "strong",
            "peak",
            "globalHome",
            "dnsHosts",
            "dnsHomeRank",
            "cnOrigins",
            "cnHomeTier",
            "homePeak",
        ],
        rows={h: v for h, v in country.items() if any(v)},
    ), counter


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    args.folder.mkdir(exist_ok=True, parents=True)
    result, cz = collect(args.folder)
    write_json(PUBLIC / "campus-tiers.json", campus_tiers(args.folder, result["rows"]))
    write_json(PUBLIC / "cn-single-market.json", single_market(args.folder, result["rows"]))
    write_json(REGIONAL, result)
    write_json(COUNTERS, cz)
    print(len(result["rows"]), len(cz))
