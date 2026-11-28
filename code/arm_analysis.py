"""
Association-rule mining on the final analytic dataset, with reliability-aware
model selection and two sensitivity analyses.

Why the primary model is restricted
-----------------------------------
A rule inherits the reliability of the items it is built from. Five items fell
below the Gwet AC1 >= 0.70 threshold against the independent coder
(H2 0.62, H5 0.62, H6 0.07, H8 0.47, H10 0.69), so the primary model is mined
over the ten items that met it. The weaker items are not discarded: they return
in the sensitivity models, and the comparison shows how far the rule set depends
on them.

Models
------
primary      ten items with AC1 >= 0.70
sens_all     all fifteen items, including H6 (AC1 = 0.07)
sens_fidelity all fifteen items, restricted to articles coded by the four coders
             whose visual-item coding agreed with the reference (>= 0.80). This
             is the closest available approximation to a corpus coded the way
             the protocol intended, since per-article corrected codes do not
             exist, only corrected prevalences.

Stability
---------
Every rule in the primary model is refitted on 1,000 bootstrap resamples of the
articles. A rule's stability is the share of resamples in which it still clears
the support, confidence and lift thresholds. Rules that survive in fewer than
80% of resamples are reported as unstable; a rule that only appears at the
chosen thresholds is not a finding.

Inputs:  data/analytic_dataset_v4.csv, tables/reliability_by_item_window.csv
Outputs: tables/arm_rules_primary.csv, tables/arm_rules_sensitivity.csv,
         tables/arm_model_comparison.csv, tables/arm_summary.json
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(20261022)
NBOOT = 1000

MIN_SUPPORT = 0.05
MIN_CONFIDENCE = 0.60
MIN_LIFT = 1.05
AC1_THRESHOLD = 0.70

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

# Coders whose coding of the visual items matched the independent reference.
HIGH_FIDELITY = ["coder_D", "coder_A", "coder_F", "coder_E"]


def mine(frame: pd.DataFrame, items: list[str]) -> pd.DataFrame:
    """Apriori rules over the given binary columns, complete cases only."""
    X = frame[items].dropna()
    if X.empty:
        return pd.DataFrame()
    X = X.astype(bool)
    freq = apriori(X, min_support=MIN_SUPPORT, use_colnames=True)
    if freq.empty:
        return pd.DataFrame()
    r = association_rules(freq, metric="confidence", min_threshold=MIN_CONFIDENCE)
    r = r[r["lift"] > MIN_LIFT].copy()
    if r.empty:
        return r
    r["antecedents"] = r["antecedents"].apply(lambda s: ", ".join(sorted(s)))
    r["consequents"] = r["consequents"].apply(lambda s: ", ".join(sorted(s)))
    r["rule"] = r["antecedents"] + " -> " + r["consequents"]
    return r.sort_values("lift", ascending=False)


def stability(frame: pd.DataFrame, items: list[str], rules: list[str]) -> dict:
    """Share of bootstrap resamples in which each rule still clears thresholds."""
    X = frame[items].dropna().astype(bool).reset_index(drop=True)
    n = len(X)
    counts = {r: 0 for r in rules}
    for _ in range(NBOOT):
        idx = RNG.integers(0, n, n)
        boot = X.iloc[idx]
        freq = apriori(boot, min_support=MIN_SUPPORT, use_colnames=True)
        if freq.empty:
            continue
        rr = association_rules(freq, metric="confidence", min_threshold=MIN_CONFIDENCE)
        rr = rr[rr["lift"] > MIN_LIFT]
        if rr.empty:
            continue
        got = {", ".join(sorted(a)) + " -> " + ", ".join(sorted(c))
               for a, c in zip(rr["antecedents"], rr["consequents"])}
        for r in rules:
            if r in got:
                counts[r] += 1
    return {r: counts[r] / NBOOT for r in rules}


def main():
    df = pd.read_csv(ROOT / "data" / "analytic_dataset_v4.csv")
    rel = pd.read_csv(ROOT / "tables" / "reliability_by_item_window.csv")
    ac1 = dict(zip(rel["item"], rel["gwet_ac1"]))

    reliable = [c for c in ITEMS if ac1.get(c, 0) >= AC1_THRESHOLD]
    weak = [c for c in ITEMS if c not in reliable]

    models = {
        "primary": (df, reliable),
        "sens_all": (df, ITEMS),
        "sens_fidelity": (df[df["coder"].isin(HIGH_FIDELITY)], ITEMS),
    }

    out, comparison = [], []
    for name, (frame, items) in models.items():
        r = mine(frame, items)
        n_tx = len(frame[items].dropna())
        comparison.append({
            "model": name, "n_articles": n_tx, "n_items": len(items),
            "n_rules": int(len(r)),
            "max_lift": round(float(r["lift"].max()), 3) if len(r) else None,
        })
        if len(r):
            r = r.assign(model=name)
            out.append(r[["model", "rule", "antecedents", "consequents",
                          "support", "confidence", "lift"]])

    R = pd.concat(out, ignore_index=True) if out else pd.DataFrame()

    prim = R[R["model"] == "primary"].copy()
    if len(prim):
        st = stability(df, reliable, prim["rule"].tolist())
        prim["bootstrap_stability"] = prim["rule"].map(st).round(3)
        prim["stable"] = prim["bootstrap_stability"] >= 0.80
        for c in ("support", "confidence", "lift"):
            prim[c] = prim[c].round(4)
        prim.sort_values(["stable", "lift"], ascending=[False, False]).to_csv(
            ROOT / "tables" / "arm_rules_primary.csv", index=False)

    sens = R[R["model"] != "primary"].copy()
    for c in ("support", "confidence", "lift"):
        if c in sens:
            sens[c] = sens[c].round(4)
    sens.to_csv(ROOT / "tables" / "arm_rules_sensitivity.csv", index=False)

    comp = pd.DataFrame(comparison)
    # which primary rules survive in each sensitivity model
    if len(prim):
        prim_rules = set(prim["rule"])
        for name in ("sens_all", "sens_fidelity"):
            got = set(R.loc[R["model"] == name, "rule"])
            comp.loc[comp["model"] == name, "primary_rules_reproduced"] = (
                f"{len(prim_rules & got)}/{len(prim_rules)}")
    comp.to_csv(ROOT / "tables" / "arm_model_comparison.csv", index=False)

    summary = {
        "thresholds": {"support": MIN_SUPPORT, "confidence": MIN_CONFIDENCE,
                       "lift": MIN_LIFT},
        "ac1_threshold": AC1_THRESHOLD,
        "items_in_primary": reliable,
        "items_excluded_from_primary": {c: ac1.get(c) for c in weak},
        "n_rules_primary": int(len(prim)) if len(prim) else 0,
        "n_rules_stable": int(prim["stable"].sum()) if len(prim) else 0,
        "bootstrap_iterations": NBOOT,
    }
    (ROOT / "tables" / "arm_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print()
    print(comp.to_string(index=False))
    print()
    if len(prim):
        print(prim.sort_values("lift", ascending=False)
              [["rule", "support", "confidence", "lift", "bootstrap_stability"]]
              .head(25).to_string(index=False))


if __name__ == "__main__":
    main()
