# Pushing this repository to GitHub

The local repository is complete and committed; it only needs a remote. This
session's GitHub access is scoped to repositories configured in advance, so it
could not create a new one — the two steps below do it from your own machine.

## 1. Create the empty repository

Either on the web — <https://github.com/new>, name `who-suicide-reporting-turkiye`,
**Public**, and do **not** add a README, .gitignore or licence (they are
already here) — or from a terminal where `gh` is logged in as `k-sarikaya`:

```bash
gh repo create who-suicide-reporting-turkiye --public \
  --description "Data and analysis code: adherence to WHO suicide-reporting guidelines in Turkish digital news (802 articles, 2023-2025), with item-level inter-rater reliability and a homicide-suicide comparison"
```

## 2. Push

From inside this folder:

```bash
git remote add origin https://github.com/k-sarikaya/who-suicide-reporting-turkiye.git
git push -u origin main
```

The commit author is set to `Kadir Sarıkaya <kadir.sarikaya@gop.edu.tr>`. If
your GitHub account uses a different address and you want the commits linked
to it, change it before pushing:

```bash
git config user.email "<the address on your GitHub account>"
git commit --amend --reset-author --no-edit
```

## 3. After the paper is accepted

Tag the release and connect Zenodo so the dataset gets a DOI:

```bash
git tag -a v1.0.0 -m "Version accompanying the published article"
git push origin v1.0.0
```

Enable the repository in <https://zenodo.org/account/settings/github/> *before*
creating the tag; Zenodo mints the DOI from the release. Then put that DOI in
the manuscript's data-availability statement and on the title page.

## What is in the repository, and what is not

Included: item codes for all 802 articles, the independent coder's validation
codes, the full analysis pipeline, every derived table, the coder instruction
sheet and the screening-flow figure.

Not included: article URLs, headlines and full texts; the manuscript files;
the raw coder workbooks and assignment pools. Coder names are pseudonymised to
`coder_A`–`coder_F` and `reference_coder`, and the assignment pools, which were
named after the coders' initials, to `pool_A`–`pool_F`.
