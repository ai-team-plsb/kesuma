"""Dev helper: show which terms triggered which skills for a sample. python tools/career_terms.py operator"""
import datetime as dt, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app.features import career
fn = {"operator": "sample-cv.txt", "pemandu": "sample-pemandu.txt", "kerani": "sample-kerani.txt"}[sys.argv[1]]
p = career.parse_cv(open(os.path.join(career.DATA, fn), encoding="utf-8").read(), dt.date(2026, 12, 7))
for s, e in p["skills"].items():
    print(s, e["terms"])
