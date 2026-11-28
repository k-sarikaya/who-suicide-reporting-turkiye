# WHO suicide-reporting guideline adherence in Turkish digital news

Data and analysis code for a content analysis of 802 suicide-related news
articles published by five Turkish national outlets between 2023 and 2025,
coded against ten harmful and five protective criteria derived from the World
Health Organization's media guidance.

The study asks three questions:

1. Which guideline criteria can be coded reliably, and what adherence do the
   reliably coded ones show?
2. Does coding from archived text rather than the published page bias the
   criteria that depend on what is visible on the page, and can that bias be
   corrected?
3. Does homicide-suicide coverage differ from individual suicide coverage on
   the criteria that can be measured reliably?

Headline results: ten of fifteen criteria reached Gwet's AC1 ≥ .70; harmful
detail was near-universal while protective content was effectively absent (no
article carried an expert perspective, 2.2% gave a helpline); two
visual-dependent criteria were systematically underestimated by coders working
from archived text; and homicide-suicide reports carried more location detail
and less romanticising language than individual suicide reports.

## What is here, and what is deliberately not

```
data/     the analytic dataset and the independent coder's validation codes
tables/   every output the analysis scripts produce, including the three
          manuscript tables, the decision log and the disagreement list
code/     the analysis pipeline and the scripts that build the tables,
          the figure and the number checks
docs/     the coder instruction sheet (Turkish)
figures/  the screening-flow figure
```

`MANIFEST.csv` lists every file with its SHA-256 checksum.

**Article URLs, headlines and full texts are not released.** The study's own
findings concern the disclosure of identifying information about people who
died by suicide and, in most cases, about a homicide victim as well;
redistributing the articles would be hard to reconcile with that. Researchers
who need the source material for replication should contact the corresponding
author.

**Coder names are replaced by stable pseudonyms** (`coder_A` … `coder_F`, and
`reference_coder` for the independent second coder). The per-coder results in
this study are about a procedure, not about the people who followed it.

## Reproducing the analysis

Python 3.13 with `pandas`, `numpy`, `scipy`, `statsmodels`, `matplotlib`,
`openpyxl` and `mlxtend`. Run in this order:

| Script | What it does |
|---|---|
| `code/rebuild_from_coders.py` | rebuilds the analytic dataset from the raw coder files |
| `code/reliability_analysis.py` | agreement coefficients and the disagreement list |
| `code/finalize_dataset.py` | analysis window, bias correction, final prevalence |
| `code/partner_hs_analysis.py` | homicide-suicide comparison (manuscript Table 3) |
| `code/arm_analysis.py` | exploratory association-rule mining |
| `code/build_tables.py` | manuscript tables from the outputs above |
| `code/figure1_screening.py` | the screening-flow figure |
| `code/verify_numbers.py` | checks every number in the manuscript against the outputs |

The scripts are released as the record of exactly what was run, with the paths
they used. Two of them read inputs that are not in this repository:

- `rebuild_from_coders.py` reads the six raw coder workbooks and the six
  assignment pools, which carry article URLs and texts and are withheld. Its
  output, `data/analytic_dataset.csv`, is included, so every later step runs
  without it.
- `finalize_dataset.py` reads the independent coder's workbook and the sample
  key as Excel files; the same content is here as
  `data/validation_subsample_reference_codes.csv` and
  `data/validation_subsample_key.csv`. Point the two `pd.read_excel` calls at
  those CSVs to run it.

Random seeds are fixed throughout: `20260920` for the stratified validation
sample, `20261022` for the reliability and bias-correction bootstraps and for
the association-rule bootstrap. Re-running reproduces the published numbers
exactly.

## Variable coding

Item codes are binary, 1 = present.

| Variable | Coding |
|---|---|
| `H1`–`H10` | ten potentially harmful criteria (method, detailed method, headline wording, location, visual content, sensational language, romanticisation, single-cause explanation, suicide note, identity disclosure) |
| `P1`–`P5` | five protective criteria (helpline, other help information, expert perspective, message of hope, preventability) |
| `cinsiyet` | 1 = male, 0 = female, 9 = unspecified |
| `murder_suicid` | 1 = homicide-suicide |
| `ilişki_düzeyi` | relationship to the homicide victim: 0 none, 1 spouse or partner, 2 parent or sibling, 3 child, 4 other relative, 5 non-relative (coding-manual priority order applied where there was more than one victim) |
| `age_missing` | the age field was blank or carried the undocumented `99` "unknown" marker |

## Licence

Code is released under the MIT Licence (`LICENSE`). Data and documentation are
released under CC BY 4.0 (`LICENSE-data`). Please cite the paper, not only the
repository — see `CITATION.cff`.

## Status

The manuscript reporting this analysis is in preparation for submission. This
repository will be tagged and archived with a DOI at that point; until then
the contents may change.
