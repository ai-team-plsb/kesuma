"""Aduan Pintar: local rule-based analysis of a complaint, SISPAA form pre-fill, submit and simulated status.

No external AI. Language detection, keyword rules, entity extraction and templates only.
Endpoints: POST /api/complaints/analyse, POST /api/complaints/submit, GET /api/complaints/status/{ref},
GET /api/complaints/sispaa, GET /api/complaints/agency/{id}.
"""
import json
import os
import re
import threading
import unicodedata
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.features import complaints_rules as R

router = APIRouter(prefix="/api/complaints")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "app", "data")
RUNTIME = os.path.join(ROOT, "data", "runtime")
JSONL = os.path.join(RUNTIME, "complaints.jsonl")
LOCK = threading.Lock()
LANGS = {"ms", "en", "zh", "ta", "bn", "ne", "my"}

# ---- compiled rules ---------------------------------------------------------------------------------------
_PAT = {k: [(re.compile(p, re.I | re.S), w) for p, w in c["patterns"]] for k, c in R.CATS.items()}
_THREAT, _FORCED, _PASSPORT = (re.compile(x, re.I) for x in (R.THREAT, R.FORCED, R.PASSPORT))
_INJURY, _SAFETY = re.compile(R.INJURY, re.I), re.compile(R.SAFETY, re.I)
_SECTORS = [(re.compile(p, re.I), s) for p, s in R.SECTORS]
_PLACES = sorted(R.PLACES.items(), key=lambda kv: -len(kv[0]))
_PLACE_RE = [(re.compile(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])"), v, k) for k, v in _PLACES]

_NUMW = {"satu": 1, "se": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "lapan": 8, "sembilan": 9, "sepuluh": 10, "sebelas": 11,
         "one": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
         "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_UNITS = [
    ("year", 365, r"tahun|years?|yrs?|年|ஆண்டு(?:கள்)?|বছর|वर्ष|बर्ष|နှစ်"),
    ("month", 30, r"bulan|months?|个月|個月|月|மாத(?:ம்|ங்கள்|மாக)?|মাস|महिना|महिनै|लै|လ(?!စာ)"),
    ("week", 7, r"minggu|weeks?|周|週|星期|வாரம்|সপ্তাহ|हप्ता|ပတ်"),
    ("day", 1, r"hari|days?|天|日|நாள்|দিন|दिन|ရက်"),
]
_UNIT_LABEL = {"year": "tahun", "month": "bulan", "week": "minggu", "day": "hari"}
_NUM = r"(\d+(?:[.,]\d+)?|satu|dua|tiga|empat|lima|enam|tujuh|lapan|sembilan|sepuluh|sebelas|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|an?|[一二两三四五六七八九十]{1,3})"
_DUR_RE = [(u, d, re.compile(rf"(?<![A-Za-z\d.]){_NUM}\s*(?:个|個)?\s*(?:{pat})(?![a-z])(\s*(?:yang )?(?:lepas|lalu|ago|前|முன்|আগে|अघि|ကြာပြီ))?", re.I))
           for u, d, pat in _UNITS]
_SE_RE = [(u, d, re.compile(rf"\bse({'|'.join(p for p in [pat.split('|')[0]])})\b", re.I)) for u, d, pat in _UNITS]
_MONTHS = {"jan": 1, "feb": 2, "mac": 3, "mar": 3, "apr": 4, "mei": 5, "may": 5, "jun": 6, "jul": 7, "ogo": 8, "aug": 8, "sep": 9, "okt": 10, "oct": 10, "nov": 11, "dis": 12, "dec": 12}


# ---- helpers ---------------------------------------------------------------------------------------------
def _norm(text):
    out = []
    for ch in text:
        if ch.isdigit() and not ch.isascii():
            d = unicodedata.digit(ch, None)
            out.append(str(d) if d is not None else ch)
        else:
            out.append(ch)
    return re.sub(r"[ \t]+", " ", "".join(out)).strip()


def _num(tok):
    tok = tok.lower()
    if tok in _NUMW:
        return _NUMW[tok]
    if re.fullmatch(r"[一二两三四五六七八九十]{1,3}", tok):  # up to 99
        if "十" in tok:
            a, _, b = tok.partition("十")
            return (_NUMW[a] if a else 1) * 10 + (_NUMW[b] if b else 0)
        return _NUMW[tok[0]]
    try:
        return float(tok.replace(",", "."))
    except ValueError:
        return None


def detect_lang(t):
    if re.search(r"[\u0980-\u09FF]", t): return "bn"
    if re.search(r"[\u0B80-\u0BFF]", t): return "ta"
    if re.search(r"[\u1000-\u109F]", t): return "my"
    if re.search(r"[\u0900-\u097F]", t): return "ne"
    if re.search(r"[\u3400-\u9FFF]", t): return "zh"
    w = re.findall(r"[a-z']+", t.lower())
    ms = {"saya", "aku", "tak", "tidak", "gaji", "majikan", "kerja", "bulan", "dah", "sudah", "belum", "ada", "nak", "apa", "macam", "boleh", "dan", "yang",
          "untuk", "dengan", "ini", "itu", "kami", "kena", "cuti", "hari", "bayar", "pekerja", "tolong", "bila", "dibayar", "masuk", "jawab", "tiada", "minggu",
          "kerana", "di", "ke", "dari", "syarikat", "kilang", "buang", "dibuang", "pasport", "ditahan", "xde", "takde", "lebih", "masa", "sebulan", "semalam"}
    en = {"my", "the", "is", "are", "not", "salary", "employer", "work", "months", "have", "has", "what", "how", "can", "and", "for", "with", "this", "that", "we",
          "leave", "day", "pay", "worker", "please", "when", "why", "boss", "holding", "paid", "wages", "passport", "company", "i", "me", "was", "been", "won't", "month",
          "weeks", "week", "fired", "injured", "accident", "hours", "unpaid"}
    a = sum(1 for x in w if x in ms)
    b = sum(1 for x in w if x in en)
    return "en" if b > a else "ms"


def _agencies():
    with open(os.path.join(DATA, "agencies.json"), encoding="utf-8") as f:
        return json.load(f)


def _today(s):
    if s:
        try:
            return date.fromisoformat(str(s)[:10])
        except ValueError:
            pass
    return date.today()


def _durations(t):
    """All (unit, count, days, span) found; skips 'N bulan lepas' (that is a date, not a duration)."""
    found = []
    for u, d, rx in _DUR_RE:
        for m in rx.finditer(t):
            if m.group(2):
                continue
            n = _num(m.group(1))
            if n is None or n <= 0 or n > 400:
                continue
            n = int(n) if float(n).is_integer() else n
            found.append((u, n, n * d, m.start()))
    for u, d, rx in _SE_RE:
        if u == "day":  # "sehari" is usually "per day" (12 jam sehari), not a duration
            continue
        for m in rx.finditer(t):
            if re.search(r"rm\s*[\d,.]+\s*$", t[max(0, m.start() - 14):m.start()], re.I):  # "RM1200 sebulan" is a rate, not a duration
                continue
            found.append((u, 1, d, m.start()))
    return found


def _ago_dates(t, today):
    out = []
    for u, d, rx in _DUR_RE:
        for m in rx.finditer(t):
            if m.group(2):
                n = _num(m.group(1))
                if n:
                    out.append(today - timedelta(days=int(n * d)))
    return out


def _dates(t, today):
    found = []
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t):
        found.append((int(m[1]), int(m[2]), int(m[3])))
    for m in re.finditer(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b", t):
        y = int(m[3]); y = y + 2000 if y < 100 else y
        found.append((y, int(m[2]), int(m[1])))
    for m in re.finditer(r"\b(\d{1,2})\s+(jan\w*|feb\w*|mac|mar\w*|apr\w*|mei|may|jun\w*|jul\w*|ogo\w*|aug\w*|sep\w*|okt\w*|oct\w*|nov\w*|dis\w*|dec\w*)\.?(?:\s+(\d{4}))?", t, re.I):
        mo = _MONTHS.get(m[2][:3].lower())
        if mo:
            y = int(m[3]) if m[3] else today.year
            if not m[3] and date(today.year, mo, min(int(m[1]), 28)) > today:
                y -= 1
            found.append((y, mo, int(m[1])))
    res = []
    for y, mo, d in found:
        try:
            dt = date(y, mo, d)
        except ValueError:
            continue
        res.append(dt)
    low = t.lower()
    if re.search(r"semalam|yesterday|昨天", low): res.append(today - timedelta(days=1))
    if re.search(r"kelmarin|day before yesterday|前天", low): res.append(today - timedelta(days=2))
    if re.search(r"hari ini|today|tadi|今天", low): res.append(today)
    if re.search(r"minggu lepas|minggu lalu|last week|seminggu (?:yang )?(?:lalu|lepas)|上周", low): res.append(today - timedelta(days=7))
    if re.search(r"bulan lepas|bulan lalu|last month|sebulan (?:yang )?(?:lalu|lepas)|上个月", low): res.append(today - timedelta(days=30))
    res += _ago_dates(t, today)
    seen, out = set(), []
    for d in res:
        if d not in seen:
            seen.add(d); out.append(d)
    return out


def _amounts(t):
    vals = []
    for m in re.finditer(r"\brm\s*([\d]{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)\s*(k|ribu|juta)?\b", t, re.I):
        vals.append((_money(m[1], m[2]), m.start()))
    for m in re.finditer(r"([\d]{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)\s*(k|ribu)?\s*(?:ringgit|myr|令吉|ரிங்கிட்|রিঙ্গিত|रिङ्गिट)", t, re.I):
        vals.append((_money(m[1], m[2]), m.start()))
    return vals


def _money(num, mult):
    v = float(num.replace(",", ""))
    if mult:
        v *= 1000 if mult.lower() in ("k", "ribu") else 1_000_000
    return v


_STOP = {"di", "dengan", "untuk", "kerja", "syarikat", "majikan", "at", "for", "with", "the", "my", "company", "working", "works", "saya", "kami", "dan", "and",
         "oleh", "kepada", "ke", "dari", "from", "to", "by", "of", "ialah", "adalah", "itu", "ini", "pada", "tapi", "tetapi", "but", "is", "was", "employer", "boss", "bekerja", "kerana", "because"}


def _employer(t):
    m = re.search(r"((?:[\w&'.-]+\s+){0,4}?)\b(sdn\.?\s*bhd\.?|berhad|bhd\.?|enterprise|trading|resources|holdings?|plt|llp|industries|corporation|corp\.?)", t, re.I)
    if m:
        words = [w for w in re.findall(r"[\w&'.-]+", m[1])]
        keep = []
        for w in reversed(words):
            if w.lower() in _STOP or re.fullmatch(r"\d+", w):
                break
            keep.append(w)
        name = " ".join(reversed(keep))
        suffix = re.sub(r"\s+", " ", m[2]).strip()
        suffix = {"sdn bhd": "Sdn Bhd", "sdn. bhd.": "Sdn Bhd", "sdn.bhd.": "Sdn Bhd", "bhd": "Bhd"}.get(suffix.lower(), suffix.title())
        if name:
            if name.islower():
                name = name.title()
            return f"{name} {suffix}"
    m = re.search(r"(?i:syarikat|company|kilang|restoran|kedai|firma|kafe|cafe|hotel)\s+((?:[A-Z][\w&'.-]*)(?:\s+[A-Z][\w&'.-]*){0,3})", t)
    if m and m[1].lower() not in _STOP:
        return m[1]
    return ""


def _place(t):
    low = t.lower()
    for rx, state, key in _PLACE_RE:
        if rx.search(low):
            return state, (key.title() if len(key) > 3 else key.upper())
    return "", ""


def _workers(t):
    low = t.lower()
    m = re.search(r"(?:kami|we|kita)\s*(?:semua)?\s*(\d{1,4})\s*(?:orang|people|workers|pekerja)?", low) or \
        re.search(r"(\d{1,4})\s*(?:orang\s*)?(?:pekerja|workers?|staf|staff|rakan sekerja|kawan sekerja|colleagues|employees|buruh|工人|தொழிலாளர்)", low)
    if m and 1 < int(m[1]) < 10000 and not re.match(r"\s*(?:bulan|minggu|hari|months?|weeks?|days?)", low[m.end(1):m.end(1) + 8]):
        return int(m[1])
    if re.search(r"ramai (?:pekerja|kawan|rakan)|semua (?:pekerja|staf|orang)|all (?:the )?(?:workers|staff|employees)|everyone|kami semua|beberapa pekerja|our whole|ramai orang", low):
        return "ramai"
    return None


def _contact(low):
    out = []
    if re.search(r"tak (?:jawab|angkat|balas)|tidak (?:menjawab|mengangkat|membalas)|(?:tak|tidak) (?:dapat|boleh) (?:dihubungi|hubungi)|susah (?:nak )?(?:hubungi|contact)|(?:won'?t|doesn'?t|don'?t|not|never|didn'?t|refuses? to) (?:answer|pick up|reply|respond|return)|ignore[sd]?|ghost\w*|block\w*|tak (?:layan|endah)|不接电话|不回|不理|அழைப்பை எடுக்க|ফোন ধরে না|फोन उठाउँदैन|ဖုန်းမကိုင်", low):
        out.append("Majikan tidak menjawab atau tidak membalas panggilan/mesej")
    if re.search(r"whatsapp|\bwsp\b|\bwa\b|mesej|message|text", low) and not out:
        out.append("Telah menghubungi majikan melalui mesej")
    if re.search(r"jumpa|berjumpa|bertemu|met (?:with )?(?:him|her|the)|(?:went|go) to (?:the )?office|pergi (?:ke )?pejabat", low):
        out.append("Telah cuba berjumpa majikan")
    if re.search(r"janji|promise[sd]?|asyik (?:tangguh|janji)|berkali-kali|many times|again and again|berulang", low):
        out.append("Majikan berjanji berulang kali tetapi tidak menunaikan")
    return out


def _fmt_dur(u, n):
    n = int(n) if float(n).is_integer() else n
    return f"{n} {_UNIT_LABEL[u]}"


# ---- analysis ---------------------------------------------------------------------------------------------
def analyse(text, lang=None, state=None, today=None):
    raw = text or ""
    t = _norm(raw)
    low = t.lower()
    today = _today(today)
    lg = lang if lang in LANGS else detect_lang(t)

    # category scoring: each distinct pattern counts once
    scores = {}
    for k, pats in _PAT.items():
        s = sum(w for rx, w in pats if rx.search(t))
        if s:
            scores[k] = s
    # monthly pay clearly below the minimum wage
    for m in re.finditer(r"(?:gaji|upah|salary|wage|pay)\D{0,25}?\brm\s*(\d[\d,]*)\s*(?:sebulan|/\s*bulan|a month|per month|monthly|setiap bulan|\s*sebulan)", low):
        if _money(m[1], None) < R.MIN_WAGE_RM:
            scores["gaji_minimum"] = scores.get("gaji_minimum", 0) + 7
    # an injury plus a compensation/claim word means a SOCSO claim; a gig account issue overrides plain "rider" words
    if "gig_keselamatan_sosial" in scores:
        scores.pop("pekerja_gig_platform", None)
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], R.CATS[kv[0]]["rank"]))
    cat_key = ranked[0][0] if ranked else None
    cat = R.CATS[cat_key] if cat_key else R.CAT_OTHER

    # entities
    st_key, town = _place(t)
    if state:
        s2 = str(state).lower().strip()
        st_key = s2 if s2 in R.STATE_OPT else st_key
    dur = _durations(t)
    best = max(dur, key=lambda x: x[2]) if dur else None
    duration = ({"text": _fmt_dur(best[0], best[1]), "value": best[1], "unit": best[0], "days": int(best[2])} if best else None)
    amounts = _amounts(t)
    dates = _dates(t, today)
    employer = _employer(raw)
    workers = _workers(low)
    contact = _contact(low)
    sector = next((s for rx, s in _SECTORS if rx.search(low)), "")

    monthly = None
    mm = re.search(r"(?:gaji|upah|salary|wage|pay)\D{0,25}?\brm\s*(\d[\d,]*(?:\.\d+)?)\s*(?:sebulan|/\s*bulan|a month|per month|monthly|setiap bulan)", low)
    if mm:
        monthly = _money(mm[1], None)
    facts = {
        "duration": duration, "amount_rm": (amounts[0][0] if amounts else None), "employer": employer or None,
        "state": R.STATE_LABEL.get(st_key) if st_key else None, "location": town or (R.STATE_LABEL.get(st_key) if st_key else None),
        "dates": [d.isoformat() for d in dates], "workers_affected": workers, "contact_attempts": contact, "sector": sector or None,
    }
    if monthly:
        facts["monthly_salary_rm"] = monthly
        if duration and duration["unit"] in ("month", "week", "day") and cat_key == "gaji_tidak_dibayar":
            months = duration["days"] / 30
            facts["estimated_unpaid_rm"] = round(monthly * months, 2)

    # agency routing
    ag = _agencies()
    aid, why = _route(cat, st_key, ag)
    agency_reason = why

    # urgency
    urg, reasons, days_left = _urgency(t, low, cat_key, duration, dates, today)

    # secondary agencies
    secondary = []
    for k, sc in ranked[1:4]:
        if sc >= 5:
            a2, w2 = _route(R.CATS[k], st_key, ag)
            if a2 != aid:
                secondary.append({"category": k, "category_label": R.CATS[k]["label"], "agency": a2, "agency_label": ag[a2]["short"], "reason": w2})
    if cat_key == "kemalangan_kerja" and not any(s["agency"] == "perkeso" for s in secondary):
        secondary.append({"category": "tuntutan_kecederaan", "category_label": R.CATS["tuntutan_kecederaan"]["label"], "agency": "perkeso", "agency_label": ag["perkeso"]["short"],
                          "reason": R.CATS["tuntutan_kecederaan"]["reason"]})
    if cat_key == "tuntutan_kecederaan" and not any(s["agency"] == "jkkp" for s in secondary) and _INJURY.search(t):
        secondary.append({"category": "kemalangan_kerja", "category_label": R.CATS["kemalangan_kerja"]["label"], "agency": "jkkp", "agency_label": ag["jkkp"]["short"],
                          "reason": R.CATS["kemalangan_kerja"]["reason"]})

    form = _form(raw, cat, cat_key, aid, ag, facts, st_key, urg, reasons)
    summary = _summary(cat, cat_key, aid, ag, facts, urg, reasons, days_left)
    steps = _steps(cat, aid, ag, days_left, urg)
    docs = [{"name": n, "why": w} for n, w in cat["docs"]]
    return {
        "text": raw, "lang": lg, "category": cat_key or "lain", "category_label": cat["label"],
        "agency": aid, "agency_label": ag[aid]["short"], "agency_reason": agency_reason, "secondary": secondary,
        "urgency": urg, "urgency_reasons": reasons, "days_left": days_left, "facts": facts, "form": form,
        "manual_fields": ["rqName", "rqDocTyp", "rqDocNo", "rqGender", "rqNation", "rqMobile", "rqEmail"],
        "documents": docs, "summary": summary, "next_steps": steps, "sector": sector,
    }


def _route(cat, st_key, ag):
    a = cat["agency"]
    if a != "jtk":
        return a, cat["reason"]
    if st_key == "sabah":
        return "jtksbh", cat["reason"] + " Tempat kerja di Sabah, jadi aduan dihantar ke JTK Sabah (Ordinan Buruh Sabah)."
    if st_key == "sarawak":
        return "jtkswk", cat["reason"] + " Tempat kerja di Sarawak, jadi aduan dihantar ke JTK Sarawak (Ordinan Buruh Sarawak)."
    where = "Semenanjung Malaysia dan Labuan"
    extra = f" Tempat kerja di {R.STATE_LABEL[st_key]}, di bawah JTKSM ({where})." if st_key else f" Negeri tidak dinyatakan, jadi JTKSM ({where}) dipilih. Tukar jika tempat kerja anda di Sabah atau Sarawak."
    return "jtksm", cat["reason"] + extra


def _urgency(t, low, cat_key, duration, dates, today):
    high, med = [], []
    days_left = None
    if _PASSPORT.search(t) or cat_key == "pasport_buruh_paksa":
        high.append("Pasport ditahan atau tanda buruh paksa. Perlu tindakan segera.")
    elif _FORCED.search(t):
        high.append("Tanda buruh paksa (dikurung atau dipaksa bekerja).")
    if _THREAT.search(t):
        high.append("Ada ancaman atau keganasan.")
    if cat_key == "gangguan_seksual":
        high.append("Gangguan seksual memerlukan perhatian segera.")
    if cat_key in ("kemalangan_kerja", "penyakit_pekerjaan") or _INJURY.search(t) and cat_key in ("tuntutan_kecederaan", "tempat_kerja_tidak_selamat"):
        high.append("Ada kecederaan atau kemalangan di tempat kerja.")
    if cat_key == "tempat_kerja_tidak_selamat" or _SAFETY.search(t):
        high.append("Risiko keselamatan di tempat kerja.")
    if cat_key == "gaji_tidak_dibayar" and duration:
        d = duration["days"]
        if d >= 60:
            high.append(f"Gaji tidak dibayar selama {duration['text']} (2 bulan atau lebih).")
        elif d >= 30:
            med.append(f"Gaji tidak dibayar selama {duration['text']} (sekurang-kurangnya 1 bulan).")
    if cat_key == "buang_kerja":
        known = [d for d in dates if d <= today]
        if known:
            dd = max(known)
            days_left = R.DISMISSAL_DAYS - (today - dd).days
            if days_left >= 0:
                med.append(f"Dibuang kerja pada {dd.strftime('%d/%m/%Y')}. Baki {days_left} hari daripada had 60 hari untuk membuat representasi.")
            else:
                med.append(f"Dibuang kerja pada {dd.strftime('%d/%m/%Y')}. Had 60 hari telah lepas {-days_left} hari. Hantar segera dan nyatakan sebab lewat.")
        else:
            med.append("Pembuangan kerja ada had 60 hari untuk representasi. Nyatakan tarikh dibuang kerja.")
    if high:
        return "tinggi", high + med, days_left
    if med:
        return "sederhana", med, days_left
    return "biasa", ["Tiada tanda bahaya atau had masa yang mendesak dikesan."], days_left


def _form(raw, cat, cat_key, aid, ag, f, st_key, urg, reasons):
    who = f["employer"] or "majikan"
    subject_core = {"gaji_tidak_dibayar": "gaji tidak dibayar", "kerja_lebih_masa": "kerja lebih masa tidak dibayar", "buang_kerja": "dibuang kerja"}.get(cat_key or "", cat["label"].lower())
    subject = f"Aduan {subject_core}: {who}"
    if f["duration"] and cat_key == "gaji_tidak_dibayar":
        subject = f"Aduan {subject_core} {f['duration']['text']}: {who}"
    detail = [raw.strip(), "", "Maklumat dikesan oleh Aduan Pintar:"]
    detail.append(f"- Jenis isu: {cat['label']}")
    if f["employer"]: detail.append(f"- Pihak yang diadu: {f['employer']}")
    if f["duration"]: detail.append(f"- Tempoh: {f['duration']['text']}")
    if f["amount_rm"]: detail.append(f"- Jumlah disebut: RM{f['amount_rm']:,.2f}")
    if f.get("estimated_unpaid_rm"): detail.append(f"- Anggaran gaji tertunggak: RM{f['estimated_unpaid_rm']:,.2f}")
    if f["location"]: detail.append(f"- Lokasi: {f['location']}")
    if f["dates"]: detail.append("- Tarikh: " + ", ".join(datetime.fromisoformat(d).strftime("%d/%m/%Y") for d in f["dates"]))
    if f["workers_affected"]: detail.append(f"- Pekerja terjejas: {f['workers_affected']}")
    if f["contact_attempts"]: detail.append("- Usaha menghubungi majikan: " + "; ".join(f["contact_attempts"]))
    expected = cat["result"]
    if f.get("estimated_unpaid_rm"): expected = expected.replace("gaji tertunggak", f"gaji tertunggak (anggaran RM{f['estimated_unpaid_rm']:,.2f})")
    target2 = ag[aid]["name_ms"] + (f" ({ag[aid]['short']})" if ag[aid]["short"] not in ag[aid]["name_ms"] else "")
    return {
        "cpTyp": "Aduan", "cpSubject": subject[:120], "cpDetail": "\n".join(detail), "cpExpResult": expected,
        "cpTarget1": "Kementerian Sumber Manusia", "cpTarget2": target2,
        "rqOccp": "Swasta" if not re.search(r"kerja sendiri|self[- ]employed|freelanc|kakitangan kerajaan|government", raw, re.I) else "Berkerja Sendiri",
        "rqCountry": "Malaysia", "rqState": R.STATE_OPT.get(st_key, "") if st_key else "",
    }


def _summary(cat, cat_key, aid, ag, f, urg, reasons, days_left):
    parts = []
    what = cat["label"].lower()
    s = f"Anda mengadu tentang {what}"
    if f["employer"]: s += f" oleh {f['employer']}"
    if f["duration"]: s += f" selama {f['duration']['text']}"
    if f["amount_rm"]: s += f" (jumlah disebut RM{f['amount_rm']:,.2f})"
    if f["location"]: s += f" di {f['location']}"
    parts.append(s + ".")
    parts.append(f"Aduan ini paling sesuai dihantar ke {ag[aid]['name_ms']} ({ag[aid]['short']}).")
    lab = {"tinggi": "TINGGI", "sederhana": "SEDERHANA", "biasa": "BIASA"}[urg]
    parts.append(f"Tahap segera: {lab}. {reasons[0]}")
    if f["contact_attempts"]: parts.append("Majikan telah dihubungi tetapi tidak memberi jawapan; ini dicatat dalam aduan.")
    parts.append("Semak borang di sebelah, lengkapkan butiran peribadi anda, kemudian tekan Hantar aduan.")
    return " ".join(parts)


def _steps(cat, aid, ag, days_left, urg):
    a = ag[aid]
    steps = list(cat["steps"])
    if days_left is not None and days_left >= 0:
        steps.insert(0, f"Baki {days_left} hari untuk membuat representasi. Hantar aduan sekarang.")
    contact = []
    if a.get("complaint_url"): contact.append(f"saluran aduan dalam talian {a['complaint_url']}")
    if a.get("phone"): contact.append(f"telefon {a['phone']}")
    if a.get("email"): contact.append(f"e-mel {a['email']}")
    if contact:
        steps.append(f"Hubungan {a['short']} (disahkan di laman rasmi): " + ", ".join(contact) + ".")
    return steps


# ---- API ---------------------------------------------------------------------------------------------------
class AnalyseIn(BaseModel):
    text: str
    lang: str | None = None
    state: str | None = None
    today: str | None = None  # ISO date, for repeatable tests and demos


class SubmitIn(BaseModel):
    form: dict
    analysis: dict


@router.post("/analyse")
def api_analyse(body: AnalyseIn):
    text = (body.text or "").strip()
    if len(text) < 3:
        raise HTTPException(400, "Sila ceritakan masalah anda (sekurang-kurangnya beberapa perkataan).")
    if len(text) > 4000:
        raise HTTPException(400, "Teks terlalu panjang (maksimum 4000 aksara).")
    return analyse(text, body.lang, body.state, body.today)


@router.get("/sispaa")
def api_sispaa():
    with open(os.path.join(DATA, "complaints", "sispaa.json"), encoding="utf-8") as f:
        return json.load(f)


@router.get("/agency/{aid}")
def api_agency(aid: str):
    ag = _agencies()
    if aid not in ag:
        raise HTTPException(404, "Agensi tidak dijumpai.")
    return {"id": aid, **ag[aid]}


def _next_ref(year):
    last = 0
    if os.path.exists(JSONL):
        with open(JSONL, encoding="utf-8") as f:
            for line in f:
                m = re.search(r'"ref":\s*"KESUMA-%d-(\d{6})"' % year, line)
                if m:
                    last = max(last, int(m[1]))
    return f"KESUMA-{year}-{last + 1:06d}"


@router.post("/submit")
def api_submit(body: SubmitIn):
    a, form = body.analysis, body.form
    ag = _agencies()
    if a.get("agency") not in ag or a.get("urgency") not in ("tinggi", "sederhana", "biasa"):
        raise HTTPException(400, "Analisis tidak sah. Sila analisis semula.")
    if not str(form.get("cpDetail", "")).strip():
        raise HTTPException(400, "Butiran aduan diperlukan.")
    facts = a.get("facts") if isinstance(a.get("facts"), dict) else {}
    now = datetime.now(timezone.utc).astimezone()
    with LOCK:
        os.makedirs(RUNTIME, exist_ok=True)
        ref = _next_ref(now.year)
        rec = {"ref": ref, "created": now.isoformat(timespec="seconds"), "lang": a.get("lang") or "ms", "text": str(a.get("text") or form.get("cpDetail"))[:4000],
               "category": a.get("category") or "lain", "agency": a["agency"], "urgency": a["urgency"], "state": facts.get("state") or "",
               "sector": a.get("sector") or facts.get("sector") or "", "employer": facts.get("employer") or "", "facts": facts}
        with open(JSONL, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ref": ref, "created": rec["created"], "status": _status(rec, ag)}


def _status(rec, ag):
    created = datetime.fromisoformat(rec["created"])
    elapsed = (datetime.now(timezone.utc).astimezone() - created).total_seconds()
    kind = "jtk" if rec["agency"] in ("jtksm", "jtksbh", "jtkswk") else rec["agency"]
    w_title, w_text = R.WORK.get(kind, R.WORK["kesuma"])
    short = ag.get(rec["agency"], {}).get("short", "agensi")
    steps, cur = [], 0
    for i, (key, title, off, text) in enumerate(R.STAGES):
        if elapsed >= off:
            cur = i
    for i, (key, title, off, text) in enumerate(R.STAGES):
        steps.append({"key": key, "title": title.format(work_title=w_title), "text": text.format(agency=short, work_text=w_text),
                      "state": "done" if i < cur or (i == cur and i == len(R.STAGES) - 1) else "now" if i == cur else "todo",
                      "at": (created + timedelta(seconds=off)).isoformat(timespec="seconds") if i <= cur else None})
    msg = steps[cur]["text"]
    return {"ref": rec["ref"], "created": rec["created"], "agency": rec["agency"], "agency_label": short, "urgency": rec["urgency"], "category": rec["category"],
            "simulated": True, "note": "Status ini simulasi untuk demo. Masa dipercepatkan; tempoh sebenar bergantung pada agensi.",
            "current": steps[cur]["key"], "message": msg, "steps": steps, "elapsed_seconds": int(elapsed)}


@router.get("/status/{ref}")
def api_status(ref: str):
    if not re.fullmatch(r"KESUMA-\d{4}-\d{6}", ref.strip().upper()):
        raise HTTPException(400, "Format nombor rujukan tidak sah. Contoh: KESUMA-2026-000123")
    ref = ref.strip().upper()
    if os.path.exists(JSONL):
        with open(JSONL, encoding="utf-8") as f:
            for line in f:
                if f'"ref": "{ref}"' in line:
                    return _status(json.loads(line), _agencies())
    raise HTTPException(404, "Nombor rujukan tidak dijumpai.")

