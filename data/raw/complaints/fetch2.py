"""Dev helper: find mailto links, phones and complaint links in raw HTML."""
import re, sys, requests, urllib3
urllib3.disable_warnings()
H = {"User-Agent": "Mozilla/5.0"}


def raw(u):
    try:
        return requests.get(u, timeout=25, verify=False, headers=H).text
    except Exception as e:
        print("FAIL", u, str(e)[:70])
        return ""


def dec(h):
    k = int(h[:2], 16)
    return "".join(chr(int(h[i:i + 2], 16) ^ k) for i in range(2, len(h), 2))


for u in sys.argv[1:]:
    h = raw(u)
    print("==", u, len(h))
    print(" mailto", set(re.findall(r"mailto:([^\"'>?]+)", h)), [dec(x) for x in re.findall(r'data-cfemail="(\w+)"', h)][:3])
    print(" links", list(set(re.findall(r'href="([^"]*(?:aduan|complaint|feedback|contact|hubungi)[^"]*)"', h, re.I)))[:8])
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", h, flags=re.S)))
    for m in list(re.finditer(r"1-300|Tel[: .]|Telefon|03-\d|\+603", t))[:2]:
        print("  ..", t[max(0, m.start() - 150):m.end() + 200])
