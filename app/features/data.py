"""Tanya Data: natural-language questions (BM / EN) over official DOSM labour statistics.

Deterministic rules only. Every number returned comes from the tidy files in app/data/data (built from OpenDOSM).
Nothing is estimated, interpolated or aggregated: if the data does not exist the answer says so.
"""
import csv
import io
import json
import os
import re
from datetime import date
from functools import lru_cache

from fastapi import APIRouter, Query
from fastapi.responses import Response

router = APIRouter(prefix="/api/data")
D = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "data"))

# ---------------------------------------------------------------- data

NUM = ["lf", "lf_employed", "lf_unemployed", "lf_outside", "p_rate", "ep_ratio", "u_rate"]


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


@lru_cache(maxsize=1)
def store():
    def load(name):
        with open(os.path.join(D, name), encoding="utf-8") as f:
            return list(csv.DictReader(f))

    s = {"SA": {}, "SQ": {}, "MA": {}, "MQ": {}, "MM": {}, "YM": {}, "W": {}}
    for r in load("state_annual.csv"):
        s["SA"].setdefault((r["state"], r["sex"]), {})[r["period"]] = r
    for r in load("state_quarter.csv"):
        s["SQ"].setdefault(r["state"], {})[r["period"]] = r
    for r in load("malaysia_annual.csv"):
        s["MA"].setdefault(r["sex"], {})[r["period"]] = r
    for r in load("malaysia_quarter.csv"):
        s["MQ"].setdefault((r["sex"], r["age"]), {})[r["period"]] = r
    for r in load("malaysia_month.csv"):
        s["MM"][r["period"]] = r
    for r in load("malaysia_youth_month.csv"):
        s["YM"][r["period"]] = r
    for r in load("wages_state.csv"):
        s["W"].setdefault(r["state"], {})[r["period"]] = r
    with open(os.path.join(D, "datasets.json"), encoding="utf-8") as f:
        s["meta"] = {m["id"]: m for m in json.load(f)}
    return s


STATES = ["Johor", "Kedah", "Kelantan", "Melaka", "Negeri Sembilan", "Pahang", "Perak", "Perlis", "Pulau Pinang", "Sabah",
          "Sarawak", "Selangor", "Terengganu", "W.P. Kuala Lumpur", "W.P. Labuan", "W.P. Putrajaya"]
STATE_ALIAS = {
    "Johor": r"johor", "Kedah": r"kedah", "Kelantan": r"kelantan", "Melaka": r"melaka|malacca",
    "Negeri Sembilan": r"negeri sembilan|n\.? ?sembilan", "Pahang": r"pahang", "Perak": r"perak", "Perlis": r"perlis",
    "Pulau Pinang": r"pulau pinang|penang", "Sabah": r"sabah", "Sarawak": r"sarawak", "Selangor": r"selangor",
    "Terengganu": r"terengganu", "W.P. Kuala Lumpur": r"kuala lumpur|kl|wp kl|w\.?p\.? ?kl",
    "W.P. Labuan": r"labuan", "W.P. Putrajaya": r"putrajaya",
}
MY = "Malaysia"
MY_ALIAS = r"malaysia|nasional|national|seluruh negara|negara kita"
SHORT = {"W.P. Kuala Lumpur": "Kuala Lumpur", "W.P. Labuan": "Labuan", "W.P. Putrajaya": "Putrajaya"}

METRICS = {  # key: (ms, en, unit kind)
    "u_rate": ("kadar pengangguran", "unemployment rate", "%"),
    "p_rate": ("kadar penyertaan tenaga buruh", "labour force participation rate", "%"),
    "ep_ratio": ("nisbah guna tenaga kepada penduduk", "employment-to-population ratio", "%"),
    "lf": ("jumlah tenaga buruh", "labour force", "k"),
    "lf_employed": ("bilangan penduduk bekerja", "employed persons", "k"),
    "lf_unemployed": ("bilangan penganggur", "unemployed persons", "k"),
    "lf_outside": ("penduduk luar tenaga buruh", "persons outside the labour force", "k"),
    "wages_median": ("gaji median sektor formal", "median formal-sector wages", "RM"),
    "employees": ("pekerja sektor formal", "formal-sector employees", "n"),
}
UNIT_LABEL = {"%": "%", "k": "ribu orang", "RM": "RM", "n": "orang"}
UNIT_LABEL_EN = {"%": "%", "k": "thousand persons", "RM": "RM", "n": "persons"}
MONTHS_MS = ["Jan", "Feb", "Mac", "Apr", "Mei", "Jun", "Jul", "Ogos", "Sep", "Okt", "Nov", "Dis"]
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEX_LABEL = {"male": ("Lelaki", "Male"), "female": ("Perempuan", "Female"), "both": ("Kedua-dua jantina", "Both sexes")}
FREQ_LABEL = {"Y": ("tahunan", "annual"), "Q": ("suku tahunan", "quarterly"), "M": ("bulanan", "monthly")}
ANNUAL_MAX = "2025"

# ---------------------------------------------------------------- parser

MS_WORDS = set("bandingkan banding kadar pengangguran belia negeri dan tahun berapa mana tertinggi terendah sejak bagi di yang dengan pada "
                "lepas bulanan penyertaan tenaga buruh gaji apakah senarai tunjuk paparkan mengikut jantina lelaki perempuan umur "
                "kemalangan pekerja asing ini ialah antara hingga sehingga semua".split())
EN_WORDS = set("compare rate unemployment youth state and year highest lowest since the of in what which how many monthly "
               "participation labour force wages show list by sex male female age between to until all rate is are".split())


def detect_lang(q):
    w = re.findall(r"[a-z]+", q.lower())
    ms, en = sum(x in MS_WORDS for x in w), sum(x in EN_WORDS for x in w)
    return "en" if en > ms else "ms"


def _has(pat, t):
    return re.search(r"(?<![a-z])(?:" + pat + r")(?![a-z])", t) is not None


UNANSWERABLE = (
    r"kemalangan|accidents?|perkeso|socso|pemberhentian|diberhentikan|retrench\w*|layoffs?|pekerja asing|foreign|migran|"
    r"imigresen|inflasi|inflation|cpi|kos sara hidup|gdp|keluaran dalam negara|harga|aduan|complaints?|cuti|leave|"
    r"kesatuan sekerja|trade unions?|mogok|strikes?|kes mahkamah|vacanc\w*|kekosongan|lowongan|graduan|graduates?|"
    r"daerah|district|etnik|kaum|ethnic\w*|agama|pendidikan|education|(?:mengikut|by) (?:sektor|industri|industry|sector)|pekerjaan gig|gig"
)


def parse(q):
    t = q.lower().replace("â€“", "-").replace("â€”", "-")
    t = re.sub(r"\s+", " ", t).strip()
    lang = detect_lang(q)
    today = date.today().year
    u = {"lang": lang, "q": q.strip()}

    # entities
    states = [s for s in STATES if _has(STATE_ALIAS[s], t)]
    u["states"] = states
    u["malaysia"] = _has(MY_ALIAS, t)
    u["all_states"] = _has(r"semua negeri|setiap negeri|all states|every state|mengikut negeri|by state|across states|negeri mana|which state|negeri\w* mana", t)

    # metric (specific first; "unemployment" contains "employment")
    m = None
    if _has(r"nisbah guna tenaga|employment[- ]population|employment[- ]to[- ]population|ep ratio", t):
        m = "ep_ratio"
    elif _has(r"luar tenaga buruh|outside (the )?labou?r force", t):
        m = "lf_outside"
    elif _has(r"gaji|upah|wages?|salary|salaries|pendapatan", t):
        m = "wages_median"
    elif _has(r"pekerja sektor formal|formal.sector employees|employees", t):
        m = "employees"
    elif _has(r"penyertaan|participation", t):
        m = "p_rate"
    elif _has(r"kadar pengangguran|unemployment rate|jobless rate", t) or (
            _has(r"pengangguran|unemployment|menganggur|unemployed|jobless", t) and not _has(r"bilangan|jumlah|number of|how many|berapa ramai|persons|orang", t)):
        m = "u_rate"
    elif _has(r"bilangan penganggur|jumlah penganggur|penganggur|number of unemployed|unemployed (persons|people)|pengangguran|unemployed", t):
        m = "lf_unemployed"
    elif _has(r"guna tenaga|bekerja|employed|employment|pekerjaan", t):
        m = "lf_employed"
    elif _has(r"tenaga buruh|labou?r force|workforce", t):
        m = "lf"
    u["youth"] = _has(r"belia|youth|youths|young people|orang muda|golongan muda|15-24|15 hingga 24", t)
    if m is None and u["youth"]:
        m = "u_rate"
    u["metric"] = m
    u["topic_missing"] = re.search(r"(?<![a-z])(?:" + UNANSWERABLE + r")(?![a-z])", t).group(0) if re.search(r"(?<![a-z])(?:" + UNANSWERABLE + r")(?![a-z])", t) else None
    # "sektor"/"industri" etc. only block when the question asks for a breakdown the data lacks

    # demographics
    sex = None
    if _has(r"lelaki|male|males|men|jantina lelaki", t) and not _has(r"female|females", t):
        sex = "male"
    if _has(r"perempuan|wanita|female|females|women", t):
        sex = "female"
    u["sex"] = sex
    u["by_sex"] = _has(r"mengikut jantina|by sex|by gender|jantina|gender|sex", t) and sex is None
    u["by_age"] = _has(r"mengikut umur|by age|age groups?|kumpulan umur|peringkat umur|umur|age", t) and not u["youth"]

    # frequency
    freq = None
    if _has(r"bulanan|monthly|setiap bulan|month by month|mengikut bulan|per month", t):
        freq = "M"
    elif _has(r"suku tahun\w*|quarterly|quarter|kuartal|suku", t):
        freq = "Q"
    elif _has(r"tahunan|annual|yearly|setiap tahun|per year", t):
        freq = "Y"
    u["freq"] = freq
    u["latest"] = _has(r"terkini|terbaru|latest|current|currently|semasa|sekarang|now|most recent|recent", t)

    # years
    y0 = y1 = None
    yrs = [int(x) for x in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", t)]
    ytxt = None
    mr = re.search(r"((?:19|20)\d\d)\s*(?:-|hingga|sehingga|ke|to|until|till|through|and|dan|sampai)\s*((?:19|20)\d\d)", t)
    if mr and _has(r"-|hingga|sehingga|ke|to|until|till|through|sampai", mr.group(0)) or (mr and re.search(r"between|antara", t)):
        y0, y1 = sorted((int(mr.group(1)), int(mr.group(2))))
        ytxt = f"{y0}-{y1}"
    elif _has(r"sejak|semenjak|since|from|bermula", t) and yrs:
        y0, y1 = yrs[0], None
        ytxt = f"sejak {y0}" if lang == "ms" else f"since {y0}"
    elif (mn := re.search(r"(\d{1,2}|dua|tiga|empat|lima|two|three|four|five)\s*tahun\s*(?:lepas|lalu|kebelakangan|terakhir)|(?:last|past|previous)\s*(\d{1,2}|two|three|four|five)\s*years?", t)):
        w = {"dua": 2, "tiga": 3, "empat": 4, "lima": 5, "two": 2, "three": 3, "four": 4, "five": 5}
        raw = mn.group(1) or mn.group(2)
        n = int(raw) if raw.isdigit() else w[raw]
        y0, y1 = today - n, today - 1
        ytxt = f"{y0}-{y1}"
    elif _has(r"tahun lepas|tahun lalu|last year|previous year", t):
        y0 = y1 = today - 1
        ytxt = str(y0)
    elif _has(r"tahun ini|this year|current year", t):
        y0 = y1 = today
        ytxt = str(y0)
    elif len(yrs) == 1:
        y0 = y1 = yrs[0]
        ytxt = str(y0)
    elif len(yrs) >= 2:
        y0, y1 = min(yrs), max(yrs)
        ytxt = f"{y0}-{y1}"
    u["y0"], u["y1"], u["years_text"] = y0, y1, ytxt
    u["year_list"] = sorted(set(yrs))

    # intent
    rank_words = _has(r"tertinggi|paling tinggi|tinggi sekali|highest|top|most|terendah|paling rendah|lowest|least|bottom|ranking|kedudukan|rank|susun|tertinggi|teratas", t)
    u["extreme"] = "low" if _has(r"terendah|paling rendah|lowest|least|bottom|paling kurang", t) else "high"
    n_ent = len(states) + (1 if u["malaysia"] else 0)
    compare_words = _has(r"bandingkan|banding|perbandingan|compare|comparison|versus|vs|berbanding|compared", t)
    if (rank_words or u["all_states"]) and len(states) < 2 and not u["malaysia"]:
        intent = "ranking"
    elif compare_words or n_ent >= 2 or u["by_sex"]:
        intent = "compare"
    elif u["by_age"] and not u["youth"]:
        intent = "age"
    else:
        intent = "trend"
    u["intent"] = intent
    return u


# ---------------------------------------------------------------- formatting

def tr(lang, ms, en):
    return ms if lang == "ms" else en


def fmt(v, key):
    if key == "wages_median":
        return f"RM{v:,.0f}"
    if key == "employees":
        return f"{v:,.0f}"
    s = f"{v:,.1f}"
    return s + "%" if METRICS.get(key, ("", "", ""))[2] == "%" else s


def unit_of(key, lang):
    k = METRICS[key][2]
    return (UNIT_LABEL if lang == "ms" else UNIT_LABEL_EN)[k]


def plabel(p, lang):
    if len(p) == 4:
        return p
    if "Q" in p:
        return p[5:] + " " + p[:4]
    return (MONTHS_MS if lang == "ms" else MONTHS_EN)[int(p[5:7]) - 1] + " " + p[:4]


def ename(e):
    return SHORT.get(e, e)


def sources_for(ids):
    s = store()["meta"]
    out = []
    for i in dict.fromkeys(ids):
        m = s[i]
        out.append({"id": i, "title": m["title_en"], "title_ms": m["title_ms"], "agency": m["agency"], "url": m["url"],
                    "csv": m["csv"], "updated": m["updated"], "data_as_of": m["data_as_of"], "frequency": m["frequency"]})
    return out


def result(u, **kw):
    base = {"understood": understood(u), "chart": None, "explanation": "", "table": {"columns": [], "rows": []},
            "sources": [], "notes": [], "highlights": [], "answerable": True}
    base.update(kw)
    return base


def understood(u):
    lang = u["lang"]
    chips = []
    mk = u.get("metric")
    if mk:
        lab = METRICS[mk][0 if lang == "ms" else 1]
        if u["youth"]:
            lab = tr(lang, "kadar pengangguran belia" if mk == "u_rate" else f"{lab} belia", "youth unemployment rate" if mk == "u_rate" else f"youth {lab}")
        chips.append({"k": tr(lang, "Metrik", "Metric"), "v": lab})
    ents = [ename(s) for s in u["states"]] + ([MY] if u["malaysia"] else [])
    if ents:
        chips.append({"k": tr(lang, "Negeri" if u["states"] else "Kawasan", "State" if u["states"] else "Area"), "v": ", ".join(ents)})
    elif u["intent"] == "ranking":
        chips.append({"k": tr(lang, "Negeri", "State"), "v": tr(lang, "semua negeri", "all states")})
    if u["years_text"]:
        chips.append({"k": tr(lang, "Tahun", "Year"), "v": u["years_text"]})
    if u["sex"]:
        chips.append({"k": tr(lang, "Jantina", "Sex"), "v": SEX_LABEL[u["sex"]][0 if lang == "ms" else 1]})
    elif u["by_sex"]:
        chips.append({"k": tr(lang, "Jantina", "Sex"), "v": tr(lang, "lelaki & perempuan", "male & female")})
    if u["youth"]:
        chips.append({"k": tr(lang, "Umur", "Age"), "v": "15-24"})
    elif u["by_age"]:
        chips.append({"k": tr(lang, "Umur", "Age"), "v": tr(lang, "semua kumpulan umur", "all age groups")})
    if u["freq"]:
        chips.append({"k": tr(lang, "Kekerapan", "Frequency"), "v": FREQ_LABEL[u["freq"]][0 if lang == "ms" else 1]})
    kind = {"compare": ("Bandingkan", "Compare"), "trend": ("Aliran", "Trend"), "ranking": ("Kedudukan", "Ranking"), "age": ("Mengikut umur", "By age")}[u["intent"]]
    chips.append({"k": tr(lang, "Jenis", "Type"), "v": kind[0 if lang == "ms" else 1]})
    return {"lang": lang, "metric": mk, "states": u["states"], "malaysia": u["malaysia"], "years": {"from": u["y0"], "to": u["y1"], "text": u["years_text"]},
            "sex": u["sex"], "youth": u["youth"], "freq": u["freq"], "intent": u["intent"], "chips": chips}


def unanswerable(u, why_ms, why_en, extra_ms=None, extra_en=None):
    lang = u["lang"]
    avail = tr(lang,
               "Data yang ada: kadar pengangguran, kadar penyertaan, tenaga buruh, bilangan bekerja/menganggur (Malaysia dan 16 negeri/wilayah persekutuan, tahunan dan suku tahunan, 2010-2026), "
               "siri bulanan Malaysia, pengangguran belia Malaysia (15-24, 15-30), mengikut jantina dan kumpulan umur (Malaysia), serta gaji median sektor formal mengikut negeri (2022-2026).",
               "Available data: unemployment rate, participation rate, labour force, employed and unemployed persons (Malaysia and 16 states/federal territories, annual and quarterly, 2010-2026), "
               "Malaysia monthly series, Malaysia youth unemployment (15-24, 15-30), by sex and age group (Malaysia), and median formal-sector wages by state (2022-2026).")
    notes = [avail]
    if extra_ms:
        notes.append(tr(lang, extra_ms, extra_en))
    return result(u, answerable=False, explanation=tr(lang, why_ms, why_en), notes=notes,
                  sources=sources_for(["lfs_state_sex", "lfs_qtr_state", "lfs_month", "lfs_month_youth"]))


# ---------------------------------------------------------------- series access

def series_for(ent, key, sex, freq):
    """Return ({period: value}, dataset id) for one entity, or (None, None)."""
    s = store()
    if key in ("wages_median", "employees"):
        d = s["W"].get(ent)
        return ({p: _f(r[key]) for p, r in d.items()}, "formal_wages_state") if d else (None, None)
    sx = sex or "both"
    if ent == MY:
        if freq == "Y":
            d, ds = s["MA"].get(sx), "lfs_year_sex"
        elif freq == "Q":
            d, ds = s["MQ"].get((sx, "overall")), ("lfs_qtr" if sx == "both" else "lfs_qtr_age")
        else:
            d, ds = s["MM"], "lfs_month"
            if sx != "both":
                return None, None
            return {p: _f(r[key]) for p, r in d.items()}, ds
    else:
        if freq == "Y":
            d, ds = s["SA"].get((ent, sx)), "lfs_state_sex"
        elif sx == "both":
            d, ds = s["SQ"].get(ent), "lfs_qtr_state"
        else:
            return None, None
    return ({p: _f(r[key]) for p, r in d.items()}, ds) if d else (None, None)


def pick_window(periods, y0, y1, default_n):
    periods = sorted(periods)
    if y0 is None and y1 is None:
        return periods[-default_n:]
    lo, hi = (y0 or 0), (y1 or 9999)
    return [p for p in periods if lo <= int(p[:4]) <= hi]


def clean_nums(d):
    return {p: v for p, v in d.items() if v is not None}


# ---------------------------------------------------------------- answers

def build_table(periods, specs, lang, first_col=None):
    cols = [first_col or tr(lang, "Tempoh", "Period")] + [s["label"] for s in specs]
    rows = [[plabel(p, lang)] + [s["values"].get(p) for s in specs] for p in periods]
    return {"columns": cols, "rows": rows}


def series_answer(u, specs, periods, key, notes, ds_ids, unit_key=None):
    """Common finish for trend/compare answers: chart, table, two-sentence explanation."""
    lang = u["lang"]
    unit = unit_of(key, lang) if unit_key is None else unit_key
    mname = METRICS[key][0 if lang == "ms" else 1]
    if u["youth"] and key in ("u_rate",):
        mname = tr(lang, "kadar pengangguran belia", "youth unemployment rate")
    labels = [plabel(p, lang) for p in periods]
    n_lab = len(periods)
    ctype = "bar" if (n_lab <= 8 and (len(specs) > 1 or n_lab == 1)) else "line"
    chart = {"type": ctype, "labels": labels, "datasets": [{"label": s["label"], "data": [s["values"].get(p) for p in periods]} for s in specs], "unit": unit}
    # sentence 1: first and last value per series
    parts = []
    for s in specs[:3]:
        pts = [(p, s["values"][p]) for p in periods if s["values"].get(p) is not None]
        if not pts:
            continue
        (p0, v0), (p1, v1) = pts[0], pts[-1]
        if p0 == p1:
            parts.append(f"{s['label']} {fmt(v0, key)} ({plabel(p0, lang)})")
        else:
            parts.append(f"{s['label']} {fmt(v0, key)} ({plabel(p0, lang)}) {tr(lang, 'kepada', 'to')} {fmt(v1, key)} ({plabel(p1, lang)})")
    # sentence 2: highest and lowest across all points
    allp = [(v, s["label"], p) for s in specs for p, v in s["values"].items() if v is not None and p in periods]
    s1 = tr(lang, f"{mname.capitalize()}: ", f"{mname.capitalize()}: ") + "; ".join(parts) + "."
    if len(allp) > 1:
        hi, lo = max(allp, key=lambda x: x[0]), min(allp, key=lambda x: x[0])  # ties: earliest series/period
        who = lambda x: (x[1] + " ") if len(specs) > 1 else ""  # noqa: E731
        s2 = tr(lang, f"Tertinggi: {who(hi)}{fmt(hi[0], key)} ({plabel(hi[2], lang)}); terendah: {who(lo)}{fmt(lo[0], key)} ({plabel(lo[2], lang)}).",
                f"Highest: {who(hi)}{fmt(hi[0], key)} ({plabel(hi[2], lang)}); lowest: {who(lo)}{fmt(lo[0], key)} ({plabel(lo[2], lang)}).")
    else:
        s2 = ""
    return result(u, chart=chart, explanation=(s1 + " " + s2).strip(), table=build_table(periods, specs, lang), notes=notes,
                  sources=sources_for(ds_ids))


def answer_youth(u, key, notes):
    lang = u["lang"]
    s = store()
    if u["states"]:
        return answer_youth_state(u, key, notes)
    freq = u["freq"]
    if key in ("u_rate", "lf_unemployed") and not u["sex"] and freq != "Q" and freq != "Y":
        ym = s["YM"]
        cols = ("u_rate_15_24", "u_rate_15_30") if key == "u_rate" else ("unemployed_15_24", "unemployed_15_30")
        specs = [{"label": tr(lang, f"Belia {c}", f"Youth {c}") .replace("Belia ", "Belia ") if False else (tr(lang, "Belia ", "Youth ") + c[-5:].replace("_", "-")),
                  "values": {p: _f(r[c]) for p, r in ym.items()}} for c in cols]
        periods = pick_window(ym.keys(), u["y0"], u["y1"], 24)
        if not periods:
            return unanswerable(u, f"Data belia bulanan hanya ada dari {min(ym)[:4]} hingga {max(ym)}.", f"Monthly youth data only covers {min(ym)[:4]} to {max(ym)}.")
        if u["y1"] and u["y1"] > int(max(ym)[:4]):
            notes.append(tr(lang, f"Data belia terkini setakat {plabel(max(ym), lang)}.", f"Latest youth data is for {plabel(max(ym), lang)}."))
        if key == "lf_unemployed":
            notes.append(tr(lang, "Angka ialah bilangan penganggur belia dalam ribu orang.", "Figures are youth unemployed persons in thousands."))
        notes.append(tr(lang, "15-24 ialah takrifan belia antarabangsa; 15-30 ialah takrifan belia Malaysia.", "15-24 is the international youth definition; 15-30 is Malaysia's national youth definition."))
        unit = "%" if key == "u_rate" else tr(lang, "ribu orang", "thousand persons")
        # the metric key for formatting
        fkey = key
        ans = series_answer(u, specs, periods, fkey, notes, ["lfs_month_youth"], unit_key=unit)
        return ans
    # quarterly by age 15-24 (any metric, optional sex)
    sx = u["sex"] or "both"
    d = s["MQ"].get((sx, "15-24"))
    sexes = [u["sex"]] if u["sex"] else (["male", "female"] if u["by_sex"] else ["both"])
    specs, ids = [], []
    for sx in sexes:
        d = s["MQ"].get((sx, "15-24"))
        specs.append({"label": tr(lang, "Belia 15-24", "Youth 15-24") + ("" if sx == "both" else f" ({SEX_LABEL[sx][0 if lang == 'ms' else 1]})"),
                      "values": {p: _f(r[key]) for p, r in d.items()}})
        ids.append("lfs_qtr_age")
    periods = pick_window(specs[0]["values"].keys(), u["y0"], u["y1"], 8)
    if not periods:
        return unanswerable(u, "Tiada data belia suku tahunan untuk tempoh itu.", "No quarterly youth data for that period.")
    notes.append(tr(lang, "Data belia mengikut jantina hanya suku tahunan, bermula 2018.", "Youth data by sex is quarterly only, from 2018."))
    return series_answer(u, specs, periods, key, notes, ids)


def answer_youth_state(u, key, notes):
    """State-level youth unemployment is not in open data: say so, show the closest official series."""
    lang = u["lang"]
    ym = store()["YM"]
    y0, y1 = u["y0"], u["y1"]
    specs = []
    for e in u["states"]:
        vals, _ = series_for(e, "u_rate", u["sex"], "Y")
        if vals:
            specs.append({"label": ename(e), "values": clean_nums(vals)})
    periods = pick_window(set().union(*[sp["values"].keys() for sp in specs]) if specs else [], y0, y1, 5)
    if not periods:
        return unanswerable(u, "Tiada data negeri untuk tempoh itu.", "No state data for that period.")
    ans = series_answer({**u, "youth": False}, specs, periods, "u_rate", notes, ["lfs_state_sex"])
    ans["notes"].insert(0, tr(lang,
        "Kadar pengangguran belia mengikut negeri tidak diterbitkan dalam data terbuka DOSM/data.gov.my (hanya peringkat Malaysia). Carta menunjukkan siri rasmi terdekat: kadar pengangguran semua umur mengikut negeri (tahunan).",
        "Youth unemployment by state is not published in DOSM / data.gov.my open data (national level only). The chart shows the closest official series: all-ages unemployment rate by state (annual)."))
    first = ans["explanation"].split(": ", 1)[1].split(" Tertinggi:")[0].split(" Highest:")[0].rstrip(".")
    s1 = tr(lang, f"Kadar pengangguran belia mengikut negeri tiada dalam data terbuka; siri terdekat (semua umur): {first}.",
            f"Youth unemployment by state is not in open data; the closest series (all ages): {first}.")
    ymp = pick_window(ym.keys(), y0, y1, 12)
    s2 = ""
    if ymp:
        a, b = ymp[0], ymp[-1]
        va, vb = _f(ym[a]["u_rate_15_24"]), _f(ym[b]["u_rate_15_24"])
        lab = tr(lang, "Belia 15-24, Malaysia", "Youth 15-24, Malaysia")
        ans["highlights"] = [{"label": lab, "period": plabel(a, lang), "value": va, "unit": "%"},
                             {"label": lab, "period": plabel(b, lang), "value": vb, "unit": "%"}]
        s2 = tr(lang, f"Bagi Malaysia, kadar pengangguran belia (15-24) ialah {fmt(va, 'u_rate')} ({plabel(a, lang)}) dan {fmt(vb, 'u_rate')} ({plabel(b, lang)}).",
                f"For Malaysia as a whole, the youth (15-24) unemployment rate was {fmt(va, 'u_rate')} ({plabel(a, lang)}) and {fmt(vb, 'u_rate')} ({plabel(b, lang)}).")
        ans["sources"] += sources_for(["lfs_month_youth"])
    ans["explanation"] = f"{s1} {s2}".strip()
    ans["understood"] = understood(u)
    ans["fallback"] = True
    return ans

def answer_ranking(u, key, notes):
    lang = u["lang"]
    s = store()
    sex = u["sex"] or "both"
    quarter = u["latest"] or (u["y1"] is not None and u["y1"] > int(ANNUAL_MAX))
    if key in ("wages_median", "employees"):
        data = {st: s["W"][st] for st in STATES if st in s["W"]}
        ids = ["formal_wages_state"]
        ref = s["W"].get(MY, {})
        cands = sorted({p for d in data.values() for p in d})
        if u["y1"] or u["y0"]:
            cands = [p for p in cands if int(p[:4]) == (u["y1"] or u["y0"])] or []
        per = cands[-1] if cands else None
        get = lambda st: _f(data[st].get(per, {}).get(key))  # noqa: E731
        refv = _f(ref.get(per, {}).get(key)) if per else None
    elif quarter and sex == "both":
        data, ids = s["SQ"], ["lfs_qtr_state"]
        cands = sorted({p for d in data.values() for p in d})
        if u["y1"]:
            cands = [p for p in cands if int(p[:4]) <= u["y1"]]
        per = cands[-1] if cands else None
        get = lambda st: _f(data[st][per][key]) if per in data.get(st, {}) else None  # noqa: E731
        refv = _f(s["MQ"][("both", "overall")][per][key]) if per in s["MQ"][("both", "overall")] else None
        ids.append("lfs_qtr")
    else:
        if quarter:
            notes.append(tr(lang, "Data suku tahunan negeri tiada mengikut jantina; guna data tahunan.", "Quarterly state data has no sex split; annual data is used."))
        data, ids = {st: s["SA"].get((st, sex), {}) for st in STATES}, ["lfs_state_sex"]
        years = sorted({p for d in data.values() for p in d})
        if u["y1"]:
            years = [p for p in years if int(p[:4]) <= u["y1"]]
        per = years[-1] if years else None
        get = lambda st: _f(data[st][per][key]) if per in data[st] else None  # noqa: E731
        refv = _f(s["MA"][sex][per][key]) if per in s["MA"].get(sex, {}) else None
        ids.append("lfs_year_sex")
        if u["y1"] and per and int(per[:4]) != u["y1"]:
            notes.append(tr(lang, f"Data tahunan negeri setakat {per}; tahun {u['y1']} belum diterbitkan secara tahunan.", f"Annual state data runs to {per}; {u['y1']} is not published annually yet."))
    if per is None:
        return unanswerable(u, "Tiada data untuk tempoh itu.", "No data for that period.")
    pairs = [(st, get(st)) for st in STATES]
    pairs = [(a, b) for a, b in pairs if b is not None]
    pairs.sort(key=lambda x: x[1], reverse=(u["extreme"] == "high"))
    unit = unit_of(key, lang)
    mname = METRICS[key][0 if lang == "ms" else 1]
    plab = plabel(per, lang)
    sexl = "" if sex == "both" else f" ({SEX_LABEL[sex][0 if lang == 'ms' else 1].lower()})"
    top = pairs[:3]
    first, last = (pairs[0], pairs[-1])
    word = tr(lang, "tertinggi" if u["extreme"] == "high" else "terendah", "highest" if u["extreme"] == "high" else "lowest")
    word2 = tr(lang, "terendah" if u["extreme"] == "high" else "tertinggi", "lowest" if u["extreme"] == "high" else "highest")
    s1 = tr(lang, f"Pada {plab}, {ename(first[0])} mencatat {mname}{sexl} {word} ({fmt(first[1], key)}) dan {ename(last[0])} {word2} ({fmt(last[1], key)}).",
            f"In {plab}, {ename(first[0])} had the {word} {mname}{sexl} ({fmt(first[1], key)}) and {ename(last[0])} the {word2} ({fmt(last[1], key)}).")
    s2 = tr(lang, "Tiga teratas: ", "Top three: ") + ", ".join(f"{ename(a)} {fmt(b, key)}" for a, b in top) + "."
    if refv is not None:
        s2 += tr(lang, f" Malaysia: {fmt(refv, key)}.", f" Malaysia: {fmt(refv, key)}.")
    table = {"columns": [tr(lang, "Negeri", "State"), f"{mname.capitalize()} ({plab})"], "rows": [[ename(a), b] for a, b in pairs] + ([[MY, refv]] if refv is not None else [])}
    chart = {"type": "bar", "labels": [ename(a) for a, _ in pairs], "datasets": [{"label": f"{mname.capitalize()} {plab}", "data": [b for _, b in pairs]}], "unit": unit, "horizontal": True}
    return result(u, chart=chart, explanation=s1 + " " + s2, table=table, notes=notes, sources=sources_for(ids))


def answer_age(u, key, notes):
    lang = u["lang"]
    s = store()
    sx = u["sex"] or "both"
    ages = ["15-24", "25-34", "35-44", "45-54", "55-64"]
    pers = sorted({p for (sex_, age), d in s["MQ"].items() if age in ages and sex_ == sx for p in d})
    if u["y1"]:
        pers = [p for p in pers if int(p[:4]) <= u["y1"]]
    if not pers:
        return unanswerable(u, "Tiada data kumpulan umur untuk tempoh itu (bermula 2018).", "No age-group data for that period (starts in 2018).")
    per = pers[-1]
    if u["states"]:
        notes.append(tr(lang, "Data mengikut kumpulan umur hanya ada untuk Malaysia, bukan mengikut negeri.", "Age-group data exists for Malaysia only, not by state."))
    vals = [(a, _f(s["MQ"][(sx, a)][per][key])) for a in ages if per in s["MQ"].get((sx, a), {})]
    mname = METRICS[key][0 if lang == "ms" else 1]
    plab = plabel(per, lang)
    hi, lo = max(vals, key=lambda x: x[1]), min(vals, key=lambda x: x[1])
    s1 = tr(lang, f"Di Malaysia pada {plab}, {mname} paling tinggi bagi umur {hi[0]} ({fmt(hi[1], key)}) dan paling rendah bagi umur {lo[0]} ({fmt(lo[1], key)}).",
            f"In Malaysia in {plab}, the {mname} was highest for ages {hi[0]} ({fmt(hi[1], key)}) and lowest for ages {lo[0]} ({fmt(lo[1], key)}).")
    s2 = ", ".join(f"{a}: {fmt(v, key)}" for a, v in vals) + "."
    chart = {"type": "bar", "labels": [a for a, _ in vals], "datasets": [{"label": f"{mname.capitalize()} {plab}", "data": [v for _, v in vals]}], "unit": unit_of(key, lang)}
    table = {"columns": [tr(lang, "Kumpulan umur", "Age group"), f"{mname.capitalize()} ({plab})"], "rows": [[a, v] for a, v in vals]}
    return result(u, chart=chart, explanation=s1 + " " + s2, table=table, notes=notes, sources=sources_for(["lfs_qtr_age"]))


def answer_series(u, key, notes):
    lang = u["lang"]
    ents = list(u["states"]) + ([MY] if u["malaysia"] or not u["states"] else [])
    if not u["states"] and not u["malaysia"]:
        ents = [MY]
        notes.append(tr(lang, "Negeri tidak dinyatakan; menunjukkan Malaysia.", "No state given; showing Malaysia."))
    sexes = [u["sex"]] if u["sex"] else (["male", "female"] if u["by_sex"] else [None])
    freq = u["freq"]
    wages = key in ("wages_median", "employees")
    if wages:
        freq = "M"
    else:
        if freq is None:
            if u["latest"]:
                freq = "M" if ents == [MY] else "Q"
            elif u["y0"] and u["y0"] > int(ANNUAL_MAX):
                freq = "M" if ents == [MY] else "Q"
            else:
                freq = "Y"
        if freq == "M" and (ents != [MY] or any(sexes)):
            freq = "Q" if not any(sexes) or ents == [MY] else "Y"
            notes.append(tr(lang, "Data bulanan hanya ada untuk Malaysia (tanpa jantina); guna data suku tahunan.", "Monthly data exists for Malaysia only (no sex split); quarterly data is used."))
        if freq == "Q" and any(sexes) and any(e != MY for e in ents):
            freq = "Y"
            notes.append(tr(lang, "Data negeri mengikut jantina hanya tahunan; guna data tahunan.", "State data by sex is annual only; annual data is used."))
    specs, ids = [], []
    for e in ents:
        for sx in sexes:
            vals, ds = series_for(e, key, sx, freq)
            if not vals:
                continue
            lab = ename(e) + (f" ({SEX_LABEL[sx][0 if lang == 'ms' else 1]})" if sx else "")
            specs.append({"label": lab, "values": clean_nums(vals)})
            ids.append(ds)
    if not specs:
        return unanswerable(u, "Data tidak tersedia untuk gabungan soalan ini.", "Data is not available for this combination.")
    default_n = {"Y": 5, "Q": 8, "M": 12}[freq]
    periods = pick_window(set().union(*[sp["values"].keys() for sp in specs]), u["y0"], u["y1"], default_n)
    if not periods:
        lo = min(min(sp["values"]) for sp in specs)
        hi = max(max(sp["values"]) for sp in specs)
        return unanswerable(u, f"Data {FREQ_LABEL[freq][0]} hanya ada dari {plabel(lo, lang)} hingga {plabel(hi, lang)}; tiada data untuk tempoh yang diminta.",
                            f"{FREQ_LABEL[freq][1].capitalize()} data only covers {plabel(lo, lang)} to {plabel(hi, lang)}; nothing exists for the period asked.")
    # honest notes about clipping
    hi_all = max(max(sp["values"]) for sp in specs)
    if u["y1"] and u["y1"] > int(hi_all[:4]):
        notes.append(tr(lang, f"Data {FREQ_LABEL[freq][0]} tersedia setakat {plabel(hi_all, lang)}; tahun selepas itu belum diterbitkan.",
                        f"{FREQ_LABEL[freq][1].capitalize()} data is available to {plabel(hi_all, lang)}; later years are not published yet."))
    ans = series_answer(u, specs, periods, key, notes, ids)
    if freq == "Y" and not u["freq"] and u["y1"] and u["y1"] >= 2026:
        ans["notes"].append(tr(lang, "Data tahunan 2026 belum diterbitkan; tambah \"suku tahunan\" untuk data 2026.", "Annual 2026 data is not published yet; add \"quarterly\" for 2026 figures."))
    return ans


@lru_cache(maxsize=256)
def _answer_raw(q):
    u = parse(q)
    lang = u["lang"]
    notes = []
    if not q.strip():
        return unanswerable(u, "Sila taip soalan.", "Please type a question.")
    key = u["metric"]
    if u["topic_missing"]:
        t = u["topic_missing"]
        return unanswerable(u, f"Data terbuka yang dimuatkan tidak mempunyai maklumat tentang \"{t}\". Cuba tanya tentang kadar pengangguran, penyertaan, tenaga buruh atau gaji median.",
                            f"The open data loaded here has nothing on \"{t}\". Try asking about unemployment, participation, labour force or median wages.")
    if key is None:
        return unanswerable(u, "Soalan ini tidak jelas tentang statistik yang dimahukan. Sebut kadar pengangguran, penyertaan, tenaga buruh, bekerja atau gaji.",
                            "The question does not say which statistic you want. Mention unemployment, participation, labour force, employed or wages.")
    if u["y0"] and u["y0"] > date.today().year or (u["y1"] and u["y1"] > date.today().year):
        return unanswerable(u, "Tahun yang diminta belum berlaku; data hanya ada sehingga 2026 dan tiada ramalan.", "That year has not happened yet; data runs to 2026 and there are no forecasts.")
    if u["youth"] and key in ("wages_median", "employees"):
        return unanswerable(u, "Gaji dan pekerja sektor formal tiada pecahan belia dalam data terbuka.", "Formal wages and employees have no youth breakdown in open data.")
    if u["youth"]:
        return answer_youth(u, key, notes)
    if u["intent"] == "ranking":
        return answer_ranking(u, key, notes)
    if u["intent"] == "age":
        if key in ("wages_median", "employees"):
            return unanswerable(u, "Gaji tiada pecahan umur dalam data terbuka ini.", "Wages have no age breakdown in this open data.")
        return answer_age(u, key, notes)
    return answer_series(u, key, notes)


def _stat(label, value, key, kind="value", refs=None, tone=None, text=None):
    return {"label": label, "value": round(value, 1) if key != "wages_median" else round(value), "display": text or fmt(value, key),
            "kind": kind, "refs": refs or [], "tone": tone}


def _last(data):
    i = max(j for j, v in enumerate(data) if v is not None)
    return i, data[i]


def _first(data):
    i = min(j for j, v in enumerate(data) if v is not None)
    return i, data[i]


def decorate(a, u):
    """Add title, subtitle and key-number stats, all computed from the returned chart/table."""
    c, key, lang = a["chart"], u["metric"], u["lang"]
    a.setdefault("stats", [])
    if not c or key is None:
        return a
    ms = lang == "ms"
    mname = METRICS[key][0 if ms else 1]
    if u["youth"] and key == "u_rate" and not a.get("fallback"):
        mname = tr(lang, "kadar pengangguran belia", "youth unemployment rate")
    if a.get("fallback"):
        mname += tr(lang, " (semua umur)", " (all ages)")
    ents = [ename(s) for s in u["states"]] + ([MY] if u["malaysia"] else [])
    if u["intent"] == "ranking":
        ents = [tr(lang, "semua negeri", "all states")]
    elif not ents:
        ents = [MY]
    places = tr(lang, " dan ", " and ").join([", ".join(ents[:-1]), ents[-1]] if len(ents) > 1 else ents)
    labs = c["labels"]
    span = labs[0] if len(labs) == 1 or u["intent"] in ("ranking", "age") else f"{labs[0]}-{labs[-1]}"
    if u["intent"] in ("ranking", "age"):
        span = a["table"]["columns"][1].split("(")[-1].rstrip(")")
    a["title"] = mname[0].upper() + mname[1:]
    a["subtitle"] = f"{places}, {span} ({c['unit']})"
    pp = tr(lang, "mata peratus", "percentage points")
    unit_txt = pp if c["unit"] == "%" else c["unit"]
    st, ds = [], c["datasets"]
    if u["intent"] in ("ranking", "age") and len(ds) == 1:
        pairs = [(l, v) for l, v in zip(labs, ds[0]["data"]) if v is not None]
        hi, lo = max(pairs, key=lambda x: x[1]), min(pairs, key=lambda x: x[1])
        st = [_stat(f"{hi[0]} ({tr(lang, 'tertinggi', 'highest')})", hi[1], key, tone="red"),
              _stat(f"{lo[0]} ({tr(lang, 'terendah', 'lowest')})", lo[1], key, tone="green")]
        mrow = [r for r in a["table"]["rows"] if r[0] == MY and isinstance(r[1], (int, float))]
        if mrow:
            st.append(_stat(MY, mrow[0][1], key))
        st.append(_stat(tr(lang, f"Jurang tertinggi-terendah ({unit_txt})", f"Gap highest-lowest ({unit_txt})"), hi[1] - lo[1], key,
                        kind="diff", refs=[hi[1], lo[1]], tone="dark", text=f"{hi[1] - lo[1]:,.1f}"))
    elif len(ds) == 1:
        i0, v0 = _first(ds[0]["data"])
        i1, v1 = _last(ds[0]["data"])
        st = [_stat(f"{ds[0]['label']}, {labs[i0]}", v0, key), _stat(f"{ds[0]['label']}, {labs[i1]}", v1, key, tone="red")]
        if i0 != i1:
            st.append(_stat(tr(lang, f"Perubahan ({unit_txt})", f"Change ({unit_txt})"), v1 - v0, key, kind="diff", refs=[v1, v0],
                            tone="dark", text=f"{v1 - v0:+,.1f}"))
    else:
        for k, d in enumerate(ds[:3]):
            i1, v1 = _last(d["data"])
            st.append(_stat(f"{d['label']}, {labs[i1]}", v1, key, tone=["red", None, "green"][k]))
        if len(ds) == 2:
            (i0, v0), (i1, v1) = _last(ds[0]["data"]), _last(ds[1]["data"])
            st.append(_stat(tr(lang, f"Jurang {ds[0]['label']} dan {ds[1]['label']}, {labs[i0]} ({unit_txt})",
                               f"Gap {ds[0]['label']} vs {ds[1]['label']}, {labs[i0]} ({unit_txt})"), abs(v0 - v1), key, kind="diff",
                            refs=[v0, v1], tone="dark", text=f"{abs(v0 - v1):,.1f}"))
    if a.get("highlights"):
        h = a["highlights"][-1]
        st.append(_stat(f"{h['label']}, {h['period']}", h["value"], "u_rate"))
    a["stats"] = st[:5]
    return a


def _answer(q):
    return decorate(_answer_raw(q), parse(q))

def answer(q):
    import copy
    return copy.deepcopy(_answer(q.strip()))


SUGGESTIONS = [
    "Bandingkan kadar pengangguran belia Sabah dan Selangor 2022-2025",
    "Negeri mana kadar pengangguran tertinggi pada 2025?",
    "Aliran kadar pengangguran Malaysia bulanan sejak 2024",
    "Compare the unemployment rate in Johor, Penang and Sarawak 2020-2025",
    "Kadar penyertaan tenaga buruh Selangor mengikut jantina",
    "Youth unemployment rate in Malaysia since 2022",
    "Which state has the lowest unemployment rate?",
    "Gaji median sektor formal mengikut negeri tahun lepas",
    "Kadar pengangguran mengikut umur",
]


@router.get("/suggestions")
def suggestions():
    return {"suggestions": [{"q": q, "lang": detect_lang(q)} for q in SUGGESTIONS]}


@router.post("/ask")
def ask(body: dict):
    return answer(str(body.get("q", ""))[:400])


@router.get("/csv")
def csv_download(q: str = Query("", max_length=400)):
    a = answer(q)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow([a["understood"]["chips"] and "; ".join(f"{c['k']}: {c['v']}" for c in a["understood"]["chips"]) or q])
    w.writerow(a["table"]["columns"])
    w.writerows(a["table"]["rows"])
    w.writerow([])
    for s in a["sources"]:
        w.writerow(["Sumber", s["title"], s["agency"], s["url"], "Dikemas kini " + s["updated"]])
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="tanya-data.csv"'})





