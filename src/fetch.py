import csv
import html
import json
import re
import time
from datetime import date
from pathlib import Path

import requests

URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
    "smartrecruiters": "https://api.smartrecruiters.com/v1/companies/{}/postings",
    "workable": "https://www.workable.com/api/accounts/{}?details=true",
    "recruitee": "https://{}.recruitee.com/api/offers/",
}
KEEP = re.compile(r"(?i)\b(data|analyst|analytics|business intelligence|consultant)\b")
SKIP = re.compile(r"(?i)\bdata cent(er|re)\b")


def clean(text):
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return " ".join(text.split())


def record(job_id, title, location, url, description, pay=(None, None)):
    return {
        "job_id": str(job_id), "title": title, "location": location,
        "url": url, "description": clean(description),
        "salary_min": pay[0], "salary_max": pay[1],
    }


def parse_greenhouse(data):
    for j in data["jobs"]:
        yield record(j["id"], j["title"], (j.get("location") or {}).get("name"),
                     j["absolute_url"], j.get("content"))


def parse_lever(data):
    for j in data:
        pay = j.get("salaryRange") or {}
        annual = pay.get("currency") == "USD" and "year" in pay.get("interval", "")
        parts = [j.get("descriptionPlain"), j.get("additionalPlain")]
        parts += [x.get("content") for x in j.get("lists", [])]
        yield record(j["id"], j["text"], (j.get("categories") or {}).get("location"),
                     j["hostedUrl"], " ".join(p or "" for p in parts),
                     (pay.get("min"), pay.get("max")) if annual else (None, None))


def parse_ashby(data):
    for j in data["jobs"]:
        if j.get("isListed", True):
            yield record(j.get("id") or j["jobUrl"], j["title"], j.get("location"),
                         j["jobUrl"],
                         j.get("descriptionPlain") or j.get("descriptionHtml"))

def join(*parts):
    return ", ".join(p for p in parts if p)


def parse_workable(data):
    for j in data["jobs"]:
        yield record(j["shortcode"], j["title"],
                     join(j.get("city"), j.get("state"), j.get("country")),
                     j["url"], j.get("description"))


def parse_recruitee(data):
    for j in data["offers"]:
        yield record(j["id"], j["title"], join(j.get("location"), j.get("country")),
                     j["careers_url"],
                     join(j.get("description"), j.get("requirements")))


def get_smartrecruiters(slug):
    base = URLS["smartrecruiters"].format(slug)
    offset = 0
    while True:
        response = requests.get(base, params={"limit": 100, "offset": offset}, timeout=60)
        response.raise_for_status()
        data = response.json()
        for j in data["content"]:
            if not KEEP.search(j["name"]) or SKIP.search(j["name"]):
                continue
            time.sleep(0.5)  # one extra request per matching job
            detail = requests.get(f"{base}/{j['id']}", timeout=60)
            detail.raise_for_status()
            d = detail.json()
            sections = d.get("jobAd", {}).get("sections", {})
            text = " ".join(s.get("text") or "" for s in sections.values()
                            if isinstance(s, dict))
            loc = j.get("location", {})
            code = loc.get("country", "")
            country = "United States" if code == "us" else f"non-domestic {code}"
            yield record(j["id"], j["name"],
                         join(loc.get("city"), loc.get("region"), country),
                         d.get("postingUrl") or f"{base}/{j['id']}", text)
        offset += 100
        if offset >= data["totalFound"]:
            return
        
PARSERS = {"greenhouse": parse_greenhouse, "lever": parse_lever, "ashby": parse_ashby, "workable": parse_workable, "recruitee": parse_recruitee}


def main():
    jobs = {}
    with open("companies.csv", newline="", encoding="utf-8") as f:
        companies = [row for row in csv.DictReader(f) if row["ats"] in URLS]
    for c in companies:
        ats, board = c["ats"], c["slug"]
        try:
            if ats == "smartrecruiters":
                found = list(get_smartrecruiters(board))
            else:
                response = requests.get(URLS[ats].format(board), timeout=60)
                response.raise_for_status()
                found = list(PARSERS[ats](response.json()))
        except (requests.RequestException, KeyError, ValueError) as error:
            print(f"Skipped {c['company']}: {error}")
            continue
        for job in found:
            if KEEP.search(job["title"]) and not SKIP.search(job["title"]):
                job["job_id"] = f"{ats}:{board}:{job['job_id']}"
                job.update(company=c["company"], source=ats)
                jobs[job["job_id"]] = job
        time.sleep(1)
    if not jobs:
        raise SystemExit("No matching jobs. Check companies.csv.")
    Path("data/raw").mkdir(parents=True, exist_ok=True)
    path = Path(f"data/raw/{date.today()}.json")
    path.write_text(json.dumps(list(jobs.values())), encoding="utf-8")
    print(f"Saved {len(jobs)} jobs to {path}")


if __name__ == "__main__":
    main()