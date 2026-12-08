"""Merge topics_1..4.py + gists.py into app/data/assistant/topics.json and validate them.

    .venv\\Scripts\\python -X utf8 data\\raw\\assistant\\build_topics.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
LANGS = ["ms", "en", "zh", "ta", "bn", "ne", "my"]

import topics_1  # noqa: E402
import topics_2  # noqa: F401,E402
import topics_3  # noqa: F401,E402
import topics_4  # noqa: F401,E402
from gists import GISTS  # noqa: E402

acts = json.load(open(os.path.join(ROOT, "app", "data", "assistant", "acts.json"), encoding="utf-8"))
sec_ids = {s["id"] for s in acts["sections"]}
agencies = json.load(open(os.path.join(ROOT, "app", "data", "agencies.json"), encoding="utf-8"))
T = topics_1.T1
ids = [t["id"] for t in T]
errs = []
assert len(ids) == len(set(ids)), "duplicate topic id"
for t in T:
    for field in ("title", "keywords", "answer"):
        miss = [l for l in LANGS if l not in t[field]]
        if miss:
            errs.append(f"{t['id']}: {field} missing {miss}")
    for l in LANGS:
        a = t["answer"].get(l)
        if a and not (a["summary"] and 3 <= len(a["steps"]) <= 5):
            errs.append(f"{t['id']}/{l}: needs summary and 3-5 steps (has {len(a['steps'])})")
        if not t["keywords"].get(l):
            errs.append(f"{t['id']}/{l}: no keywords")
    for c in t["cites"]:
        if c not in sec_ids:
            errs.append(f"{t['id']}: unknown section {c}")
        if c not in GISTS:
            errs.append(f"{t['id']}: no gist for {c}")
    for a in t["agencies"]:
        if a not in agencies:
            errs.append(f"{t['id']}: unknown agency {a}")
    for f in t["followups"]:
        if f not in ids:
            errs.append(f"{t['id']}: unknown followup {f}")
for g in GISTS:
    if g not in sec_ids:
        errs.append(f"gist for unknown section {g}")
if errs:
    print("\n".join(errs))
    raise SystemExit(1)

out = os.path.join(ROOT, "app", "data", "assistant", "topics.json")
json.dump({"topics": T, "gists": GISTS}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", out, len(T), "topics")
