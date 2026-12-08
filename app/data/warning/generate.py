"""Seeded generator for the early-warning dashboard's SYNTHETIC data ("Data sintetik untuk demo").

    .venv\\Scripts\\python app\\data\\warning\\generate.py [--end YYYY-MM-DD] [--out DIR]

Same --end date => byte-identical files. All employers, people, addresses and posts are invented.
The analytics (app/features/warning.py) shifts the dates so the data always ends "today".
"""
import argparse
import json
import os
import random
from datetime import date, timedelta

SEED = 20260607
DAYS = 90
LABEL = "Data sintetik untuk demo"
HERE = os.path.dirname(os.path.abspath(__file__))

STATE_W = {"Selangor": 20, "Johor": 12, "W.P. Kuala Lumpur": 10, "Pulau Pinang": 8, "Perak": 7, "Sabah": 7, "Sarawak": 6,
           "Kedah": 5, "Pahang": 4, "Negeri Sembilan": 4, "Melaka": 3, "Kelantan": 3, "Terengganu": 3, "Perlis": 1,
           "W.P. Labuan": 1, "W.P. Putrajaya": 0.5}
DISTRICTS = {
    "Johor": ["Johor Bahru", "Kulai", "Pasir Gudang", "Iskandar Puteri", "Batu Pahat", "Muar", "Segamat", "Kluang"],
    "Selangor": ["Petaling", "Klang", "Hulu Langat", "Gombak", "Sepang", "Kuala Langat"],
    "W.P. Kuala Lumpur": ["Cheras", "Kepong", "Segambut", "Lembah Pantai"],
    "Pulau Pinang": ["Timur Laut", "Barat Daya", "Seberang Perai Tengah", "Seberang Perai Utara"],
    "Perak": ["Kinta", "Larut Matang", "Manjung", "Kerian"],
    "Sabah": ["Kota Kinabalu", "Sandakan", "Tawau", "Lahad Datu"],
    "Sarawak": ["Kuching", "Miri", "Sibu", "Bintulu"],
    "Kedah": ["Kuala Muda", "Kulim", "Kota Setar", "Langkawi"],
    "Pahang": ["Kuantan", "Temerloh", "Bentong", "Cameron Highlands"],
    "Negeri Sembilan": ["Seremban", "Port Dickson", "Jempol", "Rembau"],
    "Melaka": ["Melaka Tengah", "Alor Gajah", "Jasin"],
    "Kelantan": ["Kota Bharu", "Pasir Mas", "Tanah Merah"],
    "Terengganu": ["Kuala Terengganu", "Kemaman", "Dungun"],
    "Perlis": ["Kangar", "Arau"],
    "W.P. Labuan": ["Labuan"],
    "W.P. Putrajaya": ["Putrajaya"],
}
SECTORS = ["Pembinaan", "Pembuatan", "Perladangan", "Perkhidmatan", "Restoran & makanan", "Pengangkutan & logistik",
           "Runcit & borong", "Elektrik & elektronik"]
SECTOR_NOUN = {"Pembinaan": ["Pembinaan", "Kejuruteraan", "Struktur"], "Pembuatan": ["Pembuatan", "Perabot", "Tekstil", "Pembungkusan"],
               "Perladangan": ["Perladangan", "Sawit", "Estet"], "Perkhidmatan": ["Perkhidmatan", "Pembersihan", "Pengurusan"],
               "Restoran & makanan": ["Makanan", "Restoran", "Katering"], "Pengangkutan & logistik": ["Logistik", "Pengangkutan", "Kargo"],
               "Runcit & borong": ["Runcit", "Borong", "Pasar Raya"], "Elektrik & elektronik": ["Elektronik", "Teknologi", "Komponen"]}
PRE = ["Sri", "Maju", "Bumi", "Harapan", "Cahaya", "Mega", "Jaya", "Utama", "Dunia", "Era", "Gemilang", "Intan", "Kencana",
       "Lestari", "Mewah", "Nusantara", "Orkid", "Perdana", "Raya", "Suria", "Teguh", "Unggul", "Wawasan", "Zamrud", "Anggerik",
       "Bayu", "Delima", "Fajar", "Gading", "Hijau"]
FIRST = ["Ahmad", "Mohd", "Siti", "Nurul", "Wong", "Lee", "Chong", "Tan", "Lim", "Kumar", "Rajendran", "Farah", "Aziz", "Hana", "Ivan", "Jamal", "Kamal", "Lina", "Mira", "Naim", "Omar", "Piri", "Qistina", "Razak", "Salmah", "Tariq", "Umar", "Vimala", "Wani", "Yusri"]
LAST = ["Abdullah", "Bakar", "Chan", "Daud", "Ehsan", "Fong", "Ghani", "Hashim", "Idris", "Jaafar", "Khoo", "Lazim", "Mahmud", "Nasir", "Ooi", "Pillai", "Rahman", "Sulaiman", "Teoh", "Wahab", "Yap", "Zainal", "Arif", "Bahar", "Chew", "Dollah", "Effendi", "Foo", "Gunasegaran", "Halim"]
STREETS = ["Jalan Perindustrian", "Jalan Mawar", "Lorong Industri", "Jalan Tun Razak", "Jalan Kenari", "Jalan Cempaka", "Jalan Rajawali"]

CATS = [("Gaji tidak dibayar", 30), ("Pemberhentian tidak adil", 14), ("Caruman KWSP/PERKESO tidak dibayar", 12),
        ("Kerja lebih masa tidak dibayar", 10), ("Keselamatan dan kesihatan tempat kerja", 10), ("Cuti dan hak lain", 6),
        ("Diskriminasi atau gangguan", 5), ("Kontrak dan dokumen", 5), ("Lain-lain", 8)]
WAGE = "Gaji tidak dibayar"

# ILO indicator ids used in `flags` (11 indicators of forced labour, see warning.py)
ILO = ["vulnerability", "deception", "movement", "isolation", "violence", "threats", "documents", "wages", "debt",
       "conditions", "overtime"]

CAT_TEXT = {
    "Gaji tidak dibayar": [
        ("ms", "Gaji {n} bulan belum dibayar. Majikan asyik janji tetapi tiada bayaran."),
        ("ms", "Gaji bulan lepas tak masuk akaun. Kami {w} orang pekerja menunggu."),
        ("en", "My salary for the past {n} months has not been paid. The employer keeps giving excuses."),
        ("en", "Wages unpaid for {n} months. About {w} workers are affected.")],
    "Pemberhentian tidak adil": [
        ("ms", "Saya diberhentikan tanpa notis selepas {y} tahun bekerja."), ("en", "I was dismissed without notice after {y} years of service.")],
    "Caruman KWSP/PERKESO tidak dibayar": [
        ("ms", "Potongan KWSP ada dalam slip gaji tetapi tiada dalam akaun KWSP saya."),
        ("en", "EPF is deducted on my payslip but never shows up in my EPF account.")],
    "Kerja lebih masa tidak dibayar": [
        ("ms", "Kerja lebih masa setiap hari tetapi bayaran OT tidak dibayar."), ("en", "I work overtime daily and the overtime pay is never paid.")],
    "Keselamatan dan kesihatan tempat kerja": [
        ("ms", "Tiada alat perlindungan diri dan mesin tiada pengadang di tempat kerja."),
        ("en", "No protective equipment and the machines have no guards at my workplace.")],
    "Cuti dan hak lain": [
        ("ms", "Cuti tahunan dan cuti sakit saya tidak dibenarkan."), ("en", "My annual leave and sick leave requests are refused.")],
    "Diskriminasi atau gangguan": [
        ("ms", "Penyelia kerap menghina dan mengganggu pekerja wanita."), ("en", "My supervisor keeps harassing the female workers.")],
    "Kontrak dan dokumen": [
        ("ms", "Majikan tidak beri salinan kontrak kerja."), ("en", "The employer has never given me a copy of my employment contract.")],
    "Lain-lain": [
        ("ms", "Saya ingin bertanya tentang masalah di tempat kerja."), ("en", "I have a problem at work and need advice.")],
}
FLAG_TEXT = {
    "documents": {"ms": "Pasport kami ditahan oleh penyelia.", "en": "The supervisor keeps our passports."},
    "overtime": {"ms": "Kerja 7 hari seminggu, tiada hari rehat.", "en": "We work 7 days a week with no rest day."},
    "threats": {"ms": "Diugut akan dihantar pulang kalau mengadu.", "en": "We are threatened with deportation if we complain."},
    "debt": {"ms": "Gaji dipotong untuk bayar hutang yuran ejen.", "en": "Wages are deducted to repay the recruitment agent's debt."},
    "movement": {"ms": "Tidak dibenarkan keluar dari asrama.", "en": "We are not allowed to leave the hostel."},
    "deception": {"ms": "Kerja dan gaji tidak seperti yang dijanjikan ejen.", "en": "The job and pay are not what the agent promised."},
    "conditions": {"ms": "Asrama sesak dan tiada air bersih.", "en": "The hostel is overcrowded and has no clean water."},
}
ACC_TYPES = [("jatuh dari tempat tinggi", "Pekerja jatuh dari {h} meter semasa bekerja."), ("terkena mesin", "Tangan pekerja tersepit pada mesin."),
             ("tertimpa objek", "Pekerja tertimpa bahan binaan yang jatuh."), ("kebakaran atau letupan", "Kebakaran kecil di kawasan kerja."),
             ("kemalangan kenderaan di tempat kerja", "Pekerja dilanggar forklift di kawasan kerja."),
             ("terkena arus elektrik", "Pekerja terkena renjatan elektrik semasa penyelenggaraan.")]
POSTS = {
    ("gaji", "negatif"): [("ms", "Kawan aku kerja kilang, gaji lambat lagi bulan ni. Tolonglah KESUMA tengok."), ("en", "Wages late again this month at the factory. Anyone else?"),
                          ("ms", "Majikan tak bayar gaji dah dua bulan. Macam mana nak hidup?")],
    ("gaji", "neutral"): [("ms", "Ada sesiapa tahu kadar gaji minimum terkini?"), ("en", "Does anyone know the current minimum wage rate?")],
    ("keselamatan", "negatif"): [("ms", "Tapak bina tu bahaya, tiada jaring keselamatan. Tunggu apa lagi?"), ("en", "That building site has no safety nets. Someone will get hurt.")],
    ("keselamatan", "neutral"): [("ms", "Kursus keselamatan tapak bina hari ini, ramai peserta."), ("en", "Site safety briefing today, good turnout.")],
    ("pekerja asing", "negatif"): [("ms", "Pekerja asing dikurung dalam asrama, kesian tengok."), ("en", "Migrant workers seem locked in a hostel. This isn't right.")],
    ("pengambilan", "positif"): [("ms", "Terima kasih MYFutureJobs, dapat kerja baru minggu ini!"), ("en", "Got a new job through MYFutureJobs this week, thank you!")],
    ("pengambilan", "neutral"): [("ms", "Ada pameran kerjaya hujung minggu ni di pusat bandar."), ("en", "Career fair this weekend downtown.")],
    ("gig", "neutral"): [("ms", "Akta Pekerja Gig baru, siapa dah baca?"), ("en", "Has anyone read the new Gig Workers Act?")],
    ("gig", "negatif"): [("ms", "Rider kena potong komisen lagi, tiada penjelasan."), ("en", "Riders got another commission cut with no explanation.")],
    ("cuti", "positif"): [("ms", "Majikan baru bagi cuti bersalin lebih panjang, bagus!"), ("en", "New employer gives longer maternity leave. Great.")],
    ("lain", "positif"): [("ms", "Pegawai JTK tadi sangat membantu, terima kasih."), ("en", "The labour office officer was very helpful today.")],
    ("lain", "neutral"): [("ms", "Esok cuti umum, ada pekerja shif masih perlu masuk?"), ("en", "Public holiday tomorrow. Do shift workers still have to work?")],
}


def pick_w(rng, pairs):
    tot = sum(w for _, w in pairs)
    x = rng.random() * tot
    for v, w in pairs:
        x -= w
        if x <= 0:
            return v
    return pairs[-1][0]


def agency_for(cat, state):
    if cat.startswith("Keselamatan"):
        return "jkkp"
    if cat.startswith("Caruman"):
        return "perkeso"
    return {"Sabah": "jtksbh", "Sarawak": "jtkswk"}.get(state, "jtksm")


def variant(rng, name):
    short = name.replace(" Sdn Bhd", "")
    return rng.choice([name, name.upper().replace("SDN BHD", "SDN. BHD."), short, short + " Sdn. Bhd."])


def build(end):
    rng = random.Random(SEED)
    emp, used = [], set()

    def add(name, state, district, sector, director, address, parent=None, group=None, size=None):
        e = {"id": f"E{len(emp) + 1:03d}", "name": name, "state": state, "district": district, "sector": sector,
             "director": director, "address": address, "parent": parent, "group": group,
             "size": size or rng.choice([15, 30, 60, 120, 250])}
        emp.append(e)
        used.add(name)
        return e

    seen_a, seen_d = set(), {"Lim Chee Keong", "Rosli bin Hamid", "Wong Siew Lan", "Hasan bin Ibrahim", "Tan Boon Kiat", "Ng Pei Shan", "Lee Mei Ling", "Zulkifli bin Ismail", "Gopal a/l Raman"}

    def addr(state):
        while True:
            a = f"No. {rng.randint(1, 80)}, {rng.choice(STREETS)} {rng.randint(1, 9)}, {rng.choice(DISTRICTS[state])}, {state}"
            if a not in seen_a:
                seen_a.add(a)
                return a

    def director():
        while True:
            d = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            if d not in seen_d:
                seen_d.add(d)
                return d

    # planted groups (related employers). Names are invented.
    jb = "Permata Seri Holdings Sdn Bhd"
    a_j = "No. 18, Jalan Tembaga 3, Kawasan Perindustrian Tebrau, Johor Bahru, Johor"
    j1 = add("Sinar Mutiara Pembinaan Sdn Bhd", "Johor", "Johor Bahru", "Pembinaan", "Lim Chee Keong", a_j, jb, "johor", 220)
    j2 = add("Nusa Kerja Perkhidmatan Sdn Bhd", "Johor", "Kulai", "Perkhidmatan", "Lim Chee Keong", "No. 7, Jalan Kenanga 2, Kulai, Johor", jb, "johor", 160)
    j3 = add("Lautan Emas Pembersihan Sdn Bhd", "Johor", "Pasir Gudang", "Perkhidmatan", "Rosli bin Hamid", a_j, None, "johor", 140)
    j4 = add("Seri Tenaga Pembekal Pekerja Sdn Bhd", "Johor", "Iskandar Puteri", "Perkhidmatan", "Rosli bin Hamid", "Lot 22, Jalan Nusa Perintis, Iskandar Puteri, Johor", None, "johor", 90)
    s1 = add("Mesra Pasar Raya Sdn Bhd", "Selangor", "Petaling", "Runcit & borong", "Wong Siew Lan", addr("Selangor"), "Segar Niaga Holdings Sdn Bhd", "selangor-runcit", 80)
    s2 = add("Segar Niaga Borong Sdn Bhd", "Selangor", "Klang", "Runcit & borong", "Hasan bin Ibrahim", addr("Selangor"), "Segar Niaga Holdings Sdn Bhd", "selangor-runcit", 60)
    s3 = add("Kedai Runcit Mewah Sdn Bhd", "Selangor", "Gombak", "Runcit & borong", "Wong Siew Lan", addr("Selangor"), None, "selangor-runcit", 40)
    b1 = add("Bina Kukuh Struktur Sdn Bhd", "Selangor", "Hulu Langat", "Pembinaan", "Tan Boon Kiat", "No. 5, Jalan Kejuruteraan 1, Hulu Langat, Selangor", None, "bina-kukuh", 180)
    b2 = add("Teguh Sinar Kejuruteraan Sdn Bhd", "W.P. Kuala Lumpur", "Cheras", "Pembinaan", "Tan Boon Kiat", addr("W.P. Kuala Lumpur"), None, "bina-kukuh", 150)
    b3 = add("Gemilang Tapak Pembinaan Sdn Bhd", "Selangor", "Petaling", "Pembinaan", "Ng Pei Shan", "No. 5, Jalan Kejuruteraan 1, Hulu Langat, Selangor", None, "bina-kukuh", 120)
    p1 = add("Anggerik Komponen Elektronik Sdn Bhd", "Pulau Pinang", "Barat Daya", "Elektrik & elektronik", "Lee Mei Ling", addr("Pulau Pinang"), "Bayu Teknologi Holdings Sdn Bhd", "penang-ee", 400)
    p2 = add("Bayu Pembungkusan Presisi Sdn Bhd", "Pulau Pinang", "Seberang Perai Tengah", "Elektrik & elektronik", "Lee Mei Ling", addr("Pulau Pinang"), "Bayu Teknologi Holdings Sdn Bhd", "penang-ee", 220)
    ns = add("Fajar Pembuatan Logam Sdn Bhd", "Negeri Sembilan", "Seremban", "Pembuatan", "Zulkifli bin Ismail", addr("Negeri Sembilan"), None, None, 300)
    sb = add("Delima Estet Sawit Sdn Bhd", "Sabah", "Lahad Datu", "Perladangan", "Gopal a/l Raman", addr("Sabah"), None, None, 500)
    # restaurants (sector-rise scenario), unrelated to each other
    rest = []
    for i in range(14):
        st = rng.choice(["Selangor", "Selangor", "W.P. Kuala Lumpur", "W.P. Kuala Lumpur", "Pulau Pinang"])
        n = f"{rng.choice(PRE)} {rng.choice(SECTOR_NOUN['Restoran & makanan'])} {rng.choice(['Utama', 'Rasa', 'Selera', 'Nusa', 'Aman'])} Sdn Bhd"
        if n not in used:
            rest.append(add(n, st, rng.choice(DISTRICTS[st]), "Restoran & makanan", director(), addr(st), None, None, rng.choice([8, 15, 25])))
    # background employers
    states, weights = list(STATE_W), list(STATE_W.values())
    while len(emp) < 130:
        st = rng.choices(states, weights)[0]
        sec = rng.choice(SECTORS)
        n = f"{rng.choice(PRE)} {rng.choice(SECTOR_NOUN[sec])} {rng.choice(['Utama', 'Maju', 'Prima', 'Global', 'Bersatu', 'Jaya'])} Sdn Bhd"
        if n in used:
            continue
        add(n, st, rng.choice(DISTRICTS[st]), sec, director(), addr(st), None, None)
    for e in emp:
        short = e["name"].replace(" Sdn Bhd", "")
        e["aliases"] = [short, e["name"].upper().replace("SDN BHD", "SDN. BHD.")]
    plain = [e for e in emp if not e["group"]]
    group_ids = {e["id"] for e in emp if e["group"]}
    pool = [e for e in plain if e["sector"] != "Restoran & makanan"]
    rest_ids = [e["id"] for e in rest]

    complaints, nid = [], [0]

    def cdate(ago):
        return (end - timedelta(days=ago)).isoformat()

    def comp(e, ago, cat, lang_text, flags, workers, extra=""):
        lang, text = lang_text
        nid[0] += 1
        complaints.append({"id": f"SYN-{nid[0]:04d}", "date": cdate(ago), "time": f"{rng.randint(8, 18):02d}:{rng.choice(['05', '20', '40', '55'])}",
                           "category": cat, "agency": agency_for(cat, e["state"]), "state": e["state"], "district": e["district"],
                           "sector": e["sector"], "employer_id": e["id"], "employer": variant(rng, e["name"]),
                           "workers": workers, "lang": lang, "text": (text + (" " + extra if extra else "")).strip(), "flags": flags, "source": "sintetik"})

    def fill(lang_text, n=None, w=None, y=None):
        lang, t = lang_text
        return (lang, t.format(n=n or rng.randint(1, 4), w=w or rng.randint(3, 40), y=y or rng.randint(1, 9)))

    # 1. background complaints, ~3.4/day
    for ago in range(DAYS):
        for _ in range(max(0, int(rng.gauss(3.4, 1.4)))):
            cat = pick_w(rng, CATS)
            e = rng.choices(pool, [STATE_W[p["state"]] for p in pool])[0]
            comp(e, ago, cat, fill(rng.choice(CAT_TEXT[cat])), [], rng.choice([1, 1, 1, 2, 5, 10, 20]))
    # scattered single indicators that must NOT form an alert
    for ago, st, flag in [(9, "Sabah", "documents"), (22, "Pahang", "conditions"), (41, "Kedah", "overtime")]:
        e = rng.choice([p for p in pool if p["state"] == st] or pool)
        lang = rng.choice(["ms", "en"])
        comp(e, ago, WAGE, fill(rng.choice([t for t in CAT_TEXT[WAGE] if t[0] == lang])), [flag, "wages"], rng.randint(2, 6), FLAG_TEXT[flag][lang])
    # background unpaid wage in Johor from unrelated employers
    for ago in (1, 4, 6, 10):
        e = rng.choice([p for p in pool if p["state"] == "Johor"])
        comp(e, ago, WAGE, fill(rng.choice(CAT_TEXT[WAGE])), [], rng.randint(1, 5))

    # 2. DEMO SCENARIO: 23 unpaid-wage complaints, 4 related employers, Johor, last 14 days, forced-labour signs
    days_ago = [0, 0, 0, 1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 7, 8, 9, 10, 11, 12, 13, 13]
    owners = [j1] * 8 + [j2] * 6 + [j3] * 5 + [j4] * 4
    rng.shuffle(owners)
    extras = ["documents", "overtime", "threats", "debt", "movement", "deception"]
    for i, (ago, e) in enumerate(zip(days_ago, owners)):
        fl = ["wages"]
        if i < 6:
            fl.append(extras[i])
        for x in extras:
            if rng.random() < {"documents": .3, "overtime": .4, "threats": .25, "debt": .3, "movement": .12, "deception": .15}[x] and x not in fl:
                fl.append(x)
        lang = "ms" if rng.random() < .6 else "en"
        base = fill(rng.choice([t for t in CAT_TEXT[WAGE] if t[0] == lang]), n=rng.randint(2, 5), w=rng.randint(8, 45))
        comp(e, ago, WAGE, base, fl, rng.randint(8, 45), " ".join(FLAG_TEXT[x][lang] for x in fl if x in FLAG_TEXT))
    for ago, e in [(35, j1), (52, j2)]:
        comp(e, ago, WAGE, fill(CAT_TEXT[WAGE][0], n=1), ["wages"], rng.randint(3, 8))

    # 3. Selangor retail group: moderate wage cluster, no coercion indicators
    for i, ago in enumerate([0, 1, 2, 3, 4, 6, 7, 9, 11]):
        e = [s1, s2, s3][i % 3]
        comp(e, ago, WAGE, fill(rng.choice(CAT_TEXT[WAGE])), ["wages"], rng.randint(3, 12))

    # 4. Restaurant sector, unpaid wages rising week over week
    weekly = {6: 1, 5: 1, 4: 2, 3: 2, 2: 3, 1: 6, 0: 9}  # weeks ago -> extra complaints
    for wk, n in weekly.items():
        for _ in range(n):
            e = rng.choice([r for r in rest if r["id"] in rest_ids])
            comp(e, wk * 7 + rng.randint(0, 6), WAGE, fill(rng.choice(CAT_TEXT[WAGE])), ["wages"], rng.randint(2, 10))

    # 5. Penang group: weak signal, 2 complaints (stays below alert threshold)
    for ago in (3, 8):
        comp(rng.choice([p1, p2]), ago, "Kerja lebih masa tidak dibayar", fill(CAT_TEXT["Kerja lebih masa tidak dibayar"][0]), [], 15)
    # 6. Sabah plantation: 2 complaints, documents + wages
    for ago in (5, 11):
        comp(sb, ago, WAGE, fill(CAT_TEXT[WAGE][1]), ["wages", "documents"], 12, FLAG_TEXT["documents"]["ms"])
    # safety complaints against the construction group (supports the JKKP alert)
    for ago in (3, 9, 17):
        comp(rng.choice([b1, b2, b3]), ago, "Keselamatan dan kesihatan tempat kerja", fill(CAT_TEXT["Keselamatan dan kesihatan tempat kerja"][0]), [], 20)
    complaints.sort(key=lambda c: (c["date"], c["id"]))

    # accidents (JKKP-style), ~1.1/day plus planted clusters
    acc, aid = [], [0]

    def accident(e, ago, sev, kind=None):
        aid[0] += 1
        k = kind or rng.choice(ACC_TYPES)
        acc.append({"id": f"KEM-{aid[0]:04d}", "date": cdate(ago), "state": e["state"], "district": e["district"], "sector": e["sector"],
                    "employer_id": e["id"], "employer": e["name"], "severity": sev, "type": k[0],
                    "summary": k[1].format(h=rng.randint(3, 12)), "workers_hurt": 1 if sev != "ringan" else rng.choice([1, 1, 2]),
                    "agency": "jkkp", "source": "sintetik"})

    for ago in range(DAYS):
        for _ in range(max(0, int(rng.gauss(1.1, 0.9)))):
            e = rng.choices(plain, [STATE_W[p["state"]] * (3 if p["sector"] in ("Pembinaan", "Pembuatan", "Perladangan") else 1) for p in plain])[0]
            accident(e, ago, rng.choices(["ringan", "parah", "maut"], [70, 26, 4])[0])
    fall = ACC_TYPES[0]
    for ago, e, sev in [(2, b1, "maut"), (6, b2, "parah"), (9, b1, "parah"), (14, b3, "maut"), (18, b2, "ringan"), (22, b1, "ringan")]:
        accident(e, ago, sev, fall)
    for ago, sev in [(1, "parah"), (5, "ringan"), (10, "parah")]:
        accident(ns, ago, sev, ACC_TYPES[1])
    acc.sort(key=lambda a: (a["date"], a["id"]))

    # public sentiment posts
    posts, pid = [], [0]

    def post(ago, topic, sent, lang_text, state="", emp_id=None, prefix=""):
        pid[0] += 1
        lang, t = lang_text
        posts.append({"id": f"POS-{pid[0]:04d}", "date": cdate(ago), "platform": rng.choice(["X", "Facebook", "TikTok", "Forum"]),
                      "state": state, "lang": lang, "text": (prefix + t).strip(), "sentiment": sent, "topic": topic,
                      "employer_id": emp_id, "source": "sintetik"})

    keys = list(POSTS)
    for ago in range(DAYS):
        for _ in range(max(0, int(rng.gauss(2.4, 1.2)))):
            topic, sent = rng.choices(keys, [5, 2, 3, 1, 2, 2, 2, 2, 2, 2, 3, 3])[0]
            post(ago, topic, sent, rng.choice(POSTS[(topic, sent)]), rng.choices(states, weights)[0] if rng.random() < .6 else "")
    jo = {j1["id"]: "Sinar Mutiara", j2["id"]: "Nusa Kerja", j3["id"]: "Lautan Emas", j4["id"]: "Seri Tenaga"}
    for i, ago in enumerate([0, 0, 1, 1, 2, 3, 3, 4, 5, 6, 7, 8, 10, 12]):
        eid = list(jo)[i % 4]
        lang = "ms" if i % 3 else "en"
        t = (f"Pekerja {jo[eid]} mengadu gaji tak dibayar berbulan-bulan dan pasport ditahan. Ada yang tahu?" if lang == "ms"
             else f"Workers at {jo[eid]} say they haven't been paid for months and their passports are held.")
        post(ago, "gaji", "negatif", (lang, t), "Johor", eid)
    for ago in (0, 1, 1, 2, 3, 4, 5, 6):
        post(ago, "gaji", "negatif", rng.choice([("ms", "Gaji pelayan restoran lambat lagi bulan ni. Dah jadi kebiasaan."), ("en", "Restaurant staff paid late again. It keeps happening.")]),
             rng.choice(["Selangor", "W.P. Kuala Lumpur"]))
    for ago in (3, 7, 12):
        post(ago, "keselamatan", "negatif", ("ms", "Ada pekerja jatuh lagi di tapak bina Hulu Langat. Tolong periksa keselamatan."), "Selangor", b1["id"])
    posts.sort(key=lambda p: (p["date"], p["id"]))

    meta = {"label": LABEL, "generated_for_end": end.isoformat(), "days": DAYS, "seed": SEED,
            "counts": {"complaints": len(complaints), "accidents": len(acc), "posts": len(posts), "employers": len(emp)},
            "note": "Semua majikan, individu, alamat dan hantaran adalah rekaan. Tarikh dianjak supaya data sentiasa berakhir hari ini."}
    return {"employers": emp, "complaints": complaints, "accidents": acc, "sentiment": posts, "meta": meta}


def write(out, end):
    os.makedirs(out, exist_ok=True)
    data = build(end)
    for k, v in data.items():
        with open(os.path.join(out, f"{k}.json"), "w", encoding="utf8", newline="\n") as f:
            json.dump(v, f, ensure_ascii=False, indent=1)
            f.write("\n")
    return data["meta"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default=date.today().isoformat())
    ap.add_argument("--out", default=HERE)
    a = ap.parse_args()
    print(write(a.out, date.fromisoformat(a.end)))

