"""Scrape the public UP_TVET course catalogue (mohon.tvet.gov.my/awam-kursus/katalog, Ambilan 1/2027), 1 request / 1 s.
Keeps JTM institutes (ADTEC JTM, JMTI, PROTON). Output: data/raw/career/katalog_jtm.json"""
import json, os, re, time, requests, urllib3
urllib3.disable_warnings()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out, allc = [], 0
H = {"User-Agent": "Mozilla/5.0"}
for p in range(1, 60):
    r = requests.get("https://mohon.tvet.gov.my/awam-kursus/katalog", params={"page": p}, timeout=60, verify=False, headers=H)
    h = r.text
    ids = re.findall(r"awam-kursus/kursus\?id_kursus=(\d+)", h)
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t))
    t = re.sub(r"(\| ?)+", "| ", t)
    items = re.split(r"\| (?=\d+\. )", t)
    n = 0
    for it in items:
        m = re.match(r"(\d+)\. (.+?) \| (?:\[(.*?)\] \| )?(?:Kod Tauliah:\| (.*?) \| )?Yuran Daftar: (.*?) \| Yuran Pengajian: (.*?) \| (.*?)Institusi:\| (.*?) \| Sektor:\| (\w+)", it)
        if not m:
            continue
        n += 1
        allc += 1
        inst = m.group(8)
        if re.search(r"ADTEC|JMTI|JAPAN|PROTON|\bILP\b", inst, re.I):
            out.append({"name": m.group(2), "ref": m.group(3), "fee_register": m.group(5), "fee_study": m.group(6), "institute": inst, "sector": m.group(9),
                        "page": p, "id": ids[len(out) % len(ids)] if False else None})
    print(p, n, len(out), flush=True)
    if n == 0:
        break
    time.sleep(1)
json.dump({"source": "https://mohon.tvet.gov.my/awam-kursus/katalog (Ambilan 1/2027)", "total_seen": allc, "courses": out},
          open(os.path.join(ROOT, "data", "raw", "career", "katalog_jtm.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
