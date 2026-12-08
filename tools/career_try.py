"""Dev helper: run the engine on the sample texts and print a summary. .venv\\Scripts\\python tools\\career_try.py [operator|pemandu|kerani] [YYYY-MM-DD]"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app.features import career  # noqa: E402

key = sys.argv[1] if len(sys.argv) > 1 else "operator"
today = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date(2026, 12, 7)
fn = {"operator": "sample-cv.txt", "pemandu": "sample-pemandu.txt", "kerani": "sample-kerani.txt"}[key]
text = open(os.path.join(career.DATA, fn), encoding="utf-8").read()
r = career.analyse(text, "", today)
p = r["parsed"]
print("parsed:", p["years"], "yrs |", p["education"], "|", p["age"], "|", p["location"], "| retrenched", p["retrenched"], "| titles", p["titles"])
print("skills:", [s["id"] for s in p["skills"]])
b = r["masco"]["best"]
print("MASCO:", b["code"], b["title_ms"], b["confidence"], b.get("level"), b["evidence_titles"])
print("alts:", [(a["code"], a["title_ms"], a["confidence"]) for a in r["masco"]["alternatives"]])
for j in r["jobs"]:
    print(" JOB", j["match"], j["title"], "|", j["town"], j["distance_km"], "km", j["match_parts"], "miss", j["missing_required"], j["missing_nice"])
print("more:", [(j["match"], j["title"]) for j in r["more_jobs"]])
print("gap:", [(g["label_ms"], g["weight"]) for g in r["gap"]])
for c in r["courses"]:
    print(" COURSE", c["name"], "|", c["institute"]["name"], c["distance_km"], "km |", c["intake"]["label"], c["covers"])
print("short:", bool(r["short_course"]), "| notes:", r.get("notes"), "| ms", r["elapsed_ms"])
if "-v" in sys.argv:
    print(json.dumps(r["journey"], ensure_ascii=False, indent=1))
