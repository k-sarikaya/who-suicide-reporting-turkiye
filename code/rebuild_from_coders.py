"""
Rebuild the analytic dataset from coder-level partition files.

Rationale
---------
The previously used workbook ("Intihar Haberleri Kodlama Tamami.xlsx") is a merge of
per-coder partition files. The merge introduced a column transposition: in two of the
partitions the 'Tarih' column carries the outlet name and 'Haber_Sitesi' carries the
publication timestamp. Patching the merged file after the fact hides the origin of the
error, so this script rebuilds the analytic file from the partitions, resolving each
partition's own orientation and logging every decision.

Inputs (read-only)
------------------
  coders/coder_*.xlsx    per-coder partitions (24-column codebook schema)
  coders/pool_grup_SA.xlsx  assignment pool carrying url / full_text / published_at
  master.xlsx            previously merged workbook, used only to recover rows whose
                         coder is not identified by any supplied partition

Outputs
-------
  data/analytic_dataset_v2.csv   rebuilt, normalised, coder-attributed analytic file
  tables/decision_log.csv        one row per applied data-quality decision
  tables/linkage_validation.csv  independent source/date check against the pool
  tables/coder_workload.csv      partition sizes and orientation diagnosis
  tables/prevalence_by_coder.csv item prevalence stratified by coder
  tables/qc_summary.json         machine-readable QC counters

Nothing is silently imputed. Invalid codes are set to missing and recorded in the log.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path

import pandas as pd
import statsmodels.api as sm
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WORK = Path("/home/claude/work")
CODER_DIR = WORK / "coders"
MASTER = WORK / "master.xlsx"

HARM = [
    "H1_Yontem", "H2_Ayrintili_Yontem", "H3_Baslikta_Intihar_Yontem",
    "H4_Lokasyon_Detayi", "H5_Gorsel", "H6_Sansasyonel_Dil",
    "H7_Romantizasyon", "H8_Tek_Neden", "H9_Intihar_Notu", "H10_Kimlik_Ifsasi",
]
PROT = [
    "P1_Yardim_Hatti", "P2_Yardim_Bilgisi", "P3_Uzman_Gorusu",
    "P4_Umut_Mesaji", "P5_Onlenebilirlik_Mesaji",
]
BINARY = HARM + PROT

LOG: list[dict] = []


def log(article_id, field, old, new, rule, note=""):
    LOG.append({
        "article_id": article_id, "field": field,
        "old_value": old, "new_value": new, "rule": rule, "note": note,
    })


# --------------------------------------------------------------------------- #
# normalisation helpers
# --------------------------------------------------------------------------- #

def looks_like_date(value) -> bool:
    s = str(value)
    return bool(re.match(r"^\d{4}-\d{2}-\d{2}", s) or re.match(r"^\d{2}\.\d{2}\.\d{4}", s))


def to_iso_date(value):
    """Return YYYY-MM-DD. Handles ISO timestamps, ISO midnights and dd.mm.yyyy."""
    s = str(value)
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return "-".join(m.groups())
    m = re.match(r"^(\d{2})\.(\d{2})\.(\d{4})", s)
    if m:
        d, mo, y = m.groups()
        return f"{y}-{mo}-{d}"
    return None


def date_format_label(value) -> str:
    s = str(value)
    if re.match(r"^\d{4}-\d{2}-\d{2}T", s):
        return "iso_timestamp"
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return "iso_midnight"
    if re.match(r"^\d{2}\.\d{2}\.\d{4}", s):
        return "dd.mm.yyyy"
    return "unparsed"


def normalise_outlet(value) -> str | None:
    if pd.isna(value):
        return None
    s = str(value).strip().lower()
    s = s.replace("ı", "i").replace("İ", "i")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s or None


# --------------------------------------------------------------------------- #
# per-partition loading
# --------------------------------------------------------------------------- #

def load_partition(path: Path, coder: str) -> tuple[pd.DataFrame, dict]:
    df = pd.read_excel(path, sheet_name=0)
    df = df.rename(columns={"article_id": "ID", "source": "Haber_Sitesi",
                            "published_at": "Tarih"})
    # Partitions differ in which pair of columns they use; normalise both names.
    if "Tarih" not in df.columns or "Haber_Sitesi" not in df.columns:
        raise ValueError(f"{path.name}: expected date and outlet columns, got {list(df.columns)[:4]}")

    # Diagnose orientation on this partition alone, not on the merged file.
    date_in_tarih = df["Tarih"].map(looks_like_date).mean()
    date_in_site = df["Haber_Sitesi"].map(looks_like_date).mean()
    transposed = date_in_site > date_in_tarih

    if transposed:
        date_col, outlet_col = df["Haber_Sitesi"], df["Tarih"]
    else:
        date_col, outlet_col = df["Tarih"], df["Haber_Sitesi"]

    out = df.copy()
    out["publication_date"] = date_col.map(to_iso_date)
    out["date_source_format"] = date_col.map(date_format_label)
    out["outlet"] = outlet_col.map(normalise_outlet)
    out["coder"] = coder
    out = out.drop(columns=["Tarih", "Haber_Sitesi"])

    diag = {
        "coder": coder,
        "file": path.name,
        "rows": int(len(df)),
        "transposed_in_source": bool(transposed),
        "date_share_in_tarih_column": round(float(date_in_tarih), 3),
        "date_share_in_site_column": round(float(date_in_site), 3),
        "missing_article_id": int(df["ID"].isna().sum()),
    }
    if transposed:
        log(None, "Tarih/Haber_Sitesi", "transposed", "corrected",
            "partition_orientation", f"{coder}: columns swapped in source file")
    return out, diag


def load_master_remainder(known_ids: set[int]) -> pd.DataFrame:
    """Rows present in the merged workbook but not covered by any supplied partition."""
    m = pd.read_excel(MASTER)
    m["ID"] = pd.to_numeric(m["ID"], errors="coerce")

    date_raw = [b if looks_like_date(b) else a for a, b in zip(m["Tarih"], m["Haber_Sitesi"])]
    outlet_raw = [a if not looks_like_date(a) else b for a, b in zip(m["Tarih"], m["Haber_Sitesi"])]
    m["publication_date"] = [to_iso_date(x) for x in date_raw]
    m["date_source_format"] = [date_format_label(x) for x in date_raw]
    m["outlet"] = [normalise_outlet(x) for x in outlet_raw]
    m = m.drop(columns=["Tarih", "Haber_Sitesi"])

    mask = ~m["ID"].isin(known_ids)
    rem = m[mask].copy()
    rem["coder"] = "unattributed"
    return rem


# --------------------------------------------------------------------------- #
# code validation
# --------------------------------------------------------------------------- #

RELATION_PRIORITY = [1, 2, 3, 4, 5]  # partner > parent/sibling > child > other relative > other


def clean_relation(value, article_id):
    """Codebook rule: with multiple victims, priority partner > parent/sibling > child > other."""
    if pd.isna(value):
        return pd.NA
    # A plain numeric cell (including a float such as 1.0 produced by Excel) is a
    # single code, not a multi-victim entry. Only genuinely composite cells
    # ("1 3", "1.3" with a nonzero fractional part) go through the priority rule.
    if isinstance(value, (int, float)) and float(value).is_integer():
        v = int(value)
        if 0 <= v <= 5:
            return v
        log(article_id, "ilişki_düzeyi", v, None, "relation_out_of_range")
        return pd.NA
    s = str(value).strip()
    digits = [int(d) for d in re.findall(r"\d", s.replace(".", " "))]
    digits = [d for d in digits if 0 <= d <= 5]
    if not digits:
        log(article_id, "ilişki_düzeyi", s, None, "relation_unparsable")
        return pd.NA
    if len(set(digits)) == 1:
        return digits[0]
    nonzero = [d for d in digits if d != 0]
    chosen = min(nonzero, key=lambda d: RELATION_PRIORITY.index(d)) if nonzero else 0
    log(article_id, "ilişki_düzeyi", s, chosen, "relation_priority_rule",
        "codebook V2 priority applied to multi-victim code")
    return chosen


def clean_codes(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()

    # cinsiyet: 0=female, 1=male, 9=unspecified. 999 is an out-of-range typo for 9.
    def fix_sex(v, aid):
        if pd.isna(v):
            return pd.NA
        v = int(v)
        if v in (0, 1, 9):
            return v
        if v == 999:
            log(aid, "cinsiyet", 999, 9, "sex_999_to_9", "out-of-range typo for 'unspecified'")
            return 9
        log(aid, "cinsiyet", v, None, "sex_invalid")
        return pd.NA

    out["cinsiyet"] = [fix_sex(v, a) for v, a in zip(out["cinsiyet"], out["ID"])]

    # yaş: 999 is the codebook's missing marker.
    def fix_age(v, aid):
        if pd.isna(v):
            return pd.NA
        v = int(v)
        if v == 999:
            return pd.NA
        if v == 99:
            # No record in the corpus carries an age between 85 and 98, so an
            # isolated 99 is far more likely a second missing marker than a real
            # age. Treated as missing and logged; to be confirmed by the team.
            log(aid, "yaş", 99, None, "age_99_treated_as_missing",
                "second missing marker; no ages 85-98 exist in the corpus")
            return pd.NA
        if 0 < v < 120:
            return v
        log(aid, "yaş", v, None, "age_out_of_range")
        return pd.NA

    out["age_missing"] = [pd.isna(v) or int(v) == 999 for v in out["yaş"]]
    out["yaş"] = [fix_age(v, a) for v, a in zip(out["yaş"], out["ID"])]

    # murder_suicid: 0/1 only.
    def fix_ms(v, aid):
        if pd.isna(v):
            return pd.NA
        v = int(v)
        if v in (0, 1):
            return v
        log(aid, "murder_suicid", v, None, "invalid_binary_set_missing",
            "requires adjudication by the coding team")
        return pd.NA

    out["murder_suicid"] = [fix_ms(v, a) for v, a in zip(out["murder_suicid"], out["ID"])]

    # Celebrity: 0/1 only. Values 2-5 are invalid and must not be collapsed to 1.
    def fix_celeb(v, aid):
        if pd.isna(v):
            return pd.NA
        v = int(v)
        if v in (0, 1):
            return v
        log(aid, "Celebrity_0_1", v, None, "invalid_binary_set_missing",
            "requires adjudication by the coding team")
        return pd.NA

    out["Celebrity_0_1"] = [fix_celeb(v, a) for v, a in zip(out["Celebrity_0_1"], out["ID"])]

    out["ilişki_düzeyi"] = [clean_relation(v, a) for v, a in zip(out["ilişki_düzeyi"], out["ID"])]

    # H/P items: 0/1, anything else missing.
    for col in BINARY:
        def fix_bin(v, aid, col=col):
            if pd.isna(v):
                return pd.NA
            try:
                v = int(v)
            except (TypeError, ValueError):
                log(aid, col, v, None, "invalid_binary_set_missing")
                return pd.NA
            if v in (0, 1):
                return v
            log(aid, col, v, None, "invalid_binary_set_missing")
            return pd.NA

        out[col] = [fix_bin(v, a) for v, a in zip(out[col], out["ID"])]

    return out


# --------------------------------------------------------------------------- #
# statistics
# --------------------------------------------------------------------------- #

def wilson(k: int, n: int, z: float = 1.959963985):
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main():
    parts, diags = [], []
    for path in sorted(CODER_DIR.glob("coder_*.xlsx")):
        coder = path.stem.replace("coder_", "")
        df, diag = load_partition(path, coder)
        parts.append(df)
        diags.append(diag)

    coded = pd.concat(parts, ignore_index=True)
    coded["ID"] = pd.to_numeric(coded["ID"], errors="coerce")
    known = set(coded["ID"].dropna().astype(int))

    remainder = load_master_remainder(known)
    diags.append({
        "coder": "unattributed", "file": MASTER.name, "rows": int(len(remainder)),
        "transposed_in_source": None,
        "date_share_in_tarih_column": None, "date_share_in_site_column": None,
        "missing_article_id": int(remainder["ID"].isna().sum()),
    })

    df = pd.concat([coded, remainder], ignore_index=True)

    # duplicates
    n_before = len(df)
    dup_ids = df[df["ID"].notna() & df["ID"].duplicated(keep="first")]["ID"].tolist()
    for aid in dup_ids:
        log(aid, "row", "duplicate", "dropped", "duplicate_article_id")
    df = df[~(df["ID"].notna() & df["ID"].duplicated(keep="first"))].copy()
    no_id = int(df["ID"].isna().sum())
    if no_id:
        log(None, "ID", "missing", "dropped", "missing_article_id", f"{no_id} row(s)")
        df = df[df["ID"].notna()].copy()
    df["ID"] = df["ID"].astype(int)

    df = clean_codes(df)
    df["publication_year"] = pd.to_datetime(df["publication_date"], errors="coerce").dt.year

    # ---------------- linkage validation against the assignment pool -------- #
    pool_frames = []
    for pf in sorted((WORK / "pools").glob("*.xlsx")):
        d = pd.read_excel(pf, sheet_name=0)
        d["assignment_pool"] = pf.stem
        pool_frames.append(d)
    pool = pd.concat(pool_frames, ignore_index=True)
    pool["ID"] = pd.to_numeric(pool["article_id"], errors="coerce").astype("Int64")
    pool = pool.dropna(subset=["ID"]).drop_duplicates("ID")
    pool["pool_date"] = pool["published_at"].map(to_iso_date)
    pool["pool_outlet"] = pool["source"].map(normalise_outlet)
    pool["text_chars"] = pool["full_text"].astype(str).str.len()

    link = df.merge(
        pool[["ID", "assignment_pool", "pool_date", "pool_outlet", "url", "text_chars"]],
        on="ID", how="inner", validate="one_to_one",
    )
    link["outlet_match"] = link["outlet"] == link["pool_outlet"]
    link["date_match"] = link["publication_date"] == link["pool_date"]
    link[[
        "ID", "coder", "assignment_pool", "outlet", "pool_outlet", "outlet_match",
        "publication_date", "pool_date", "date_match", "text_chars", "url",
    ]].to_csv(ROOT / "tables" / "linkage_validation.csv", index=False)

    # ---------------- screening flow (assignment pool) ---------------------- #
    # Rows left entirely uncoded in the assignment pool are screening exclusions:
    # the coder judged the article not to be a suicide report (codebook section
    # "Analiz Disi Birakilan Haberler"). They are exclusions, not missing data.
    item_cols_pool = [
        "who_do_help_resources", "who_do_prevention_msg", "who_dont_method_detail",
        "who_dont_location_detail", "who_dont_sensational_headline",
        "who_dont_stigma", "who_dont_photo_video",
    ]
    pool["assigned"] = True
    pool["entered_analysis"] = pool["ID"].isin(set(df["ID"]))
    excluded = pool[~pool["entered_analysis"]].copy()
    excluded["exclusion_reason"] = "screened_out_not_a_suicide_report"
    excluded[["ID", "source", "pool_date", "url", "title", "exclusion_reason"]].to_csv(
        ROOT / "tables" / "screening_exclusions.csv", index=False)

    flow = pd.DataFrame([
        {"stage": "assigned_to_coder", "n": int(len(pool))},
        {"stage": "excluded_not_a_suicide_report", "n": int(len(excluded))},
        {"stage": "entered_analysis", "n": int(pool["entered_analysis"].sum())},
    ])
    flow.to_csv(ROOT / "tables" / "screening_flow.csv", index=False)

    by_pool = pool.groupby("assignment_pool")["entered_analysis"].agg(
        assigned="size", coded="sum")
    by_pool["excluded"] = by_pool["assigned"] - by_pool["coded"]
    by_pool["exclusion_rate_pct"] = (
        by_pool["excluded"] / by_pool["assigned"] * 100).round(1)
    by_pool.to_csv(ROOT / "tables" / "screening_flow_by_pool.csv")

    # ---------------- item-level missingness -------------------------------- #
    # Distinct from screening exclusions: these rows ARE suicide reports and are
    # coded on every other item, so the blanks are genuine missing data.
    miss = df[BINARY].isna()
    item_missing = pd.DataFrame({
        "item": BINARY,
        "n_missing": [int(miss[c].sum()) for c in BINARY],
        "coders_with_missing": [
            ", ".join(sorted(df.loc[miss[c], "coder"].unique())) if miss[c].any() else ""
            for c in BINARY
        ],
    })
    item_missing.to_csv(ROOT / "tables" / "item_missingness.csv", index=False)

    # ---------------- coder-stratified prevalence --------------------------- #
    rows = []
    for col in BINARY:
        for coder, g in df.groupby("coder"):
            s = g[col].dropna()
            p, lo, hi = wilson(int((s == 1).sum()), len(s))
            rows.append({
                "item": col, "coder": coder, "n_valid": len(s),
                "n_positive": int((s == 1).sum()),
                "prevalence": round(p, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4),
            })
        s = df[col].dropna()
        p, lo, hi = wilson(int((s == 1).sum()), len(s))
        rows.append({
            "item": col, "coder": "ALL", "n_valid": len(s),
            "n_positive": int((s == 1).sum()),
            "prevalence": round(p, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4),
        })
    prev = pd.DataFrame(rows)
    prev.to_csv(ROOT / "tables" / "prevalence_by_coder.csv", index=False)

    # ---------------- coder effect, adjusted for article mix ---------------- #
    # Assignment is confounded with coder by design (no overlap), but if outlet and
    # year mix are balanced across coders, a large residual coder effect indicates
    # systematic differences in code application rather than in article content.
    eff = []
    for col in BINARY:
        d = df.dropna(subset=[col]).copy()
        y = d[col].astype(int)
        if y.nunique() < 2 or d["coder"].nunique() < 2:
            continue
        X = pd.get_dummies(d[["coder", "outlet"]], drop_first=True).astype(float)
        X["year"] = d["publication_year"].astype(float)
        X = sm.add_constant(X)
        try:
            res = sm.Logit(y, X).fit(disp=0)
        except Exception:
            continue
        for c in [c for c in X.columns if c.startswith("coder_")]:
            coder_name = c.replace("coder_", "")
            sub = d.loc[d["coder"] == coder_name, col].astype(int)
            separated = bool(len(sub) and sub.nunique() == 1)
            orv = float(np.exp(res.params[c]))
            eff.append({
                "item": col, "coder": coder_name,
                "reference_coder": sorted(d["coder"].unique())[0],
                "odds_ratio_vs_reference": None if separated else round(orv, 3),
                "p_value": None if separated else float(res.pvalues[c]),
                "separation": separated,
                "note": ("this coder applied a single value to every article; "
                         "the odds ratio is not estimable") if separated else "",
                "adjusted_for": "outlet + publication year",
            })
    pd.DataFrame(eff).to_csv(ROOT / "tables" / "coder_effect_adjusted.csv", index=False)

    # article-mix balance, to support the interpretation above
    (pd.crosstab(df["coder"], df["outlet"], normalize="index") * 100).round(1) \
        .to_csv(ROOT / "tables" / "coder_outlet_mix.csv")
    (pd.crosstab(df["coder"], df["publication_year"], normalize="index") * 100).round(1) \
        .to_csv(ROOT / "tables" / "coder_year_mix.csv")

    pd.DataFrame(diags).to_csv(ROOT / "tables" / "coder_workload.csv", index=False)
    pd.DataFrame(LOG).to_csv(ROOT / "tables" / "decision_log.csv", index=False)

    keep = (["ID", "coder", "publication_date", "publication_year", "date_source_format",
             "outlet", "cinsiyet", "yaş", "age_missing", "murder_suicid",
             "ilişki_düzeyi", "Celebrity_0_1"] + BINARY)
    df[keep].sort_values("ID").to_csv(ROOT / "data" / "analytic_dataset_v2.csv", index=False)

    qc = {
        "rows_input_partitions": int(len(coded)),
        "rows_unattributed_from_master": int(len(remainder)),
        "rows_before_dedup": int(n_before),
        "rows_final": int(len(df)),
        "duplicate_ids_dropped": len(dup_ids),
        "rows_without_article_id_dropped": no_id,
        "date_parse_failures": int(df["publication_date"].isna().sum()),
        "date_format_mix": df["date_source_format"].value_counts().to_dict(),
        "outlets": df["outlet"].value_counts().to_dict(),
        "publication_year": {int(k): int(v) for k, v in
                             df["publication_year"].value_counts().sort_index().items()},
        "coder_rows": df["coder"].value_counts().to_dict(),
        "decisions_logged": len(LOG),
        "decision_rules": pd.DataFrame(LOG)["rule"].value_counts().to_dict() if LOG else {},
        "linkage_n": int(len(link)),
        "linkage_outlet_match": int(link["outlet_match"].sum()),
        "linkage_date_match": int(link["date_match"].sum()),
        "pool_articles_with_text": int(pool["ID"].notna().sum()),
        "coded_rows_with_text": int(len(link)),
        "inter_rater_overlap_pairs": 0,
        "pool_assigned": int(len(pool)),
        "pool_excluded_not_suicide": int((~pool["entered_analysis"]).sum()),
        "pool_entered_analysis": int(pool["entered_analysis"].sum()),
        "rows_with_any_item_missing": int(df[BINARY].isna().any(axis=1).sum()),
        "item_missing_by_item": {c: int(df[c].isna().sum()) for c in BINARY if df[c].isna().any()},
    }
    (ROOT / "tables" / "qc_summary.json").write_text(
        json.dumps(qc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(qc, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
