"""Polite fetch helper: python fetch.py URL [out_name] -> prints text (tags stripped) and saves it under data/raw/career/pages/."""
import os, re, sys, requests, urllib3
urllib3.disable_warnings()
u = sys.argv[1]
r = requests.get(u, timeout=40, verify=False, headers={"User-Agent": "Mozilla/5.0"})
print(u, r.status_code, len(r.text), r.url)
t = re.sub(r"<script.*?</script>|<style.*?</style>", "", r.text, flags=re.S)
links = re.findall(r'href="([^"]+)"', t)
t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t))
t = re.sub(r"(\| ?)+", "| ", t)
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pages")
os.makedirs(d, exist_ok=True)
name = sys.argv[2] if len(sys.argv) > 2 else re.sub(r"\W+", "_", u)[:80]
open(os.path.join(d, name + ".txt"), "w", encoding="utf-8").write(t)
lim = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
print(t[:lim])
if os.environ.get("LINKS"):
    print("\n".join(links[:150]))
