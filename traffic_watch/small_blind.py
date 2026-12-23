"""Pin URL-only predictions from SHA-256-verified public pages before reading new PV."""

import argparse
from pathlib import Path

from .cn_external import read_source
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .sitemap_month import forecast, homepage, read_maps, training
from .small_replay import calibration, predict
from .small_site import AS_OF, home_signals, validate_home


def prior_signals():
    names = set(load(PUBLIC / "sparse-month.json")["hosts"])
    names.update(load(PUBLIC / "reach-index.json")["rows"])
    return {h.removeprefix("www.") for h in names}


def freeze(inputs, cache):
    _, old, pool = calibration()
    ranked = prior_signals()
    prev = training(load(STUDIES / "cn-months.json")["sites"], ranked, structured=True)
    known = {h.removeprefix("www.") for h in old}
    trackers = {s["tracker"] for s in old.values()}
    rows = {}
    for host, site in sorted(inputs["sites"].items()):
        base = host.removeprefix("www.")
        if (
            homepage(host) != host
            or base in known
            or site.get("tracker") in trackers
            or set(site)
            - {
                "source",
                "map",
                "tracker",
                "group",
                "title",
                "filing",
                "share",
                "available",
                "ranked",
            }
            or list(site["source"]) != [host]
        ):
            raise ValueError("Unexpected host, overlapping study or unblinded fields")
        known.add(base)
        if "tracker" in site:
            trackers.add(site["tracker"])
        ref = site["source"][host][0]
        if ref["url"] != f"https://{host}/":
            raise ValueError("Expected a public homepage")
        home = home_signals(read_source(ref, cache), host)
        snapshot = site.get("map")
        validate_home(home, ref["sha256"], snapshot)
        if snapshot:
            docs = snapshot["documents"]
            entry = docs[0]["url"]
            if entry not in (ref["url"] + "sitemap.xml", ref["url"] + "sitemap-index.xml"):
                raise ValueError("Unexpected sitemap")
            files = {d["url"]: read_source(d, cache) for d in docs}
            rebuilt = read_maps(host, entry, files.__getitem__)
            if rebuilt | {k: home[k] for k in ("links", "homeSha256")} != snapshot:
                raise ValueError("Unmatched sitemap")
        row = dict(home=home, ranked=base in ranked, v33=None, v34=None)
        if snapshot is not None:
            try:
                row["v33"] = forecast(prev, host, snapshot)
            except ValueError:
                pass  # The legacy page-count gate abstains outside its training range.
        if snapshot or (home["links"] and (home["archive"] or home["datedDays"])):
            row["v34"] = predict(host, home, snapshot, pool)
        rows[host] = row
    return dict(asOf=AS_OF.isoformat(), sites=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new path to preserve earlier predictions")
    write_json(args.output, freeze(load(args.sources), args.cache))
