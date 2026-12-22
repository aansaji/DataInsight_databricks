# DataInsight+

One-page data cleaning & role-based dashboard app. Built per the
DataInsight+ Quick Reference (17 Dec 2026).

## Core design decisions (from the quick reference)

- Every uploaded file is converted into tables first; later steps are identical
  for any file type.
- Databricks (Delta Lake, PySpark, SQL warehouse) and the Claude API are core.
  A local pandas engine and a rule-based chart fallback exist only for tests,
  offline work and emergencies.
- Raw data is never overwritten. Each cleaning run creates a new table version
  (Delta version locally simulated), which also gives undo.
- Only column names, data types, summary statistics and masked samples may be
  sent to Claude; never raw rows. Every call is logged.

## Modules (build order)

1. Accounts & database · 2. File upload · 3. PDF/Word table reader ·
4. Databricks data layer · 5. Missing values · 6. Quality score ·
7. Privacy · 8. Roles · 9. Claude layer · 10. Dashboard · 11. Export ·
12. Admin & activity log

## Setup

```bash
cp .env.example .env
# edit .env with Databricks host/token and Claude API key (core services)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
flask db-init   # initialises the SQLite metadata database
flask run
```

The app falls back to the local pandas engine and rule-based Claude fallback
when `DATA_ENGINE=local` or the Databricks / Claude credentials are absent.

## First task (per the plan)

A 2-hour connectivity test proving Databricks and the Claude API are reachable:

```bash
flask connectivity-test
```

It reports reachability for both services and exits non-zero if either fails.
