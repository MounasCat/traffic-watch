"""Reduce locally archived category listings to exact-host evidence, without page content."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from lxml import html

from .io import write_json
from .signal_sources import SOURCES, graph, prefix

CATEGORIES = {
    "gov": "政务与公共机构",
    "gov_shiyedanwei": "公共机构",
    "gov_zhengfu": "政府网站",
    "gov_zhineng": "政府部门",
    "jiaotonglvyou": "交通旅游",
    "jiaoyu": "教育文化",
    "jiaoyu_baike": "百科辞典",
    "jiaoyu_daxue": "高等教育",
    "jiaoyu_kaoshi": "教育考试",
    "jiaoyu_zaixianjiaoyu": "在线教育",
    "news": "新闻媒体",
    "qiye": "行业企业",
    "shenghuo": "生活服务",
    "shenghuo_caijing": "金融财经",
    "shenghuo_life": "生活百科",
    "shenghuo_qiche": "汽车",
    "shenghuo_yinhang": "银行保险",
    "shopping": "购物电商",
    "tiyu": "体育健身",
    "wangluo": "网络科技",
    "wangluo_jishu": "技术编程",
    "wangluo_yingyong": "应用工具",
    "wangluo_zhifu": "电子支付",
    "yiliao": "医疗健康",
    "yule": "休闲娱乐",
    "yule_shipindianying": "视频电影",
    "yule_xiaoshuo": "小说阅读",
    "yule_yinyue": "音乐",
    "yule_youxi": "游戏",
    "zonghe": "综合其他",
    "zonghe_daohang": "网址导航",
    "zonghe_difang": "地方资讯",
    "zonghe_falu": "法律法规",
    "zonghe_luntan": "论坛社区",
    "zonghe_menhu": "综合门户",
    "zonghe_shejiao": "社交",
    "zonghe_sousuo": "搜索引擎",
}
LISTING = "https://top.chinaz.com/hangye/index_{}.html"
DIVISIONS = (
    "https://raw.githubusercontent.com/modood/Administrative-divisions-of-China/master/dist/{}.json"
)


def entries(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("gb18030")
    for item in html.fromstring(text).xpath('//div[@class="CentTxt"]/h3'):
        if not item.xpath(".//a") or not item.xpath(".//span"):
            continue
        name = item.xpath(".//a")[0].text_content().strip()
        host = item.xpath(".//span")[0].text_content().strip().lower().removeprefix("www.")
        if re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", host):
            yield host, name


def match_portal(name, divisions):
    # Never infer a jurisdiction from a transliterated host or a substring.
    name = re.sub(r"\s+", "", name)
    stem = re.sub(r"(?:(?:人民政府|政府|政务)(?:门户)?(?:网站|主网|网)?|门户网站)$", "", name)
    if stem == name and not stem.startswith("中国"):
        return
    place = re.sub("^中国[·•-]?", "", stem)
    codes = divisions.get(place, [])
    if not codes and stem.startswith("中国"):
        codes = [c for c in divisions.get(place + "市", []) if len(c) == 4]
    if len(codes) == 1:
        return codes[0]


def compile_directory(folder):
    provenance = {}

    def read(path, url):
        raw = path.read_bytes()
        provenance[url] = hashlib.sha256(raw).hexdigest()
        return raw

    divisions = defaultdict(list)
    for kind in ["cities", "areas"]:
        for row in json.loads(read(folder / kind, DIVISIONS.format(kind))):
            if row["name"] not in {"市辖区", "县", "省直辖县级行政区划", "自治区直辖县级行政区划"}:
                divisions[row["name"]].append(row["code"])
    evidence = defaultdict(dict)
    locations = defaultdict(set)
    for path in sorted((folder / "cn").glob("index_*")):
        if path.suffix:
            continue
        slug = path.name[6:]
        group = re.sub(r"_\d+$", "", slug)
        if group not in CATEGORIES:
            raise ValueError(slug)
        rows = list(entries(read(path, LISTING.format(slug))))
        if not rows:
            raise ValueError(f"Empty or blocked: {slug}")
        for host, name in rows:
            evidence[host].setdefault(group, slug)
            if group == "gov_zhengfu" and host.endswith(".gov.cn"):
                if code := match_portal(name, divisions):
                    locations[host].add(code)
    catalog = {}
    portals = {}
    for host, groups in sorted(evidence.items()):
        specific = [g for g in groups if "_" in g]
        if len({g.split("_")[0] for g in groups}) != 1 or len(specific) > 1:
            continue
        selected = (specific or list(groups))[0]
        catalog[host] = [CATEGORIES[selected], groups[selected]]
        if selected == "gov_zhengfu" and len(locations[host]) == 1:
            portals[host] = next(iter(locations[host]))
    return dict(sources=provenance, catalog=catalog, portals=portals)


def main():
    import gzip

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path, help="cities, areas, cn/index_<slug> (extensionless)")
    cli.add_argument("graph", type=Path, help=SOURCES["cn"][0])
    cli.add_argument("--date", required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    data = compile_directory(args.archive)
    with gzip.open(args.graph, "rb") as stream:
        ranks = graph(prefix(stream, "cn"), data["portals"], hosts=True)
    write_json(args.output, dict(date=args.date, **data, ranks=ranks))


if __name__ == "__main__":
    main()
