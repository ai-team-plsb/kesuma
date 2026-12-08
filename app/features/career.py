"""Career Copilot: CV -> MASCO occupation -> sample vacancies -> skills gap -> JTM courses -> agency journey.

Local and deterministic (no external AI). CVs are processed in memory only: never written to disk, never logged.
Data: app/data/career/*.json (built by tools/career_build_data.py).
"""
import datetime as dt
import io
import json
import math
import os
import re
import time
from collections import Counter

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

router = APIRouter(prefix="/api/career")

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data", "career")
MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 40000

# ------------------------------------------------------------------ data

_cache = {}


def _load(name):
    if name not in _cache:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            _cache[name] = json.load(f)
    return _cache[name]


def _agencies():
    with open(os.path.join(os.path.dirname(DATA), "agencies.json"), encoding="utf-8") as f:
        return json.load(f)


def norm(s):
    """Lower-case and reduce to alphanumerics (+ '#') so phrases and CV text tokenise the same way."""
    s = s.lower().replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"[^a-z0-9+#]+", " ", s).strip()


_GENERIC = {"operator", "officer", "executive", "assistant", "supervisor", "manager", "worker", "technician", "clerk", "engineer",
            "helper", "labourer", "controller", "specialist", "consultant", "analyst", "inspector", "coordinator", "adviser",
            "administrator", "developer", "programmer", "agent", "representative", "pembantu", "pegawai", "pekerja", "penyelia", "kerani"}


def _clean_title(t):
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"(?i)\bgr(?:ade|ed)\.? ?[a-z]?\d+\b", " ", t)
    return t


def _variants(title):
    t = _clean_title(title)
    out = {norm(t)}
    parts = [p.strip() for p in t.split(",") if p.strip()]
    if len(parts) == 2:
        out.add(norm(parts[1] + " " + parts[0]))
        out.add(norm(parts[0] + " " + parts[1]))
    return {o for o in out if o and not (len(o.split()) == 1 and (o in _GENERIC or len(o) < 4))}


def _w(phrase, base=1.0):
    n = len(phrase.split())
    return base * (1.5 if n == 1 else 2.2 if n == 2 else 2.8)


class _Index:
    """Pre-computed lookups built once from the JSON data."""

    def __init__(self):
        sk = _load("skills.json")["skills"]
        self.skills = {s["id"]: s for s in sk}
        self.skill_phr = {}  # normalised synonym -> skill id
        for s in sk:
            for syn in s["synonyms"]:
                p = norm(syn)
                if p and len(p) >= 2:
                    self.skill_phr.setdefault(p, s["id"])
        m = _load("masco.json")
        self.occ = {o["code"]: o for o in m["occupations"]}
        self.family = {}
        for i, f in enumerate(m["families"]):
            for c in f:
                self.family.setdefault(c, i)
        n = len(self.occ)
        df = Counter(s for o in self.occ.values() for s in set(o["skills"]))
        self.idf = {s: math.log((n + 1) / (df.get(s, 0) + 0.5)) for s in self.skills}
        self.occ_phr = {}  # code -> {phrase: (weight, kind)}
        for code, o in self.occ.items():
            d = {}

            def add(text, base, kind):
                for v in _variants(text):
                    w = _w(v, base)
                    if v not in d or d[v][0] < w:
                        d[v] = (w, kind)
            for a in o["aliases"]:
                add(a, 1.0, "alias")
            add(o["title_en"], 1.0, "unit")
            add(o["title_ms"], 1.0, "unit")
            for t in o["titles_en"]:
                add(t, 0.9, "title")
            for t in o["titles_ms"]:
                add(t["title_ms"], 0.9, "title")
            self.occ_phr[code] = d
        t = _load("towns.json")
        self.towns = {x["name"]: x for x in t["towns"]}
        self.town_phr = {norm(n): n for n in self.towns}
        for a, n in t["aliases"].items():
            self.town_phr[norm(a)] = n
        self.states = t["states"]
        self.inst = {i["id"]: i for i in _load("institutes.json")["institutes"]}
        self.vac = _load("vacancies.json")["vacancies"]
        self.courses = _load("courses.json")["courses"]
        self.support = _load("support.json")


_idx = None


def idx():
    global _idx
    if _idx is None:
        _idx = _Index()
    return _idx


# ------------------------------------------------------------------ text extraction (in memory only)

def extract_text(data: bytes, filename: str) -> str:
    name = (filename or "").lower()
    if data[:4] == b"%PDF" or name.endswith(".pdf"):
        import pymupdf
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception:
            raise HTTPException(400, "PDF tidak dapat dibaca. Cuba muat naik fail lain atau tampal teks CV.")
        if doc.needs_pass:
            raise HTTPException(400, "PDF dilindungi kata laluan.")
        return "\n".join(p.get_text() for p in list(doc)[:8])
    if data[:2] == b"PK" or name.endswith(".docx"):
        import docx
        try:
            d = docx.Document(io.BytesIO(data))
        except Exception:
            raise HTTPException(400, "Fail DOCX tidak dapat dibaca.")
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                lines.append("  ".join(c.text for c in row.cells))
        return "\n".join(lines)
    if name.endswith(".doc"):
        raise HTTPException(400, "Format .doc lama tidak disokong. Simpan sebagai DOCX atau PDF.")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise HTTPException(400, "Format fail tidak disokong.")


# ------------------------------------------------------------------ parsing

MONTHS = {"jan": 1, "feb": 2, "mar": 3, "mac": 3, "apr": 4, "may": 5, "mei": 5, "jun": 6, "jul": 7, "aug": 8, "ogo": 8, "sep": 9,
          "oct": 10, "okt": 10, "nov": 11, "dec": 12, "dis": 12}
RANGE = re.compile(
    r"(?:(?P<m1>[a-z]{3,9})\.?\s+|(?P<n1>\d{1,2})[/.-])?(?P<y1>(?:19|20)\d\d)\s*(?:-|\s(?:to|hingga|sehingga|until|till)\s)\s*"
    r"(?:(?P<m2>[a-z]{3,9})\.?\s+|(?P<n2>\d{1,2})[/.-])?(?P<y2>(?:19|20)\d\d|present|kini|sekarang|current|now|masa kini)", re.I)
TITLE_WORDS = re.compile(r"(?i)\b(operator|technician|juruteknik|executive|eksekutif|clerk|kerani|driver|pemandu|supervisor|penyelia|pegawai|engineer|"
                         r"jurutera|assistant|pembantu|pekerja|inspector|inspektor|welder|jurukimpal|leader|ketua|promoter|cashier|juruwang|"
                         r"mekanik|mechanic|developer|programmer|guard|pengawal|tukang|cook|waiter|pelayan)\b")
RETRENCH = re.compile(r"(?i)retrench|diberhentikan|berhenti kerja kerana|dibuang kerja|layoff|lay-off|laid off|redundan|redundancy|penutupan kilang|"
                      r"kilang (?:ditutup|tutup)|syarikat (?:ditutup|tutup)|company clos|factory clos|ceased operation|vss\b|mss\b|"
                      r"skim pemisahan|penamatan perkhidmatan")


def _month_idx(m, n):
    if n:
        v = int(n)
        return v if 1 <= v <= 12 else None
    return MONTHS.get((m or "")[:3].lower())


def parse_cv(text: str, today: dt.date, town_override: str = ""):
    ix = idx()
    text = text.replace("\r", "\n")[:MAX_CHARS]
    t = text.replace("\u2013", "-").replace("\u2014", "-")
    low = t.lower()
    toks = norm(t).split()
    grams, first = Counter(), {}
    for n in range(1, 6):
        for i in range(len(toks) - n + 1):
            g = " ".join(toks[i:i + n])
            grams[g] += 1
            first.setdefault(g, i)

    # skills (town names masked: "Pasir Gudang" is not a warehouse skill)
    masked = norm(t)
    for phrase in sorted(ix.town_phr, key=len, reverse=True):
        if len(phrase) > 3:
            masked = re.sub(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", "xtown", masked)
    mt = masked.split()
    sgrams, sfirst = Counter(), {}
    for n in range(1, 6):
        for i in range(len(mt) - n + 1):
            g = " ".join(mt[i:i + n])
            sgrams[g] += 1
            sfirst.setdefault(g, i)
    skills = {}
    for p, sid in ix.skill_phr.items():
        c = sgrams.get(p, 0)
        if c:
            e = skills.setdefault(sid, {"count": 0, "first": sfirst[p], "terms": []})
            e["count"] += c
            e["first"] = min(e["first"], sfirst[p])
            e["terms"].append(p)

    # experience
    now_y = today.year + (today.month - 0.5) / 12
    spans, role_lines = [], []
    for m in RANGE.finditer(t):
        y1 = int(m.group("y1"))
        mo1 = _month_idx(m.group("m1"), m.group("n1"))
        a = y1 + ((mo1 or 6.5) - 0.5) / 12
        y2s = m.group("y2").lower()
        if y2s.isdigit():
            mo2 = _month_idx(m.group("m2"), m.group("n2"))
            b = int(y2s) + ((mo2 or 6.5) - 0.5) / 12
        else:
            b = now_y
        if 0 <= b - a <= 50 and y1 >= 1970 and b <= now_y + 0.1:
            spans.append((a, b))
            ls = t.rfind("\n", 0, m.start()) + 1
            line = t[ls:m.start()].strip(" |-,:\t") or ""
            if not line:  # title on the previous line
                pls = t.rfind("\n", 0, max(0, ls - 1)) + 1
                line = t[pls:ls].strip()
            if 3 <= len(line) <= 90 and TITLE_WORDS.search(line):
                role_lines.append(re.split(r"\s+[-|]\s+|,\s", re.sub(r"\s+", " ", line))[0].strip())
    spans.sort()
    merged = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    from_dates = sum(b - a for a, b in merged)
    explicit = 0
    for m in re.finditer(r"(?i)(\d{1,2})\+?\s*(?:years?|yrs?|tahun)\b", low):
        ctx = low[max(0, m.start() - 40): m.end() + 40]
        if re.search(r"experience|pengalaman|exp\b", ctx):
            explicit = max(explicit, int(m.group(1)))
    years = int(max(explicit, int(from_dates))) if (explicit or from_dates) else 0
    years = min(years, 45)

    # education (highest)
    edu_levels = [
        ("PhD / Doktor Falsafah", r"\bph\.?d\b|doktor falsafah|doctorate"),
        ("Sarjana (Master)", r"\bmaster'?s?\b|\bsarjana\b(?! muda)|\bm\.?sc\b|\bmba\b"),
        ("Ijazah Sarjana Muda", r"sarjana muda|bachelor|\bb\.?sc\b|\bb\.?eng\b|\bdegree\b|ijazah"),
        ("Diploma", r"\bdiploma\b|\bdkm\b|\bdlkm\b|\bdiploma kemahiran"),
        ("Sijil / SKM", r"sijil (?:kemahiran|teknologi|vokasional|tahap)|certificate in|\bskm\b|\bsvm\b|vokasional"),
        ("STPM / Matrikulasi", r"\bstpm\b|matrikulasi|foundation|asasi|\bstam\b"),
        ("SPM", r"\bspm\b|sijil pelajaran malaysia|\bo-level\b|\bigcse\b"),
        ("PT3 / PMR", r"\bpt3\b|\bpmr\b"),
    ]
    edu_found = [name for name, rx in edu_levels if re.search(rx, low)]
    education = edu_found[0] if edu_found else None

    # age
    age = None
    m = re.search(r"(?i)(?:umur|age)\s*[:\-]?\s*(\d{2})\b", t)
    if m and 16 <= int(m.group(1)) <= 75:
        age = int(m.group(1))
    else:
        m = re.search(r"(?i)(?:tarikh lahir|date of birth|dob|born|lahir)[^\n]{0,30}?((?:19|20)\d\d)", t)
        if m:
            age = today.year - int(m.group(1))
            if not (16 <= age <= 75):
                age = None

    # expected salary
    sal = None
    m = re.search(r"(?i)(?:expected salary|gaji (?:dijangka|diharap\w*|yang diharap\w*)|salary expectation)[^\n\d]{0,20}(?:rm|myr)?\s*([\d,]{4,6})", t)
    if m:
        sal = int(m.group(1).replace(",", ""))

    # location
    location = None
    if town_override and town_override in ix.towns:
        location = {"town": town_override, "state": ix.towns[town_override]["state"], "source": "pilihan pengguna"}
    else:
        head = " ".join(toks[:90])
        score = Counter()
        firstpos = {}
        for phrase, tn in ix.town_phr.items():
            c = grams.get(phrase, 0)
            if not c or len(phrase) < 3 and phrase not in ("jb", "kl", "bp", "pg"):
                continue
            score[tn] += c
            firstpos[tn] = min(firstpos.get(tn, 10**9), first[phrase])
            if re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", head):
                score[tn] += 4
        for m in re.finditer(r"(?i)(?:alamat|address|lokasi|location|domicile|tinggal di|resides in)[^\n]{0,120}", t):
            seg = norm(m.group(0))
            for phrase, tn in ix.town_phr.items():
                if len(phrase) >= 3 and re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", seg):
                    score[tn] += 5
        if score:
            best = max(score, key=lambda k: (score[k], -firstpos.get(k, 0)))
            location = {"town": best, "state": ix.towns[best]["state"], "source": "dikesan dalam CV"}
        else:
            for st, aliases in ix.states.items():
                if any(re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", low) for a in aliases):
                    town = next(n for n, v in ix.towns.items() if v["state"] == st)
                    location = {"town": town, "state": st, "source": f"negeri dikesan ({st}); bandar anggaran"}
                    break

    return {
        "text_len": len(text), "grams": grams, "first": first, "skills": skills, "years": years,
        "education": education, "education_all": edu_found, "age": age, "expected_salary": sal, "location": location,
        "role_lines": list(dict.fromkeys(role_lines))[:5], "retrenched": bool(RETRENCH.search(t)),
        "token_count": len(toks),
    }


# ------------------------------------------------------------------ MASCO inference

def infer_masco(p):
    ix = idx()
    grams, first = p["grams"], p["first"]
    cv_skills = set(p["skills"])
    scored = []
    for code, o in ix.occ.items():
        best, hits = 0.0, []
        for phrase, (w, kind) in ix.occ_phr[code].items():
            c = grams.get(phrase, 0)
            if c:
                pos = first[phrase]
                hits.append((w + (0.4 if pos < 120 else 0), phrase, kind, c))
        hits.sort(reverse=True)
        title_score = 0.0
        if hits:
            title_score = hits[0][0] + 0.25 * min(len(hits) - 1, 3) + 0.15 * min(hits[0][3] - 1, 3)
        inter = [s for s in o["skills"] if s in cv_skills]
        total = sum(ix.idf[s] for s in o["skills"]) or 1.0
        got = sum(ix.idf[s] for s in inter)
        skill_score = 3.0 * (got / total) * min(1.0, len(inter) / 3.0)
        scored.append((title_score + skill_score, code, hits, inter, title_score, skill_score))
    scored.sort(key=lambda x: (-x[0], x[1]))
    top = scored[:3]
    if not top or top[0][0] < 0.6:
        return None
    exps = [math.exp(s[0] / 1.3) for s in scored[:12]]
    den = sum(exps)
    out = []
    for k, (s, code, hits, inter, ts, ss) in enumerate(top):
        o = ix.occ[code]
        conf = exps[k] / den
        matched_title = None
        for w, phrase, kind, c in hits:
            if kind == "title":
                matched_title = phrase
                break
        example = [f"{t['code']} {t['title_ms']}" for t in o["titles_ms"][:3]]
        out.append({
            "code": code, "title_ms": o["title_ms"], "title_en": o["title_en"], "score": round(s, 2),
            "confidence": round(min(0.97, max(0.2, conf * (0.55 + min(s, 6) / 8))), 2),
            "evidence_titles": [h[1] for h in hits[:3]], "evidence_skills": [ix.skills[x]["label_ms"] for x in inter[:6]],
            "matched_title": matched_title, "example_titles": example, "source": o["source"],
        })
    c0 = out[0]["confidence"]
    out[0]["level"] = "Tinggi" if c0 >= 0.6 else "Sederhana" if c0 >= 0.4 else "Rendah"
    return out


# ------------------------------------------------------------------ geography, vacancies, gap

def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def occ_fit(code, target):
    ix = idx()
    if code == target:
        return 1.0
    if code[:3] == target[:3]:
        return 0.8
    if ix.family.get(code) is not None and ix.family.get(code) == ix.family.get(target):
        return 0.65
    if code[:2] == target[:2]:
        return 0.4
    if code[0] == target[0]:
        return 0.15
    return 0.0


def loc_fit(d, same_state):
    if d is None:
        return 0.3
    if d <= 30:
        return 1.0
    if d <= 80:
        return 0.8
    if same_state:
        return 0.6
    if d <= 250:
        return 0.35
    if d <= 600:
        return 0.15
    return 0.05


def score_vacancies(p, masco, today):
    ix = idx()
    cv = set(p["skills"])
    target = masco[0]["code"]
    town = ix.towns.get(p["location"]["town"]) if p["location"] else None
    mids = sorted((v["salary_min"] + v["salary_max"]) / 2 for v in ix.vac if occ_fit(v["masco"], target) >= 0.65)
    ref = mids[len(mids) // 2] if mids else 2500
    res = []
    for v in ix.vac:
        req, nice = v["required"], v["nice"]
        have_r = [s for s in req if s in cv]
        have_n = [s for s in nice if s in cv]
        den = 2 * len(req) + len(nice)
        skill = (2 * len(have_r) + len(have_n)) / den if den else 0
        occ = occ_fit(v["masco"], target)
        vt = ix.towns[v["town"]]
        d = km(town, vt) if town else None
        loc = loc_fit(d, bool(p["location"]) and p["location"]["state"] == v["state"])
        mid = (v["salary_min"] + v["salary_max"]) / 2
        if p["expected_salary"]:
            sal = min(1.0, v["salary_max"] / p["expected_salary"])
        else:
            sal = max(0.2, min(1.0, 0.5 + (mid - ref) / ref))
        if occ == 0 and not have_r:
            continue
        score = 0.45 * skill + 0.20 * occ + 0.15 * loc + 0.20 * sal
        posted = today - dt.timedelta(days=v["days_ago"])
        res.append({
            "id": v["id"], "title": v["title"], "employer": v["employer"], "town": v["town"], "state": v["state"],
            "salary_min": v["salary_min"], "salary_max": v["salary_max"], "masco": v["masco"],
            "masco_title": ix.occ[v["masco"]]["title_ms"], "posted": posted.isoformat(), "type": v["type"],
            "distance_km": round(d) if d is not None else None,
            "match": round(100 * score), "match_parts": {"kemahiran": round(100 * skill), "pekerjaan": round(100 * occ), "lokasi": round(100 * loc), "gaji": round(100 * sal)},
            "have": [ix.skills[s]["label_ms"] for s in have_r + have_n],
            "missing_required": [s for s in req if s not in cv], "missing_nice": [s for s in nice if s not in cv],
            "synthetic": True,
        })
    res.sort(key=lambda r: (-r["match"], r["distance_km"] if r["distance_km"] is not None else 9999, r["id"]))
    return res


def skill_gap(jobs):
    ix = idx()
    w, who = Counter(), {}
    for j in jobs:
        for s in j["missing_required"]:
            w[s] += 2
            who.setdefault(s, []).append(j["id"])
        for s in j["missing_nice"]:
            w[s] += 1
            who.setdefault(s, []).append(j["id"])
    gap = []
    for s, wt in sorted(w.items(), key=lambda kv: (-kv[1], ix.skills[kv[0]]["label_ms"])):
        req_n = sum(1 for j in jobs if s in j["missing_required"])
        gap.append({"id": s, "label_ms": ix.skills[s]["label_ms"], "label_en": ix.skills[s]["label_en"], "weight": wt,
                    "jobs": who[s], "required_in": req_n, "category": ix.skills[s]["category"]})
    return gap


# ------------------------------------------------------------------ courses

def first_weekday(year, month, weekday):
    d = dt.date(year, month, 1)
    return d + dt.timedelta(days=(weekday - d.weekday()) % 7)


def next_intake(today):
    """JTM full-time intakes are January and July (jtm.gov.my). The exact day is synthetic: first Monday of that month."""
    y, m = today.year, today.month
    for _ in range(14):
        if m in (1, 7):
            d = first_weekday(y, m, 0)
            if d > today:
                return d
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return today


def next_short_course(today):
    y, m = (today.year, today.month + 1) if today.month < 12 else (today.year + 1, 1)
    return first_weekday(y, m, 5)


MS_MONTHS = ["", "Januari", "Februari", "Mac", "April", "Mei", "Jun", "Julai", "Ogos", "September", "Oktober", "November", "Disember"]


def ms_date(d):
    return f"{d.day} {MS_MONTHS[d.month]} {d.year}"


def months_away(today, d):
    return (d.year - today.year) * 12 + d.month - today.month


def fee_text(c):
    reg = c["fee_register"] if c["fee_register"] not in (None, "-") else None
    if c["level"] == "Sijil":
        s = "Yuran pengajian percuma"
    else:
        s = "Yuran pengajian Diploma RM3,000 setahun (pinjaman PTPK boleh dipohon bagi yang layak)"
    if reg:
        s += f"; yuran pendaftaran {reg}"
    return s


def recommend_courses(gap, p, today, limit=4):
    ix = idx()
    if not gap:
        return [], []
    town = ix.towns.get(p["location"]["town"]) if p["location"] else None
    gap_ids = [g["id"] for g in gap[:4]]
    gap_w = {g["id"]: g["weight"] for g in gap[:4]}
    best_by_inst = {}
    for c in ix.courses:
        cov = [s for s in c["skills"] if s in gap_w]
        if not cov:
            continue
        i = ix.inst[c["institute"]]
        d = km(town, i) if town else None
        key = c["institute"]
        val = (sum(gap_w[s] for s in cov), -(c["level"] == "Diploma"))
        if key not in best_by_inst or val > best_by_inst[key][0]:
            best_by_inst[key] = (val, c, cov, d)
    intake = next_intake(today)
    age = p["age"]
    cards, excluded = [], []
    for _, c, cov, d in best_by_inst.values():
        i = ix.inst[c["institute"]]
        amin, amax = c["age_min"] or 17, c["age_max"] or 35
        eligible = age is None or amin <= age <= amax
        card = {
            "id": c["id"], "code": c["code"], "name": c["name"], "level": c["level"], "mode": c["mode"],
            "duration": c["duration"], "fee": fee_text(c),
            "institute": {"id": i["id"], "name": i["name"], "town": i["town"], "state": i["state"], "url": i["url"], "tel": i["tel"]},
            "distance_km": round(d) if d is not None else None,
            "covers": [ix.skills[s]["label_ms"] for s in cov], "covers_ids": cov,
            "blurb": (c["description"] or "")[:260].rsplit(" ", 1)[0] + ("..." if c["description"] and len(c["description"]) > 260 else "") if c["description"] else None,
            "age_rule": f"Umur {amin} hingga {amax} tahun, warganegara Malaysia",
            "eligible": eligible, "source": c["source"], "detail_verified": c["detail_verified"],
            "intake": {"date": intake.isoformat(), "label": ms_date(intake), "in_months": months_away(today, intake), "synthetic": True,
                       "note": "JTM mengambil pelajar sepenuh masa pada Januari dan Julai; tarikh tepat ialah data sintetik untuk demo."},
            "apply_url": "https://mohon.tvet.gov.my/main/perdana",
        }
        (cards if eligible else excluded).append(card)
    cards.sort(key=lambda c: (c["distance_km"] if c["distance_km"] is not None else 9999, -len(c["covers_ids"]), c["id"]))
    excluded.sort(key=lambda c: (c["distance_km"] if c["distance_km"] is not None else 9999, c["id"]))
    return cards[:limit], excluded[:2]


def short_course_option(p, today):
    """For people outside the full-time age range, or when no course matches: JTM short (modular, weekend) courses."""
    ix = idx()
    town = ix.towns.get(p["location"]["town"]) if p["location"] else None
    cands = [i for i in ix.inst.values() if i["short"].startswith("ADTEC")]
    cands.sort(key=lambda i: km(town, i) if town else 0)
    i = cands[0]
    d = next_short_course(today)
    return {"institute": {"id": i["id"], "name": i["name"], "town": i["town"], "state": i["state"], "url": i["url"], "tel": i["tel"]},
            "distance_km": round(km(town, i)) if town else None,
            "start": {"date": d.isoformat(), "label": ms_date(d), "synthetic": True},
            "text": ix.support["tvet"]["short_course_ms"], "portal": ix.support["tvet"]["short_course_url"],
            "note": "Kursus jangka pendek tidak mempunyai had umur 17 hingga 35. Semak senarai semasa di portal JTM; tarikh di sini sintetik untuk demo."}


# ------------------------------------------------------------------ journey

def build_journey(p, masco, jobs, courses, short, today):
    ag = _agencies()
    sup = idx().support
    j = []
    if jobs:
        j.append({"agency": "myfuturejobs", "name": "MyFutureJobs", "icon": "job", "title": "Cari kerja",
                  "text": f"{len(jobs)} jawatan contoh sepadan ({jobs[0]['match']}% tertinggi). Daftar dan mohon jawatan sebenar di MyFutureJobs.",
                  "url": ag["myfuturejobs"]["url"], "cta": "Buka MyFutureJobs"})
    c = courses[0] if courses else None
    if c:
        j.append({"agency": "jtm", "name": "JTM", "icon": "course", "title": "Naik taraf kemahiran",
                  "text": f"{c['name']} di {c['institute']['name']}, {c['institute']['town']} (~{c['distance_km']} km). Ambilan seterusnya {c['intake']['label']}.",
                  "url": c["apply_url"], "cta": "Mohon di UP_TVET"})
    elif short:
        j.append({"agency": "jtm", "name": "JTM", "icon": "course", "title": "Naik taraf kemahiran",
                  "text": f"Kursus jangka pendek di {short['institute']['name']}, {short['institute']['town']}. {short['text']}",
                  "url": short["portal"], "cta": "Lihat kursus jangka pendek"})
    pt = sup["ptpk"]
    diploma = bool(c and c["level"] == "Diploma")
    j.append({"agency": "ptpk", "name": "PTPK", "icon": "finance", "title": "Biaya latihan",
              "text": (pt["jtm_note_ms"] + " " if diploma else "Kursus Sijil JTM percuma; PTPK relevan jika anda memilih Diploma atau latihan swasta. ") + pt["employee_ms"],
              "url": pt["url"], "cta": "Laman PTPK"})
    sp = sup["sip"]
    if p["retrenched"]:
        txt = "CV anda menyebut pemberhentian kerja. Jika anda mencarum SIP, anda mungkin layak: Elaun Mencari Pekerjaan 3 hingga 6 bulan, Elaun Latihan RM10 hingga RM20 sehari dan Yuran Latihan sehingga RM4,000."
    else:
        txt = "Jika anda hilang kerja, SIP memberi Elaun Mencari Pekerjaan (3 hingga 6 bulan), Elaun Latihan RM10 hingga RM20 sehari dan Yuran Latihan sehingga RM4,000."
    j.append({"agency": "perkeso", "name": "PERKESO (SIP)", "icon": "support", "title": "Sokongan semasa latihan",
              "text": txt, "url": sp["url"], "cta": "Laman PERKESO"})
    return j


# ------------------------------------------------------------------ main analysis

def analyse(text: str, town: str = "", today: dt.date = None):
    t0 = time.perf_counter()
    today = today or dt.date.today()
    ix = idx()
    if len(text.strip()) < 40:
        raise HTTPException(400, "Teks CV terlalu pendek atau tidak dapat dibaca. Jika PDF anda ialah imej imbasan, tampal teks CV.")
    p = parse_cv(text, today, town)
    masco = infer_masco(p)
    base = {"ok": True, "today": today.isoformat()}
    skills_out = sorted(({"id": s, "label_ms": ix.skills[s]["label_ms"], "label_en": ix.skills[s]["label_en"], "category": ix.skills[s]["category"],
                          "mentions": e["count"]} for s, e in p["skills"].items()), key=lambda x: (-x["mentions"], x["label_ms"]))
    titles = list(p["role_lines"])
    if masco:
        for h in masco[0]["evidence_titles"]:
            if h not in [norm(x) for x in titles]:
                titles.append(h)
    parsed = {"chars": p["text_len"], "titles": titles[:5], "skills": skills_out, "years": p["years"], "education": p["education"],
              "education_all": p["education_all"], "age": p["age"], "location": p["location"], "retrenched": p["retrenched"],
              "expected_salary": p["expected_salary"]}
    base["parsed"] = parsed
    if not masco:
        base.update({"masco": None, "jobs": [], "gap": [], "courses": [], "journey": [], "short_course": None,
                     "message": "Kami tidak dapat mengenal pasti jawatan atau kemahiran dalam teks ini. Tambah tajuk jawatan dan senarai kemahiran."})
        base["elapsed_ms"] = round((time.perf_counter() - t0) * 1000)
        return base
    if not p["location"]:
        base.setdefault("notes", []).append("Lokasi tidak dikesan dalam CV. Jarak dikira dari Kuala Lumpur; pilih bandar anda untuk keputusan lebih tepat.")
        p["location"] = {"town": "Kuala Lumpur", "state": "W.P. Kuala Lumpur", "source": "lalai (tidak dikesan)"}
        parsed["location"] = p["location"]
    ranked = score_vacancies(p, masco, today)
    jobs = ranked[:3]
    gap = skill_gap(jobs)
    courses, excluded = recommend_courses(gap, p, today)
    short = short_course_option(p, today) if (excluded and not courses) or not courses or (p["age"] and p["age"] > 35) else None
    notes = base.get("notes", [])
    if p["age"] and p["age"] > 35:
        notes.append(f"Umur {p['age']} tahun: kursus sepenuh masa JTM yang disemak menghadkan umur 17 hingga 35 tahun. Pilihan kursus jangka pendek ditunjukkan.")
    if gap and not courses:
        notes.append("Tiada kursus sepenuh masa JTM dalam data prototaip ini yang menutup jurang tersebut. Semak katalog UP_TVET dan kursus jangka pendek.")
    base.update({
        "masco": {"best": masco[0], "alternatives": masco[1:]},
        "jobs": jobs, "more_jobs": ranked[3:6], "gap": gap[:6], "courses": courses, "ineligible_courses": excluded, "short_course": short,
        "journey": build_journey(p, masco, jobs, courses, short, today), "notes": notes,
        "sources": {"masco": ix_sources(), "jobs": "Data contoh (sintetik), bukan iklan sebenar MyFutureJobs", "real_job_search": "https://www.myfuturejobs.gov.my/"},
    })
    base["elapsed_ms"] = round((time.perf_counter() - t0) * 1000)
    return base


def ix_sources():
    return _load("masco.json")["sources"]


# ------------------------------------------------------------------ routes

@router.post("/analyse")
async def analyse_cv(file: UploadFile = File(None), text: str = Form(""), town: str = Form("")):
    data = None
    name = ""
    if file is not None and file.filename:
        data = await file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "Fail terlalu besar (had 5 MB).")
        name = file.filename
    if data:
        content = extract_text(data, name)
    elif text and text.strip():
        content = text
    else:
        raise HTTPException(400, "Muat naik CV (PDF, DOCX, TXT) atau tampal teks CV.")
    if town and town not in idx().towns:
        town = ""
    return analyse(content, town)


@router.get("/sample-cv")
def sample_cv(format: str = "pdf"):
    """Built-in fictional sample CV (retrenched production operator, Batu Pahat)."""
    if format == "text":
        with open(os.path.join(DATA, "sample-cv.txt"), encoding="utf-8") as f:
            return {"filename": "CV_Aizat_Roslan.pdf", "text": f.read()}
    return FileResponse(os.path.join(DATA, "sample-cv.pdf"), media_type="application/pdf", filename="CV_Aizat_Roslan.pdf")


SAMPLE_KEYS = {"operator": "sample-cv.txt", "pemandu": "sample-pemandu.txt", "kerani": "sample-kerani.txt"}


@router.get("/sample-text/{key}")
def sample_text(key: str):
    if key not in SAMPLE_KEYS:
        raise HTTPException(404, "Contoh tidak wujud.")
    with open(os.path.join(DATA, SAMPLE_KEYS[key]), encoding="utf-8") as f:
        return {"key": key, "text": f.read()}


@router.get("/skills")
def skill_labels():
    return {s: v["label_ms"] for s, v in idx().skills.items()}


@router.get("/meta")
def meta():
    ix = idx()
    sup = ix.support
    ag = _agencies()
    return {
        "towns": sorted(ix.towns), "vacancy_count": len(ix.vac), "course_count": len(ix.courses), "institute_count": len(ix.inst),
        "occupation_count": len(ix.occ), "skill_count": len(ix.skills),
        "agencies": {k: {"name": ag[k]["short"], "url": ag[k]["url"]} for k in ("myfuturejobs", "jtm", "ptpk", "perkeso", "hrdcorp", "jpk")},
        "sources": {
            "masco": ["https://www.dosm.gov.my/uploads/content-downloads/file_20220920110308.pdf", "https://emasco.mohr.gov.my/"],
            "jtm_institutes": "https://www.jtm.gov.my/2015v3/hubungi-kami/adtec",
            "jtm_courses": "https://mohon.tvet.gov.my/awam-kursus/katalog",
            "jtm_intake": "https://www.jtm.gov.my/2015v3/program-sepenuh-masa",
            "ptpk": sup["ptpk"]["sources"], "sip": sup["sip"]["sources"], "hrdcorp": sup["hrdcorp"]["sources"],
        },
        "support": {"ptpk": sup["ptpk"], "sip": sup["sip"], "hrdcorp": sup["hrdcorp"], "tvet": sup["tvet"]},
    }

