"""Public data locations, source-specific caches, and download validation."""

import json
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .config import Paths, Settings, Wikimedia
from .io import staged_file

WIKI_API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate"
DUMPS = "https://dumps.wikimedia.org/other/pageviews"
GITHUB = "https://raw.githubusercontent.com/numenta/NAB"


def download(url: str, destination: Path) -> Path:
    if destination.is_file() and destination.stat().st_size:
        return destination
    request = Request(url, headers={"User-Agent": "TrafficWatchPortfolio/1.0 (academic analysis)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response, staged_file(destination) as temp:
                with temp.open("wb") as output:
                    shutil.copyfileobj(response, output)
                declared = response.headers.get("Content-Length")
                size = temp.stat().st_size
                if not size or (declared is not None and size != int(declared)):
                    raise OSError(f"Incomplete response for {url}")
            return destination
        except (OSError, HTTPException) as error:
            permanent = (
                isinstance(error, HTTPError) and error.code < 500 and error.code not in {408, 429}
            )
            if permanent or attempt == 2:
                raise OSError(f"Could not download {url}: {error}") from error
            time.sleep(2**attempt)
    raise AssertionError("unreachable retry state")


def wiki_api_files(wiki: Wikimedia, paths: Paths):
    for project in wiki.projects:
        url = f"{WIKI_API}/{project}.wikipedia/all-access/user/hourly/{wiki.start}/{wiki.end}"
        yield url, paths.raw / "wiki_api" / f"{wiki.start}-{wiki.end}" / f"{project}.json"


def wiki_dump_files(wiki: Wikimedia, paths: Paths):
    date = wiki.dump_date
    for hour in wiki.dump_hours:
        name = f"pageviews-{date}-{hour:02d}0000.gz"
        yield f"{DUMPS}/{date[:4]}/{date[:4]}-{date[4:6]}/{name}", paths.raw / "wiki_dumps" / name


def nab_cache(settings: Settings, paths: Paths) -> Path:
    return paths.raw / "nab" / settings.nab.revision


def nab_members(settings: Settings, paths: Paths):
    root = nab_cache(settings, paths)
    labels_path = root / "combined_windows.json"
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    members = []
    for key in sorted(labels):
        path = PurePosixPath(key)
        if path.parent == PurePosixPath(settings.nab.category) and path.suffix == ".csv":
            members.append((key, root.joinpath(*path.parts), labels[key]))
    if not members:
        raise ValueError(f"NAB labels have no CSV entries for {settings.nab.category}")
    return members


def download_all(settings: Settings, paths: Paths) -> None:
    base = f"{GITHUB}/{settings.nab.revision}"
    labels_path = nab_cache(settings, paths) / "combined_windows.json"
    download(f"{base}/labels/combined_windows.json", labels_path)
    downloads = [(f"{base}/data/{key}", path) for key, path, _ in nab_members(settings, paths)]
    downloads.extend(wiki_api_files(settings.wiki, paths))
    downloads.extend(wiki_dump_files(settings.wiki, paths))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for dest in pool.map(lambda pair: download(*pair), downloads):
            print(f"Cached {dest.relative_to(paths.raw)}", flush=True)


if __name__ == "__main__":
    import sys

    from .cli import main

    raise SystemExit(main([*sys.argv[1:], "fetch"]))
