"""Find JTM catalogue course info pages (UP_TVET) for key courses and report whether the syllabus text mentions PLC.
Saves ids + url into data/raw/career/course_ids.json (keys: 'CODE|INSTITUTE_SHORT')."""
import json, os, re, time, requests, urllib3
urllib3.disable_warnings()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = {"User-Agent": "Mozilla/5.0"}
k = json.load(open(os.path.join(ROOT, "data", "raw", "career", "katalog_jtm.json"), encoding="utf-8"))
pages = sorted({c["page"] for c in k["courses"]})
ids = {}
for p in pages:
    h = requests.get("https://mohon.tvet.gov.my/awam-kursus/katalog", params={"page": p}, timeout=60, verify=False, headers=H).text
    links = re.findall(r"awam-kursus/kursus\?id_kursus=(\d+)", h)
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    parts = re.split(r"(?=\d+\. [A-Z0-9/]+ )", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t)))
    n = 0
    for part in parts:
        m = re.match(r"(\d+)\. (\S+) .*?Institusi:\|? ?\|? ?(.*?) \|", part.replace("| ", "|").replace("|", " | "))
        if m and "Institusi" in part:
            if n < len(links):
                ids[f"{p}:{m.group(2)}:{m.group(3)[:60]}"] = links[n]
            n += 1
    time.sleep(1)
json.dump(ids, open(os.path.join(ROOT, "data", "raw", "career", "course_ids.json"), "w", encoding="utf-8"), indent=1)
print(len(ids))
want = [(kk, v) for kk, v in ids.items() if re.search(r":(SAME03|SEIP03|SEEI03|SMET03|DAME04):.*(BATU PAHAT|PASIR GUDANG)", kk)]
for kk, v in want[:6]:
    r = requests.get("https://mohon.tvet.gov.my/awam-kursus/kursus", params={"id_kursus": v}, timeout=60, verify=False, headers=H)
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", r.text, flags=re.S)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t))
    t = re.sub(r"(\| ?)+", "| ", t)
    print(kk, v, "PLC" in t.upper(), len(t))
    for m in re.finditer(r".{80}PLC.{80}", t, re.I):
        print("   ...", m.group(0))
        break
    open(os.path.join(ROOT, "data", "raw", "career", "pages", f"course_{v}.txt"), "w", encoding="utf-8").write(t)
    time.sleep(1)
