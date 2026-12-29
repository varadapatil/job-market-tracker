import json
import os
import sqlite3
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

import re

SENIOR = re.compile(r"(?i)\b(senior|sr|staff|principal|lead|manager|director|head|vp|vice president|chief|iii|iv)\b")
US_NAMED = re.compile(r"\bUSA?\b|\bU\.S\.|(?i:\bunited states\b)")
FOREIGN = re.compile(r"(?i)\b(non-domestic|canada|toronto|vancouver|montreal|uk|united kingdom|london|ireland|dublin|india|bengaluru|bangalore|hyderabad|gurugram|germany|berlin|munich|france|paris|spain|madrid|netherlands|amsterdam|poland|warsaw|portugal|lisbon|israel|tel aviv|singapore|japan|tokyo|australia|sydney|brazil|(?<!new )mexico|argentina|colombia|philippines|china|korea|emea|apac|latam|europe)\b")
US_PLACE = re.compile(
    r",\s*(AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b"
    r"|(?i:\b(new york|san francisco|los angeles|boston|chicago|seattle|san diego|atlanta|denver|washington|california|texas|michigan|detroit|ann arbor)\b)"
)

def is_us(location):
    for part in re.split(r"[;|/•]| or ", location):
        if US_NAMED.search(part):
            return True
        if US_PLACE.search(part) and not FOREIGN.search(part):
            return True
    return False


load_dotenv()
QUERIES = {
    "jobs": "SELECT * FROM jobs",
    "job_skills": "SELECT * FROM job_skills",
}


ALIASES = {
    "nyc": "New York",
    "new york city": "New York",
    "sf": "San Francisco",
}
NOT_CITIES = {"", "us", "usa", "united states"}


def get_city(part):
    text = re.sub(r"\([^)]*\)", "", part)  # drops (HQ), (US), etc.
    text = re.sub(r"(?i)\b(office|bay area|hq)\b", "", text)
    # "Massachusetts - Boston" -> "Boston"
    pieces = [p for p in text.split(" - ") if not re.fullmatch(r"\s*[A-Z]{2}\s*", p)]
    city = pieces[-1].split(",")[0].strip() if pieces else ""
    if city.lower() in NOT_CITIES:
        return None
    city = ALIASES.get(city.lower(), city)
    if city == "Washington" and re.search(r"D\.?C\b|District of Columbia", part):
        return "Washington, DC"
    return city


def clean_location(location):
    if re.search(r"(?i)remote", location):
        return "Remote"
    cities = {get_city(p) for p in re.split(r"[;|•/]| or ", location)}
    cities.discard(None)
    if len(cities) > 1:
        return "Multiple locations"
    return cities.pop() if cities else "Unspecified"


def main():
    Path("data/exports").mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect("data/jobs.db")
    frames = {name: pd.read_sql(sql, db) for name, sql in QUERIES.items()}
    db.close()
    
    jobs = frames["jobs"].fillna({"title": "", "location": ""})
    keep = jobs.apply(
        lambda r: not SENIOR.search(r["title"]) and is_us(r["location"]), axis=1
    )
    jobs[~keep].to_csv("data/exports/excluded.csv", index=False)
    frames["jobs"] = jobs[keep]
    skills = frames["job_skills"]
    frames["job_skills"] = skills[skills["job_id"].isin(jobs[keep]["job_id"])]
    frames["jobs"] = frames["jobs"].assign(
        location_clean=frames["jobs"]["location"].map(clean_location)
    )

    for name, df in frames.items():
        df.to_csv(f"data/exports/{name}.csv", index=False)

    key = os.getenv("GOOGLE_SERVICE_ACCOUNT")
    if not key:
        return  # CSV only until Google Sheets is set up
    import gspread
    sheet = gspread.service_account_from_dict(json.loads(key)).open_by_key(os.environ["SHEET_ID"])
    for name, df in frames.items():
        clean = df.astype(object).where(df.notna(), "")
        tab = sheet.worksheet(name)
        tab.clear()
        tab.update([clean.columns.tolist()] + clean.values.tolist())


if __name__ == "__main__":
    main()