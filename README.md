# US Data Job Market Tracker

An automated pipeline that collects non-senior level data and analyst postings from public company job boards, tracks which skills they ask for, and visualizes the results in Tableau.

**Live dashboard:** [View on Tableau Public](https://public.tableau.com/shared/XZD7FRXK6?:display_count=n&:origin=viz_share_link)

![Dashboard screenshot](images/dashboard.png)

## Questions this answers

- Which skills are most requested in data and analyst roles?
- Which companies are hiring for them?
- Where are those jobs located?

## Key findings

*As of 12/28/2026:*

- **SQL** appears in 36% of open postings.
- **San Francisco** is the most common city, with 106  postings.
- **SpaceX** has the most open data and analyst roles (80).

## How it works

```mermaid
flowchart LR
    A[Company job boards] --> B[fetch.py]
    B --> C[transform.py]
    C --> D[(SQLite)]
    D --> E[export.py]
    E --> F[CSV files]
    E --> G[Google Sheets]
    G --> H[Tableau Public]
```

GitHub Actions runs the pipeline every Monday at 12:17 UTC.

1. **Collect:** `fetch.py` pulls postings from Greenhouse, Lever, Ashby, SmartRecruiters, Workable and Recruitee boards, keeping titles that match data and analyst keywords.
2. **Transform:** `transform.py` finds skills in each description with regular expressions and stores jobs and skills in SQLite. Descriptions are not stored in the database.
3. **Export:** `export.py` keeps US, non-senior roles, cleans location names, and writes CSV files and a Google Sheet.
4. **Visualize:** Tableau Public reads the data and shows skill demand, locations and hiring companies.

## Tools

Python, pandas, requests, SQL (SQLite), pytest, GitHub Actions, Google Sheets API, Tableau Public

## Project structure

```text
├── .github/workflows/weekly.yml   # scheduled run
├── src/
│   ├── fetch.py
│   ├── transform.py
│   └── export.py
├── tests/test_transform.py
├── data/
│   ├── jobs.db
│   └── exports/                   # includes excluded.csv for review
├── companies.csv                  # job boards to collect from
└── requirements.txt
```

## Run it yourself

```bash
git clone https://github.com/YOUR_USERNAME/job-market-tracker.git
cd job-market-tracker
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m pytest
python src/fetch.py
python src/transform.py
python src/export.py
```

No job data API key is needed. To also write to Google Sheets, create a `.env` file:

```text
SHEET_ID=your_sheet_id
GOOGLE_SERVICE_ACCOUNT='your_service_account_json_on_one_line'
```

The sheet needs tabs named `jobs` and `job_skills`, shared with the service account as an Editor. Without these settings, the pipeline creates CSV files only.

## Limitations

- **Coverage:** only companies in `companies.csv`, so results don't represent the whole US job market.
- **Keyword matching:** skill, seniority and location rules can miss or misclassify postings.
- **Locations:** remote and multi-location postings are grouped separately. Postings with an unclear country are excluded.
- **History:** trends begin when collection started (December 2026). The first week includes every job that was already open.

## Data credit

The company list is adapted from [ats-career-boards](https://github.com/7bshiup/ats-career-boards), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Author

Varada Patil
