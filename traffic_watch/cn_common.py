"""Administrative groups, domain boundaries and log-ratio errors for annual PV."""

import numpy as np


def level(site):
    return 0 if site[2:6] == "0000" else 1 if site[4:6] == "00" else 2


def root(row):
    return ".".join(row["host"].split(".")[-3:])


def score(actual, pred):
    diff = np.abs(np.log(actual) - np.log(pred))
    return dict(
        n=len(diff),
        median=round(float(np.exp(np.median(diff))), 3),
        p90=round(float(np.exp(np.quantile(diff, 0.9))), 3),
        within2=round(float(np.mean(diff <= np.log(2))), 4),
        mape50=round(float(np.median(np.abs(pred / actual - 1))), 4),
    )
