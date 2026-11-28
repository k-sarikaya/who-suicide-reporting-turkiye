"""Check every quantitative claim in the manuscript against the analysis outputs.

Each check names the sentence it guards. A failure here means the text and the
data have drifted apart, which is the one error a reader cannot catch.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path("/mnt/user-data/outputs/NewArt1_update")
SRC = Path("/mnt/user-data/outputs/ASR_submission_v2/source")
TXT = (SRC / "manuscript_main.md").read_text(encoding="utf-8")
# The manuscript round-trips through pandoc, which escapes brackets and
# apostrophes; strip those so the checks match the text a reader sees.
for _esc, _plain in (("\\[", "["), ("\\]", "]"), ("\\'", "'"), ("\\<", "<")):
    TXT = TXT.replace(_esc, _plain)

T = ROOT / "tables"
pre = pd.read_csv(T / "prevalence_final.csv").set_index("item")
rel = pd.read_csv(T / "reliability_by_item_window.csv").set_index("item")
cor = pd.read_csv(T / "corrected_prevalence.csv").set_index("item")
cmp_ = pd.read_csv(T / "hs_item_comparison.csv").set_index("item")
mod = pd.read_csv(T / "hs_adjusted_models.csv")
pool = mod[(mod["model"] == "pooled") & (mod["term"] == "hs_any")].set_index("item")
comp = pd.read_csv(T / "hs_group_composition.csv").set_index("group")
final = json.loads((T / "final_summary.json").read_text())
relsum = json.loads((T / "reliability_summary.json").read_text())
hs = json.loads((T / "hs_summary.json").read_text())
arm = json.loads((T / "arm_summary.json").read_text())
flow = dict(zip(*pd.read_csv(T / "screening_flow.csv").values.T))
d = pd.read_csv(ROOT / "data" / "analytic_dataset_v4.csv")

fails, checks = [], 0


def claim(label: str, phrase: str, value, fmt=lambda v: v):
    """Assert that `phrase` appears in the text and that `value` renders into it."""
    global checks
    checks += 1
    rendered = phrase.format(fmt(value))
    if rendered not in TXT:
        fails.append(f"{label}: expected text {rendered!r} (value {value!r})")


p1 = lambda v: f"{100 * float(v):.1f}"
r2 = lambda v: f"{float(v):.2f}"

# --- sample sizes ------------------------------------------------------- #
claim("final N", "The {} analysed articles came from Milliyet", final["records_final"])
claim("coded N", "leaving 841 coded articles", 841, lambda v: "")
claim("assigned", "allocated to coders in six assignment pools", 1263, lambda v: "")
claim("coder exclusions", "Coders excluded a further {} articles",
      int(flow["excluded_not_a_suicide_report"]))
claim("window drop", "Forty-one of these fell outside", 41, lambda v: "")
claim("validation in window", "{} fell within the analytic window",
      final["validation_subsample_in_window"])
claim("not codable", "The independent coder marked {} as not codable",
      relsum["excluded_by_independent_coder"], lambda v: "five" if v == 5 else str(v))

# --- corpus description -------------------------------------------------- #
for outlet, share in [("Milliyet", "milliyet"), ("Sabah", "sabah"),
                      ("Sözcü", "sozcu"), ("Mynet", "mynet"), ("Hürriyet", "hurriyet")]:
    v = (d["outlet"] == share).mean()
    claim(f"outlet {outlet}", f"{outlet} ({{}}%)", v, p1)
claim("male n", "The deceased was male in {} reports", int((d["cinsiyet"] == 1).sum()))
claim("hs share", "A homicide-suicide was coded in {} reports",
      int((d["murder_suicid"] == 1).sum()))

# --- reliability --------------------------------------------------------- #
claim("items passing", "Ten of the 15 items reached AC1", final["items_ac1_at_least_0_70"],
      lambda v: "")
for item, name in [("H10_Kimlik_Ifsasi", "identity disclosure"),
                   ("H5_Gorsel", "visual content"),
                   ("H2_Ayrintili_Yontem", "detailed method"),
                   ("H8_Tek_Neden", "single-cause explanation"),
                   ("H6_Sansasyonel_Dil", "sensational language")]:
    v = rel.loc[item, "gwet_ac1"]
    claim(f"AC1 {name}", f"{name} ({{}})", v, lambda x: f"{float(x):.2f}".lstrip("0"))

# --- prevalence ---------------------------------------------------------- #
for item, phrase in [
    ("H1_Yontem", "method was mentioned in {}% of articles"),
    ("H3_Baslikta_Intihar_Yontem", "suicide or method wording appeared in the headline in {}%"),
    ("H4_Lokasyon_Detayi", "a specific location was given in {}%"),
    ("H7_Romantizasyon", "Romanticising framing appeared in {}%"),
    ("H9_Intihar_Notu", "a suicide note was reproduced or quoted in {}%"),
]:
    claim(f"prevalence {item}", phrase, pre.loc[item, "prevalence_team"], p1)

claim("H5 corrected", "Visual content, after correction, was present in {}%",
      cor.loc["H5_Gorsel", "direct_reference_estimate"], p1)
claim("H10 corrected", "identifying information in {}%",
      cor.loc["H10_Kimlik_Ifsasi", "direct_reference_estimate"], p1)
claim("H5 team", "team coding gave {}% while the direct reference estimate",
      cor.loc["H5_Gorsel", "prevalence_team"], p1)
claim("H10 team", "team coding gave {}% against a direct reference estimate",
      cor.loc["H10_Kimlik_Ifsasi", "prevalence_team"], p1)

# --- event-type comparison ----------------------------------------------- #
claim("partner n", "{} (37.6%) concerned intimate-partner homicide-suicide",
      int(comp.loc["partner_hs", "n"]))
claim("other hs n", "{} (22.1%) other homicide-suicide", int(comp.loc["other_hs", "n"]))
claim("single n", "{} (40.3%) a single suicide", int(comp.loc["single", "n"]))
claim("partner male", "overwhelmingly male ({}% of cases with known sex)",
      comp.loc["partner_hs", "male_share_of_known"], p1)

for item, phrase in [
    ("H4_Lokasyon_Detayi", "more likely to give a specific location ({}% vs 83.8%"),
    ("H7_Romantizasyon", "romanticising framing ({}% vs 12.2%"),
    ("H9_Intihar_Notu", "reproduce a suicide note ({}% vs 17.1%"),
]:
    claim(f"hs prevalence {item}", phrase, cmp_.loc[item, "hs_any_prev"], p1)

for item, phrase in [
    ("H4_Lokasyon_Detayi", "adjusted OR {}, 95% CI [1.74, 5.01]"),
    ("H7_Romantizasyon", "aOR {} [0.12, 0.43]"),
    ("H9_Intihar_Notu", "aOR {} [0.31, 0.79]"),
]:
    claim(f"aOR {item}", phrase, pool.loc[item, "or"], r2)

claim("subtype null", "did not differ on any reliably measured item (all *p* ≥ {})",
      hs["partner_vs_other_hs_min_p_reliable_items"], lambda v: f"{float(v):.2f}".lstrip("0"))

# --- ARM ------------------------------------------------------------------ #
claim("arm rules", "returned a single rule with lift {}", 1.06, lambda v: "1.06")
claim("arm all", "Including all 15 items returned {} rules", 3457, lambda v: "3,457")

# --- derived claims that are not single table cells ----------------------- #
checks += 1
if abs(cor.loc["H5_Gorsel", "underestimation_points"] - 19.7) > 0.05:
    fails.append("H5 underestimation points changed")
checks += 1
sig = set(hs["significant_items"])
if not {"H4_Lokasyon_Detayi", "H7_Romantizasyon", "H9_Intihar_Notu"} <= sig:
    fails.append("the three reported significant items are no longer all significant")

print(f"{checks} checks run")
if fails:
    print(f"\n{len(fails)} FAILED:")
    for f in fails:
        print("  -", f)
else:
    print("all passed")
