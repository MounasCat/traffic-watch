"""Stable, auditable sector labels for annual government website reports."""

import re
from collections import Counter

PORTAL = "政府门户"
OTHER = "其他部门"

# Priority matters, for example a transport bureau may also mention construction.
SECTORS = (
    ("教育科技", "教育|教委|科技|科学技术|知识产权|考试院"),
    ("卫生医保", "卫生|疾控|医疗|医保|药品|健康"),
    ("人社民政", "人力资源|人事|就业|社会保障|社保|民政|退役军人|残联|公积金"),
    ("文化旅游", "文物|文化|旅游|体育|广电|广播|新闻出版"),
    ("交通运输", "交通|公路|运输|海事|港航"),
    ("财税金融", "财政|税务|金融|审计|政府采购"),
    ("产业经济", "发展改革|发展和改革|工信|经济|商务|工业|市场监|统计|国资|国有资产|投资"),
    (
        "城乡环境",
        "农业|农村|林业|生态|环境|自然资源|水利|水务|建设|住建|城管|城市管理|规划|园林|粮食",
    ),
    ("公共安全与法治", "公安|应急|司法|安全生产|监狱|人防|国防动员|消防"),
)


def sector(name, kind):
    if kind == "portal":
        return PORTAL
    if kind != "department":
        raise ValueError(f"Unknown report type: {kind}")
    return next((label for label, pattern in SECTORS if re.search(pattern, name)), OTHER)


def category(row):
    return sector(row["name"], row.get("kind", "portal"))


def validate(rows):
    """A single host can serve several platforms. Do not map ambiguous data to a host."""
    identities = Counter()
    hosts = Counter()
    for row in rows:
        year, host = row["year"], row["host"].removeprefix("www.")
        if (
            not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.gov\.cn", host)
            or not re.fullmatch(r"\d{10}", row["site"])
            or not 0 < row["uv"] <= row["pv"]
        ):
            raise ValueError(f"Invalid record for {host}, {year}")
        identities[(row["site"], year)] += 1
        hosts[(host, year)] += 1
    if any(n > 1 for n in (*identities.values(), *hosts.values())):
        raise ValueError("Ambiguous site or host for a reporting year")
