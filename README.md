# RepairFair: B2B product marketing case study

A B2B product marketing case study and portfolio microsite for **RepairFair**, a working prototype that lets independent car repair workshops in Sydney send itemised quotes that drivers approve by text, so nothing reaches the bill without their OK.

Prototype repository: https://github.com/harsa1905/repairfair
Author: Harsameep Khurana, a solo project (prototype, research and marketing): https://www.linkedin.com/in/harsameep-khurana

## Pages

Plain HTML, CSS and JavaScript, with no build step. Shared styles live in `assets/css/showcase.css` and `assets/js/showcase.js`.

- `index.html`: Case study overview for recruiters. Summarises what the review study found, the work done, what is decided versus tested in the pilot, and links to the evidence.
- `product.html`: Workshop-owner product page with an interactive example quote, workflow steps, prototype screenshots, "nothing to switch" positioning and planned Free / Pro pricing.
- `research.html`: Sydney workshop review study (1,754 coded 1 and 2 star Google reviews across 174 workshops). Shows complaint mix, regional ranges as dots with 95% ranges, robustness checks, coding method and limits.
- `go-to-market.html`: Go-to-market decision log (10 decisions with evidence, trade-offs and pilot tests) and a live unit economics and price calculator.
- `dashboard.html`: The 7-page Power BI report as a download (`powerbi/RepairFair.pbix`, opens in Power BI Desktop), with the headline and a one-line summary for each page.
- `sales-sheet.html`: Print-first one-page A4 sheet for an in-person workshop drop-in visit.

## Data and models

- `model/`: Python scripts that produce the public aggregates, region scores, unit economics workbook, Power BI CSVs and Google Trends summaries.
- `data/`: Public aggregate JSON files (`data/review_model.json`, `data/region_score.json`).
- `research/gtm/unit_economics.xlsx`: Formula-driven unit economics and price-test workbook (inputs in blue, placeholders labelled).
- `powerbi/`: Anonymised CSV star schema (`powerbi/data/`), Power BI project (`powerbi/RepairFair.pbip`), TMDL model definition (`powerbi/model-tmdl/`) and `powerbi/BUILD_GUIDE.md`.

## How to rebuild

Run from the repository root:

- `python model/review_model.py`: Reads the private 180-workshop run (`research/private/run_180/`) and cleaned ABS/TfNSW files (`research/private/market-research-new/cleaned/`), and writes aggregates only to `data/review_model.json`. Requires the private raw data, which is not in this repository.
- `python model/powerbi_export.py`: Reads `research/private/run_180/` and `data/review_model.json`, and writes 11 anonymised CSV tables to `powerbi/data/` (`dim_workshop.csv`, `fact_review.csv`, `bridge_review_topic.csv`, `fact_disputed_item.csv`, `dim_code.csv`, `dim_topic.csv`, `dim_job_type.csv`, `dim_item.csv`, `dim_year.csv`, `dim_region.csv`, `ranges.csv`). Requires the private raw data.
- `python model/region_score.py`: Reads `data/review_model.json` (plus listing coordinates for region centres) and writes `data/region_score.json` and `powerbi/data/region_score.csv`.
- `python model/unit_economics.py`: Builds `research/gtm/unit_economics.xlsx` (requires `openpyxl`). Open and recalculate the workbook in Excel before exporting.
- `python model/export_unit_economics.py`: Reads the recalculated `research/gtm/unit_economics.xlsx` and writes `powerbi/data/price_test.csv` and `powerbi/data/messaging_setups.csv`.
- `python model/analyse_trends.py`: Reads the hand-collected Google Trends CSVs in `research/gtm/manual/trends/`, prints summary tables and writes `powerbi/data/trends_season.csv`, `powerbi/data/trends_related.csv` and `powerbi/data/trends_compare.csv`.

## View the site locally

From the repository root, start a local server:

```
python -m http.server 8765
```

Then open `http://localhost:8765` in a browser.

## Honesty notes

- **Working prototype, not yet available:** RepairFair has no customers, no pilots run, no revenue and no testimonials. Targets, pricing plans and unit economics figures are labelled as plans, targets or illustrative assumptions.
- **Review coding:** Review figures are AI-coded (Claude, with Gemini coding all 1,754 reviews blind) and spot-checked by a person on 60 random reviews.
- **Private raw data:** Raw Google review text, workshop names, reviewer names and place IDs stay in `research/private/` (git-ignored) and are not included in this repository.
- **Working notes kept local:** Research notes, saved copies of third-party web pages and the planning briefs are not in this repository. The scripts that read `research/private/` therefore only run on the author's machine; everything they produce (`data/*.json`, `powerbi/data/*.csv`) is included.
