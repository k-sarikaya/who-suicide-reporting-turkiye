"""Build the manuscript tables straight from the analysis outputs.

Nothing here is typed by hand: every cell is read from the CSV written by the
analysis scripts, so a table and the text cannot drift apart silently. The
labels are the only editorial content.
"""
from pathlib import Path
import pandas as pd
import numpy as np

T = Path("/mnt/user-data/outputs/NewArt1_update/tables")
OUT = Path("/mnt/user-data/outputs/ASR_submission")

LABEL = {
    "H1_Yontem": "H1 Method mentioned",
    "H2_Ayrintili_Yontem": "H2 Method described in detail",
    "H3_Baslikta_Intihar_Yontem": "H3 Suicide/method wording in headline",
    "H4_Lokasyon_Detayi": "H4 Specific location given",
    "H5_Gorsel": "H5 Visual content of scene or deceased",
    "H6_Sansasyonel_Dil": "H6 Sensational language",
    "H7_Romantizasyon": "H7 Romanticising framing",
    "H8_Tek_Neden": "H8 Single-cause explanation",
    "H9_Intihar_Notu": "H9 Suicide note reproduced or quoted",
    "H10_Kimlik_Ifsasi": "H10 Identity disclosed",
    "P1_Yardim_Hatti": "P1 Helpline number",
    "P2_Yardim_Bilgisi": "P2 Other help-seeking information",
    "P3_Uzman_Gorusu": "P3 Expert or scientific perspective",
    "P4_Umut_Mesaji": "P4 Message of hope or recovery",
    "P5_Onlenebilirlik_Mesaji": "P5 Suicide stated to be preventable",
}
ORDER = list(LABEL)


def pct(x, nd=1):
    return "—" if pd.isna(x) else f"{100 * float(x):.{nd}f}"


def num(x, nd=2):
    return "—" if pd.isna(x) else f"{float(x):.{nd}f}"


# ---------------------------------------------------------------- Table 1 --
rel = pd.read_csv(T / "reliability_by_item_window.csv").set_index("item")
kap = pd.read_csv(OUT / "source" / "kappa_window.csv").set_index("item")
rows = []
for it in ORDER:
    r, k = rel.loc[it], kap.loc[it]
    rows.append({
        "Item": LABEL[it],
        "Observed agreement (%)": pct(r["observed_agreement"]),
        "Cohen's κ": num(k["kappa"]),
        "Gwet's AC1": num(r["gwet_ac1"]),
        "95% CI": f"[{num(r['ac1_ci_low'])}, {num(r['ac1_ci_high'])}]",
        "Reliably measured": "Yes" if r["gwet_ac1"] >= 0.70 else "No",
    })
t1 = pd.DataFrame(rows)

# ---------------------------------------------------------------- Table 2 --
pre = pd.read_csv(T / "prevalence_final.csv").set_index("item")
cor = pd.read_csv(T / "corrected_prevalence.csv").set_index("item")
rows = []
for it in ORDER:
    p = pre.loc[it]
    corrected = p["estimate_used"] == "corrected"
    if corrected:
        est, lo, hi = p["prevalence_corrected"], p["ci_low_corrected"], p["ci_high_corrected"]
        src = "Corrected"
        c = cor.loc[it]
        denom = f"{int(round(c['direct_reference_estimate'] * c['n_reference']))}/{int(c['n_reference'])}"
    else:
        est, lo, hi = p["prevalence_team"], p["ci_low_team"], p["ci_high_team"]
        src = "Team coding"
        denom = f"{int(p['n_positive'])}/{int(p['n_valid'])}"
    rows.append({
        "Item": LABEL[it],
        "n/N": denom,
        "Prevalence (%)": pct(est),
        "95% CI": f"[{pct(lo)}, {pct(hi)}]",
        "Estimate": src,
        "Gwet's AC1": num(p["gwet_ac1"]),
        "Reliably measured": "Yes" if p["reportable"] == "evet" else "No",
    })
t2 = pd.DataFrame(rows)

# ---------------------------------------------------------------- Table 3 --
cmp_ = pd.read_csv(T / "hs_item_comparison.csv").set_index("item")
mod = pd.read_csv(T / "hs_adjusted_models.csv")
pool = mod[(mod["model"] == "pooled") & (mod["term"] == "hs_any")].set_index("item")
rows = []
for it in ORDER:
    c = cmp_.loc[it]
    aor = ci = ph = "—"
    if it in pool.index and pd.notna(pool.loc[it, "or"]):
        m = pool.loc[it]
        aor = num(m["or"])
        ci = f"[{num(m['ci_low'])}, {num(m['ci_high'])}]"
        ph = ("< .001" if m.get("p_holm", np.nan) < 0.001
              else f"{m['p_holm']:.3f}".lstrip("0")
              if pd.notna(m.get("p_holm", np.nan)) else "—")
    elif it in pool.index:
        aor = "not estimable"
    rows.append({
        "Item": LABEL[it],
        "Homicide-suicide (%)": pct(c["hs_any_prev"]),
        "Single suicide (%)": pct(c["single_prev"]),
        "Difference (pp)": f"{c['difference_points']:+.1f}",
        "Adjusted OR": aor,
        "95% CI": ci,
        "Holm p": ph,
        "Reliably measured": "Yes" if c["reliable"] == "evet" else "No",
    })
t3 = pd.DataFrame(rows)

# ------------------------------------------------------------ Table S-comp -
comp = pd.read_csv(T / "hs_group_composition.csv")

for name, df in [("Table1_reliability", t1), ("Table2_prevalence", t2),
                 ("Table3_event_type", t3), ("TableS2_group_composition", comp)]:
    df.astype(str).to_csv(OUT / "source" / f"{name}.csv", index=False)
    print(f"### {name}")
    print(df.to_markdown(index=False))
    print()
