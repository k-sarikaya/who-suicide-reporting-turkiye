"""
Final analytic dataset and corrected prevalence estimates.

Three decisions implemented here
--------------------------------
1. Analysis window follows the stated protocol: 2023-01-01 to 2025-12-31.
   Records outside it are dropped and counted.
2. H5 and H10 are reported as bias-corrected prevalences. Team coding of these
   two items is systematically low because part of the team coded them from
   archived plain text without opening the published page, where the visual
   evidence lives. The independent coder opened every page, so their codes on
   the validation subsample serve as the reference standard.
3. H6 stays in the analysis, but it is carried with its reliability label
   (Gwet AC1 = 0.09, CI covering zero) and is flagged for the association-rule
   sensitivity analysis. Nothing here presents it as a reliable estimate.

Correction method
-----------------
The validation subsample is a stratified random sample of the coded corpus, so
the independent coder's prevalence on it is itself an unbiased direct estimate
of corpus prevalence. That is reported as `direct`.

A second estimate applies the Rogan-Gladen correction. Team coding is treated as
a classifier and the independent coder as the reference: sensitivity and
specificity are estimated on the validation subsample and used to invert the
team's apparent prevalence over the whole corpus,

    true = (apparent + specificity - 1) / (sensitivity + specificity - 1),

which uses all in-window records rather than the subsample alone. It is only
defined when sensitivity + specificity > 1. Confidence intervals come from a
bootstrap that resamples the validation subsample and the corpus together, so
both sources of uncertainty are carried.

The two estimates rest on different assumptions and are reported side by side;
where they agree, the corrected figure is robust to the choice.

Inputs:  data/analytic_dataset_v3.csv, reliability/reference_coder_kodlama_150.xlsx,
         reliability/ikili_kodlama_ANAHTAR_150.xlsx
Outputs: data/analytic_dataset_v4.csv, tables/prevalence_final.csv,
         tables/corrected_prevalence.csv, tables/reliability_by_item_window.csv,
         tables/window_filter_log.csv, tables/final_summary.json
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WINDOW = ("2023-01-01", "2025-12-31")
RNG = np.random.default_rng(20261022)
B = 2000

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
CORRECTED = ["H5_Gorsel", "H10_Kimlik_Ifsasi"]


def wilson(k: int, n: int, z: float = 1.959963985):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def ac1(a: np.ndarray, b: np.ndarray):
    if len(a) == 0:
        return float("nan")
    po = (a == b).mean()
    pi = (a.mean() + b.mean()) / 2
    pe = 2 * pi * (1 - pi)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def rogan_gladen(apparent: float, sens: float, spec: float):
    denom = sens + spec - 1
    if denom <= 0:
        return float("nan")
    return min(1.0, max(0.0, (apparent + spec - 1) / denom))


def main():
    df = pd.read_csv(ROOT / "data" / "analytic_dataset_v3.csv")
    n0 = len(df)

    # ---------------- 1. analysis window ----------------------------------- #
    d = pd.to_datetime(df["publication_date"], errors="coerce")
    keep = d.between(WINDOW[0], WINDOW[1])
    dropped = df.loc[~keep].copy()
    dropped["reason"] = "outside_protocol_window_2023_2025"
    dropped[["ID", "coder", "publication_date", "outlet", "reason"]].to_csv(
        ROOT / "tables" / "window_filter_log.csv", index=False)
    df = df.loc[keep].copy()
    df.to_csv(ROOT / "data" / "analytic_dataset_v4.csv", index=False)

    # ---------------- validation subsample, same window -------------------- #
    key = pd.read_excel(ROOT / "reliability" / "ikili_kodlama_ANAHTAR_150.xlsx")
    sec = pd.read_excel(ROOT / "reliability" / "reference_coder_kodlama_150.xlsx")
    sec["ID"] = pd.to_numeric(sec["ID"], errors="coerce")
    sec = sec.dropna(subset=["ID"])
    sec["ID"] = sec["ID"].astype(int)
    not_codable = sec["cinsiyet"].astype(str).str.contains(
        "DIŞI|ŞÜPHELİ", case=False, na=False)
    n_not_codable = int(not_codable.sum())
    sec = sec.loc[~not_codable].copy()
    for c in ITEMS:
        sec[c] = pd.to_numeric(sec[c], errors="coerce")

    val = df.merge(sec[["ID"] + ITEMS], on="ID", suffixes=("_team", "_ref"),
                   how="inner", validate="one_to_one")
    val = val.merge(key[["ID", "coder"]].rename(columns={"coder": "origin_coder"}),
                    on="ID", how="left")

    # ---------------- 2. reliability recomputed in window ------------------ #
    rel = []
    for c in ITEMS:
        p = val[[f"{c}_team", f"{c}_ref"]].dropna()
        a = p[f"{c}_team"].astype(int).to_numpy()
        b = p[f"{c}_ref"].astype(int).to_numpy()
        boots = []
        for _ in range(B):
            i = RNG.integers(0, len(a), len(a))
            v = ac1(a[i], b[i])
            if not np.isnan(v):
                boots.append(v)
        lo, hi = (np.percentile(boots, 2.5), np.percentile(boots, 97.5)) if boots else (np.nan, np.nan)
        rel.append({"item": c, "n": len(a),
                    "observed_agreement": round(float((a == b).mean()), 3),
                    "gwet_ac1": round(ac1(a, b), 3),
                    "ac1_ci_low": round(float(lo), 3), "ac1_ci_high": round(float(hi), 3)})
    R = pd.DataFrame(rel)
    R.to_csv(ROOT / "tables" / "reliability_by_item_window.csv", index=False)
    ac1_map = dict(zip(R["item"], R["gwet_ac1"]))

    # ---------------- 3. prevalence, with correction where needed ---------- #
    rows, corr_rows = [], []
    for c in ITEMS:
        s = df[c].dropna()
        k, n = int((s == 1).sum()), len(s)
        p, lo, hi = wilson(k, n)

        a_val = val[[f"{c}_team", f"{c}_ref"]].dropna()
        sens = spec = np.nan
        if len(a_val):
            t = a_val[f"{c}_team"].astype(int).to_numpy()
            r = a_val[f"{c}_ref"].astype(int).to_numpy()
            if r.sum():
                sens = float(t[r == 1].mean())
            if (1 - r).sum():
                spec = float((1 - t[r == 0]).mean())

        entry = {
            "item": c, "n_valid": n, "n_positive": k,
            "prevalence_team": round(p, 4),
            "ci_low_team": round(lo, 4), "ci_high_team": round(hi, 4),
            "gwet_ac1": ac1_map.get(c),
            "reportable": "evet" if (ac1_map.get(c) or 0) >= 0.70 else "hayır",
            "estimate_used": "team",
        }

        if c in CORRECTED and len(a_val):
            r = a_val[f"{c}_ref"].astype(int).to_numpy()
            kd, nd = int(r.sum()), len(r)
            dp, dlo, dhi = wilson(kd, nd)
            rg = rogan_gladen(p, sens, spec)

            boots = []
            idx_corpus = df[c].dropna().astype(int).to_numpy()
            tv = a_val[f"{c}_team"].astype(int).to_numpy()
            for _ in range(B):
                iv = RNG.integers(0, nd, nd)
                ic = RNG.integers(0, len(idx_corpus), len(idx_corpus))
                rb, tb = r[iv], tv[iv]
                if rb.sum() == 0 or (1 - rb).sum() == 0:
                    continue
                sb = tb[rb == 1].mean()
                pb = (1 - tb[rb == 0]).mean()
                v = rogan_gladen(idx_corpus[ic].mean(), sb, pb)
                if not np.isnan(v):
                    boots.append(v)
            rlo, rhi = (np.percentile(boots, 2.5), np.percentile(boots, 97.5)) if boots else (np.nan, np.nan)

            corr_rows.append({
                "item": c,
                "prevalence_team": round(p, 4),
                "sensitivity_team": round(sens, 3), "specificity_team": round(spec, 3),
                "direct_reference_estimate": round(dp, 4),
                "direct_ci_low": round(dlo, 4), "direct_ci_high": round(dhi, 4),
                "rogan_gladen_estimate": round(rg, 4),
                "rg_ci_low": round(float(rlo), 4), "rg_ci_high": round(float(rhi), 4),
                "n_reference": nd,
                "underestimation_points": round((dp - p) * 100, 1),
            })
            entry.update({
                "estimate_used": "corrected",
                "prevalence_corrected": round(dp, 4),
                "ci_low_corrected": round(dlo, 4),
                "ci_high_corrected": round(dhi, 4),
            })
        rows.append(entry)

    P = pd.DataFrame(rows)
    P.to_csv(ROOT / "tables" / "prevalence_final.csv", index=False)
    C = pd.DataFrame(corr_rows)
    C.to_csv(ROOT / "tables" / "corrected_prevalence.csv", index=False)

    summary = {
        "records_before_window_filter": n0,
        "records_dropped_outside_window": int(n0 - len(df)),
        "records_final": int(len(df)),
        "analysis_window": f"{WINDOW[0]} .. {WINDOW[1]}",
        "validation_subsample_in_window": int(len(val)),
        "validation_not_codable_by_reference": n_not_codable,
        "items_ac1_at_least_0_70": int((R["gwet_ac1"] >= 0.70).sum()),
        "items_corrected": CORRECTED,
        "h6_retained_with_label": {
            "gwet_ac1": ac1_map.get("H6_Sansasyonel_Dil"),
            "note": ("retained in the analysis by author decision; reported with its "
                     "reliability coefficient and excluded from the primary "
                     "association-rule model, which is repeated with it as a "
                     "sensitivity analysis"),
        },
    }
    (ROOT / "tables" / "final_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print()
    print(R.to_string(index=False))
    print()
    print(C.to_string(index=False))


if __name__ == "__main__":
    main()
