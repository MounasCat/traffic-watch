"""Collect and verify annual government website reports from published source URLs."""

import argparse
import hashlib
import json
import re
import subprocess
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lxml import html

from .io import write_json


def government(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and bool(re.fullmatch(r"[a-z0-9.-]+\.gov\.cn", parts.netloc))


def cache_path(directory, url):
    return directory / hashlib.sha256(url.encode()).hexdigest()[:28]


class OfficialOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not government(newurl):
            raise ValueError("Outside official sources")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_group(pair):
    directory, urls = pair
    opener = build_opener(OfficialOnly())
    for url in urls:
        target = cache_path(directory, url)
        if target.exists() or not government(url):
            continue
        try:
            req = Request(url, headers={"User-Agent": "TrafficWatch/12 annual reports"})
            with opener.open(req, timeout=18) as res:
                raw = res.read(6000001)
                if len(raw) > 6000000:
                    continue
                target.write_bytes(raw)
        except (OSError, ValueError) as exc:
            print(url, exc)
        finally:
            time.sleep(1)


def fetch(directory, urls):
    directory.mkdir(exist_ok=True, parents=True)
    groups = {}
    for link in sorted(set(urls)):
        groups.setdefault(urlsplit(link).hostname, []).append(link)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(fetch_group, [(directory, g) for g in groups.values()]))


def document(data):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("gb18030", "ignore")
    return html.fromstring(text.replace("\x00", "") or "<div></div>")


def discover(directory, index):
    path = cache_path(directory, index)
    if not path.exists():
        return set()
    result = set()
    for a in document(path.read_bytes()).xpath("//a[@href]"):
        name = re.sub(r"\s", "", a.text_content() + (a.get("title") or ""))
        url = urljoin(index, a.get("href")).split("#")[0]
        if (
            government(url)
            and re.search(
                "网站.{0,12}(年报|年度报表|工作报表)|政府门户网站|人民政府网站|政府网$|[区县市州]$",
                name,
            )
            and "监管" not in name
        ):
            result.add(url)
    return result


def text_of(path):
    data = path.read_bytes()
    if data.startswith(b"%PDF"):
        res = subprocess.run(
            ["pdftotext", "-layout", "-f", "1", "-l", "1", str(path), "-"],
            capture_output=True,
            timeout=10,
            check=True,
        )
        return res.stdout.decode()
    root = document(data)
    return "".join(
        root.xpath("//title/text()|//body//text()[not(parent::script or parent::style)]")
    )


def report_kind(kind, title):
    """Checkbox lists must select one category. Bare single choices are also common."""
    choices = re.findall(r"[☑■√Rþ\uf052\uf0fe]□?(政府门户|部门|专项)网站", kind)
    if not choices:
        choices = re.findall(r"(政府门户|部门|专项)网站", kind)
        # Some legacy HTML/PDFs lose the checkmark during text extraction.
        # Only recover an explicitly named government homepage, never infer a department.
        if (
            choices == ["政府门户", "部门", "专项"]
            and re.search("人民政府|政府门户|政府网站", title)
            and not re.search("部门|专项|办公室", title)
        ):
            return "portal"
    if len(choices) != 1:
        return None
    return {"政府门户": "portal", "部门": "department"}.get(choices[0])


def separate_registration(text):
    """Preserve PDF row boundaries before stripping whitespace.

    In some forms the first line of the police filing number floats above
    the ICP row. A continuous 21-digit identifier must still fail validation.
    """
    return re.sub(
        r"(网站标识码[ \t:：]*(\d{10}))[ \t]*\r?\n(?=[ \t]*\d{11}\s*ICP\s*备案号)",
        r"\1|",
        text,
    )


def parse(text, url, *, departments=False):
    """Reject ambiguous totals, unknown years, unknown types and mixed-site documents."""
    if not government(url):
        return None
    s = re.sub(r"\s", "", separate_registration(unicodedata.normalize("NFKC", text)))
    if s.count("独立用户访问") != 1:
        return None
    pos = s.index("独立用户访问")
    pre = s[:pos]
    j = pre.rfind("网站名称")
    if j < 0 or pos - j > 450:
        return None
    info = pre[j:]
    kind = info.partition("网站类型")[2].split("标识码")[0]
    name = re.search(r"网站名称[:：]?(.{2,50}?)首页网址", info)
    host = re.search(
        r"首页网址[:：]?(?:https?://)?([a-z0-9-]+(?:\.[a-z0-9-]+)*\.gov\.cn)(?=/|主办单位)",
        info,
        re.I,
    )
    code = re.search(r"(?:政府)?网站标识码[:：]?(\d{10})(?!\d)", info)
    prefix = pre[max(0, j - 240) : j]
    years = set(re.findall(r"(20\d{2})年度", prefix))
    if not years:
        years = set(re.findall(r"(20\d{2})年(?=.{0,22}网站)", prefix))
    if not (name and host and code and len(years) == 1):
        return None
    last_year = datetime.now(timezone(timedelta(hours=8))).year - 1
    if not 2017 <= int(next(iter(years))) <= last_year:
        return None
    title = name[1].strip(":")
    kind = report_kind(kind, title)
    if kind is None or (kind == "department" and not departments):
        return None
    if kind == "department" and (
        len(title) < 3
        or "人民政府门户" in title
        or title.count("(") != title.count(")")
        or not re.match(r"(?:/(?:index\.(?:s?html?|jsp))?)?主办单位", info[host.end() :], re.I)
    ):
        return None
    # Some agencies self-report a "government portal". Do not silently use
    # their metrics as an administrative area's general-purpose homepage.
    sponsor = info.partition("主办单位")[2].partition("网站类型")[0]
    if (
        kind == "portal"
        and not re.search("政府|公众信息网", title)
        and re.search("局$|厅$|委$|委员会$", sponsor)
    ):
        return None
    if kind == "portal" and re.search(
        "局|委员会|中心|民政厅|商务厅|公安|国资委|统计网|交通网|应急管理|国防动员|管委会|新区|能源化工基地|信用中国|数据开放|公共资源|政务服务平台|政务服务网|开发区|试验区|街道|管理区|示范区|高新区|工业园区",
        title,
    ):
        return None
    totals = re.sub(r"\(单位:.[次个条]?\)|[,，]", "", s[pos : pos + 170])
    nums = re.match(
        r"独立用户访问总量?(\d{1,12})量?网站总访问量?(\d{1,12})量?(?:信息发布|总数)", totals
    )
    if not nums:
        return None
    uv, pv = map(int, nums.groups())
    if not 0 < uv <= pv:
        return None
    pub = re.match(
        r"(?:信息发布)?总数(\d{1,8})(?:信息发布|概况)",
        totals[nums.start(2) + len(nums[2]) :].lstrip("量"),
    )
    h = host[1].lower()
    return dict(
        kind=kind,
        year=int(years.pop()),
        site=code[1],
        host=h,
        name=title,
        uv=uv,
        pv=pv,
        posts=int(pub[1]) if pub else None,
        url=url,
    )


def ingest(directory, urls, *, departments=False):
    rows = {}
    conflicts = set()
    for url in sorted(set(urls)):
        f = cache_path(directory, url)
        if not f.exists() or not government(url):
            continue
        try:
            row = parse(text_of(f), url, departments=departments)
        except (ValueError, subprocess.SubprocessError):
            continue
        if not row:
            continue
        key = (row["site"], row["year"])
        if key in rows and any(rows[key][c] != row[c] for c in ("pv", "uv", "host", "kind")):
            conflicts.add(key)
        row["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        rows[key] = row
    return [rows[k] for k in sorted(rows.keys() - conflicts)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="JSON list of report URLs")
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--indexes", action="store_true", help="Discover reports on annual index pages"
    )
    parser.add_argument("--departments", action="store_true", help="Include department reports")
    args = parser.parse_args()
    urls = json.loads(args.sources.read_text())
    fetch(args.cache, urls)
    if args.indexes:
        urls = set().union(*(discover(args.cache, u) for u in urls))
        fetch(args.cache, urls)
    write_json(args.output, ingest(args.cache, urls, departments=args.departments))
