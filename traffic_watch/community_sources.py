"""Rebuild public Chinese forum aggregates from pinned snapshots. No user fields are stored."""

import argparse
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from .io import write_json
from .signal_sources import STUDIES, load

INPUT = STUDIES / "cn-communities.json"
START = datetime.fromisoformat("2026-11-21T00:00:00+08:00")
FIELDS = ("topics_30_days", "posts_30_days", "users_30_days", "active_users_30_days")


def counts(values):
    if not all(type(x) is int and x >= 0 for x in values):
        raise ValueError("Invalid counter")
    return values


def summarize(about, pages, start=START):
    end = start + timedelta(days=30)
    stats = about["about"]["stats"]
    topics, posts, users, active = counts([stats[k] for k in FIELDS])
    result = dict(topics=topics, posts=posts, users=users, active=active)
    if not pages:
        return result
    seen = {}
    before = False
    for page in pages:
        for t in page["topic_list"]["topics"]:
            if not t["visible"]:
                continue
            created = datetime.fromisoformat(t["created_at"])
            before |= created < start and not t.get("pinned")
            if start <= created < end:
                number, messages, views = counts([t["id"], t["posts_count"], t["views"]])
                if not messages:
                    raise ValueError("Missing opening post")
                # Pinned entries may occur twice. Keep the first observation.
                seen.setdefault(number, (messages - 1, views))
    if not before or not seen:
        if start < START:
            return None
        raise ValueError("Did not reach the start of the cohort")
    result.update(
        visible=len(seen),
        followups=sum(r for r, _ in seen.values()),
        views=sum(v for _, v in seen.values()),
    )
    return result


def validate(rows):
    roots = set()
    for r in rows:
        base = urlsplit(r["base"])
        host = r["host"]
        if base.scheme != "https" or base.netloc != host or host in roots:
            raise ValueError("Invalid or duplicate forum")
        roots.add(host)
        if r["group"] not in ("business", "community", "campus"):
            raise ValueError("Unknown group")
        urls = [r["base"] + "about.json"] + [
            r["base"] + f"latest.json?order=created&page={i}" for i in range(len(r["sources"]) - 1)
        ]
        if [s["url"] for s in r["sources"]] != urls:
            raise ValueError("Incomplete source list")
        for source in r["sources"]:
            if len(bytes.fromhex(source["sha256"])) != 32 or not source["time"].startswith(
                "2026-12-21T"
            ):
                raise ValueError("Invalid snapshot")
        fields = {"active", "users", "posts", "topics"}
        if len(urls) > 1:
            fields.update(("visible", "followups", "views"))
        if fields != r["counts"].keys():
            raise ValueError("Counts and page scope disagree")
        counts(r["counts"].values())
        if r.get("prior"):
            if set(r["prior"]) != {"visible", "followups", "views"}:
                raise ValueError("Invalid prior window")
            counts(r["prior"].values())


def rebuild(row, folder):
    documents = []
    for s in row["sources"]:
        raw = (folder / s["sha256"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != s["sha256"]:
            raise ValueError("Snapshot changed")
        documents.append(json.loads(raw))
    current = summarize(documents[0], documents[1:])
    prior = summarize(documents[0], documents[1:], START - timedelta(days=30))
    return dict(
        row,
        counts=current,
        prior={k: prior[k] for k in ("visible", "followups", "views")}
        if prior and "views" in prior
        else None,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = [rebuild(row, args.folder) for row in load(INPUT)]
    validate(rows)
    write_json(args.output, rows)
