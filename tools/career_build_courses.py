"""Fetch the UP_TVET info page of every JTM course (ADTEC JTM, JMTI, PROTON Institute) in the catalogue and build
data/raw/career/jtm_courses_raw.json  (1 request / 1 s; cached under data/raw/career/pages/)."""
import json, os, re, time, requests, urllib3
urllib3.disable_warnings()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "career")
H = {"User-Agent": "Mozilla/5.0"}
k = json.load(open(os.path.join(RAW, "katalog_jtm.json"), encoding="utf-8"))["courses"]
ids = json.load(open(os.path.join(RAW, "course_ids.json"), encoding="utf-8"))
out = []
for c in k:
    if not re.search(r"ADTEC JTM|JMTI|JEPUN MALAYSIA|PROTON", c["institute"]):
        continue
    code = c["name"].split()[0]
    key = next((kk for kk in ids if kk.startswith(f"{c['page']}:{code}:") and kk.split(":", 2)[2][:50] == c["institute"][:50]), None)
    if not key:
        print("no id", c["name"], c["institute"]); continue
    cid = ids[key]
    fn = os.path.join(RAW, "pages", f"course_{cid}.txt")
    if os.path.exists(fn):
        t = open(fn, encoding="utf-8").read()
    else:
        r = requests.get("https://mohon.tvet.gov.my/awam-kursus/kursus", params={"id_kursus": cid}, timeout=60, verify=False, headers=H)
        t = re.sub(r"<script.*?</script>|<style.*?</style>", "", r.text, flags=re.S)
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t))
        t = re.sub(r"(\| ?)+", "| ", t)
        open(fn, "w", encoding="utf-8").write(t)
        time.sleep(1)
    g = lambda pat: (re.search(pat, t) or [None, None])[1]
    age = re.search(r"Umur Minimum : (\d+)\| Umur Maksimum : (\d+)", t)
    desc = re.search(r"Pengenalan Kursus ?\|(.+?)\| Tahap Pengajian", t)
    out.append({
        "id_kursus": cid, "code": code, "name": re.sub(r"^\S+\s+", "", c["name"]).replace("&amp;", "&"),
        "institute_raw": c["institute"], "fee_register": c["fee_register"], "fee_study": c["fee_study"],
        "level": g(r"Tahap Pengajian \| ([^|]+)"), "duration": g(r"Tempoh Pengajian \| ([^|]+)"),
        "age_min": int(age.group(1)) if age else None, "age_max": int(age.group(2)) if age else None,
        "description": (desc.group(1).strip()[:1800] if desc else None),
        "careers": g(r"Prospek Kerjaya \| (.+?) \| Butiran Penyedia"),
        "other_info": g(r"Lain-lain Maklumat Berkaitan \| (.+?)(?: \| Pusat Latihan|$)"),
        "source": f"https://mohon.tvet.gov.my/awam-kursus/kursus?id_kursus={cid}",
    })
    print(len(out), code, c["institute"][:40], flush=True)
json.dump(out, open(os.path.join(RAW, "jtm_courses_raw.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

