"""Typed configuration shared by the CLI and experiment stages."""

import json
import re
import tomllib
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config.toml"


@dataclass(frozen=True)
class Wikimedia:
    projects: tuple[str, ...]
    start: str
    end: str
    dump_date: str
    dump_hours: tuple[int, ...]

    def hours(self) -> tuple[str, ...]:
        start = datetime.strptime(self.start, "%Y%m%d%H")
        end = datetime.strptime(self.end, "%Y%m%d%H")
        count = (end - start) // timedelta(hours=1) + 1
        if not 100 <= count <= 366 * 24:
            raise ValueError("wikimedia needs 100 to 8,784 consecutive hourly buckets")
        return tuple(
            (start + timedelta(hours=offset)).strftime("%Y%m%d%H") for offset in range(count)
        )


@dataclass(frozen=True)
class NAB:
    revision: str
    category: str
    request_prefix: str


@dataclass(frozen=True)
class Spark:
    master: str
    shuffle_partitions: int


@dataclass(frozen=True)
class Evaluation:
    fit_fraction: float
    calibration_fraction: float
    quantiles: tuple[float, ...]
    operating_point: float
    methods: tuple[str, ...]
    default_method: str


@dataclass(frozen=True)
class Settings:
    wiki: Wikimedia
    nab: NAB
    spark: Spark
    evaluation: Evaluation
    default_series: str


@dataclass(frozen=True)
class Paths:
    data: Path = ROOT / "data"
    output: Path = ROOT / "web" / "data"

    @property
    def raw(self) -> Path:
        return self.data / "raw"

    @property
    def processed(self) -> Path:
        return self.data / "processed"


def valid_ids(values, pattern):
    return (
        bool(values)
        and len(set(values)) == len(values)
        and all(re.fullmatch(pattern, v) for v in values)
    )


def read_settings(path: Path = DEFAULT_CONFIG) -> Settings:
    try:
        with path.open("rb") as source:
            data = tomllib.load(source)
        wiki = Wikimedia(
            **{
                **data["wikimedia"],
                "projects": tuple(data["wikimedia"]["projects"]),
                "dump_hours": tuple(data["wikimedia"]["dump_hours"]),
            }
        )
        nab = NAB(**data["nab"])
        spark = Spark(**data["spark"])
        evaluation = Evaluation(
            **{
                **data["evaluation"],
                "quantiles": tuple(data["evaluation"]["quantiles"]),
                "methods": tuple(data["evaluation"]["methods"]),
            }
        )
        default_series = data["web"]["default_series"]
        settings = Settings(wiki, nab, spark, evaluation, default_series)
        validate(settings)
        return settings
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path}: {error}") from error


def validate(settings: Settings) -> None:
    wiki, nab, spark, policy = settings.wiki, settings.nab, settings.spark, settings.evaluation
    if not valid_ids(wiki.projects, r"[a-z][a-z0-9-]*"):
        raise ValueError("wikimedia.projects must contain unique Wikipedia language codes")
    if not all(re.fullmatch(r"\d{10}", t) for t in (wiki.start, wiki.end)):
        raise ValueError("Wikimedia API dates must use YYYYMMDDHH")
    wiki.hours()
    if not re.fullmatch(r"\d{8}", wiki.dump_date):
        raise ValueError("wikimedia.dump_date must use YYYYMMDD")
    datetime.strptime(wiki.dump_date, "%Y%m%d")
    hours = wiki.dump_hours
    if (
        not hours
        or len(set(hours)) != len(hours)
        or any(type(h) is not int or not 0 <= h <= 23 for h in hours)
    ):
        raise ValueError("wikimedia.dump_hours must contain unique integer hours between 0 and 23")
    if not re.fullmatch(r"[a-f0-9]{40}", nab.revision) or not re.fullmatch(
        r"[a-zA-Z0-9_-]+", nab.category
    ):
        raise ValueError("NAB requires a full commit SHA and a single category directory")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", nab.request_prefix):
        raise ValueError("nab.request_prefix must be a nonempty file prefix")
    if (
        not spark.master.strip()
        or type(spark.shuffle_partitions) is not int
        or spark.shuffle_partitions < 1
    ):
        raise ValueError("Spark requires a master and a positive shuffle partition count")
    if not (
        0.2 <= policy.fit_fraction <= 0.8
        and 0.1 <= policy.calibration_fraction <= 0.5
        and policy.fit_fraction + policy.calibration_fraction <= 0.9
    ):
        raise ValueError("Evaluation split needs at least 20% fit, 10% calibration, and 10% test")
    if (
        not policy.quantiles
        or sorted(set(policy.quantiles)) != list(policy.quantiles)
        or any(not 0 < q < 1 for q in policy.quantiles)
    ):
        raise ValueError("evaluation.quantiles must be unique, ascending and between 0 and 1")
    if policy.operating_point not in policy.quantiles:
        raise ValueError("evaluation.operating_point must be one of the quantiles")
    if (
        not valid_ids(policy.methods, r"[a-z][a-z0-9_-]*")
        or policy.default_method not in policy.methods
    ):
        raise ValueError("evaluation.methods needs unique IDs and must include the default method")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", settings.default_series):
        raise ValueError("web.default_series must be a valid series ID")


def wiki_snapshot(wiki: Wikimedia) -> dict:
    return json.loads(json.dumps(asdict(wiki)))
