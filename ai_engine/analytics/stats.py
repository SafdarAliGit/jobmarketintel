"""Pure pandas/numpy analytics: top-N, trends, emerging technologies, co-occurrence/correlation.

Inputs are plain records so the same code serves the backend, reports and tests.
All outputs include sample sizes so the UI can display ``n`` with every statistic.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def top_skills(pairs: pd.DataFrame, total_jobs: int, n: int = 10) -> list[dict]:
    """pairs: DataFrame[job_id, skill] (unique pairs)."""
    if pairs.empty or total_jobs == 0:
        return []
    counts = pairs.drop_duplicates().groupby("skill")["job_id"].nunique().sort_values(ascending=False)
    out = []
    for rank, (skill, c) in enumerate(counts.head(n).items(), 1):
        out.append({"rank": rank, "skill": skill, "jobs": int(c), "share": round(100.0 * c / total_jobs, 2)})
    return out


def trend_table(pairs: pd.DataFrame, jobs: pd.DataFrame, freq: str = "MS", skills: list[str] | None = None) -> dict:
    """pairs: [job_id, skill]; jobs: [job_id, date]. Returns per-period counts & shares."""
    if jobs.empty:
        return {"periods": [], "totals": [], "series": {}}
    jobs = jobs.copy()
    jobs["period"] = pd.to_datetime(jobs["date"]).dt.to_period(freq[0] if freq != "MS" else "M").dt.start_time
    totals = jobs.groupby("period")["job_id"].nunique().sort_index()
    periods = list(totals.index)
    series = {}
    if not pairs.empty:
        merged = pairs.merge(jobs[["job_id", "period"]], on="job_id")
        if skills:
            merged = merged[merged["skill"].isin(skills)]
        grp = merged.groupby(["skill", "period"])["job_id"].nunique()
        for skill in (skills or sorted(merged["skill"].unique())):
            vals = [int(grp.get((skill, p), 0)) for p in periods]
            series[skill] = {"counts": vals,
                             "shares": [round(100.0 * v / t, 2) if t else 0.0 for v, t in zip(vals, totals.values)]}
    return {"periods": [p.date().isoformat() for p in periods], "totals": [int(t) for t in totals.values],
            "series": series}


def emerging(pairs: pd.DataFrame, jobs: pd.DataFrame, as_of: pd.Timestamp, window_months: int = 6,
             min_support: int = 20, min_delta_pp: float = 2.0, min_relative_growth: float = 0.5) -> dict:
    """Compare skill shares between [as_of-2w, as_of-w) and [as_of-w, as_of]."""
    if jobs.empty:
        return {"items": [], "recent_n": 0, "previous_n": 0}
    d = pd.to_datetime(jobs["date"])
    end = pd.Timestamp(as_of)
    mid = end - pd.DateOffset(months=window_months)
    start = mid - pd.DateOffset(months=window_months)
    recent_ids = set(jobs.loc[(d > mid) & (d <= end), "job_id"])
    prev_ids = set(jobs.loc[(d > start) & (d <= mid), "job_id"])
    rn, pn = len(recent_ids), len(prev_ids)
    result = {"items": [], "recent_n": rn, "previous_n": pn, "recent_period": [mid.date().isoformat(), end.date().isoformat()],
              "previous_period": [start.date().isoformat(), mid.date().isoformat()]}
    if rn == 0 or pn == 0 or pairs.empty:
        return result
    rc = pairs[pairs["job_id"].isin(recent_ids)].groupby("skill")["job_id"].nunique()
    pc = pairs[pairs["job_id"].isin(prev_ids)].groupby("skill")["job_id"].nunique()
    for skill, r in rc.items():
        p = int(pc.get(skill, 0))
        if r < min_support:
            continue
        rs, ps = 100.0 * r / rn, 100.0 * p / pn
        delta = rs - ps
        rel = (rs - ps) / ps if ps > 0 else float("inf")
        if delta >= min_delta_pp and rel >= min_relative_growth:
            result["items"].append({"skill": skill, "recent_jobs": int(r), "previous_jobs": p,
                                    "recent_share": round(rs, 2), "previous_share": round(ps, 2),
                                    "delta_pp": round(delta, 2),
                                    "relative_growth": None if rel == float("inf") else round(rel, 3),
                                    "new": p == 0})
    result["items"].sort(key=lambda x: x["delta_pp"], reverse=True)
    return result


def cooccurrence(pairs: pd.DataFrame, skills: list[str], total_jobs: int) -> dict:
    """Co-occurrence counts, Jaccard and lift for the given skills."""
    if pairs.empty or not skills or total_jobs == 0:
        return {"skills": skills, "counts": [], "jaccard": [], "lift": []}
    sub = pairs[pairs["skill"].isin(skills)].drop_duplicates()
    mat = pd.crosstab(sub["job_id"], sub["skill"]).clip(upper=1)
    for s in skills:
        if s not in mat.columns:
            mat[s] = 0
    mat = mat[skills]
    m = mat.values.astype(np.int64)
    co = m.T @ m
    freq = np.diag(co).astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        union = freq[:, None] + freq[None, :] - co
        jac = np.where(union > 0, co / union, 0.0)
        lift = np.where((freq[:, None] * freq[None, :]) > 0, co * total_jobs / (freq[:, None] * freq[None, :]), 0.0)
    return {"skills": skills, "counts": co.astype(int).tolist(), "jaccard": np.round(jac, 3).tolist(),
            "lift": np.round(lift, 2).tolist(), "frequency": freq.astype(int).tolist()}


def related_skills(pairs: pd.DataFrame, given: list[str], total_jobs: int, min_support: int = 5,
                   limit: int = 10) -> list[dict]:
    """Skills most associated (by lift) with jobs that require any of ``given``."""
    if pairs.empty or not given or total_jobs == 0:
        return []
    jobs_with = set(pairs.loc[pairs["skill"].isin(given), "job_id"])
    if not jobs_with:
        return []
    freq = pairs.groupby("skill")["job_id"].nunique()
    co = pairs[pairs["job_id"].isin(jobs_with)].groupby("skill")["job_id"].nunique()
    out = []
    for skill, c in co.items():
        if skill in given or c < min_support:
            continue
        lift = (c / len(jobs_with)) / (freq[skill] / total_jobs)
        out.append({"skill": skill, "co_jobs": int(c), "lift": round(float(lift), 2)})
    out.sort(key=lambda x: (x["lift"], x["co_jobs"]), reverse=True)
    return out[:limit]
