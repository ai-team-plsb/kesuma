"""Build app/data/career/masco.json from the official MASCO 2020 PDF (English titles, DOSM/KESUMA copy)
and the e-MASCO portal pages (Bahasa Melayu titles). One polite request per unit group, 0.8 s apart.

    .venv\\Scripts\\python tools\\career_build_masco.py
"""
import json, os, re, sys, time
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "career")
CACHE = os.path.join(RAW, "emasco")
os.makedirs(CACHE, exist_ok=True)

UNITS = """1120 1211 1212 1213 1219 1221 1222 1321 1323 1324 1330 1349 1411 1420 1439
2141 2142 2143 2144 2145 2146 2149 2151 2152 2153 2161 2263 2411 2412 2423 2431 2432 2433 2511 2512 2513 2514 2521 2522 2523 2529 2310 2341 2351
3111 3112 3113 3114 3115 3116 3117 3118 3119 3121 3122 3123 3131 3134 3139 3151 3152 3211 3256 3311 3321 3322 3323 3324 3331 3333 3341 3343 3351 3511 3512 3513 3514 3521 3257
4110 4120 4131 4132 4211 4221 4222 4226 4311 4312 4313 4321 4322 4323 4411 4412 4415 4419
5111 5120 5131 5132 5141 5151 5153 5211 5221 5222 5223 5230 5242 5244 5311 5321 5411 5412 5413 5414
7111 7112 7115 7119 7121 7125 7126 7127 7131 7132 7211 7212 7213 7214 7221 7222 7223 7231 7232 7233 7311 7411 7412 7413 7421 7422 7511 7512 7522 7531 7543 7549 7114 7123
8111 8121 8122 8131 8141 8142 8143 8151 8152 8153 8160 8171 8172 8181 8182 8183 8189 8211 8212 8219 8311 8321 8322 8331 8332 8341 8342 8343 8344 8350
9111 9112 9121 9211 9311 9312 9313 9321 9329 9331 9333 9334 9411 9611 9621 9622 9623 9629""".split()
UNITS = sorted(set(UNITS))


def page_text(html):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
    t = re.sub(r"<[^>]+>", "|", t)
    t = re.sub(r"\s+", " ", t)
    return re.sub(r"(\| ?)+", "| ", t)


def fetch(code):
    fn = os.path.join(CACHE, code + ".txt")
    if os.path.exists(fn):
        return open(fn, encoding="utf-8").read()
    r = requests.get(f"https://emasco.mohr.gov.my/masco/{code}", timeout=40, headers={"User-Agent": "Mozilla/5.0"})
    if r.status_code != 200:
        return ""
    t = page_text(r.text)
    open(fn, "w", encoding="utf-8").write(t)
    time.sleep(0.8)
    return t


def pdf_titles():
    """code6 -> English title, unit4 -> English title, from the systematic index (PDF pages 314-445)."""
    import pymupdf
    d = pymupdf.open(os.path.join(RAW, "masco.pdf"))
    t6, t4 = {}, {}
    for i in range(314, 446):
        L = [x.strip() for x in d[i].get_text().split("\n") if x.strip()]
        k = 0
        while k < len(L):
            m = re.fullmatch(r"(\d{4})-(\d{2})", L[k])
            if m and k + 2 < len(L):
                # layout: MASCO2020 code, MASCO2013 code or "New", title (possibly "code title" on one line)
                key = L[k]
                m2 = re.match(r"^(\d{4}-\d{2}|New)\s+(.+)$", L[k + 1])
                if m2:
                    title = m2.group(2); k += 2
                else:
                    title = L[k + 2]; k += 3
                t6.setdefault(key, title)
                continue
            m = re.fullmatch(r"(\d{4})", L[k])
            if m and k + 1 < len(L) and L[k + 1].isupper():
                t4.setdefault(m.group(1), L[k + 1].title())
            k += 1
    return t6, t4


def main():
    t6, t4 = pdf_titles()
    raw = open(os.path.join(RAW, "masco.txt"), encoding="utf-8").read()
    t4b = {m.group(1): m.group(2).title() for m in re.finditer(r"^(\d{4})\s*\n([A-Z][A-Z ,/&()-]+)$", raw, re.M)}
    print("pdf titles", len(t6), len(t4))
    out = []
    for u in UNITS:
        t = fetch(u)
        if not t or "Kod MASCO|" not in t:
            print("skip", u)
            continue
        m = re.search(r"Kod MASCO\| %s\| Bandingkan \| ([^|]+?) \|" % u, t)
        ms = m.group(1).strip() if m else None
        sec = t.split("Kumpulan Unit Kecil", 1)
        items = []
        if len(sec) > 1:
            seg = sec[1].split("| MASCO|")[0]
            for c, name in re.findall(r"(\d{4}-\d{2})\|\s*([^|]+?)\s*(?=\||$)", seg):
                items.append({"code": c, "title_ms": name})
        en = t4.get(u) or t4b.get(u)
        en_titles = sorted({v for k, v in t6.items() if k.startswith(u + "-")})[:60]
        out.append({"code": u, "title_ms": ms, "title_en": en, "titles": items[:40], "titles_en": en_titles})
    json.dump({
        "_note": "MASCO 2020 unit groups (4-digit) with minor-unit-group (6-digit) titles. title_en: official MASCO 2020 publication "
                 "(Ministry of Human Resources, 2020). title_ms: e-MASCO portal. Skill keywords are NOT here: see skills.json (own mapping).",
        "sources": ["https://www.dosm.gov.my/uploads/content-downloads/file_20220920110308.pdf", "https://emasco.mohr.gov.my/masco/<code>"],
        "occupations": out}, open(os.path.join(ROOT, "app", "data", "career", "masco_raw.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("units", len(out), "titles", sum(len(o["titles"]) for o in out))
    print("missing en", [o["code"] for o in out if not o["title_en"]][:40])


main()

