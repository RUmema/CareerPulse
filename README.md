# CareerPulse

**US Workforce & Employment Intelligence**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white) ![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?style=flat-square&logo=sqlite) ![Data](https://img.shields.io/badge/Data-Synthetic-64748b?style=flat-square)

## Overview

Compare employment trends, wage benchmarks and geographic opportunities and forecast employment. The project provides a repeatable analytics pipeline, SQL reporting views and a local interactive dashboard.

**Business question:** Identify growing state and industry clusters with competitive wages.

**Data:** Synthetic state-industry monthly labor-market records. BLS public API is a possible source for future data integrations; included optional fetch example uses a user-selected BLS series. This is a portfolio demonstration, not an employer deliverable or a claim of commercial impact.

## Dashboard

![Static analytical report preview](docs/dashboard-preview.png)

*Static preview generated from the bundled output; run.py refreshes the interactive dashboard and CSV/JSON/SQLite outputs. The supplied preview image and Excel workbook represent the bundled sample run.*

Open `dashboard.html` directly in a browser. Choose a business segment and month, inspect trends and comparisons, adjust the what-if slider, and export a filtered KPI summary to CSV.

## Run locally

Python 3.10 or newer; no third-party packages needed.

```bash
python run.py
python -m unittest -v
```

Double-click `dashboard.html`, or use `python run.py --open`. The pipeline creates deterministic demo data if `data/raw.csv` is absent; otherwise it validates the existing input. To reset the sample input, remove `data/raw.csv` and run again.

## Analytical workflow

1. Generate/read the CSV and validate types, IDs, periods and domain constraints.
2. Quarantine invalid and duplicate records; write cleaned rows and an audit.
3. Load the clean dataset into a local SQLite database and create monthly SQL reporting views.
4. Calculate correctly denominated KPIs and segment-level diagnostics using Python.
5. Produce a rolling three-month mean forecast with last-three-month rolling holdout MAE.
6. Build the interactive HTML dashboard and CSV/JSON exports.

## Measures and methodology

| KPI | Calculation |
| --- | --- |
| Employment | Sum |
| Unemployment rate | Unemployment |
| Weighted annual wage | Wage |
| Employment growth | Growth |

**Grain:** Monthly, non-overlapping fictional state-industry cohort.

**Definitions:** Employment and labor force are snapshot counts; wages are annual USD.

**Analysis:** Select the latest month in a filter context for employment and weighted wages; growth compares first/last selected snapshots. Opportunity score = clipped 50 + 2×growth% + (wage−65000)/2000 − 2×unemployment%.

See [data dictionary](docs/data-dictionary.md), [BI guide](docs/bi-guide.md), and [SQL views](sql/analysis.sql). Forecast is an illustrative baseline rather than a production prediction.

## Repository guide

| File | Purpose |
| --- | --- |
| `run.py` | Run the entire pipeline |
| `generate_data.py` | Reproducible synthetic inputs |
| `analysis.py` | Cleaning, SQL loading, metric calculation and analysis |
| `sql/analysis.sql` | SQL views, aggregates and window functions |
| `data/raw.csv`, `data/clean.csv` | Raw and validated sample data |
| `outputs/` | SQLite database, audit, summary, forecast, JSON and Excel analysis workbook |
| `dashboard.html` | Offline interactive dashboard |
| `test_analysis.py` | Unit/integration tests |
| `docs/` | Data dictionary, BI implementation and preview |

## Limitations

Employment is a snapshot, not a count of job vacancies. Market rows represent fictional non-overlapping cohorts; never sum across periods. Wages are modeled annual averages, weighted by employment.

**Technology:** Python • SQL • Power BI/Tableau-ready CSV • REST API example. The working dashboard is HTML/JavaScript; the BI guide contains rebuild instructions, not a native Power BI or Tableau workbook.
