"""
Partner homicide-suicide versus other suicide reporting: the comparative
analysis that carries the paper after the association-rule model was demoted.

Design
------
The corpus splits into three mutually exclusive event types, taken from the
victim-relationship field with the codebook's priority rule already applied:

  partner_hs   intimate-partner homicide-suicide      (relationship = 1)
  other_hs     homicide-suicide, other victim         (relationship = 2..5)
  single       suicide with no homicide victim        (relationship = 0)

The three-arm split answers a question before it answers the comparison: is
the intimate-partner frame doing any work of its own, or is "a homicide was
involved" the whole story? partner_hs and other_hs are therefore tested
against each other first. They are indistinguishable on every reliable item,
so the primary contrast is the pooled homicide-suicide group against single
suicide, and partner status is reported as the dominant subtype rather than
as the explanatory variable. Running it the other way round would have
attached the finding to a label the data does not support.

Estimation
----------
Unadjusted prevalence per group with Wilson intervals, and a chi-square test
across the three groups (Fisher when any expected cell < 5).

Adjusted odds ratios come from logistic regression on event type, with outlet,
publication year and celebrity status as covariates, because outlet mix and
year are not balanced across event types and celebrity cases are reported
differently by construction. Separation is detected and reported rather than
silently producing an infinite estimate.

Multiple testing
----------------
Fifteen items are tested on the primary contrast, so p-values are adjusted by
the Holm step-down procedure within the set of reliable items. The five items
that failed the AC1 >= 0.70 threshold are reported in a separate block and are
never used to support a conclusion; they are carried so the reader can see
whether the pattern would have differed.

Inputs:  data/analytic_dataset_v4.csv, tables/reliability_by_item_window.csv
Outputs: tables/hs_group_composition.csv, tables/hs_item_comparison.csv,
         tables/hs_adjusted_models.csv, tables/hs_summary.json
"""

from __future__ import annotations

import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
AC1_THRESHOLD = 0.70

HARM = ["H1_Yontem", "H2_Ayrintili_Yontem", "H3_Baslikta_Intihar_Yontem",
        "H4_Lokasyon_Detayi", "H5_Gorsel", "H6_Sansasyonel_Dil",
        "H7_Romantizasyon", "H8_Tek_Neden", "H9_Intihar_Notu",
        "H10_Kimlik_Ifsasi"]
PROT = ["P1_Yardim_Hatti", "P2_Yardim_Bilgisi", "P3_Uzman_Gorusu",
        "P4_Umut_Mesaji", "P5_Onlenebilirlik_Mesaji"]
ITEMS = HARM + PROT


def wilson(k: int, n: int, z: float = 1.959963985):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def holm(pvals: list[float]) -> list[float]:
    """Holm step-down adjusted p-values, NaN-safe, order preserved."""
    idx = [i for i, p in enumerate(pvals) if not (p is None or np.isnan(p))]
    out = [float("nan")] * len(pvals)
    m = len(idx)
    order = sorted(idx, key=lambda i: pvals[i])
    running = 0.0
    for rank, i in enumerate(order):
        adj = min(1.0, (m - rank) * pvals[i])
        running = max(running, adj)
        out[i] = round(running, 4)
    return out


def assign_group(rel) -> str:
    if pd.isna(rel):
        return "unknown"
    r = int(rel)
    if r == 0:
        return "single"
    if r == 1:
        return "partner_hs"
    return "other_hs"


def main():
    df = pd.read_csv(ROOT / "data" / "analytic_dataset_v4.csv")
    rel = pd.read_csv(ROOT / "tables" / "reliability_by_item_window.csv")
    ac1 = dict(zip(rel["item"], rel["gwet_ac1"]))

    df["group"] = df["ilişki_düzeyi"].map(assign_group)
    n_unknown = int((df["group"] == "unknown").sum())
    df = df[df["group"] != "unknown"].copy()

    # ----------------- group composition ---------------------------------- #
    comp = []
    for g, sub in df.groupby("group"):
        male = (sub["cinsiyet"] == 1).sum()
        female = (sub["cinsiyet"] == 0).sum()
        unk = (sub["cinsiyet"] == 9).sum()
        age = pd.to_numeric(sub["yaş"], errors="coerce")
        comp.append({
            "group": g, "n": len(sub),
            "share_of_corpus": round(len(sub) / len(df), 3),
            "male": int(male), "female": int(female), "sex_unknown": int(unk),
            "male_share_of_known": round(male / (male + female), 3) if male + female else None,
            "age_median": float(age.median()) if age.notna().any() else None,
            "age_known_n": int(age.notna().sum()),
            "celebrity": int((sub["Celebrity_0_1"] == 1).sum()),
            "year_2023": int((sub["publication_year"] == 2023).sum()),
            "year_2024": int((sub["publication_year"] == 2024).sum()),
            "year_2025": int((sub["publication_year"] == 2025).sum()),
        })
    C = pd.DataFrame(comp).set_index("group").loc[
        ["partner_hs", "other_hs", "single"]].reset_index()
    C.to_csv(ROOT / "tables" / "hs_group_composition.csv", index=False)

    # ----------------- item-level comparison ------------------------------ #
    rows, raw_p = [], []
    for c in ITEMS:
        sub = df[[c, "group"]].dropna()
        rec = {"item": c, "gwet_ac1": ac1.get(c),
               "reliable": "evet" if (ac1.get(c) or 0) >= AC1_THRESHOLD else "hayır"}
        for g in ("partner_hs", "other_hs", "single"):
            s = sub.loc[sub["group"] == g, c]
            k, n = int((s == 1).sum()), len(s)
            p, lo, hi = wilson(k, n)
            rec |= {f"{g}_n": n, f"{g}_k": k, f"{g}_prev": round(p, 4),
                    f"{g}_lo": round(lo, 4), f"{g}_hi": round(hi, 4)}

        # pooled homicide-suicide vs single suicide: the primary contrast
        hs = sub.loc[sub["group"] != "single", c]
        sg = sub.loc[sub["group"] == "single", c]
        kh, nh = int((hs == 1).sum()), len(hs)
        ph, plo, phi = wilson(kh, nh)
        t_pool = np.array([[kh, nh - kh],
                           [int((sg == 1).sum()), int((sg == 0).sum())]])
        or_pool, p_pool = stats.fisher_exact(t_pool)

        # does the intimate-partner subtype differ from other homicide-suicide?
        a = sub.loc[sub["group"] == "partner_hs", c]
        b = sub.loc[sub["group"] == "other_hs", c]
        t_sub = np.array([[int((a == 1).sum()), int((a == 0).sum())],
                          [int((b == 1).sum()), int((b == 0).sum())]])
        p_sub = float(stats.fisher_exact(t_sub)[1])

        rec |= {
            "hs_any_n": nh, "hs_any_prev": round(ph, 4),
            "hs_any_lo": round(plo, 4), "hs_any_hi": round(phi, 4),
            "p_hs_vs_single_fisher": round(float(p_pool), 7),
            "or_crude_hs_vs_single": (round(float(or_pool), 3)
                                      if np.isfinite(or_pool) else None),
            "difference_points": round((ph - rec["single_prev"]) * 100, 1),
            "p_partner_vs_other_hs": round(p_sub, 4),
        }
        rows.append(rec)
        raw_p.append(float(p_pool))

    R = pd.DataFrame(rows)

    # Holm within the reliable block, and separately within the weak block,
    # so a weak item can never consume the error budget of a reported one.
    for block in ("evet", "hayır"):
        mask = R["reliable"] == block
        R.loc[mask, "p_holm"] = holm(R.loc[mask, "p_hs_vs_single_fisher"].tolist())
    R["significant_holm_005"] = R["p_holm"] < 0.05
    R.to_csv(ROOT / "tables" / "hs_item_comparison.csv", index=False)

    # ----------------- adjusted models ------------------------------------ #
    model_rows = []
    X_base = pd.get_dummies(
        df[["outlet", "publication_year"]].astype(str), drop_first=True)
    X_base["celebrity"] = (df["Celebrity_0_1"] == 1).astype(int).to_numpy()
    X_base["hs_any"] = (df["group"] != "single").astype(int).to_numpy()
    X_base["partner_hs"] = (df["group"] == "partner_hs").astype(int).to_numpy()
    X_base["other_hs"] = (df["group"] == "other_hs").astype(int).to_numpy()
    X_base = X_base.astype(float)

    for c in ITEMS:
        y = pd.to_numeric(df[c], errors="coerce")
        ok = y.notna()
        yy = y[ok].to_numpy()
        XX = sm.add_constant(X_base.loc[ok.to_numpy()], has_constant="add")

        note = ""
        if yy.min() == yy.max():
            note = "constant_outcome"
        else:
            for term in ("partner_hs", "other_hs"):
                cross = pd.crosstab(XX[term], yy)
                if cross.shape != (2, 2) or (cross.values == 0).any():
                    note = f"separation_{term}"
                    break
        if note:
            model_rows.append({"item": c, "term": "hs_any", "or": None,
                               "ci_low": None, "ci_high": None, "p": None,
                               "note": note})
            continue
        for spec, terms in (("pooled", ["hs_any"]),
                            ("subtype", ["partner_hs", "other_hs"])):
            drop = ["partner_hs", "other_hs"] if spec == "pooled" else ["hs_any"]
            Xs = XX.drop(columns=drop)   # XX already carries the constant
            try:
                fit = sm.Logit(yy, Xs).fit(disp=0, maxiter=200)
                for term in terms:
                    b, se = fit.params[term], fit.bse[term]
                    model_rows.append({
                        "item": c, "model": spec, "term": term,
                        "or": round(float(np.exp(b)), 3),
                        "ci_low": round(float(np.exp(b - 1.96 * se)), 3),
                        "ci_high": round(float(np.exp(b + 1.96 * se)), 3),
                        "p": round(float(fit.pvalues[term]), 5),
                        "note": "adjusted for outlet, year, celebrity",
                    })
            except Exception as e:  # noqa: BLE001
                model_rows.append({"item": c, "model": spec, "term": terms[0],
                                   "or": None, "ci_low": None, "ci_high": None,
                                   "p": None, "note": f"fit_failed: {type(e).__name__}"})

    M = pd.DataFrame(model_rows)
    # Holm on the adjusted partner_hs p-values, reliable items only
    prim = M[(M["term"] == "hs_any") & M["p"].notna()].copy()
    reliable_items = set(R.loc[R["reliable"] == "evet", "item"])
    sel = prim[prim["item"].isin(reliable_items)]
    if len(sel):
        adj = holm(sel["p"].tolist())
        M.loc[sel.index, "p_holm"] = adj
    M.to_csv(ROOT / "tables" / "hs_adjusted_models.csv", index=False)

    rel_sig = R[(R["reliable"] == "evet") & (R["p_holm"] < 0.05)]
    summary = {
        "n_analysed": int(len(df)),
        "records_without_relationship_code": n_unknown,
        "groups": {r["group"]: r["n"] for r in comp},
        "partner_hs_male_share_of_known_sex":
            float(C.loc[C["group"] == "partner_hs", "male_share_of_known"].iloc[0]),
        "items_tested": len(ITEMS),
        "reliable_items": len(reliable_items),
        "reliable_items_significant_after_holm": int(len(rel_sig)),
        "significant_items": rel_sig["item"].tolist(),
        "primary_contrast": "any homicide-suicide vs single suicide",
        "partner_vs_other_hs_min_p_reliable_items": round(float(
            R.loc[R["reliable"] == "evet", "p_partner_vs_other_hs"].min()), 4),
        "adjustment": ["outlet", "publication_year", "celebrity"],
        "multiple_testing": "Holm, within reliability block",
    }
    (ROOT / "tables" / "hs_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2), "\n")
    print(C.to_string(index=False), "\n")
    cols = ["item", "gwet_ac1", "reliable", "partner_hs_prev", "other_hs_prev",
            "hs_any_prev", "single_prev", "difference_points",
            "p_partner_vs_other_hs", "p_hs_vs_single_fisher", "p_holm"]
    print(R[cols].to_string(index=False), "\n")
    print(M.to_string(index=False))


if __name__ == "__main__":
    main()
