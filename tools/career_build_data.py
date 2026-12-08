"""Assemble app/data/career/*.json from raw downloads (data/raw/career) and the hand-written sources in tools/career_src_*.py.

    .venv\\Scripts\\python tools\\career_build_data.py
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from career_src_skills import SKILLS, TOWNS, STATES, TOWN_ALIASES  # noqa: E402
from career_src_masco import SPEC, FAMILIES  # noqa: E402
from career_src_vacancies import V  # noqa: E402

RAW = os.path.join(ROOT, "data", "raw", "career")
OUT = os.path.join(ROOT, "app", "data", "career")
os.makedirs(OUT, exist_ok=True)


def dump(name, obj):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    print("wrote", name)


skill_ids = {s[0] for s in SKILLS}

# ---------------------------------------------------------------- skills.json
dump("skills.json", {
    "_note": "Kamus kemahiran dan sinonim BM/EN: pemetaan sendiri prototaip ini, bukan taksonomi rasmi.",
    "skills": [{"id": i, "label_ms": ms, "label_en": en, "category": c, "synonyms": syn} for i, ms, en, c, syn in SKILLS],
})

# ---------------------------------------------------------------- towns.json
dump("towns.json", {
    "_note": "Koordinat pusat bandar anggaran (senarai sendiri) untuk anggaran jarak garis lurus sahaja.",
    "towns": [{"name": n, "lat": v[0], "lng": v[1], "state": v[2]} for n, v in TOWNS.items()],
    "states": STATES, "aliases": TOWN_ALIASES,
})

# ---------------------------------------------------------------- masco.json
raw = json.load(open(os.path.join(ROOT, "app", "data", "career", "masco_raw.json"), encoding="utf-8"))
occ = []
for o in raw["occupations"]:
    code = o["code"]
    skills, aliases = [], []
    for prefix, sk, al in SPEC:
        if code.startswith(prefix):
            skills += [s for s in sk if s not in skills]
            aliases += al
    for s in skills:
        assert s in skill_ids, (code, s)
    occ.append({
        "code": code, "title_ms": o["title_ms"], "title_en": re.sub(r"\b(And|Of|The|Not|Elsewhere|Classified|In|For|Or)\b", lambda m: m.group(1).lower(), o["title_en"]).replace("Not Elsewhere Classified", "Not Elsewhere Classified"), "major": code[0],
        "source": f"https://emasco.mohr.gov.my/masco/{code}",
        "titles_ms": o["titles"], "titles_en": o["titles_en"],
        "skills": skills, "aliases": aliases,
    })
fam = [sorted(f) for f in FAMILIES]
dump("masco.json", {
    "_note": "Kod dan tajuk MASCO 2020 (kumpulan unit 4 digit; tajuk 6 digit dari e-MASCO). title_en: penerbitan rasmi MASCO 2020 "
             "(Kementerian Sumber Manusia, 2020). title_ms: portal e-MASCO. Medan 'skills' dan 'aliases' ialah PEMETAAN SENDIRI prototaip "
             "ini (bukan data rasmi MASCO).",
    "sources": ["https://www.dosm.gov.my/uploads/content-downloads/file_20220920110308.pdf", "https://emasco.mohr.gov.my/"],
    "skills_source": "Pemetaan sendiri (bukan data rasmi MASCO)",
    "families": fam, "occupations": occ,
})

# ---------------------------------------------------------------- vacancies.json
vac = []
for n, (title, masco, emp, town, lo, hi, req, nice, days) in enumerate(V, 1):
    assert town in TOWNS, town
    assert masco in {o["code"] for o in occ}, (title, masco)
    for s in req + nice:
        assert s in skill_ids, (title, s)
    assert lo >= 1700, title  # national minimum wage RM1,700 (from 1 Feb 2025)
    vac.append({"id": f"V{n:03d}", "title": title, "masco": masco, "employer": emp, "town": town, "state": TOWNS[town][2],
                "salary_min": lo, "salary_max": hi, "required": req, "nice": nice, "days_ago": days, "type": "Tetap"})
dump("vacancies.json", {
    "_note": "Data contoh (sintetik), bukan iklan sebenar MyFutureJobs. Majikan rekaan. Julat gaji munasabah (anggaran sendiri). "
             "'days_ago' ialah umur iklan relatif kepada hari ini.",
    "real_search": "https://www.myfuturejobs.gov.my/", "vacancies": vac,
})

# ---------------------------------------------------------------- institutes.json
txt = open(os.path.join(RAW, "pages", "adtec.txt"), encoding="utf-8").read()
body = txt[txt.index("ALAMAT|") + 7: txt.index("Peta Laman|")]
body = re.sub(r"KAMPUS\s*\|\s*", "KAMPUS ", body)
parts = re.split(r"\| (?=(?:ADTEC JTM KAMPUS|INSTITUT TEKNIKAL JEPUN|INSTITUT TEKNOLOGI AUTOMOTIF))", body)
TOWN_OF = {"BATU PAHAT": "Batu Pahat", "SHAH ALAM": "Shah Alam", "KULIM": "Kulim", "KEMAMAN": "Kemaman", "TAIPING": "Taiping", "BINTULU": "Bintulu",
           "JERANTUT": "Jerantut", "SERIAN": "Serian", "KUALA LUMPUR": "Kuala Lumpur", "KOTA BHARU": "Kota Bharu", "KUALA TERENGGANU": "Kuala Terengganu",
           "KUANTAN": "Kuantan", "JITRA": "Jitra", "IPOH": "Ipoh", "BUKIT KATIL": "Ayer Keroh", "PASIR GUDANG": "Pasir Gudang", "KANGAR": "Kangar",
           "PEDAS": "Pedas", "TANGKAK": "Tangkak", "LABUAN": "Labuan", "KOTA KINABALU": "Kota Kinabalu", "KOTA SAMARAHAN": "Kota Samarahan",
           "KEPALA BATAS": "Kepala Batas", "KUALA LANGAT": "Banting", "SELANDAR": "Selandar", "MERSING": "Mersing", "MARANG": "Marang", "MIRI": "Miri",
           "SANDAKAN": "Sandakan", "PERAI": "Perai", "NIBONG TEBAL": "Nibong Tebal", "SENAI": "Senai"}
inst = []
for p in parts:
    p = p.strip()
    m = re.match(r"(.+?)\| (https?://\S+)\s*\| (.+?)\| Tel ?: ?\|? ?([^|]*)", p)
    name = re.split(r"\|", p)[0].strip()
    name = re.sub(r"\s+", " ", name)
    if name.startswith("INSTITUT TEKNIKAL JEPUN"):
        town, short = "Simpan Ampat" if False else "Simpang Ampat", "JMTI"
    elif name.startswith("INSTITUT TEKNOLOGI AUTOMOTIF"):
        town, short = "Alor Gajah", "PROTON Institute (ADTEC Melaka)"
    else:
        key = name.replace("ADTEC JTM KAMPUS", "").strip()
        town = TOWN_OF.get(key)
        short = "ADTEC JTM Kampus " + key.title()
    if not town or town not in TOWNS:
        print("!! unknown institute", name, town)
        continue
    url = re.search(r"(https?://[^\s|]+)", p)
    addr = re.search(r"\| ((?:NO\.|LOT|KM|JALAN|BANDAR|PT |PAYOH|KAMPUNG|PENGKALAN|KAWASAN|PADANG|10,|59 ,|\d)[^|]+?)\| Tel", p)
    tel = re.search(r"Tel ?: ?\|? ?([0-9][0-9 /,\-+]*)", p)
    rec = {"id": re.sub(r"\W+", "-", short.lower()).strip("-"), "name": name.title().replace("Adtec Jtm", "ADTEC JTM").replace("Jmti", "JMTI"),
           "short": short, "town": town, "state": TOWNS[town][2], "address": addr.group(1).strip().title() if addr else None,
           "tel": tel.group(1).strip() if tel else None, "url": url.group(1).rstrip("/") if url else None,
           "lat": TOWNS[town][0], "lng": TOWNS[town][1]}
    if short.startswith("PROTON"):
        rec["name"] = "Institut Teknologi Automotif Termaju PROTON (ADTEC Melaka)"
    if town == "Senai":  # JTM page repeats the Pasir Gudang URL/phone for Senai: likely a copy error, so leave out
        rec["url"] = None; rec["tel"] = None
    inst.append(rec)
dump("institutes.json", {
    "_note": "Institut JTM: ADTEC JTM (dahulu ILP), JMTI dan PROTON Institute. Nama, alamat, telefon dan laman web dari "
             "https://www.jtm.gov.my/2015v3/hubungi-kami/adtec . Bandar dan koordinat ialah anggaran sendiri untuk jarak.",
    "source": "https://www.jtm.gov.my/2015v3/hubungi-kami/adtec",
    "intro_source": "https://www.jtm.gov.my/2015v3/program-sepenuh-masa",
    "institutes": inst,
})
print("institutes", len(inst))

# ---------------------------------------------------------------- courses.json
cat = json.load(open(os.path.join(RAW, "katalog_jtm.json"), encoding="utf-8"))["courses"]
info = {(c["code"], c["institute_raw"]): c for c in json.load(open(os.path.join(RAW, "jtm_courses_raw.json"), encoding="utf-8"))}


def inst_for(raw_name):
    low = raw_name.upper()
    m = re.search(r"KAMPUS ([A-Z ]+?) \(", low)
    if m:
        return next((i for i in inst if i["short"].upper() == "ADTEC JTM KAMPUS " + m.group(1)), None)
    if "JEPUN MALAYSIA" in low:
        return next(i for i in inst if i["short"] == "JMTI")
    if "PROTON" in low:
        return next(i for i in inst if i["short"].startswith("PROTON"))
    return None


NAME_SKILLS = [  # (regex on course name, skills) own mapping
    (r"mekatronik", ["pneumatic_hydraulic", "sensors_control", "troubleshooting", "electronics_basic"]),
    (r"elektronik", ["electronics_basic", "soldering", "troubleshooting"]),
    (r"elektrik pendawaian|elektrik kuasa", ["electrical_wiring", "safety_osh"]),
    (r"instrumen", ["sensors_control", "troubleshooting"]),
    (r"kimpalan", ["welding", "fabrication", "blueprint"]),
    (r"fabrikasi", ["fabrication", "welding", "blueprint"]),
    (r"pemesinan|perkakasan|dai\b|die\b|mould", ["cnc_machining", "metrology", "blueprint"]),
    (r"cadd|rekabentuk produk", ["cad", "blueprint"]),
    (r"penyelenggaraan mekanikal", ["preventive_maintenance", "troubleshooting", "pneumatic_hydraulic"]),
    (r"penyejukbekuan", ["hvac", "troubleshooting"]),
    (r"automotif", ["automotive_service", "troubleshooting"]),
    (r"hibrid|kenderaan elektrik", ["hybrid_ev"]),
    (r"komputer rangkaian|rangkaian komputer", ["networking", "it_support"]),
    (r"komputer \(?sistem|komputer ?\(sistem", ["it_support", "ms_office"]),
    (r"keselamatan siber", ["cybersecurity", "networking"]),
    (r"telekomunikasi", ["networking", "electronics_basic"]),
    (r"jaminan kualiti", ["qc_inspection", "iso_sop", "spc", "metrology"]),
    (r"paip dan sanitari", ["plumbing"]),
    (r"berasaskan kayu|perabot", ["carpentry"]),
    (r"penyelenggaraan bangunan", ["preventive_maintenance", "electrical_wiring"]),
    (r"binaan sivil|sivil dan struktur", ["site_supervision", "blueprint", "surveying"]),
    (r"polimer", ["plastic_injection", "qc_inspection"]),
    (r"pembuatan \(?pemesinan", ["cnc_machining", "metrology", "blueprint"]),
]
DESC_SKILLS = ["plc", "hmi_scada", "robotics", "pneumatic_hydraulic", "sensors_control", "cad", "cnc_machining", "welding",
               "networking", "cybersecurity", "electrical_wiring", "hvac", "smt", "soldering"]
syn = {s[0]: s[4] for s in SKILLS}


def has(sid, text):
    return any(re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text) for w in syn[sid])


courses, seen = [], set()
for c in cat:
    i = inst_for(c["institute"])
    if not i:
        continue
    code = c["name"].split()[0]
    name = re.sub(r"^\S+\s+", "", c["name"]).replace("&amp;", "&").strip()
    key = (code, i["id"])
    if key in seen:
        continue
    seen.add(key)
    d = info.get((code, c["institute"]))
    desc = (d or {}).get("description") or ""
    skills = []
    low = name.lower()
    for rx, sk in NAME_SKILLS:
        if re.search(rx, low):
            skills += [s for s in sk if s not in skills]
    low_d = desc.lower()
    for sid in DESC_SKILLS:
        if sid not in skills and low_d and has(sid, low_d):
            skills.append(sid)
    level = "Diploma" if re.match(r"(?i)diploma", name) else "Sijil"
    courses.append({
        "id": f"{i['id']}:{code}", "code": code, "name": name, "level": level, "institute": i["id"], "mode": "Sepenuh masa",
        "duration": (d or {}).get("duration"), "age_min": (d or {}).get("age_min"), "age_max": (d or {}).get("age_max"),
        "fee_register": c["fee_register"], "fee_study": c["fee_study"],
        "description": desc or None, "careers": (d or {}).get("careers"),
        "skills": skills, "source": (d or {}).get("source") or "https://mohon.tvet.gov.my/awam-kursus/katalog",
        "detail_verified": bool(d),
    })
# Same course code = same national curriculum: share skills found in any campus's description.
by_code = {}
for c in courses:
    by_code.setdefault(c["code"], set()).update(s for s in c["skills"] if s in DESC_SKILLS)
for c in courses:
    c["skills"] += [s for s in sorted(by_code[c["code"]]) if s not in c["skills"]]
dump("courses.json", {
    "_note": "Kursus sepenuh masa JTM dalam Katalog UP_TVET (Ambilan 1/2027). Nama kursus, yuran, tempoh dan syarat umur dari "
             "https://mohon.tvet.gov.my/awam-kursus/katalog . 'skills' ialah pemetaan sendiri (dari nama/penerangan kursus). "
             "Tarikh ambilan TIDAK disimpan di sini: JTM mengambil pelajar sepenuh masa pada Januari dan Julai (jtm.gov.my); "
             "tarikh tepat dalam UI ialah data sintetik untuk demo.",
    "source": "https://mohon.tvet.gov.my/awam-kursus/katalog",
    "intakes": [1, 7], "intake_source": "https://www.jtm.gov.my/2015v3/program-sepenuh-masa",
    "courses": courses,
})
print("courses", len(courses), "with detail", sum(1 for c in courses if c["detail_verified"]))

# ---------------------------------------------------------------- support.json
dump("support.json", {
    "_note": "Fakta agensi disahkan pada laman rasmi; setiap item ada 'source'. Semak semula kadar terkini di laman agensi.",
    "ptpk": {
        "name": "Perbadanan Tabung Pembangunan Kemahiran (PTPK)",
        "what_ms": "Pinjaman latihan kemahiran (PLK-i dan pinjaman TVET) untuk pelajar di institusi latihan awam dan swasta.",
        "employee_ms": "Pekerja yang menjalani latihan semula/peningkatan kemahiran: bayaran balik bermula bulan selepas tamat pengajian, "
                       "caj pentadbiran 1% setahun (baki berkurangan), tempoh bayaran balik maksimum 60 bulan.",
        "school_leaver_ms": "Lepasan sekolah: bayaran balik bermula 6 bulan selepas tamat pengajian, caj pentadbiran 3% setahun, maksimum 120 bulan.",
        "apply_ms": "Mohon melalui portal MyPerkasa TVET.",
        "jtm_note_ms": "Yuran Diploma ADTEC JTM ialah RM3,000 setahun dan pinjaman PTPK boleh dipohon bagi yang layak. Sijil dan Sijil Lanjutan percuma kecuali pelajar tajaan.",
        "url": "https://www.ptpk.gov.my/",
        "sources": ["https://www.malaysia.gov.my/en/personas/ipt-students/mendapatkan-biasiswa-bantuan-kewangan-dan-pinjaman-pendidikan/skills-development-fund-corporation-ptpk",
                    "https://www.jtm.gov.my/2015v3/program-sepenuh-masa"],
        "checked": "2026-12-07",
    },
    "sip": {
        "name": "Sistem Insurans Pekerjaan (SIP / EIS), PERKESO",
        "what_ms": "Skim keselamatan sosial PERKESO di bawah Akta Sistem Insurans Pekerjaan 2017: bantuan kewangan sementara dan sokongan mendapatkan pekerjaan semula bagi pekerja yang hilang kerja.",
        "benefits": [
            {"name_ms": "Elaun Mencari Pekerjaan (EMP)", "detail_ms": "Elaun diterima selama 3 hingga 6 bulan."},
            {"name_ms": "Elaun Bekerja Semula Awal (EBSA)", "detail_ms": "Insentif 25% bagi penerima yang kembali bekerja lebih awal dalam tempoh EMP."},
            {"name_ms": "Elaun Latihan (EL)", "detail_ms": "Elaun harian RM10 hingga RM20 semasa menjalani latihan semula."},
            {"name_ms": "Yuran Latihan (FL)", "detail_ms": "Yuran dibayar terus kepada penyedia latihan, sehingga RM4,000."},
            {"name_ms": "Elaun Pendapatan Berkurang (EPB)", "detail_ms": "Gantian pendapatan bagi mereka yang mempunyai lebih satu majikan dan hilang satu atau lebih pekerjaan."},
        ],
        "eligible_ms": ["Penamatan kerja biasa", "Skim Pemisahan Sukarela (VSS) / Skim Pemisahan Bersama (MSS)", "Penutupan tempat kerja akibat bencana alam",
                        "Penutupan perniagaan atau penghentian operasi", "Pemberhentian secara konstruktif"],
        "ineligible_ms": ["Pemberhentian akibat salah laku pekerja", "Perletakan jawatan secara sukarela", "Persaraan wajib"],
        "note_ms": "PERKESO mengumumkan peningkatan faedah SIP sehingga RM25,000 seorang berkuatkuasa 1 Oktober (Bernama, 18 Okt 2026). Semak butiran dan kadar terkini di PERKESO.",
        "apply_ms": "Mohon di portal LINDUNG KERJAYA PERKESO dan daftar sebagai pencari kerja di MyFutureJobs.",
        "url": "https://www.perkeso.gov.my/",
        "sources": ["https://www.malaysia.gov.my/en/personas/job-seekers/mendapatkan-bantuan-sebagai-pencari-kerja/employment-insurance-scheme-eis-assistance-under-perkeso",
                    "https://newswav.com/article/eis-benefits-rise-to-rm25-000-as-socso-steps-up-support-for-jobseekers-A2610_WNGnss"],
        "checked": "2026-12-07",
    },
    "hrdcorp": {
        "name": "HRD Corp (Perbadanan Pembangunan Sumber Manusia)",
        "what_ms": "Dana levi latihan untuk majikan berdaftar. Individu tidak memohon terus: selepas mendapat kerja, majikan boleh menuntut kos latihan pekerja daripada HRD Corp.",
        "url": "https://hrdcorp.gov.my/",
        "sources": ["https://hrdcorp.gov.my/", "https://www.adtecbp.gov.my/index.php/program/jangka-pendek"],
        "checked": "2026-12-07",
    },
    "tvet": {
        "name": "Pensijilan SKM dan permohonan TVET",
        "what_ms": "Kursus JTM dalam katalog UP_TVET membawa kepada Sijil/Diploma Kemahiran Malaysia (SKM/DKM) yang ditauliahkan JPK. Permohonan sepenuh masa melalui UP_TVET Perdana.",
        "apply_url": "https://mohon.tvet.gov.my/main/perdana",
        "catalog_url": "https://mohon.tvet.gov.my/awam-kursus/katalog",
        "short_course_url": "https://kjp.jims.jtm.gov.my/senarai-kursus",
        "short_course_ms": "ADTEC JTM juga menawarkan kursus jangka pendek (modular, sambilan dan hujung minggu) dalam bidang mekanikal, elektrik, komputer dan multimedia; tarikh bergantung kepada jumlah permohonan.",
        "jpk_url": "https://www.dsd.gov.my/index.php",
        "sources": ["https://www.jtm.gov.my/2015v3/program-sepenuh-masa", "https://www.adtecbp.gov.my/index.php/program/jangka-pendek", "https://mohon.tvet.gov.my/awam-kursus/katalog"],
        "checked": "2026-12-07",
    },
    "myfuturejobs": {"name": "MyFutureJobs (PERKESO)", "url": "https://www.myfuturejobs.gov.my/",
                     "what_ms": "Portal pekerjaan kebangsaan PERKESO. Carian sebenar dan permohonan jawatan dibuat di sini."},
    "full_time_rules_ms": "Kursus sepenuh masa JTM yang disemak: umur 17 hingga 35 tahun dan warganegara Malaysia; yuran Sijil percuma (yuran pendaftaran kira-kira RM700 hingga RM750, tertakluk kepada institut).",
})

