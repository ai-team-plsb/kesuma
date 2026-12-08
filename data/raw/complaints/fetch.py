"""Dev helper: print contact snippets from agency pages. usage: fetch.py URL REGEX [width]"""
import re, sys, requests, urllib3
from bs4 import BeautifulSoup
urllib3.disable_warnings()
u, pat = sys.argv[1], sys.argv[2]
w = int(sys.argv[3]) if len(sys.argv) > 3 else 200
try:
    r = requests.get(u, timeout=25, verify=False, headers={"User-Agent": "Mozilla/5.0"})
    s = BeautifulSoup(r.text, "lxml")
    for t in s(["script", "style"]):
        t.decompose()
    txt = re.sub(r"\s+", " ", s.get_text(" "))
    print("==", u, r.status_code, r.url)
    for m in list(re.finditer(".{0,%d}(%s).{0,%d}" % (w, pat, w), txt))[:4]:
        print("  ..", m.group(0))
    for a in s.find_all("a", href=True):
        if re.search(r"hubungi|contact|aduan|complaint", a["href"] + a.get_text(), re.I):
            print("  link", a["href"], a.get_text(strip=True)[:40])
except Exception as e:
    print("==", u, "FAIL", str(e)[:100])
