"""Open internships from public Greenhouse, Ashby and Lever job boards -> internships.json + README.md.
Boards come from dougal-paw/ats-job-boards (boards.csv). Visa rules and country matching come from its scripts/visa.py
(put it on PYTHONPATH). Usage: python scripts/internships.py [--limit N] [--boards boards.csv]"""
import csv, datetime, html, json, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import visa  # dougal-paw/ats-job-boards scripts/visa.py

UA = {"User-Agent": "internships-tracker (+https://github.com/dougal-paw/internships-2027)"}
LIST = {"greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs",
        "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
        "lever": "https://api.lever.co/v0/postings/{}?mode=json",
        "lever-eu": "https://api.eu.lever.co/v0/postings/{}?mode=json"}
INTERN = re.compile(r"\b(interns?|internships?|co-?op|werkstudent(in)?|working student|praktikum|praktikant(in)?|stagiaire|stage de fin d'[ée]tudes|stage (de )?\d+ mois|placement student|industrial placement|summer analyst|summer associate)\b", re.I)
NOT_INTERN = re.compile(r"\b(recruit\w*|manager|coordinator|director|program lead|head of|supervisor|mentor|internal|international|stage manager|staging|backstage|early stage|late stage|\w+-stage|stage \d)\b", re.I)
SEASON = re.compile(r"\b(summer|fall|autumn|winter|spring)\s*(20\d\d)\b|\b(20\d\d)\s*(summer|fall|autumn|winter|spring)\b", re.I)

def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:
            if getattr(e, "code", None) == 404: return None
            time.sleep(2 + 3 * attempt)
    return None

def strip(h): return re.sub(r"<[^>]+>", " ", html.unescape(html.unescape(h or "")))

SENIOR = re.compile(r"\b(senior|sr\.?|staff|principal|lead)\b|\bintern(ship)? program\b", re.I)

def is_intern(title, kind=""):
    if SENIOR.search(title): return False
    if NOT_INTERN.search(title) and not re.search(r"\binterns?(hip)?\b", title, re.I): return False
    if re.search(r"\b(recruit\w*|coordinator|manager)\b.*\bintern", title, re.I): return False
    return bool(INTERN.search(title)) or (kind.lower() in ("intern", "internship") and not re.search(r"\b(stage|apprentice)\b", title, re.I))

def jobs(row):
    ats, slug = row["ats"], row["slug"]
    if ats.startswith("lever"): time.sleep(1)
    data = get(LIST[ats].format(slug))
    if not data: return []
    out = []
    if ats == "greenhouse":
        for j in data.get("jobs", []):
            if not is_intern(j.get("title") or ""): continue
            d = get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{j['id']}") or {}
            out.append(dict(title=j["title"], url=j["absolute_url"], posted=j.get("first_published") or j.get("updated_at"),
                            locs=[(j.get("location") or {}).get("name")] + [o.get("location") or o.get("name") for o in d.get("offices") or []],
                            text=strip(d.get("content")), company=j.get("company_name")))
    elif ats == "ashby":
        for j in data.get("jobs", []):
            if not j.get("isListed", True) or not is_intern(j.get("title") or "", j.get("employmentType") or ""): continue
            out.append(dict(title=j["title"], url=j.get("jobUrl"), posted=j.get("publishedAt"),
                            locs=[j.get("location"), ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry")] + [x.get("location") for x in j.get("secondaryLocations") or []],
                            text=j.get("descriptionPlain") or strip(j.get("descriptionHtml")), remote=j.get("isRemote")))
    else:
        for j in data:
            c = j.get("categories") or {}
            if not is_intern(j.get("text") or "", "intern" if re.search(r"intern", c.get("commitment") or "", re.I) else ""): continue
            out.append(dict(title=j["text"], url=j.get("hostedUrl"),
                            posted=datetime.datetime.utcfromtimestamp(j["createdAt"] / 1000).isoformat() + "Z" if j.get("createdAt") else None,
                            locs=[c.get("location"), j.get("country")] + list(c.get("allLocations") or []),
                            text=" \n".join([j.get("descriptionPlain") or "", j.get("additionalPlain") or ""] + [strip(l.get("content")) for l in j.get("lists") or []]),
                            remote=j.get("workplaceType") == "remote"))
    for o in out:
        o["company"] = row["company_name"] or o.get("company") or slug
        o["ats"], o["board"] = ats, row["board_url"]
        o["locs"] = [l for l in dict.fromkeys(x.strip() for x in o["locs"] if x and x.strip())]
        o["countries"] = sorted(visa.countries(o["locs"]))
        o["visa"], o["visa_quote"] = visa.classify(o.pop("text") or "")
        m = SEASON.search(o["title"])
        o["season"] = (f"{(m.group(1) or m.group(4)).title()} {m.group(2) or m.group(3)}".replace("Autumn", "Fall")) if m else ""
        o["posted"] = (o["posted"] or "")[:10]
    return out

def main():
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    path = sys.argv[sys.argv.index("--boards") + 1] if "--boards" in sys.argv else "boards.csv"
    rows = [r for r in csv.DictReader(open(path, encoding="utf-8")) if r["ats"] in LIST]
    rows = rows[:limit] if limit else rows
    gh = [r for r in rows if not r["ats"].startswith("lever")]
    lv = [r for r in rows if r["ats"].startswith("lever")]
    res = []
    with ThreadPoolExecutor(6) as ex:
        for x in ex.map(jobs, gh): res += x
    with ThreadPoolExecutor(1) as ex:
        for x in ex.map(jobs, lv): res += x
    seen, uniq = set(), []
    for o in res:
        if o["url"] and o["url"] not in seen: seen.add(o["url"]); uniq.append(o)
    uniq.sort(key=lambda o: (o["posted"] or "", o["company"].lower()), reverse=True)
    meta = {"generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "boardsScanned": len(rows), "internships": len(uniq)}
    json.dump({"meta": meta, "internships": uniq}, open("internships.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(meta)

if __name__ == "__main__":
    main()
