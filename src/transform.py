import json
import re
import sqlite3
from pathlib import Path

SKILLS = {
    "SQL": r"(?i)\bSQL\b",
    "Python": r"(?i)\bpython\b",
    "R": r"(?<![\w&.\-])R(?![\w&.\-'])",
    "Excel": r"\bExcel\b",
    "Tableau": r"(?i)\btableau\b",
    "Power BI": r"(?i)\bpower\s?bi\b",
    "Statistics": r"(?i)\bstatistic(s|al)\b",
    "Machine learning": r"(?i)\bmachine learning\b",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY, title TEXT, company TEXT, source TEXT,
    location TEXT, salary_min REAL, salary_max REAL, url TEXT,
    first_seen TEXT, last_seen TEXT
);
CREATE TABLE IF NOT EXISTS job_skills (
    job_id TEXT, skill TEXT, PRIMARY KEY (job_id, skill)
);
"""


def find_skills(text):
    return [name for name, pattern in SKILLS.items() if re.search(pattern, text)]


def main():
    latest = sorted(Path("data/raw").glob("*.json"))[-1]
    db = sqlite3.connect("data/jobs.db")
    db.executescript(SCHEMA)
    for row in json.loads(latest.read_text(encoding="utf-8")):
        skills = find_skills(row.pop("description"))  # descriptions aren't stored
        row["seen"] = latest.stem
        db.execute("""
            INSERT INTO jobs VALUES (:job_id, :title, :company, :source,
                :location, :salary_min, :salary_max, :url, :seen, :seen)
            ON CONFLICT(job_id) DO UPDATE SET
                title=excluded.title, company=excluded.company,
                location=excluded.location, salary_min=excluded.salary_min,
                salary_max=excluded.salary_max, url=excluded.url,
                last_seen=excluded.last_seen
        """, row)
        db.execute("DELETE FROM job_skills WHERE job_id = ?", (row["job_id"],))
        db.executemany("INSERT INTO job_skills VALUES (?, ?)",
                       [(row["job_id"], s) for s in skills])
    bad = db.execute("SELECT COUNT(*) FROM jobs WHERE salary_min > salary_max").fetchone()[0]
    assert bad == 0, f"{bad} jobs have min salary above max"
    db.commit()
    db.close()


if __name__ == "__main__":
    main()