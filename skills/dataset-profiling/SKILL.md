---
name: dataset-profiling
description: "Profile a dataset before analyzing it so you know exactly what you have. Use when the user uploads or points at a CSV, XLSX, JSON, JSONL, or Parquet file (or names a warehouse table) and says things like 'profile this dataset', 'what's in this data', 'check data quality', 'summarize this CSV', 'is this data clean', 'how much is missing', 'find duplicates and outliers', 'explore this file before I analyze it', 'sanity-check this export', 'what are the join keys between these files', or 'can I trust this data'. Produces a markdown profiling report plus a machine-readable JSON summary covering shape, inferred types, missingness, distributions, outliers, cardinality and candidate keys, duplicate rows, date coverage and gaps, categorical levels, cross-file join keys, ranked data-quality flags, and a recommended analysis plan naming usable versus needs-cleaning columns."
user-selectable: true
icon: table-properties
metadata:
  perplexity:
    display_name: "Dataset profiling"
---

# Dataset profiling

Profile first, analyze second. This skill produces a reproducible description of a dataset —
its shape, types, gaps, distributions, keys, and defects — so that no downstream statistic is
computed on data the user does not understand yet.

## When to use this skill

Use it when the user:

- Uploads a data file (CSV, TSV, XLSX, JSON, JSONL, Parquet) and asks what is in it.
- Asks to check data quality, missingness, duplicates, or outliers.
- Wants to know whether two or more files can be joined, and on which columns.
- Is about to run a regression, model, or aggregation and has not yet inspected the inputs.
- Names a Snowflake or Databricks table and asks for a profile of it.

## Do not use this skill for

- **Answering substantive analytical questions.** "Does treatment X raise Y?" is analysis, not
  profiling. Profile first if needed, then hand off to the `data` or `data-warehouses` skill.
- **Charting or dashboards** as the deliverable. This skill emits at most small diagnostic
  plots; polished visualization belongs to the `visualize` skill.
- **Cleaning or transforming the data.** This skill *recommends* cleaning steps and never
  overwrites the user's source file. Cleaning is a separate, explicitly requested task.
- **Warehouse metric questions** ("what was MRR last week"). That is `data-warehouses`.
- **Document review** of PDF/DOCX/PPTX content. That is `document-review`.
- **Datasets you have not been given.** Never profile from memory or from a web description of
  a public dataset; profile only bytes you actually read.

## Inputs

Required:

1. **One or more data files in the workspace**, or a warehouse table name. If the user
   references a file you cannot find, list the workspace (`ls -la /home/user/workspace`) and
   ask no questions — pick the obvious candidate; if genuinely ambiguous, profile all
   candidates and label each report.

Optional, use defaults when unstated:

2. **Target/outcome column** — if named, its missingness and distribution are reported first.
3. **Grain the user believes the data has** ("one row per patient-visit"). Used to test the
   candidate-key claim explicitly.
4. **Row limit / sampling permission** — default: sample if the file exceeds the memory budget
   (see step 1).
5. **Output directory** — default `/home/user/workspace/profile/`.

## Output artifacts

Always write all three, using a slug derived from the input filename:

| Path | Contents |
| --- | --- |
| `profile/<slug>_profile.md` | Human-readable profiling report, sections in the order of steps 3-11 |
| `profile/<slug>_profile.json` | Machine-readable summary: per-column stats, flags, key candidates |
| `profile/profile_<slug>.py` | The exact script that produced both, so the profile is re-runnable |

Optionally, when they clarify something the tables cannot:
`profile/<slug>_missingness.png`, `profile/<slug>_hist_<column>.png`.

Share the markdown report with `share_file`. Mention the JSON and script paths in the reply.

## Workflow

Run these steps in order. Each step writes its findings into the accumulating report; do not
skip a step silently — if a step does not apply (e.g. no datetime columns), say so in one line
in the report.

### 1. Inventory and load strategy

1. `ls -la` the workspace, and record for every input file: path, size in bytes, extension.
2. Choose a loader by extension: `pd.read_csv`, `pd.read_excel` (record every sheet name),
   `pd.read_json` / `pd.read_json(..., lines=True)`, `pd.read_parquet`.
3. Decide the load mode from file size:
   - **< 200 MB** — load fully. Profile is *complete*.
   - **200 MB - 2 GB** — for CSV/JSONL, profile in chunks
     (`pd.read_csv(path, chunksize=200_000)`) and accumulate counts, sums, sums of squares,
     min/max, null counts, and per-column value counts capped at the top 1000 levels. For
     Parquet, read only the needed column subsets via `columns=`. Profile is *complete but
     streamed*; exact quantiles are approximate — say so.
   - **> 2 GB, or chunking is impractical** — draw a random sample (for CSV, a reservoir or
     row-skip sample; for Parquet, a subset of row groups), target ~1,000,000 rows. Profile is
     **sampled**.
4. When the profile is sampled or streamed, the report title line and the JSON field
   `profile_scope` must both say so explicitly: `"sampled"` with `sample_rows`,
   `sampled_fraction`, and the sampling method. Never present a sampled profile as complete.
5. Peek at the first 5 raw lines of text formats before parsing, to catch a preamble, a second
   header row, a non-comma delimiter, or a BOM.

### 2. Parse-integrity check

Before any statistics, confirm the parse itself is sound:

- Column count consistent across rows; no `Unnamed: N` columns from trailing delimiters.
- No column names that are duplicated, blank, or numeric-looking.
- Row count matches `wc -l` minus header (for single-line-record CSV).
- Encoding read without replacement characters.

A failed parse-integrity check outranks every other finding — report it and stop before
step 3 if the data cannot be trusted to be loaded correctly.

### 3. Shape and structure

Report: row count, column count, in-memory footprint, and for Excel every sheet with its own
shape. State the apparent grain in one sentence and mark it as *asserted* until step 7
confirms it.

### 4. Inferred types

For each column report: pandas dtype, your *semantic* type, and the evidence.

Semantic types to distinguish: integer count, continuous measure, boolean, categorical (low
cardinality), high-cardinality identifier, free text, datetime, date-only, duration,
geographic code, currency amount, percentage.

Flag type hazards specifically:

- Numbers stored as text (thousands separators, currency symbols, `%`, stray whitespace).
- IDs stored as numbers, where leading zeros may already be lost.
- Booleans encoded as `Y/N`, `1/0`, `true/TRUE/yes`.
- Mixed-type object columns — report the type mix.
- Dates as strings, and whether the format is ambiguous (`03/04/2025`).

### 5. Missingness

Per column: null count, null percentage, and the *encodings* of missing found in the data —
`NaN`, empty string, `"NA"`, `"N/A"`, `"none"`, `"-"`, `"?"`, `999`, `-1`, `0` used as a
sentinel. Sentinel values masquerading as data are the single most common source of wrong
downstream results; call them out by name.

Then characterize the *pattern*:

- Columns that are 100% null (drop candidates) and columns >50% null (usability risk).
- Rows with any null, and rows with more than half their fields null.
- Co-missingness: pairs/blocks of columns that are null together, which usually indicates a
  failed join or an optional module in the source system.
- Whether missingness correlates with a date range or a group level (i.e. not missing at
  random) — check by comparing null rate across time buckets and across the top group levels.

### 6. Distributions and summary statistics

Numeric columns: count, mean, std, min, 1/5/25/50/75/95/99 percentiles, max, skew, kurtosis,
zero count, negative count, and share of the modal value.

Categorical columns: number of levels, top 10 levels with counts and shares, share held by the
top level, and long-tail size (levels appearing once).

Text columns: min/median/max character length, and whether values look delimited (embedded
`;`, `|`, JSON) and therefore need parsing before use.

### 7. Cardinality, candidate keys, and duplicates

1. Distinct count and distinct ratio for every column.
2. Single-column candidate keys: distinct count == row count and zero nulls.
3. If no single-column key, test composite keys of 2 then 3 columns drawn from the
   low-nullness, high-cardinality columns, and report the smallest combination that is unique.
4. Test the user's asserted grain from step 3 directly and report pass/fail with the number of
   violating groups and an example.
5. Duplicates: fully duplicated rows (count and share), and duplicates on the candidate key
   with differing payloads — the latter is worse, because it means the key is not a key.

### 8. Date/time coverage and gaps

For every datetime/date column:

- Min, max, span; count of unrecoverably unparseable values.
- Implied frequency (daily, weekly, monthly, irregular) inferred from modal gap.
- Missing periods against a complete calendar at that frequency: list gap ranges, or count them
  if numerous.
- Volume per period, and periods whose volume deviates sharply from the median — a partial
  first or last period is the classic trap that makes a trend look like a collapse.
- Timestamps in the future, before a plausible epoch, or at exactly midnight for every row
  (a sign the time component is fabricated).
- Mixed or absent timezones.

### 9. Outliers

Use two methods and report both, never auto-remove anything:

- **IQR rule** — outside `Q1 - 1.5*IQR` .. `Q3 + 1.5*IQR`.
- **Robust z-score** — `0.6745 * (x - median) / MAD`, flag `|z| > 3.5`.

For each numeric column report the count flagged by each method and the 5 most extreme values
with their row indices. Then classify each cluster as: plausible extreme, unit error (off by
1000x), sentinel (`9999`, `-1`), or impossible-given-the-domain (negative age, share > 1).
Only the last two are defects.

### 10. Cross-file join keys (when 2+ files)

For every pair of files, for every plausible column pair (compatible semantic type):

1. Name similarity and type compatibility as the shortlist.
2. Overlap of distinct values in both directions: `|A ∩ B| / |A|` and `/ |B|`.
3. Inferred relationship: 1:1, 1:many, many:1, many:many.
4. Predicted row count after an inner join, plus the count of left- and right-only keys, so
   fan-out or silent row loss is visible before anyone joins.
5. Formatting mismatches that would break the join even at high nominal overlap: case,
   whitespace, zero-padding, type (`"123"` vs `123`), differing ID schemes.

Report the best key per pair and any near-miss key with the specific fix needed.

### 11. Ranked data-quality flags

Consolidate everything into one ranked table. Severity definitions:

- **Blocker** — downstream analysis would be wrong, not merely noisy. Broken parse, key that is
  not unique, sentinel values inside a numeric column, target column >50% null, join with
  massive fan-out, truncated final period.
- **High** — materially biases results. Not-missing-at-random gaps, duplicate rows, unit
  errors, ambiguous date parsing, timezone mixing.
- **Medium** — narrows what is answerable. High-cardinality categoricals, long tails, columns
  50-100% null, small class imbalance.
- **Low** — cosmetic. Naming, whitespace, redundant columns.

Each row: `severity | column(s) | finding | evidence (numbers) | recommended fix | affects`.
Sort by severity, then by share of rows affected. No flag without a number attached.

### 12. Recommended analysis plan

Close the report with an explicit three-bucket verdict:

- **Usable as-is** — column, semantic type, and what it supports.
- **Usable after cleaning** — column, required fix, and the cost/risk of that fix.
- **Not usable** — column and why (too null, unparseable, constant, leaky, duplicated).

Then: the confirmed grain, the recommended join path if multiple files, the analyses the data
can support, the analyses it cannot support and why, and the single highest-value fix to make
first. Keep this to a page a researcher can paste into a methods section.

## Implementation notes

- Use pandas plus numpy. `pyarrow` for Parquet, `openpyxl` for XLSX. Do not install a
  heavyweight auto-profiler; a written script is auditable and the report needs judgement that
  a generated HTML dump does not provide.
- Write the script to `profile/profile_<slug>.py` and execute it, rather than running many ad
  hoc snippets. It is a deliverable: the user must be able to re-run the identical profile.
- Never mutate the input file. Read-only, always.
- Cap expensive work: composite-key search over at most 3 columns from the top 12 candidates;
  value counts to the top 1000 levels; pairwise join checks to at most 200 column pairs per
  file pair, shortlisted by name/type.
- Print numbers with thousands separators and percentages to one decimal. Every claim in the
  report carries its number.
- If loading fails, report the exact exception and the failing row/line, then fall back to
  `on_bad_lines='warn'` with the skipped-row count stated in the report — never quietly.

## Warehouse variant (Snowflake / Databricks)

When the source is a warehouse table and a Snowflake or Databricks connector is available, do
not export the table to a file. Compute the same profile in SQL and load the `data-warehouses`
skill for connector mechanics. Mapping:

- Shape — `SELECT COUNT(*)` plus `INFORMATION_SCHEMA.COLUMNS` for names and declared types.
- Missingness — one query with `COUNT(*) - COUNT(col)` per column, plus
  `SUM(CASE WHEN TRIM(col) IN ('','NA','N/A','-','?') THEN 1 ELSE 0 END)` for sentinels.
- Distributions — `MIN`, `MAX`, `AVG`, `STDDEV`, and `APPROX_PERCENTILE` /
  `PERCENTILE_CONT` at the same cut points.
- Cardinality and keys — `APPROX_COUNT_DISTINCT` to shortlist, then exact `COUNT(DISTINCT ...)`
  on the shortlist; uniqueness via `HAVING COUNT(*) > 1` on the candidate key.
- Duplicates — `GROUP BY` all columns `HAVING COUNT(*) > 1`.
- Date coverage — `DATE_TRUNC` bucket counts joined against a generated calendar.
- Join keys — value-overlap counts between the two tables' key columns.

Prefer one wide aggregate query per table over one query per column. Sample with
`TABLESAMPLE` for exploratory passes on very large tables, and label the profile sampled.
Deliver the same two artifacts, and store the SQL alongside them as
`profile/profile_<slug>.sql` instead of the Python script.

## Report skeleton

```markdown
# Dataset profile — <filename>
Scope: complete | streamed | sampled (n=..., ...% of rows, method: ...)
Generated: <date> · Script: profile/profile_<slug>.py

## 1. Verdict
Three sentences: what this dataset is, the grain, and whether it is fit for the intended analysis.

## 2. Ranked data-quality flags
| Severity | Column(s) | Finding | Evidence | Recommended fix | Affects |

## 3. Shape and structure
## 4. Column dictionary (name, dtype, semantic type, %null, distinct, example values)
## 5. Missingness
## 6. Distributions
## 7. Keys and duplicates
## 8. Date coverage
## 9. Outliers
## 10. Join keys across files
## 11. Recommended analysis plan
Usable as-is / Usable after cleaning / Not usable · confirmed grain · join path ·
supported analyses · unsupported analyses · first fix to make
```

## JSON summary shape

```json
{
  "file": "trials_2026.csv",
  "profile_scope": {"mode": "sampled", "sample_rows": 1000000, "sampled_fraction": 0.08,
                    "method": "row-skip"},
  "rows": 12500000, "columns": 34,
  "grain": {"asserted": "one row per patient-visit", "confirmed": false,
            "violating_groups": 412},
  "candidate_keys": [["patient_id", "visit_date"]],
  "duplicate_rows": {"count": 1832, "share": 0.0015},
  "columns_detail": [
    {"name": "age", "dtype": "float64", "semantic_type": "continuous",
     "null_count": 4210, "null_share": 0.042, "distinct": 91,
     "stats": {"mean": 51.3, "std": 17.8, "p50": 52, "p99": 88, "min": -1, "max": 240},
     "sentinels": [-1], "outliers": {"iqr": 12, "robust_z": 9}, "flags": ["sentinel_value"]}
  ],
  "datetime_coverage": [
    {"column": "visit_date", "min": "2019-01-02", "max": "2026-07-14",
     "frequency": "daily", "gap_periods": 37, "partial_final_period": true}
  ],
  "join_keys": [
    {"left": "trials.patient_id", "right": "labs.subject_id", "overlap_left": 0.97,
     "overlap_right": 0.61, "relationship": "1:many", "predicted_inner_rows": 8200000,
     "issues": ["right side zero-padded to 8 chars"]}
  ],
  "flags": [
    {"severity": "blocker", "columns": ["age"], "finding": "-1 used as missing sentinel",
     "evidence": "4,102 rows (0.03%)", "fix": "map -1 to null before any mean",
     "affects": "all age statistics"}
  ],
  "analysis_plan": {"usable": ["visit_date", "site_id"],
                    "needs_cleaning": ["age", "cost_usd"],
                    "unusable": ["notes_free_text", "legacy_flag"]}
}
```

## Quality bar

A profile is done only when all of these hold:

1. Every column appears in the column dictionary — no column silently omitted.
2. Every flag carries a number and a named fix.
3. Sampling or streaming is disclosed in the report title, the JSON, and the chat reply.
4. The asserted grain has been tested, not assumed.
5. The script re-runs to identical output.
6. The reply states the top three flags and the first fix, not just "report attached".
