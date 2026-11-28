"""
Inter-rater reliability between the original coding team and an independent
second coder, on a stratified random subsample of the corpus.

Design
------
150 articles were drawn from the 841 coded articles, proportionally allocated
across coder x outlet strata with a fixed seed. An independent psychiatrist who
had not previously worked on the project coded them blind: the package carried
title, full text and URL, and empty code columns.

Both agreement and chance-corrected coefficients are reported. Cohen's kappa is
unstable when a code is near-universal or near-absent (the prevalence paradox),
which applies to several items here, so Gwet's AC1 is reported alongside it and
is the preferred coefficient under high prevalence. Confidence intervals come
from a non-parametric bootstrap over articles.

Inputs
------
  data/analytic_dataset_v3.csv            team codes, after adjudication
  data/validation_subsample_reference_codes.csv   independent coder's returned codes
  reliability/ikili_kodlama_ANAHTAR_150.xlsx   sample key (ID -> original coder)

Outputs
-------
  tables/reliability_by_item.csv      per-item agreement, kappa, AC1 with CIs
  tables/reliability_disagreements.csv every disagreeing article-item cell
  tables/reliability_by_coder.csv     agreement with each original coder
  tables/reliability_summary.json     headline counters
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
reference_coder = ROOT / "data" / "validation_subsample_reference_codes.csv"

HARM = [
    "H1_Yontem", "H2_Ayrintili_Yontem", "H3_Baslikta_Intihar_Yontem",
    "H4_Lokasyon_Detayi", "H5_Gorsel", "H6_Sansasyonel_Dil",
    "H7_Romantizasyon", "H8_Tek_Neden", "H9_Intihar_Notu", "H10_Kimlik_Ifsasi",
]
PROT = [
    "P1_Yardim_Hatti", "P2_Yardim_Bilgisi", "P3_Uzman_Gorusu",
    "P4_Umut_Mesaji", "P5_Onlenebilirlik_Mesaji",
]
ITEMS = HARM + PROT
RNG = np.random.default_rng(20261022)
B = 2000


def coefficients(a: np.ndarray, b: np.ndarray) -> dict:
    """Observed agreement, Cohen's kappa and Gwet's AC1 for two binary vectors."""
    n = len(a)
    if n == 0:
        return {"n": 0, "po": np.nan, "kappa": np.nan, "ac1": np.nan}
    po = float((a == b).mean())

    pa1, pb1 = a.mean(), b.mean()
    pe_k = pa1 * pb1 + (1 - pa1) * (1 - pb1)
    kappa = (po - pe_k) / (1 - pe_k) if pe_k < 1 else np.nan

    # Gwet's AC1: chance agreement from the mean marginal probability.
    pi = (pa1 + pb1) / 2
    pe_g = 2 * pi * (1 - pi)
    ac1 = (po - pe_g) / (1 - pe_g) if pe_g < 1 else np.nan

    return {"n": n, "po": po, "kappa": kappa, "ac1": ac1}


def bootstrap_ci(a: np.ndarray, b: np.ndarray, stat: str) -> tuple[float, float]:
    n = len(a)
    if n < 5:
        return (np.nan, np.nan)
    vals = []
    for _ in range(B):
        idx = RNG.integers(0, n, n)
        v = coefficients(a[idx], b[idx])[stat]
        if not np.isnan(v):
            vals.append(v)
    if len(vals) < B * 0.5:
        return (np.nan, np.nan)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def main():
    team = pd.read_csv(ROOT / "data" / "analytic_dataset_v3.csv")
    key = pd.read_excel(ROOT / "reliability" / "ikili_kodlama_ANAHTAR_150.xlsx")
    sec = pd.read_csv(reference_coder)
    sec["ID"] = pd.to_numeric(sec["ID"], errors="coerce")
    sec = sec.dropna(subset=["ID"]).copy()
    sec["ID"] = sec["ID"].astype(int)

    # The second coder marked some articles as not codable (suspected case).
    flag = sec["cinsiyet"].astype(str).str.contains("DIŞI|ŞÜPHELİ", case=False, na=False)
    excluded = sec.loc[flag, "ID"].tolist()
    sec = sec.loc[~flag].copy()

    for c in ITEMS:
        sec[c] = pd.to_numeric(sec[c], errors="coerce")

    m = team.merge(sec[["ID"] + ITEMS], on="ID", suffixes=("_team", "_ind"),
                   how="inner", validate="one_to_one")
    m = m.merge(key[["ID", "coder"]].rename(columns={"coder": "origin_coder"}),
                on="ID", how="left")

    rows, disagreements = [], []
    for c in ITEMS:
        pair = m[[f"{c}_team", f"{c}_ind", "ID", "origin_coder"]].dropna(
            subset=[f"{c}_team", f"{c}_ind"])
        a = pair[f"{c}_team"].astype(int).to_numpy()
        b = pair[f"{c}_ind"].astype(int).to_numpy()
        st = coefficients(a, b)
        klo, khi = bootstrap_ci(a, b, "kappa")
        alo, ahi = bootstrap_ci(a, b, "ac1")
        rows.append({
            "item": c,
            "n": st["n"],
            "prevalence_team": round(float(a.mean()), 3),
            "prevalence_independent": round(float(b.mean()), 3),
            "observed_agreement": round(st["po"], 3),
            "cohen_kappa": round(st["kappa"], 3) if not np.isnan(st["kappa"]) else None,
            "kappa_ci_low": round(klo, 3) if not np.isnan(klo) else None,
            "kappa_ci_high": round(khi, 3) if not np.isnan(khi) else None,
            "gwet_ac1": round(st["ac1"], 3) if not np.isnan(st["ac1"]) else None,
            "ac1_ci_low": round(alo, 3) if not np.isnan(alo) else None,
            "ac1_ci_high": round(ahi, 3) if not np.isnan(ahi) else None,
        })
        d = pair[a != b]
        for _, r in d.iterrows():
            disagreements.append({
                "ID": int(r["ID"]), "original_coder": r["origin_coder"], "item": c,
                "team": int(r[f"{c}_team"]), "independent": int(r[f"{c}_ind"]),
            })

    by_item = pd.DataFrame(rows)
    by_item.to_csv(ROOT / "tables" / "reliability_by_item.csv", index=False)
    D = pd.DataFrame(disagreements)
    D.to_csv(ROOT / "tables" / "reliability_disagreements.csv", index=False)

    # agreement with each original coder, pooled over items
    recs = []
    for coder, g in m.groupby("origin_coder"):
        tot = agr = 0
        for c in ITEMS:
            p = g[[f"{c}_team", f"{c}_ind"]].dropna()
            tot += len(p)
            agr += int((p[f"{c}_team"] == p[f"{c}_ind"]).sum())
        recs.append({"original_coder": coder, "articles": len(g),
                     "cells": tot, "agreeing_cells": agr,
                     "agreement": round(agr / tot, 3) if tot else None})
    pd.DataFrame(recs).sort_values("agreement").to_csv(
        ROOT / "tables" / "reliability_by_coder.csv", index=False)

    summary = {
        "sample_drawn": 150,
        "returned": int(len(sec) + len(excluded)),
        "excluded_by_independent_coder": len(excluded),
        "excluded_ids": excluded,
        "analysed": int(len(m)),
        "items": len(ITEMS),
        "cells_compared": int(sum(r["n"] for r in rows)),
        "mean_observed_agreement": round(float(by_item["observed_agreement"].mean()), 3),
        "items_ac1_at_least_0_70": int((by_item["gwet_ac1"] >= 0.70).sum()),
        "items_kappa_at_least_0_70": int((by_item["cohen_kappa"] >= 0.70).sum()),
    }
    (ROOT / "tables" / "reliability_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print()
    print(by_item.to_string(index=False))


if __name__ == "__main__":
    main()
