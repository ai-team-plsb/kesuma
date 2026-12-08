"""JTM short-course catalogue (JiMS KJP): list course pages and print name + text snippet."""
import re, time, requests, urllib3
urllib3.disable_warnings()
H = {"User-Agent": "Mozilla/5.0"}
for i in [40, 29, 21, 24, 10, 13, 39, 26, 25, 28, 32, 27, 31]:
    r = requests.get(f"https://kjp.jims.jtm.gov.my/senarai-kursus/{i}", timeout=40, verify=False, headers=H)
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", r.text, flags=re.S)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t))
    t = re.sub(r"(\| ?)+", "| ", t)
    a = t.find("LAMAN UTAMA")
    print(i, r.status_code, t[a:a + 900])
    print("---")
    time.sleep(1)
