"""Early-warning analytics (feature 6). Local Python only, deterministic, no external AI.

Synthetic data ("Data sintetik untuk demo") lives in app/data/warning/*.json (see generate.py).
New complaints from the Smart complaints feature are read from data/runtime/complaints.jsonl on every request.
"""
import json
import math
import os
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/warning")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "app", "data", "warning")
RUNTIME = os.path.join(ROOT, "data", "runtime", "complaints.jsonl")
HIST = 90                      # days of history
WAGE = "Gaji tidak dibayar"
LABEL = "Data sintetik untuk demo"

STATES = ["Johor", "Kedah", "Kelantan", "Melaka", "Negeri Sembilan", "Pahang", "Perak", "Perlis", "Pulau Pinang", "Sabah",
          "Sarawak", "Selangor", "Terengganu", "W.P. Kuala Lumpur", "W.P. Labuan", "W.P. Putrajaya"]
SECTORS = ["Pembinaan", "Pembuatan", "Perladangan", "Perkhidmatan", "Restoran & makanan", "Pengangkutan & logistik",
           "Runcit & borong", "Elektrik & elektronik"]
AGENCY_NAMES = {"jtk": "JTK", "jkkp": "JKKP", "perkeso": "PERKESO"}

# The 11 ILO indicators of forced labour. Verified against the ILO booklet "ILO indicators of forced labour,
# 2025 revised edition", section 3.1-3.11 (same 11 as the 2012 list).
ILO_SOURCE = {
    "title": "ILO indicators of forced labour (2025 revised edition)",
    "url": "https://www.ilo.org/sites/default/files/2025-11/ILO%20Indicators%20of%20Forced%20Labour%202025.pdf",
    "earlier": "https://www.ilo.org/sites/default/files/wcmsp5/groups/public/@asia/@ro-bangkok/documents/publication/wcms_345673.pdf",
}
ILO = [
    ("vulnerability", "Abuse of vulnerability", "Penyalahgunaan kerentanan pekerja"),
    ("deception", "Deception", "Penipuan (janji tidak ditunaikan)"),
    ("movement", "Restriction of movement", "Sekatan pergerakan"),
    ("isolation", "Isolation", "Pengasingan"),
    ("violence", "Physical and sexual violence", "Keganasan fizikal dan seksual"),
    ("threats", "Intimidation and threats", "Ugutan dan ancaman"),
    ("documents", "Retention of identity documents", "Penahanan dokumen pengenalan diri"),
    ("wages", "Withholding of wages", "Penahanan gaji"),
    ("debt", "Debt bondage", "Ikatan hutang"),
    ("conditions", "Abusive working and living conditions", "Keadaan kerja dan penginapan yang menindas"),
    ("overtime", "Excessive overtime", "Kerja lebih masa berlebihan"),
]
ILO_BY_ID = {i: {"id": i, "en": en, "ms": ms} for i, en, ms in ILO}
COERCIVE = {"documents", "threats", "movement", "debt", "violence", "isolation"}

# keyword rules (BM + EN) used on complaint text
FLAG_RULES = {
    "documents": r"pasport|passport|dokumen\w* (?:\w+ )?(?:ditahan|disimpan|dirampas)|identity doc",
    "overtime": r"tiada hari rehat|tanpa hari rehat|no rest day|7 hari seminggu|7 days a week|seven days a week",
    "threats": r"diugut|ugut|threat|ancam|deport|dihantar pulang",
    "debt": r"hutang|yuran (?:ejen|perekrutan)|recruitment (?:fee|agent)|\bdebt",
    "movement": r"tidak dibenarkan keluar|dikurung|not allowed to leave|locked in|cannot leave",
    "violence": r"dipukul|dicederakan|beaten|assault|sexual",
    "deception": r"tidak seperti (?:yang )?dijanjikan|not what .{0,20}promised|ditipu",
    "isolation": r"telefon dirampas|phone (?:was )?confiscated|tidak boleh hubungi keluarga|cannot contact (?:my )?family",
    "conditions": r"asrama sesak|overcrowded|tiada air bersih|no clean water",
}
FLAG_RE = {k: re.compile(v, re.I) for k, v in FLAG_RULES.items()}

STATE_ALIAS = {"kuala lumpur": "W.P. Kuala Lumpur", "wp kuala lumpur": "W.P. Kuala Lumpur", "w.p. kuala lumpur": "W.P. Kuala Lumpur",
               "wilayah persekutuan kuala lumpur": "W.P. Kuala Lumpur", "kl": "W.P. Kuala Lumpur", "penang": "Pulau Pinang",
               "malacca": "Melaka", "labuan": "W.P. Labuan", "wp labuan": "W.P. Labuan", "putrajaya": "W.P. Putrajaya",
               "wp putrajaya": "W.P. Putrajaya", "johor darul takzim": "Johor", "n. sembilan": "Negeri Sembilan"}
SECTOR_KW = [("Pembinaan", "bina|construct"), ("Perladangan", "ladang|plantation|sawit|estet"), ("Restoran & makanan", "restoran|makan|food|f&b|katering|cafe|kafe"),
             ("Pengangkutan & logistik", "logistik|angkut|transport|kargo"), ("Runcit & borong", "runcit|retail|borong|pasar raya"),
             ("Elektrik & elektronik", "elektr|electr"), ("Pembuatan", "kilang|manufact|buatan|pembuatan"),
             ("Perkhidmatan", "perkhidmatan|service|pembersih|clean|keselamatan|security")]
CAT_KW = [("Gaji tidak dibayar", r"gaji|wage|salary|upah"), ("Pemberhentian tidak adil", r"berhenti|dismiss|terminat|buang kerja"),
          ("Caruman KWSP/PERKESO tidak dibayar", r"kwsp|perkeso|epf|socso|caruman"), ("Kerja lebih masa tidak dibayar", r"lebih masa|overtime"),
          ("Keselamatan dan kesihatan tempat kerja", r"keselamatan|safety|osh|kemalangan|accident"), ("Cuti dan hak lain", r"cuti|leave"),
          ("Diskriminasi atau gangguan", r"diskrim|ganggu|harass"), ("Kontrak dan dokumen", r"kontrak|contract|dokumen")]

TH = {"jtk": (65, 30), "jkkp": (50, 25)}   # (tinggi, sederhana) score thresholds per agency
_cache = {}


# ---------- loading and normalising ----------
def _static(name):
    p = os.path.join(DATA, f"{name}.json")
    if not os.path.exists(p):
        raise HTTPException(503, "Data sintetik belum dijana. Jalankan app/data/warning/generate.py")
    m = os.path.getmtime(p)
    if _cache.get(name, (None,))[0] != m:
        with open(p, encoding="utf-8") as f:
            _cache[name] = (m, json.load(f))
    return _cache[name][1]


def norm_name(s):
    s = re.sub(r"\b(sdn|bhd|berhad|enterprise|ent|pte|ltd|plt)\b\.?", " ", str(s or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def norm_state(s):
    t = str(s or "").strip()
    if t in STATES:
        return t
    k = t.lower().replace("  ", " ")
    if k in STATE_ALIAS:
        return STATE_ALIAS[k]
    for st in STATES:
        if st.lower() == k:
            return st
    return ""


def norm_sector(s):
    t = str(s or "").strip()
    if t in SECTORS:
        return t
    for sec, kw in SECTOR_KW:
        if re.search(kw, t.lower()):
            return sec
    return t or ""


def norm_cat(cat, text):
    c = str(cat or "")
    for name, kw in CAT_KW:
        if re.search(kw, c.lower()):
            return name
    for name, kw in CAT_KW[:1] + CAT_KW[2:4]:
        if re.search(kw, str(text).lower()) and re.search(r"belum|tidak|tak |unpaid|not (?:been )?paid|tak masuk", str(text).lower()):
            return name
    return c or "Lain-lain"


def detect_flags(text):
    return {k for k, rx in FLAG_RE.items() if rx.search(text or "")}


def agency_group(a):
    a = str(a or "").lower()
    return "jtk" if a.startswith("jtk") else a


def _agency_for(cat, state):
    if cat.startswith("Keselamatan"):
        return "jkkp"
    if cat.startswith("Caruman"):
        return "perkeso"
    return {"Sabah": "jtksbh", "Sarawak": "jtkswk"}.get(state, "jtksm")


class Snap:
    """All records for one request, with dates shifted so synthetic data ends today."""

    def __init__(self, today=None):
        self.today = today or date.today()
        meta = _static("meta")
        shift = (self.today - date.fromisoformat(meta["generated_for_end"])).days
        self.meta = meta
        self.entities = {}
        for e in _static("employers"):
            self.entities[e["id"]] = {**e, "synthetic": True}
        self.by_name = {}
        for e in self.entities.values():
            for n in [e["name"], *e.get("aliases", [])]:
                self.by_name[norm_name(n)] = e["id"]
        self.complaints, self.accidents, self.posts = [], [], []
        for c in _static("complaints"):
            ago = (self.today - (date.fromisoformat(c["date"]) + timedelta(days=shift))).days
            r = {**c, "ago": ago, "date": (self.today - timedelta(days=ago)).isoformat(), "eid": c["employer_id"], "new": False,
                 "flags": set(c.get("flags", [])) | detect_flags(c["text"]), "agency": c["agency"]}
            self.complaints.append(r)
        for a in _static("accidents"):
            ago = (self.today - (date.fromisoformat(a["date"]) + timedelta(days=shift))).days
            self.accidents.append({**a, "ago": ago, "date": (self.today - timedelta(days=ago)).isoformat(), "eid": a["employer_id"]})
        for p in _static("sentiment"):
            ago = (self.today - (date.fromisoformat(p["date"]) + timedelta(days=shift))).days
            self.posts.append({**p, "ago": ago, "date": (self.today - timedelta(days=ago)).isoformat(), "eid": p.get("employer_id")})
        self._load_runtime()
        self._groups()

    # new complaints written by the Smart complaints feature
    def _load_runtime(self):
        self.new_count = 0
        if not os.path.exists(RUNTIME):
            return
        with open(RUNTIME, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        for i, ln in enumerate(lines):
            try:
                j = json.loads(ln)
                d = date.fromisoformat(str(j.get("created") or "")[:10])
            except (ValueError, TypeError):
                continue
            if not isinstance(j, dict):
                continue
            ago = max(0, (self.today - d).days)
            text = str(j.get("text") or "")
            facts = j.get("facts") if isinstance(j.get("facts"), (dict, list)) else {}
            ftxt = " ".join(str(v) for v in (facts.values() if isinstance(facts, dict) else facts) if isinstance(v, (str, int)))
            state = norm_state(j.get("state"))
            cat = norm_cat(j.get("category"), text)
            eid = self._resolve(j.get("employer"), state, norm_sector(j.get("sector")))
            flags = detect_flags(text + " " + ftxt) | ({"wages"} if cat == WAGE else set())
            workers = facts.get("workers") if isinstance(facts, dict) and isinstance(facts.get("workers"), int) else 1
            self.complaints.append({
                "id": str(j.get("ref") or f"BARU-{i + 1}"), "date": d.isoformat(), "time": str(j.get("created"))[11:16], "ago": ago, "category": cat,
                "agency": str(j.get("agency") or _agency_for(cat, state)).lower(), "state": state, "district": "", "sector": norm_sector(j.get("sector")),
                "employer_id": eid, "eid": eid, "employer": str(j.get("employer") or ""), "workers": workers, "lang": j.get("lang") or "ms",
                "text": text, "flags": flags, "source": "baru", "new": True})
            self.new_count += 1

    def _resolve(self, name, state, sector):
        n = norm_name(name)
        if not n:
            return None
        if n in self.by_name:
            return self.by_name[n]
        toks = set(n.split())
        best, score = None, 0
        for k, eid in self.by_name.items():
            kt = set(k.split())
            if len(toks) >= 2 and len(kt) >= 2:
                s = len(toks & kt) / len(toks | kt)
                if s > score:
                    best, score = eid, s
        if best and score >= 0.75:
            return best
        eid = "X-" + n.replace(" ", "-")
        if eid not in self.entities:
            self.entities[eid] = {"id": eid, "name": str(name).strip(), "state": state, "district": "", "sector": sector, "director": None,
                                  "address": None, "parent": None, "size": None, "synthetic": False}
        self.by_name[n] = eid
        return eid

    # entity resolution: employers linked by the same director, address or parent company
    def _groups(self):
        parent = {e: e for e in self.entities}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        keys = defaultdict(list)
        for e in self.entities.values():
            for typ in ("director", "address", "parent"):
                v = norm_name(e.get(typ))
                if v:
                    keys[(typ, v)].append((e["id"], e[typ]))
        self.links = []
        for (typ, _), mem in keys.items():
            for (a, val), (b, _) in zip(mem, mem[1:]):
                parent[find(a)] = find(b)
                self.links.append({"a": a, "b": b, "type": typ, "value": val})
        comp = defaultdict(list)
        for e in self.entities:
            comp[find(e)].append(e)
        self.groups = {}
        self.group_of = {}
        for mem in comp.values():
            if len(mem) > 1:
                gid = "G-" + sorted(mem)[0]
                self.groups[gid] = sorted(mem)
                for m in mem:
                    self.group_of[m] = gid

    def unit(self, eid):
        return self.group_of.get(eid) or eid

    def unit_members(self, u):
        return self.groups.get(u) or [u]

    def ename(self, eid):
        return self.entities[eid]["name"] if eid in self.entities else ""


# ---------- helpers ----------
def inwin(r, days, off=0):
    return off <= r["ago"] < off + days


def stats(n, hist, days):
    span = max(HIST - days, 7)
    exp = hist / span * days
    return {"observed": n, "expected": round(exp, 2), "ratio": round(n / max(exp, 0.5), 1), "z": round((n - exp) / math.sqrt(exp + 1), 1)}


def state_phrase(states, lang="ms"):
    c = Counter(s for s in states if s)
    if not c:
        return "lokasi tidak dinyatakan" if lang == "ms" else "unspecified location"
    tot = sum(c.values())
    top = c.most_common()
    if top[0][1] / tot >= 0.8:
        return top[0][0]
    if len(top) == 2:
        return f"{top[0][0]} {'dan' if lang == 'ms' else 'and'} {top[1][0]}"
    return "beberapa negeri" if lang == "ms" else "several states"


def sev_rank(s):
    return {"tinggi": 3, "sederhana": 2, "pantau": 1}.get(s, 0)


def forced_labour(recs):
    """Transparent rule: >=2 distinct non-wage ILO indicators, at least one of them coercive."""
    ind = Counter(f for r in recs for f in r["flags"])
    other = {f for f in ind if f != "wages"}
    return len(other) >= 2 and bool(other & COERCIVE), ind


def ind_list(ind):
    return [{**ILO_BY_ID[k], "count": v, "coercive": k in COERCIVE} for k, v in sorted(ind.items(), key=lambda kv: -kv[1]) if k in ILO_BY_ID]


# ---------- alerts ----------
def build_alerts(s, days=14):
    alerts = []
    wage = [c for c in s.complaints if c["category"] == WAGE and c["eid"]]
    used = set()      # complaint ids already explained by a cluster alert
    used_acc = set()

    # 1. clusters of unpaid-wage complaints against one employer or a group of related employers
    by_unit = defaultdict(list)
    for c in wage:
        if inwin(c, days):
            by_unit[s.unit(c["eid"])].append(c)
    for u, recs in by_unit.items():
        emps = {c["eid"] for c in recs}
        if not ((len(emps) >= 2 and len(recs) >= 5) or len(recs) >= 8):
            continue
        hist = sum(1 for c in wage if s.unit(c["eid"]) == u and c["ago"] >= days)
        st = stats(len(recs), hist, days)
        if st["z"] < 2.5:
            continue
        fl, ind = forced_labour(recs)
        states = [c["state"] for c in recs]
        sp, spe = state_phrase(states), state_phrase(states, "en")
        k, n = len(emps), len(recs)
        if k > 1:
            ms = f"Amaran: {n} aduan gaji tidak dibayar terhadap {k} majikan berkaitan di {sp} dalam {days} hari."
            en = f"Alert: {n} unpaid-wage complaints against {k} related employers in {spe} in {days} days."
        else:
            ms = f"Amaran: {n} aduan gaji tidak dibayar terhadap {s.ename(next(iter(emps)))} di {sp} dalam {days} hari."
            en = f"Alert: {n} unpaid-wage complaints against {s.ename(next(iter(emps)))} in {spe} in {days} days."
        if fl:
            ms += " Petunjuk buruh paksa dikesan."
            en += " Possible forced-labour indicators detected."
        used |= {c["id"] for c in recs}
        action = f"Cadangan: pemeriksaan bersama JTK ke atas {k} majikan; semak rekod gaji, penginapan dan dokumen pekerja."
        if fl:
            action += " Nilai petunjuk buruh paksa ILO dan rujuk kepada pihak berkuasa yang berkaitan."
        alerts.append(_alert(s, f"gaji-{u}", "kluster-gaji", "tinggi" if fl else "sederhana", recs, [], [], days, ms, en, st, fl, ind, "jtk", action, u))

    # 2. sectors where unpaid-wage complaints rise (cluster complaints removed first)
    resid = [c for c in wage if c["id"] not in used and c["sector"]]
    for sec in {c["sector"] for c in resid}:
        rs = [c for c in resid if c["sector"] == sec]
        win = [c for c in rs if inwin(c, days)]
        st = stats(len(win), sum(1 for c in rs if c["ago"] >= days), days)
        if len(win) >= 8 and st["ratio"] >= 2 and st["z"] >= 3:
            sp, spe = state_phrase([c["state"] for c in win]), state_phrase([c["state"] for c in win], "en")
            ms = (f"Amaran: aduan gaji tidak dibayar dalam sektor {sec} meningkat {st['ratio']:g} kali ganda "
                  f"({len(win)} aduan dalam {days} hari, jangkaan {st['expected']:.0f}) di {sp}.")
            en = (f"Alert: unpaid-wage complaints in the {sec} sector are {st['ratio']:g}x the usual level "
                  f"({len(win)} in {days} days, about {st['expected']:.0f} expected) in {spe}.")
            fl, ind = forced_labour(win)
            posts = [p for p in s.posts if inwin(p, days) and p["topic"] == "gaji" and p["sentiment"] == "negatif" and not p["eid"]
                     and p["state"] in {c["state"] for c in win}]
            sev = "tinggi" if st["ratio"] >= 4 and len(win) >= 25 else "sederhana"
            alerts.append(_alert(s, f"sektor-{re.sub('[^a-z]+', '-', sec.lower())}", "sektor-gaji", sev, win, [], posts, days, ms, en, st, fl, ind, "jtk",
                                 f"Cadangan: kempen pematuhan dan pemeriksaan sampel majikan dalam sektor {sec}.", None))

    # 3. accident clusters for JKKP (30-day window at least, accidents are rarer than complaints)
    aw = max(days, 30)
    accs = [a for a in s.accidents if a["eid"]]
    by_unit = defaultdict(list)
    for a in accs:
        if inwin(a, aw):
            by_unit[s.unit(a["eid"])].append(a)
    for u, recs in by_unit.items():
        fatal = sum(1 for a in recs if a["severity"] == "maut")
        if len(recs) < 3 and fatal < 2:
            continue
        hist = sum(1 for a in accs if s.unit(a["eid"]) == u and a["ago"] >= aw)
        st = stats(len(recs), hist, aw)
        if st["z"] < 2.5:
            continue
        emps = {a["eid"] for a in recs}
        sp, spe = state_phrase([a["state"] for a in recs]), state_phrase([a["state"] for a in recs], "en")
        fm = f" ({fatal} maut)" if fatal else ""
        fe = f" ({fatal} fatal)" if fatal else ""
        if len(emps) > 1:
            ms = f"Amaran: {len(recs)} kemalangan di tempat kerja{fm} melibatkan {len(emps)} majikan berkaitan di {sp} dalam {aw} hari."
            en = f"Alert: {len(recs)} workplace accidents{fe} involving {len(emps)} related employers in {spe} in {aw} days."
        else:
            nm = s.ename(next(iter(emps)))
            ms = f"Amaran: {len(recs)} kemalangan di tempat kerja{fm} di {nm} ({sp}) dalam {aw} hari."
            en = f"Alert: {len(recs)} workplace accidents{fe} at {nm} ({spe}) in {aw} days."
        sev = "tinggi" if fatal >= 2 or len(recs) >= 5 else "sederhana"
        used_acc |= {a["id"] for a in recs}
        posts = [p for p in s.posts if inwin(p, aw) and p["eid"] in set(s.unit_members(u))]
        alerts.append(_alert(s, f"kemalangan-{u}", "kemalangan", sev, [], recs, posts, aw, ms, en, st, False, Counter(), "jkkp",
                             "Cadangan: pemeriksaan JKKP ke atas tapak kerja berkaitan; semak langkah keselamatan dan laporan kemalangan.", u))

    # 4. accident spikes by state + sector (cluster accidents removed first)
    resid = [a for a in s.accidents if a["id"] not in used_acc]
    for key in {(a["state"], a["sector"]) for a in resid}:
        rs = [a for a in resid if (a["state"], a["sector"]) == key]
        win = [a for a in rs if inwin(a, aw)]
        st = stats(len(win), sum(1 for a in rs if a["ago"] >= aw), aw)
        if len(win) >= 5 and st["ratio"] >= 2.5 and st["z"] >= 3.5:
            ms = f"Amaran: kemalangan sektor {key[1]} di {key[0]} meningkat ({len(win)} dalam {aw} hari, jangkaan {st['expected']:.0f})."
            en = f"Alert: accidents in the {key[1]} sector in {key[0]} are rising ({len(win)} in {aw} days, about {st['expected']:.0f} expected)."
            alerts.append(_alert(s, f"kemalangan-{re.sub('[^a-z]+', '-', (key[0] + key[1]).lower())}", "kemalangan", "sederhana", [], win, [], aw, ms, en, st,
                                 False, Counter(), "jkkp", "Cadangan: pemantauan JKKP bagi sektor dan negeri ini.", None))

    # 5. negative public sentiment by topic, posts about alerted employers removed first
    linked = {m for a in alerts for m in a["employer_ids"]}
    neg = [p for p in s.posts if p["sentiment"] == "negatif" and p["eid"] not in linked]
    for topic in {p["topic"] for p in neg}:
        ps = [p for p in neg if p["topic"] == topic]
        win = [p for p in ps if inwin(p, days)]
        st = stats(len(win), sum(1 for p in ps if p["ago"] >= days), days)
        if len(win) >= 8 and st["ratio"] >= 2 and st["z"] >= 3 and not any(a["type"] == "sektor-gaji" and topic == "gaji" for a in alerts):
            sp, spe = state_phrase([p["state"] for p in win]), state_phrase([p["state"] for p in win], "en")
            ms = f"Pemantauan: hantaran negatif tentang '{topic}' meningkat ({len(win)} dalam {days} hari, jangkaan {st['expected']:.0f}) di {sp}."
            en = f"Watch: negative posts about '{topic}' are rising ({len(win)} in {days} days, about {st['expected']:.0f} expected) in {spe}."
            alerts.append(_alert(s, f"sentimen-{topic}", "sentimen", "pantau", [], [], win, days, ms, en, st, False, Counter(), "jtk",
                                 "Cadangan: pantau aduan rasmi dan hubungi pegawai negeri berkaitan.", None))
    alerts.sort(key=lambda a: (-sev_rank(a["severity"]), -a["forced_labour"], -a["stats"]["z"]))
    return alerts


def _alert(s, aid, typ, sev, comps, accs, posts, days, ms, en, st, fl, ind, agency, action, unit):
    emps = sorted({r["eid"] for r in [*comps, *accs] if r["eid"]})
    states = [r["state"] for r in [*comps, *accs, *posts] if r["state"]]
    allr = [*comps, *accs]
    return {
        "id": aid, "type": typ, "severity": sev, "state": state_phrase(states), "states": [k for k, _ in Counter(states).most_common()],
        "sector": allr[0]["sector"] if allr and len({r["sector"] for r in allr}) == 1 else "",
        "agency": agency, "agencies": [agency], "days": days, "title_ms": ms, "title_en": en, "forced_labour": bool(fl),
        "counts": {"complaints": len(comps), "accidents": len(accs), "fatal": sum(1 for a in accs if a["severity"] == "maut"),
                   "employers": len(emps), "workers": sum(int(c.get("workers") or 0) for c in comps) or sum(a.get("workers_hurt", 0) for a in accs),
                   "posts": len(posts), "new": sum(1 for c in comps if c["new"])},
        "indicators": ind_list(ind), "stats": st, "employer_ids": emps, "group_id": unit if unit and unit.startswith("G-") else None,
        "latest": max([r["date"] for r in [*allr, *posts]] or [""]), "action": action,
        "_complaints": comps, "_accidents": accs, "_posts": posts,
    }


def public(a):
    return {k: v for k, v in a.items() if not k.startswith("_")}


# ---------- scoring and ranking ----------
def risk_rows(s, agency, days, alerts):
    """Transparent score: every point comes from a listed reason."""
    rows = {}
    cl = defaultdict(list)
    for a in alerts:
        for e in (s.unit_members(a["group_id"]) if a["group_id"] else a["employer_ids"]):
            cl[e].append(a)
    rows = {}

    def R(eid):
        return rows.setdefault(eid, {"comp": [], "acc": [], "posts": []})

    for c in s.complaints:
        if c["eid"] and inwin(c, days) and c["category"].startswith("Keselamatan") == (agency == "jkkp"):
            if agency == "jkkp" or not c["category"].startswith("Caruman"):
                R(c["eid"])["comp"].append(c)
    for a in s.accidents:
        if agency == "jkkp" and a["eid"] and inwin(a, days):
            R(a["eid"])["acc"].append(a)
    for p in s.posts:
        if p["eid"] and p["sentiment"] == "negatif" and inwin(p, days) and (p["topic"] == "keselamatan") == (agency == "jkkp"):
            R(p["eid"])["posts"].append(p)
    out = []
    for eid, r in rows.items():
        e = s.entities[eid]
        reasons = []

        def add(text, pts):
            if pts > 0:
                reasons.append({"text": text, "points": round(pts, 1)})

        comp, accs, posts = r["comp"], r["acc"], r["posts"]
        if agency == "jtk":
            w = [c for c in comp if c["category"] == WAGE]
            add(f"{len(w)} aduan gaji tidak dibayar dalam {days} hari (3 mata setiap satu, maksimum 30)", min(30, 3 * len(w)))
            oth = len(comp) - len(w)
            add(f"{oth} aduan lain (1 mata setiap satu, maksimum 6)", min(6, oth))
            fl = Counter(f for c in comp for f in c["flags"] if f != "wages")
            add("Petunjuk ILO: " + ", ".join(ILO_BY_ID[k]["ms"] for k in fl) + " (6 mata setiap petunjuk, maksimum 36)" if fl else "", min(36, 6 * len(fl)))
            wk = sum(int(c.get("workers") or 0) for c in w)
            add(f"{wk} pekerja terjejas (1 mata setiap 10 pekerja, maksimum 10)", min(10, wk / 10))
            add(f"{sum(1 for c in comp if c['ago'] < 7)} aduan dalam 7 hari terakhir (1 mata setiap satu, maksimum 5)", min(5, sum(1 for c in comp if c["ago"] < 7)))
            add(f"{len(posts)} hantaran awam negatif menyebut majikan ini (1 mata setiap satu, maksimum 5)", min(5, len(posts)))
            ca = [a for a in (cl.get(eid) or []) if a["type"] == "kluster-gaji"]
            if ca:
                add(f"Majikan berkaitan dengan kluster aduan ({ca[0]['counts']['employers']} majikan, {ca[0]['counts']['complaints']} aduan)", 20)
                if any(a["forced_labour"] for a in ca):
                    add("Kluster mempunyai petunjuk buruh paksa ILO", 10)
        else:
            fa = sum(1 for a in accs if a["severity"] == "maut")
            pa = sum(1 for a in accs if a["severity"] == "parah")
            ra = sum(1 for a in accs if a["severity"] == "ringan")
            add(f"{fa} kemalangan maut (15 mata setiap satu, maksimum 45)", min(45, 15 * fa))
            add(f"{pa} kemalangan parah (7 mata setiap satu, maksimum 28)", min(28, 7 * pa))
            add(f"{ra} kemalangan ringan (2 mata setiap satu, maksimum 8)", min(8, 2 * ra))
            add(f"{len(comp)} aduan keselamatan (3 mata setiap satu, maksimum 9)", min(9, 3 * len(comp)))
            if len(accs) >= 2:
                add("Kemalangan berulang (2 atau lebih)", 5)
            add(f"{len(posts)} hantaran awam negatif (2 mata setiap satu, maksimum 4)", min(4, 2 * len(posts)))
            ca = [a for a in (cl.get(eid) or []) if a["type"] == "kemalangan"]
            if ca:
                add(f"Majikan berkaitan dengan kluster kemalangan ({ca[0]['counts']['employers']} majikan, {ca[0]['counts']['accidents']} kemalangan)", 15)
        reasons = [x for x in reasons if x["text"]]
        score = min(100, round(sum(x["points"] for x in reasons)))
        if score <= 0:
            continue
        rel = [{"id": m, "name": s.ename(m)} for m in s.unit_members(s.unit(eid)) if m != eid] if s.unit(eid) in s.groups else []
        aids = [a["id"] for a in (cl.get(eid) or []) if a["type"] in ("kluster-gaji", "kemalangan")]
        out.append({"employer_id": eid, "employer": e["name"], "state": e["state"], "district": e.get("district") or "", "sector": e["sector"],
                    "group_id": s.group_of.get(eid), "related": rel, "score": score,
                    "level": "tinggi" if score >= TH[agency][0] else "sederhana" if score >= TH[agency][1] else "rendah", "reasons": reasons,
                    "complaints": len(comp), "accidents": len(accs), "new": sum(1 for c in comp if c["new"]), "alert_ids": aids,
                    "synthetic": e.get("synthetic", True)})
    out.sort(key=lambda x: (-x["score"], x["employer"]))
    for i, x in enumerate(out, 1):
        x["rank"] = i
    return out


# ---------- filtering / aggregation ----------
def match(r, state, sector, agency, has_agency=True):
    if state and r.get("state") != state:
        return False
    if sector and r.get("sector") != sector:
        return False
    if agency and has_agency and agency_group(r.get("agency")) != agency:
        return False
    return True


def alert_matches(a, state, sector, agency):
    return (not state or state in a["states"]) and (not sector or a["sector"] == sector or not a["sector"]) and (not agency or a["agency"] == agency)


def clean_agency(a):
    a = (a or "").lower()
    return a if a in ("jtk", "jkkp", "perkeso") else ""


def weekly(recs, weeks=13):
    out = [0] * weeks
    for r in recs:
        k = r["ago"] // 7
        if 0 <= k < weeks:
            out[weeks - 1 - k] += 1
    return out


def overview(days=14, state="", sector="", agency=""):
    s = Snap()
    state, sector, agency = norm_state(state), norm_sector(sector) if sector else "", clean_agency(agency)
    days = max(1, min(HIST, int(days)))
    alerts = build_alerts(s, 14 if days < 14 else days)
    comp = [c for c in s.complaints if match(c, state, sector, agency)]
    acc = [a for a in s.accidents if match(a, state, sector, "jkkp" if agency in ("jkkp", "") else "-")]
    posts = [p for p in s.posts if match(p, state, "", "", False)]
    cw, cp = [c for c in comp if inwin(c, days)], [c for c in comp if inwin(c, days, days)]
    aw, ap = [a for a in acc if inwin(a, days)], [a for a in acc if inwin(a, days, days)]
    nw = [p for p in posts if p["sentiment"] == "negatif" and inwin(p, days)]
    pw = [p for p in posts if inwin(p, days)]
    pp = [p for p in posts if inwin(p, days, days)]
    fl_c = [c for c in cw if (c["flags"] - {"wages"}) & COERCIVE]
    sel_alerts = [a for a in alerts if alert_matches(a, state, sector, agency)]
    rank_j = risk_rows(s, "jtk", max(days, 14), alerts)

    def pct(a, b):
        return round((a - b) / b * 100) if b else None

    states_out = []
    for st in STATES:
        sc = [c for c in s.complaints if c["state"] == st and inwin(c, days) and match(c, "", sector, agency)]
        sa = [a for a in s.accidents if a["state"] == st and inwin(a, days) and match(a, "", sector, "jkkp" if agency in ("jkkp", "") else "-")]
        sp = [p for p in s.posts if p["state"] == st and p["sentiment"] == "negatif" and inwin(p, days)]
        al = [a for a in alerts if st in a["states"] and alert_matches(a, "", sector, agency)]
        top = max([sev_rank(a["severity"]) for a in al] or [0])
        level = {3: "tinggi", 2: "sederhana", 1: "pantau", 0: "normal"}[top]
        states_out.append({"name": st, "complaints": len(sc), "accidents": len(sa), "neg_posts": len(sp), "alerts": len(al), "level": level,
                           "alert_ids": [a["id"] for a in al]})
    sec_rows = []
    for sec in SECTORS:
        cur = sum(1 for c in comp if c["sector"] == sec and c["category"] == WAGE and inwin(c, days))
        prev = sum(1 for c in comp if c["sector"] == sec and c["category"] == WAGE and inwin(c, days, days))
        sec_rows.append({"sector": sec, "wage": cur, "previous": prev})
    new_in = [c for c in comp if c["new"] and inwin(c, days)]
    daily_n = min(days, 30)
    d_lab = [(s.today - timedelta(days=k)).isoformat() for k in range(daily_n - 1, -1, -1)]
    wk_lab = [(s.today - timedelta(days=7 * k + 6)).isoformat() for k in range(12, -1, -1)]
    return {
        "label": LABEL, "today": s.today.isoformat(), "days": days, "filters": {"state": state, "sector": sector, "agency": agency},
        "kpis": {
            "complaints": {"value": len(cw), "previous": len(cp), "change_pct": pct(len(cw), len(cp))},
            "wage_complaints": {"value": sum(1 for c in cw if c["category"] == WAGE), "previous": sum(1 for c in cp if c["category"] == WAGE)},
            "alerts": {"value": len(sel_alerts), "high": sum(1 for a in sel_alerts if a["severity"] == "tinggi")},
            "forced_labour": {"complaints": len(fl_c), "employers": len({c["eid"] for c in fl_c if c["eid"]}),
                              "alerts": sum(1 for a in sel_alerts if a["forced_labour"])},
            "accidents": {"value": len(aw), "previous": len(ap), "fatal": sum(1 for a in aw if a["severity"] == "maut")},
            "negative_sentiment": {"value": len(nw), "share_pct": round(100 * len(nw) / len(pw)) if pw else 0, "previous_share_pct":
                                   round(100 * sum(1 for p in pp if p["sentiment"] == "negatif") / len(pp)) if pp else 0},
            "high_risk_workplaces": sum(1 for r in rank_j if r["level"] == "tinggi"),
            "new_complaints": len(new_in),
        },
        "inputs": {"complaints": len(s.complaints), "accidents": len(s.accidents), "posts": len(s.posts), "employers": len(s.entities),
                   "groups": len(s.groups), "history_days": HIST},
        "states": states_out,
        "hotspots": [{"alert_id": a["id"], "state": a["states"][0] if a["states"] else "", "severity": a["severity"], "type": a["type"],
                      "forced_labour": a["forced_labour"], "label": a["title_ms"]} for a in alerts if alert_matches(a, "", sector, agency) and a["states"]],
        "trends": {
            "weekly_labels": wk_lab,
            "weekly_complaints": weekly([c for c in comp if c["category"] != WAGE]), "weekly_wage": weekly([c for c in comp if c["category"] == WAGE]),
            "weekly_accidents": {k: weekly([a for a in acc if a["severity"] == k]) for k in ("maut", "parah", "ringan")},
            "weekly_negative_posts": weekly([p for p in posts if p["sentiment"] == "negatif"]), "weekly_posts": weekly(posts),
            "daily_labels": d_lab,
            "daily_complaints": [sum(1 for c in comp if c["ago"] == k) for k in range(daily_n - 1, -1, -1)],
            "daily_wage": [sum(1 for c in comp if c["ago"] == k and c["category"] == WAGE) for k in range(daily_n - 1, -1, -1)],
        },
        "sectors": sec_rows,
        "alerts": [public(a) for a in sel_alerts],
        "new_complaints_total": s.new_count,
        "meta": {"synthetic_note": LABEL, "boundary": BOUNDARY, "ilo": ILO_SOURCE, "ilo_indicators": [ILO_BY_ID[i] for i, *_ in ILO]},
    }


BOUNDARY = {"name": "geoBoundaries gbOpen, Malaysia ADM1 (simplified)", "url": "https://www.geoboundaries.org/",
            "licence": "geoBoundaries is CC BY 4.0; the MYS ADM1 layer's own licence is ODbL 1.0 (source: OpenStreetMap contributors)",
            "licence_url": "https://www.geoboundaries.org/api/current/gbOpen/MYS/ADM1/"}


# ---------- endpoints ----------
@router.get("/overview")
def api_overview(days: int = Query(14, ge=1, le=90), state: str = "", sector: str = "", agency: str = ""):
    return overview(days, state, sector, agency)


@router.get("/alerts")
def api_alerts(days: int = Query(14, ge=1, le=90)):
    s = Snap()
    return {"label": LABEL, "today": s.today.isoformat(), "alerts": [public(a) for a in build_alerts(s, days)]}


@router.get("/alert/{alert_id}")
def api_alert(alert_id: str, days: int = Query(14, ge=1, le=90)):
    s = Snap()
    a = next((x for x in build_alerts(s, days) if x["id"] == alert_id), None)
    if not a:
        raise HTTPException(404, "Amaran tidak dijumpai")
    members = set(s.unit_members(a["group_id"])) if a["group_id"] else set(a["employer_ids"])
    emps = []
    for m in sorted(members):
        e = s.entities[m]
        emps.append({"id": m, "name": e["name"], "state": e["state"], "district": e.get("district") or "", "sector": e["sector"],
                     "director": e.get("director"), "address": e.get("address"), "parent": e.get("parent"),
                     "complaints": sum(1 for c in a["_complaints"] if c["eid"] == m), "accidents": sum(1 for x in a["_accidents"] if x["eid"] == m)})
    ltxt = {"director": "pengarah sama", "address": "alamat berdaftar sama", "parent": "syarikat induk sama"}
    links = [{**k, "a_name": s.ename(k["a"]), "b_name": s.ename(k["b"]), "label": ltxt[k["type"]]} for k in s.links if k["a"] in members and k["b"] in members]
    comps = sorted(a["_complaints"], key=lambda c: (c["ago"], c["id"]))
    daily = [sum(1 for c in a["_complaints"] if c["ago"] == k) for k in range(a["days"] - 1, -1, -1)]
    return {**public(a), "label": LABEL, "employers": emps, "links": links,
            "complaints": [{k: (sorted(v) if k == "flags" else v) for k, v in c.items() if k not in ("employer_id",)} for c in comps],
            "accidents": sorted(a["_accidents"], key=lambda x: (x["ago"], x["id"])),
            "posts": sorted(a["_posts"], key=lambda x: (x["ago"], x["id"]))[:10],
            "daily_labels": [(s.today - timedelta(days=k)).isoformat() for k in range(a["days"] - 1, -1, -1)], "daily": daily,
            "ilo_source": ILO_SOURCE}


@router.get("/ranking")
def api_ranking(agency: str = Query("jtk"), days: int = Query(30, ge=1, le=90), state: str = "", sector: str = "", limit: int = Query(15, ge=1, le=50)):
    agency = agency.lower()
    if agency not in ("jtk", "jkkp"):
        raise HTTPException(400, "agency mesti jtk atau jkkp")
    s = Snap()
    rows = risk_rows(s, agency, days, build_alerts(s, 14))
    st, sec = norm_state(state), (norm_sector(sector) if sector else "")
    rows = [r for r in rows if (not st or r["state"] == st) and (not sec or r["sector"] == sec)]
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return {"label": LABEL, "agency": agency, "agency_name": AGENCY_NAMES[agency], "days": days, "ranking": rows[:limit],
            "method": f"Skor 0-100 ialah jumlah mata daripada sebab yang disenaraikan. Tinggi: {TH[agency][0]} ke atas. Sederhana: {TH[agency][1]} hingga {TH[agency][0] - 1}."}


