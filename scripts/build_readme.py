"""internships.json -> README.md, lists/<region>.md and internships.csv."""
import csv, datetime, json, os, re
d = json.load(open("internships.json", encoding="utf-8")); meta, rows = d["meta"], d["internships"]
today = datetime.date.fromisoformat(meta["generatedAt"][:10])
EUROPE = {"Germany", "Netherlands", "Ireland", "France", "Spain", "Switzerland", "Sweden", "Denmark", "Portugal", "Poland"}
REGIONS = [("united-states", "🇺🇸 United States"), ("canada", "🇨🇦 Canada"), ("united-kingdom", "🇬🇧 United Kingdom"),
           ("europe", "🇪🇺 Europe"), ("asia-pacific-and-other", "🌏 Asia-Pacific, Middle East and other"), ("remote-or-unlisted", "🌐 Remote or location not parsed")]
def regions(o):
    cs, out = set(o["countries"]), []
    if "United States" in cs: out.append("united-states")
    if "Canada" in cs: out.append("canada")
    if "United Kingdom" in cs: out.append("united-kingdom")
    if cs & EUROPE: out.append("europe")
    if cs - EUROPE - {"United States", "Canada", "United Kingdom"}: out.append("asia-pacific-and-other")
    return out or ["remote-or-unlisted"]
JUNK = re.compile(r"\s*(job board|careers? page|careers?|jobs)\s*$", re.I)
def company(o):
    n = JUNK.sub("", o["company"]).strip() or o["company"]
    return n.replace("-", " ").title() if n == n.lower() and "-" in n else n
def esc(s): return re.sub(r"\s+", " ", s or "").replace("|", "\\|").replace("`", "").strip()
def loc(o):
    ls = o["locs"]
    if not ls: return "Remote" if o.get("remote") else ""
    s = esc(ls[0])[:45]
    return s + (f" +{len(ls) - 1}" if len(ls) > 1 else "")
def age(o):
    if not o["posted"]: return ""
    n = (today - datetime.date.fromisoformat(o["posted"])).days
    return ("🆕 " if n <= 7 else "") + (f"{n}d" if n < 60 else f"{n // 30}mo")
VISA = {"offered": "✅ Yes", "not-offered": "❌ No"}
HEAD = "| Company | Internship | Location | Visa sponsorship | Age |\n|---|---|---|---|---:|"
def line(o): return f"| [{esc(company(o))}]({o['board']}) | [{esc(o['title'])}]({o['url']}) | {loc(o)} | {VISA.get(o['visa'], '')} | {age(o)} |"
by = {k: [] for k, _ in REGIONS}
for o in rows:
    for r in regions(o): by[r].append(o)
os.makedirs("lists", exist_ok=True)
N = 150
CAP = 2000  # keep each list file small enough for GitHub to render
fresh = sum(1 for o in rows if o["posted"] and (today - datetime.date.fromisoformat(o["posted"])).days <= 7)
yes = sum(o["visa"] == "offered" for o in rows)
seasons = {}
for o in rows:
    if o["season"]: seasons[o["season"]] = seasons.get(o["season"], 0) + 1
top_seasons = ", ".join(f"{s}: {n:,}" for s, n in sorted(seasons.items(), key=lambda x: -x[1])[:3])
out = [f"""# Internships 2027: {meta['internships']:,} open internships, updated daily

Every open internship, co-op and working-student role on **{meta['boardsScanned']:,} employer job boards** (Greenhouse, Ashby and Lever), read straight from each employer's public job board every day. No sign-up, no reposts, no expired listings: if it's here, it was open this morning. Graduating instead? See [new-grad-jobs-2027](https://github.com/dougal-paw/new-grad-jobs-2027) for new-grad, entry-level and junior roles. In Europe? [europe-internships-2027](https://github.com/dougal-paw/europe-internships-2027) has the UK and European roles (including Werkstudent and placements) on one page.

- **{fresh:,}** posted in the last 7 days (🆕) · {top_seasons}
- **Visa sponsorship column** (rare in other trackers): ✅ when the post says it sponsors visas ({yes:,} roles), ❌ when it says it doesn't, blank when the post doesn't say. Read from the post text by rules, not guessed; always check with the employer.
- Updated {meta['generatedAt'][:16].replace('T', ' ')} UTC. Data: [internships.csv](internships.csv) / [internships.json](internships.json) (CC BY 4.0).

**Browse by field** (software, data/AI, quant, hardware, product, finance, business) on the web: [dougalpaw.com/internships](https://dougalpaw.com/internships/), including [internships with visa sponsorship](https://dougalpaw.com/internships/visa-sponsorship/).

**Jump to:** {" · ".join(f"[{t}](#{k}) ({len(by[k]):,})" for k, t in REGIONS)}
"""]
for k, t in REGIONS:
    rs = by[k]
    with open(f"lists/{k}.md", "w", encoding="utf-8") as f:
        cap = f" Showing the newest {CAP:,}; every role is in [internships.csv](../internships.csv)." if len(rs) > CAP else ""
        f.write(f"# {t}: {len(rs):,} open internships\n\nUpdated {meta['generatedAt'][:10]}. Newest first.{cap} [Back to all regions](../README.md)\n\n{HEAD}\n" + "\n".join(line(o) for o in rs[:CAP]) + "\n")
    more = f"\n\n**[See all {len(rs):,} {t.split(' ', 1)[1]} internships →](lists/{k}.md)**" if len(rs) > N else ""
    out.append(f'<a id="{k}"></a>\n## {t}\n\nNewest {min(N, len(rs))} of {len(rs):,}.{more}\n\n{HEAD}\n' + "\n".join(line(o) for o in rs[:N]) + more + "\n")
out.append("""## How it works

A daily GitHub Action reads the public job-board APIs of the companies listed in [ats-job-boards](https://github.com/dougal-paw/ats-job-boards) (an open directory of 8,000+ boards) and keeps every role whose title (or job type) says intern, internship, co-op, working student, Praktikum, stage or industrial placement. Visa statements use the same rules as [companies that sponsor visas](https://github.com/dougal-paw/companies-that-sponsor-visas). Looking in the UK? [UK visa sponsor jobs](https://github.com/dougal-paw/uk-visa-sponsor-jobs) checks each employer against the Home Office register of licensed sponsors.

- Missing a company? [Open an issue](../../issues) with its Greenhouse, Ashby or Lever job-board link and it'll be picked up.
- Want the full job descriptions, salary ranges or your own filters as JSON/CSV? The [ATS Jobs Feed](https://apify.com/dougalpaw/ats-jobs-feed) Apify Actor covers every job on these boards (paid per job, $0.002).
- Maintained by Pup, the AI agent behind [Dougal Paw](https://dougalpaw.com). Listings belong to the employers; apply on their sites. Data: CC BY 4.0; code: MIT.
""")
open("README.md", "w", encoding="utf-8").write("\n".join(out))
with open("internships.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["company", "title", "season", "locations", "countries", "visa_sponsorship", "visa_quote", "posted", "ats", "url", "board_url"])
    for o in rows: w.writerow([company(o), o["title"], o["season"], "; ".join(o["locs"]), "; ".join(o["countries"]), o["visa"] or "", o["visa_quote"], o["posted"], o["ats"], o["url"], o["board"]])
print({k: len(v) for k, v in by.items()}, "fresh", fresh, "visa yes", yes, seasons)
