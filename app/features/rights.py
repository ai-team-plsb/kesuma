"""Semak Hak Saya: personal rights checker. Deterministic rules from app/data/rights/rules.json.

POST /api/rights/check {answers} -> profile, sections, deadlines, contacts
POST /api/rights/pdf   {answers} -> one-page A4 PDF
"""
import datetime as dt
import html
import io
import json
import os

import pymupdf
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

router = APIRouter(prefix="/api/rights")

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
with open(os.path.join(DATA, "rights", "rules.json"), encoding="utf-8") as _f:
    RULES = json.load(_f)
C = RULES["constants"]

WORK_TYPES = {"employee", "gig", "self", "domestic"}
STATES = ["Johor", "Kedah", "Kelantan", "Melaka", "Negeri Sembilan", "Pahang", "Perak", "Perlis", "Pulau Pinang",
          "Sabah", "Sarawak", "Selangor", "Terengganu", "W.P. Kuala Lumpur", "W.P. Labuan", "W.P. Putrajaya"]
PLATFORMS = {"delivery", "ehailing", "other_platform", "non_platform"}
NATIONALITIES = {"citizen", "pr", "foreign"}
LABEL = {"employee": "Pekerja bergaji", "gig": "Pekerja gig", "self": "Bekerja sendiri", "domestic": "Pekerja domestik"}


class Body(BaseModel):
    answers: dict


# ---------- input ----------
def _num(a, key, lo, hi, default=None):
    v = a.get(key)
    if v in (None, ""):
        return default
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise HTTPException(422, f"{key} mesti nombor")
    if not lo <= v <= hi:
        raise HTTPException(422, f"{key} di luar julat")
    return v


def _clean(a, today):
    wt = a.get("work_type")
    if wt not in WORK_TYPES:
        raise HTTPException(422, "work_type tidak sah")
    state = a.get("state") or "Selangor"
    if state not in STATES:
        raise HTTPException(422, "state tidak sah")
    nat = a.get("nationality") or "citizen"
    if nat not in NATIONALITIES:
        raise HTTPException(422, "nationality tidak sah")
    plat = a.get("platform")
    if wt == "gig" and plat not in PLATFORMS:
        raise HTTPException(422, "platform tidak sah")
    ended = a.get("ended_on") or None
    if ended:
        try:
            ended = dt.date.fromisoformat(str(ended)[:10])
        except ValueError:
            raise HTTPException(422, "ended_on mesti YYYY-MM-DD")
        if ended > today:
            raise HTTPException(422, "ended_on tidak boleh pada masa depan")
    return {
        "work_type": wt, "state": state, "nationality": nat, "platform": plat if wt == "gig" else None,
        "monthly_pay": _num(a, "monthly_pay", 0, 1_000_000), "years": _num(a, "years", 0, 60, 1.0),
        "hours_week": _num(a, "hours_week", 1, 100, 45.0), "age": _num(a, "age", 14, 100),
        "ended_on": ended,
    }


def _today(a):
    t = a.get("today")
    try:
        return dt.date.fromisoformat(str(t)[:10]) if t else dt.date.today()
    except ValueError:
        raise HTTPException(422, "today mesti YYYY-MM-DD")


# ---------- helpers ----------
def rm(x):
    return f"RM{x:,.2f}"


def rm0(x):
    return f"RM{x:,.0f}"


def tier(table, years, key):
    for t in table:
        if t["under_years"] is None or years < t["under_years"]:
            return t[key]


def basis(*ids):
    out = []
    for i in ids:
        b = RULES["basis"][i]
        out.append({"act": b["act"], "section": b["section"], "url": b["url"]})
    return out


def sec(id_, title, status, what, numbers, bas, action=""):
    return {"id": id_, "title": title, "status": status, "what_you_get": what, "numbers": numbers,
            "basis": basis(*bas), "action": action}


# ---------- sections ----------
def s_employee_ea(p, tk):
    """Employment Act sections for Peninsular Malaysia and Labuan."""
    pay, yrs = p["monthly_pay"], p["years"]
    out = [sec("coverage", "Anda dilindungi Akta Kerja 1955", "ok",
               "Sejak pindaan 2022 (berkuat kuasa 1 Jan 2023), Akta Kerja melindungi semua pekerja yang ada kontrak perkhidmatan "
               "di Semenanjung Malaysia dan Labuan, tidak kira gaji. Beberapa kadar tertentu tidak terpakai jika gaji melebihi RM4,000 sebulan.",
               {"had_gaji_sebulan": C["first_schedule_wage_limit"]}, ["ea_apply"])]
    out.append(s_minwage(p))
    over = pay is not None and pay > C["first_schedule_wage_limit"]
    hours_over = p["hours_week"] > C["weekly_hours_limit"]
    n = {"jam_seminggu_anda": p["hours_week"], "had_jam_seminggu": C["weekly_hours_limit"], "jam_sehari_biasa_andaian": C["daily_hours_assumed"]}
    if pay:
        daily = pay / C["monthly_divisor"]
        hourly = daily / C["daily_hours_assumed"]
        n.update({"gaji_sebulan": round(pay, 2), "kadar_biasa_sehari": round(daily, 2), "kadar_sejam": round(hourly, 2),
                  "lebih_masa_hari_biasa_sejam": round(hourly * C["ot_weekday"], 2),
                  "hari_rehat_separuh_hari": round(daily / 2, 2), "hari_rehat_sehari_penuh": round(daily, 2),
                  "hari_rehat_lebih_masa_sejam": round(hourly * C["ot_rest_day"], 2),
                  "cuti_umum_tambahan_sehari": round(daily * C["public_holiday_extra_days"], 2),
                  "cuti_umum_lebih_masa_sejam": round(hourly * C["ot_public_holiday"], 2)})
        what = (f"Kadar sejam anda ialah {rm(hourly)} (gaji Ã· 26 hari Ã· 8 jam). Lebih masa hari biasa: sekurang-kurangnya 1.5 kali, iaitu {rm(hourly * 1.5)} sejam. "
                f"Kerja pada hari rehat: separuh hari kerja dibayar {rm(daily / 2)}, lebih separuh hari {rm(daily)}, dan lebih masa {rm(hourly * 2)} sejam (2 kali). "
                f"Kerja pada cuti umum: tambahan {rm(daily * 2)} (2 hari gaji) di atas gaji cuti, dan lebih masa {rm(hourly * 3)} sejam (3 kali). "
                "Had biasa ialah 8 jam sehari dan 45 jam seminggu.")
    else:
        what = ("Lebih masa hari biasa dibayar sekurang-kurangnya 1.5 kali kadar sejam, hari rehat 2 kali (selepas jam biasa), cuti umum 3 kali. "
                "Kadar sejam = gaji bulanan Ã· 26 Ã· jam kerja biasa sehari. Masukkan gaji anda untuk mendapat jumlah RM.")
    status, action = "ok", ""
    if over:
        status = "check"
        what += (" Gaji anda melebihi RM4,000, jadi kadar lebih masa dalam Akta tidak terpakai kecuali kerja anda manual, memandu kenderaan komersial "
                 "atau menyelia pekerja manual. Semak kontrak anda.")
        action = "Semak kontrak atau tanya JTKSM sama ada kerja anda termasuk Jadual Pertama perenggan 2."
    if hours_over:
        status = "warn"
        what += (f" Anda bekerja {p['hours_week']:.0f} jam seminggu, melebihi had 45 jam (s.60A(1)(d)). "
                 "Majikan hanya boleh melebihi had ini dengan kebenaran Ketua Pengarah atau dalam keadaan khas dalam Akta.")
        action = "Simpan rekod jam kerja anda dan tanya JTKSM sama ada majikan ada kebenaran."
    out.append(sec("overtime", "Kerja lebih masa, hari rehat dan cuti umum", status, what, n, ["ea_overtime", "ea_rate", "ea_hours"], action))
    ann = tier(C["annual_leave"], yrs, "days")
    sick = tier(C["sick_leave"], yrs, "days")
    out.append(sec("leave", "Cuti", "ok",
                   f"Dengan tempoh kerja anda: cuti tahunan {ann} hari setahun, cuti sakit {sick} hari setahun (tanpa wad) dan {C['hospital_leave']} hari jika perlu dimasukkan ke hospital. "
                   f"Jika berkenaan: cuti bersalin {C['maternity_days']} hari berturut-turut; cuti paterniti {C['paternity_days']} hari untuk pekerja lelaki berkahwin yang sudah bekerja sekurang-kurangnya 12 bulan dan memberitahu majikan sekurang-kurangnya 30 hari sebelum tarikh bersalin.",
                   {"cuti_tahunan_hari": ann, "cuti_sakit_hari": sick, "cuti_sakit_hospital_hari": C["hospital_leave"],
                    "cuti_bersalin_hari": C["maternity_days"], "cuti_paterniti_hari": C["paternity_days"]},
                   ["ea_annual", "ea_sick", "ea_maternity", "ea_paternity"],
                   "Cuti sakit memerlukan pemeriksaan doktor berdaftar dan majikan dimaklumkan dalam 48 jam."))
    wk = tier(C["notice_weeks"], yrs, "weeks")
    out.append(sec("notice", "Notis penamatan", "ok",
                   f"Jika kontrak tidak menyatakan tempoh notis secara bertulis, notis minimum ialah {wk} minggu untuk anda dan majikan.",
                   {"notis_minggu": wk}, ["ea_notice"]))
    return out


def s_minwage(p, domestic=False):
    mw = C["min_wage"]
    pay = p["monthly_pay"]
    b = ["mw_order", "mw_2027"]
    nxt = f" Kerajaan mengumumkan kadar baharu RM{mw['next_announced']:,} mulai {mw['next_when']} (Bajet 2027), tetapi belum diwartakan."
    if domestic:
        return sec("min_wage", "Gaji minimum", "check",
                   "Perintah Gaji Minimum 2024 tidak terpakai kepada pekerja domestik. Gaji ialah mengikut persetujuan dengan majikan.",
                   {"gaji_minimum": mw["monthly"]}, ["mw_order"], "Tanya JTKSM jika gaji tidak dibayar.")
    n = {"gaji_minimum_sebulan": mw["monthly"], "gaji_minimum_sejam": mw["hourly"]}
    if pay is None:
        return sec("min_wage", "Gaji minimum", "check", f"Gaji minimum ialah {rm0(mw['monthly'])} sebulan ({rm(mw['hourly'])} sejam). Masukkan gaji anda untuk dibandingkan.{nxt}", n, b)
    n.update({"gaji_anda": round(pay, 2), "kurang_sebulan": round(max(0, mw["monthly"] - pay), 2)})
    if pay < mw["monthly"]:
        short = mw["monthly"] - pay
        return sec("min_wage", "Gaji anda di bawah gaji minimum", "warn",
                   f"Gaji minimum ialah {rm0(mw['monthly'])} sebulan, berkuat kuasa 1 Feb 2025 (majikan 5 pekerja ke atas) dan 1 Ogos 2025 (majikan kurang 5 pekerja). "
                   f"Gaji anda {rm0(pay)} kurang {rm(short)} sebulan.{nxt}", n, b,
                   "Buat aduan gaji kurang dari minimum. Simpan slip gaji.")
    return sec("min_wage", "Gaji minimum", "ok",
               f"Gaji anda {rm0(pay)} memenuhi gaji minimum {rm0(mw['monthly'])} sebulan.{nxt}", n, b)


def s_eis(p, tk):
    pay = p["monthly_pay"]
    e = C["eis"]
    n = {"umur_minimum": e["min_age"], "had_umur_tidak_termasuk": e["max_age_exclusive"], "bulan_elaun_mencari_kerja": e["search_months"]}
    reasons = []
    if p["age"] is not None and (p["age"] < e["min_age"] or p["age"] >= e["max_age_exclusive"]):
        reasons.append("umur anda di luar had 18 hingga bawah 60 tahun")
    if p["nationality"] == "foreign":
        reasons.append("pekerja asing tidak dilindungi kecuali penduduk tetap atau pemegang pas tertentu")
    if p["work_type"] == "domestic":
        return sec("sip", "Sistem Insurans Pekerjaan (SIP)", "check",
                   "Akta SIP tidak menyenaraikan pekerja domestik dalam golongan yang dikecualikan, tetapi kami tidak dapat mengesahkan kelayakan anda. Tanya PERKESO.",
                   n, ["eis_scope"], "Tanya PERKESO sama ada majikan anda mencarum SIP.")
    if reasons:
        return sec("sip", "Sistem Insurans Pekerjaan (SIP)", "check",
                   "Anda mungkin tidak layak SIP: " + "; ".join(reasons) + ". Penjawat awam dan pekerja badan berkanun juga dikecualikan.",
                   n, ["eis_scope"], "Sahkan dengan PERKESO.")
    return sec("sip", "Sistem Insurans Pekerjaan (SIP)", "ok",
               "Pekerja bergaji berumur 18 hingga bawah 60 tahun (bukan penjawat awam) dilindungi SIP. Jika hilang kerja, anda boleh dapat elaun mencari pekerjaan 3 hingga 6 bulan "
               "(80% gaji anggapan bulan pertama, 50% bulan kedua, 40% bulan ketiga dan keempat, 30% bulan kelima dan keenam), elaun bekerja semula awal, elaun latihan dan yuran latihan. "
               "Anda perlu sekurang-kurangnya 12 bulan caruman dalam 24 bulan terakhir bagi tuntutan pertama.",
               n, ["eis_scope", "eis_benefit"], "Mohon melalui PERKESO selepas kehilangan pekerjaan. Semak kadar terkini dengan PERKESO.")


def s_dismissal(p, today, who="pekerja"):
    d = p["ended_on"]
    if not d:
        return None, None
    left = C["dismissal_days"] - (today - d).days
    n = {"tarikh_dibuang": d.isoformat(), "hari_berlalu": (today - d).days, "had_hari": C["dismissal_days"], "baki_hari": left}
    dl_date = d + dt.timedelta(days=C["dismissal_days"])
    if left < 0:
        st, what = "warn", (f"Anda dibuang kerja pada {d.strftime('%d/%m/%Y')}. Tempoh 60 hari untuk representasi telah tamat {-left} hari lalu ({dl_date.strftime('%d/%m/%Y')}). "
                            "Pengarah Jeneral tidak akan melayan representasi selepas tempoh ini. Tanya JPPM sama ada masih ada ruang.")
    elif left <= 14:
        st, what = "warn", f"Anda dibuang kerja pada {d.strftime('%d/%m/%Y')}. Tinggal {left} hari untuk memfailkan representasi ke JPPM (hingga {dl_date.strftime('%d/%m/%Y')}). Segera."
    else:
        st, what = "check", f"Anda dibuang kerja pada {d.strftime('%d/%m/%Y')}. Anda ada {left} hari lagi (hingga {dl_date.strftime('%d/%m/%Y')}) untuk memfailkan representasi di pejabat JPPM terdekat."
    what += " Jika diberi notis, anda boleh failkan semasa tempoh notis dan tidak lewat daripada 60 hari selepas notis tamat. Anda boleh mewakili diri sendiri."
    s = sec("dismissal", "Dibuang kerja: had 60 hari", st, what, n, ["ira_s20"],
            "Hantar representasi bertulis ke pejabat JPPM yang terdekat dengan tempat kerja anda.")
    dl = {"id": "dismissal_60", "label": "Representasi dibuang kerja tanpa sebab (JPPM)", "date": dl_date.isoformat(), "days_left": left,
          "status": "warn" if left <= 14 else "check", "note": "Akta Perhubungan Perusahaan 1967 s.20(1a)", "basis": basis("ira_s20")}
    return s, dl


def s_gig(p, today):
    out, dls = [], []
    plat, nat = p["platform"], p["nationality"]
    pr = nat in ("citizen", "pr")
    covered = pr and plat != "non_platform"
    n = {"warganegara_atau_PR": pr, "jenis": plat}
    if not pr:
        out.append(sec("gig_status", "Status pekerja gig", "warn",
                       "Akta Pekerja Gig 2025 mentakrifkan pekerja gig sebagai warganegara atau penduduk tetap Malaysia. Berdasarkan jawapan anda, anda mungkin tidak termasuk. Tanya KESUMA.",
                       n, ["gig_def"], "Hubungi eAduan Gig atau KESUMA."))
    elif plat == "non_platform":
        out.append(sec("gig_status", "Status pekerja gig", "check",
                       "Untuk kerja bukan platform digital, anda pekerja gig hanya jika perkhidmatan anda disenaraikan dalam Jadual Akta: lakonan, penggambaran filem, muzik, solek dan gaya rambut, "
                       "terjemahan dan jurubahasa isyarat, kewartawanan, penjagaan ibu bersalin, penjagaan warga emas atau paliatif, dan fotografi atau videografi.",
                       n, ["gig_def", "gig_force"], "Semak sama ada kerja anda ada dalam Jadual Akta 872."))
    else:
        kind = {"delivery": "penghantaran makanan atau barang", "ehailing": "e-panggilan (e-hailing)"}.get(plat, "platform digital")
        out.append(sec("gig_status", "Anda dilindungi Akta Pekerja Gig 2025", "ok",
                       f"Anda pekerja gig: warganegara atau penduduk tetap, membuat perjanjian perkhidmatan dengan penyedia platform ({kind}), dan menerima pendapatan. "
                       "Akta Pekerja Gig 2025 [Akta 872] berkuat kuasa penuh 31 Mac 2026. Jika sebenarnya anda bekerja bawah kontrak perkhidmatan dengan syarikat, Akta ini tidak terpakai dan Akta Kerja yang melindungi anda.",
                       n, ["gig_def", "gig_force"]))
    if covered or plat == "non_platform":
        g = C["gig"]
        out.append(sec("gig_rights", "Hak anda sebagai pekerja gig", "ok",
                       "Anda berhak: diberitahu syarat perjanjian, jenis kerja dan kadar bayaran sebelum bersetuju; dibayar mengikut tempoh dipersetujui (jika tiada, dalam 7 hari selepas kerja siap); "
                       "dirunding jika syarat diubah; tidak ditamatkan tanpa sebab munasabah; tidak didiskriminasi dan tidak dilarang bekerja dengan pihak lain; menyertai persatuan pekerja gig. "
                       "Potongan daripada pendapatan terhad (contohnya membetulkan bayaran lebih dalam 3 bulan terakhir). Entiti kontrak yang bukan individu mesti beri slip pendapatan jika diminta. "
                       "Syarat perjanjian yang kurang baik daripada Akta adalah terbatal.",
                       {"bayaran_dalam_hari": g["pay_days"], "potongan_bayaran_lebih_bulan": g["deduct_lookback_months"]},
                       ["gig_rights", "gig_earnings"]))
        if plat != "non_platform":
            out.append(sec("gig_algorithm", "Algoritma dan penyahaktifan akaun", "ok",
                           "Platform mesti memberitahu sistem pemantauan dan keputusan automatik yang digunakan, serta menyediakan semakan oleh manusia. "
                           f"Platform boleh menggantung akses sehingga {g['suspend_days']} hari untuk siasatan dengan notis bertulis. Jika tiada sebab, akaun dipulihkan dan anda dibayar separuh purata pendapatan harian. "
                           "Anda berhak didengar sebelum akaun ditamatkan dan mendapat penjelasan bertulis.",
                           {"gantung_maks_hari": g["suspend_days"]}, ["gig_deactivation"]))
            out.append(sec("gig_social", "Perlindungan PERKESO", "ok",
                           "Platform mesti mendaftarkan anda dalam Skim Keselamatan Sosial Pekerjaan Sendiri (Akta 789), memotong caruman daripada pendapatan anda dan membayarnya kepada PERKESO. "
                           f"Kadar yang diumumkan ialah {g['socso_rate']} bagi setiap kerja (tidak termasuk tip dan insentif). Anda berhak melihat potongan dalam aplikasi platform. "
                           "Platform diberi 3 hingga 6 bulan dari 31 Mac 2026 untuk menyambung sistem, jadi semak sama ada caruman anda sudah masuk. Perlindungan merangkumi kemalangan dan penyakit akibat kerja; semak faedah tepat dengan PERKESO.",
                           {"kadar_caruman": g["socso_rate"]}, ["gig_social", "gig_rate_1_25", "sksp"],
                           "Tanya PERKESO atau semak aplikasi platform sama ada anda sudah didaftarkan."))
        out.append(sec("gig_file", "Cara membuat tuntutan atau aduan", "ok",
                       f"1) Hantar aduan bertulis kepada entiti kontrak; mereka mesti selesaikan dalam {g['grievance_days']} hari (tidak untuk kes penyahaktifan, dan tidak jika majikan individu atau perniagaan milik tunggal). "
                       "2) Jika tidak selesai, failkan kepada Pendamai di Jabatan Perhubungan Perusahaan Malaysia (JPPM). "
                       "3) Jika pendamaian gagal, Pendamai merujuk kes ke Tribunal Pekerja Gig. Anda tidak boleh memfailkan terus ke tribunal. Peguam tidak dibenarkan; anda boleh diwakili ahli keluarga atau wakil persatuan pekerja gig. "
                       f"Award dibuat dalam masa 30 hari selepas perbicaraan jika boleh, dan rayuan ke Mahkamah Tinggi dalam {g['appeal_days']} hari.",
                       {"aduan_dalaman_hari": g["grievance_days"], "rayuan_hari": g["appeal_days"]},
                       ["gig_dispute", "gig_tpg", "gig_eaduan"],
                       "Failkan aduan melalui eAduan Gig atau pejabat JPPM, kemudian Tribunal Pekerja Gig."))
        out.append(sec("gig_income", "Kadar pendapatan minimum", "check",
                       "Kadar pendapatan minimum pekerja gig akan disyorkan oleh Majlis Ekonomi Gig (MyGiG) dan ditetapkan melalui perintah Menteri. Pada tarikh semakan, kadar itu belum ditetapkan. "
                       "Gaji minimum RM1,700 ialah untuk pekerja bergaji dan bukan untuk pekerja gig.",
                       {}, ["gig_income"]))
    out.append(sec("sip", "SIP", "check",
                   "SIP (Akta 800) untuk pekerja bawah kontrak perkhidmatan. Perjanjian perkhidmatan pekerja gig bukan kontrak perkhidmatan (Akta 872 s.2), jadi perlindungan anda datang daripada skim keselamatan sosial pekerjaan sendiri di atas.",
                   {}, ["gig_def", "eis_scope"]))
    if p["ended_on"]:
        d = p["ended_on"]
        out.append(sec("gig_ended", "Akaun dinyahaktif atau perkhidmatan ditamatkan", "check",
                       f"Anda melaporkan perkhidmatan ditamatkan pada {d.strftime('%d/%m/%Y')} ({(today - d).days} hari lalu). Akta 872 tidak menetapkan tempoh had memfailkan aduan, tetapi segerakan. "
                       "Minta penjelasan bertulis daripada platform (s.14(9)). Jika tidak puas hati, anda boleh failkan kepada Pendamai JPPM.",
                       {"hari_berlalu": (today - d).days}, ["gig_deactivation", "gig_dispute"], "Simpan tangkap layar mesej dan amaun pendapatan."))
        dls.append({"id": "gig_no_limit", "label": "Aduan penyahaktifan: tiada had hari dalam Akta, failkan segera", "date": None, "days_left": None,
                    "status": "check", "note": "Akta Pekerja Gig 2025 s.14, s.18", "basis": basis("gig_deactivation")})
    return out, dls


def s_self(p):
    return [sec("self_status", "Bekerja sendiri", "check",
                "Pekerja bekerja sendiri bukan pekerja bawah kontrak perkhidmatan, jadi Akta Kerja (gaji minimum, lebih masa, cuti) tidak terpakai. "
                "Jika anda menerima kerja melalui platform digital atau dalam senarai Jadual Akta Pekerja Gig 2025 dan anda warganegara atau penduduk tetap, anda mungkin pekerja gig. "
                "Anda boleh mendapat perlindungan kemalangan kerja melalui Skim Keselamatan Sosial Pekerjaan Sendiri (Akta 789) di PERKESO.",
                {}, ["gig_def", "sksp"], "Tanya PERKESO sama ada pekerjaan anda wajib atau boleh didaftarkan dalam SKSPS."),
            sec("sip", "SIP", "check", "SIP (Akta 800) hanya untuk pekerja bergaji bawah kontrak perkhidmatan. Pekerja bekerja sendiri tidak dilindungi.", {}, ["eis_scope"])]


def s_domestic(p, tk):
    return [sec("coverage", "Pekerja domestik dan Akta Kerja", "check",
                "Pekerja domestik berada dalam Akta Kerja 1955 tetapi banyak peruntukan tidak terpakai, termasuk waktu kerja, kerja lebih masa, cuti tahunan, cuti sakit, cuti paterniti dan notis penamatan. "
                "Hak ini ditetapkan dalam persetujuan anda dengan majikan. Anda masih boleh membuat tuntutan gaji tertunggak.",
                {}, ["ea_domestic", "ea_apply"], "Tanya JTKSM tentang gaji tertunggak dan persetujuan kerja anda."),
            s_minwage(p, domestic=True), s_eis(p, tk)]


def s_sabah_sarawak(p, tk):
    state = p["state"]
    law = "Ordinan Buruh Sabah [Bab 67]" if state == "Sabah" else "Ordinan Buruh Sarawak [Bab 76]"
    jtk = "JTK Sabah" if state == "Sabah" else "JTK Sarawak"
    return [sec("coverage", f"Undang-undang buruh anda: {law}", "check",
                f"Akta Kerja 1955 hanya terpakai di Semenanjung Malaysia dan Labuan. Di {state}, hak seperti kerja lebih masa, cuti dan notis datang daripada {law}. "
                f"Kami tidak memberi angka di sini kerana kadarnya belum disahkan. Hubungi {jtk} untuk kadar tepat.",
                {}, ["labour_sabah_sarawak", "ea_apply"], f"Hubungi {jtk}.")]


# ---------- main ----------
def agencies():
    with open(os.path.join(DATA, "agencies.json"), encoding="utf-8") as f:
        return json.load(f)


def contact(ag, key, reason):
    a = dict(ag.get(key, {}))
    ex = RULES["extra_contacts"].get(key if key != "tpg" else "tpg", {})
    for k, v in ex.items():
        if not a.get(k):
            a[k] = v
    return {"id": key, "name": a.get("short") or key, "full_name": a.get("name_ms", ""), "scope": a.get("scope_ms", ""), "url": a.get("url", ""),
            "phone": a.get("phone", ""), "email": a.get("email", ""), "reason": reason}


def complaint_text(p, secs):
    parts = []
    wt = p["work_type"]
    if wt == "gig":
        parts.append("Saya pekerja gig platform.")
        if p["ended_on"]:
            parts.append(f"Akaun saya dinyahaktif pada {p['ended_on'].isoformat()}.")
    else:
        parts.append(f"Saya bekerja di {p['state']}.")
        if p["ended_on"]:
            parts.append(f"Saya dibuang kerja pada {p['ended_on'].isoformat()}.")
    for s in secs:
        if s["id"] == "min_wage" and s["status"] == "warn":
            parts.append(f"Gaji saya {rm0(p['monthly_pay'])} sebulan, kurang daripada gaji minimum.")
        if s["id"] == "overtime" and s["status"] == "warn":
            parts.append(f"Saya bekerja {p['hours_week']:.0f} jam seminggu.")
    return " ".join(parts)


# ---------- short forms for the v2 UI (additive; full text stays in what_you_get) ----------
def _brief(s, p):
    """Return (one plain sentence, key number or None) for a section."""
    n, i, st = s["numbers"], s["id"], s["status"]
    K = lambda v, l: {"value": v, "label": l}
    if i == "coverage":
        if p["work_type"] == "domestic":
            return "Banyak hak Akta Kerja tidak terpakai kepada pekerja domestik.", None
        if p["region"] != "semenanjung":
            return f"Akta Kerja tidak terpakai di {p['state']}. Hubungi JTK negeri anda untuk kadar tepat.", None
        return "Akta Kerja 1955 melindungi anda, tanpa mengira gaji.", K("Akta 265", "undang-undang utama")
    if i == "min_wage":
        if "gaji_minimum" in n:
            return "Gaji minimum tidak terpakai kepada pekerja domestik.", None
        if st == "warn":
            return f"Gaji anda kurang {rm(n['kurang_sebulan'])} sebulan daripada gaji minimum.", K(rm0(n["kurang_sebulan"]), "kurang sebulan")
        if "gaji_anda" in n:
            return "Gaji anda memenuhi gaji minimum.", K(rm0(n["gaji_minimum_sebulan"]), "gaji minimum sebulan")
        return "Gaji minimum ialah RM1,700 sebulan. Masukkan gaji untuk dibandingkan.", K(rm0(n["gaji_minimum_sebulan"]), "gaji minimum sebulan")
    if i == "overtime":
        extra = " Jam kerja anda melebihi 45 jam seminggu." if st == "warn" else ""
        if "kadar_sejam" in n:
            return f"Lebih masa hari biasa dibayar sekurang-kurangnya {rm(n['lebih_masa_hari_biasa_sejam'])} sejam (1.5 kali).{extra}", K(rm(n["lebih_masa_hari_biasa_sejam"]), "lebih masa sejam")
        return "Lebih masa dibayar 1.5 kali kadar sejam pada hari biasa." + extra, K("1.5x", "lebih masa hari biasa")
    if i == "leave":
        return f"Cuti tahunan {n['cuti_tahunan_hari']} hari dan cuti sakit {n['cuti_sakit_hari']} hari setahun.", K(f"{n['cuti_tahunan_hari']} hari", "cuti tahunan")
    if i == "notice":
        return f"Notis penamatan minimum {n['notis_minggu']} minggu jika kontrak tidak menyatakan.", K(f"{n['notis_minggu']} minggu", "notis minimum")
    if i == "sip":
        if st == "ok":
            return "Anda dilindungi SIP. Jika hilang kerja, elaun dibayar 3 hingga 6 bulan.", K("3-6 bulan", "elaun mencari pekerjaan")
        if p["work_type"] in ("gig", "self"):
            return "SIP untuk pekerja bergaji. Anda dilindungi melalui skim PERKESO pekerjaan sendiri.", None
        return "Kelayakan SIP anda perlu disahkan dengan PERKESO.", None
    if i == "dismissal":
        left = n["baki_hari"]
        return ((f"Tinggal {left} hari untuk memfailkan representasi ke JPPM." if left >= 0 else f"Tempoh 60 hari telah tamat {-left} hari lalu."),
                K(f"{left} hari" if left >= 0 else "Tamat", "baki had 60 hari"))
    if i == "gig_status":
        return {"ok": "Anda pekerja gig yang dilindungi Akta 872.", "warn": "Anda mungkin tidak termasuk dalam takrif pekerja gig."}.get(st, "Kerja anda dilindungi hanya jika disenaraikan dalam Jadual Akta 872."), None
    if i == "gig_rights":
        return "Anda berhak tahu kadar bayaran dahulu dan dibayar tepat pada masa.", K("7 hari", "bayaran jika tiada tempoh dipersetujui")
    if i == "gig_algorithm":
        return "Platform mesti beritahu cara algoritma menilai anda dan beri semakan oleh manusia.", K("14 hari", "gantung akaun maksimum")
    if i == "gig_social":
        return "Platform mesti mendaftar anda dengan PERKESO dan mencarum bagi pihak anda.", K("1.25%", "potongan PERKESO setiap kerja")
    if i == "gig_file":
        return "Aduan kepada platform dahulu, kemudian Pendamai JPPM, kemudian Tribunal Pekerja Gig.", K("30 hari", "aduan dalaman platform")
    if i == "gig_income":
        return "Kadar pendapatan minimum pekerja gig belum ditetapkan.", None
    if i == "gig_ended":
        return "Minta penjelasan bertulis daripada platform dan failkan aduan segera.", K(f"{n['hari_berlalu']} hari", "sejak tamat")
    if i == "self_status":
        return "Akta Kerja tidak terpakai. Anda boleh daftar skim PERKESO pekerjaan sendiri.", None
    return s["what_you_get"].split(". ")[0].rstrip(".") + ".", None


def _stats(p, secs, dls):
    """3-4 headline numbers."""
    by = {s["id"]: s for s in secs}
    out = []
    S = lambda v, l, tone="": {"value": v, "label": l, "tone": tone}
    if p["work_type"] == "gig":
        if p["nationality"] == "foreign":
            return []
        if p["platform"] != "non_platform":
            out.append(S("1.25%", "potongan PERKESO setiap kerja", "dark"))
        out += [S("7 hari", "bayaran selepas kerja siap"), S("30 hari", "aduan dalaman platform"), S("14 hari", "rayuan ke Mahkamah Tinggi")]
        return out[:4]
    for d in dls:
        if d.get("days_left") is not None:
            out.append(S(f"{d['days_left']} hari" if d["days_left"] >= 0 else "Tamat", "baki had 60 hari dibuang kerja", "red"))
    mw = by.get("min_wage")
    if mw and mw["status"] == "warn":
        out.append(S(rm0(mw["numbers"]["kurang_sebulan"]), "gaji kurang sebulan", "red"))
    elif mw and "gaji_anda" in mw["numbers"]:
        out.append(S(rm0(mw["numbers"]["gaji_minimum_sebulan"]), "gaji minimum sebulan", "green"))
    ot = by.get("overtime")
    if ot and "kadar_sejam" in ot["numbers"]:
        out.append(S(rm(ot["numbers"]["lebih_masa_hari_biasa_sejam"]), "lebih masa sejam (1.5x)"))
    lv = by.get("leave")
    if lv:
        out.append(S(f"{lv['numbers']['cuti_tahunan_hari']} hari", "cuti tahunan"))
        out.append(S(f"{lv['numbers']['cuti_sakit_hari']} hari", "cuti sakit setahun"))
    nt = by.get("notice")
    if nt:
        out.append(S(f"{nt['numbers']['notis_minggu']} minggu", "notis penamatan"))
    return out[:4]


def _route(p, dls):
    """Filing route as steps: title (short) + note (plain)."""
    g = C["gig"]
    if p["work_type"] == "gig" and p["nationality"] != "foreign":
        return {"title": "Cara membuat tuntutan: pekerja gig", "basis": basis("gig_dispute", "gig_tpg"), "steps": [
            {"title": "Aduan dalaman", "sub": f"{g['grievance_days']} hari", "note": f"Hantar aduan bertulis kepada platform. Mereka mesti selesaikan dalam {g['grievance_days']} hari. Tidak untuk kes penyahaktifan."},
            {"title": "Pendamai JPPM", "sub": "pendamaian", "note": "Jika tidak selesai, failkan kepada Pendamai di Jabatan Perhubungan Perusahaan Malaysia (eAduan Gig atau pejabat JPPM)."},
            {"title": "Tribunal Pekerja Gig", "sub": "perbicaraan", "note": "Jika pendamaian gagal, Pendamai merujuk kes ke Tribunal. Anda tidak boleh memfailkan terus. Peguam tidak dibenarkan."},
            {"title": "Award", "sub": f"{g['grievance_days']} hari", "note": "Tribunal membuat award tanpa lengah dan, jika boleh, dalam 30 hari selepas perbicaraan terakhir."},
            {"title": "Rayuan", "sub": f"{g['appeal_days']} hari", "note": f"Pihak yang tidak puas hati boleh merayu ke Mahkamah Tinggi dalam {g['appeal_days']} hari dari tarikh award."}]}
    if p["work_type"] in ("employee", "domestic") and p["ended_on"]:
        left = dls[0]["days_left"] if dls else None
        return {"title": "Cara membuat tuntutan: dibuang kerja tanpa sebab", "basis": basis("ira_s20"), "steps": [
            {"title": "Failkan representasi", "sub": "60 hari" + (f" (baki {left})" if left is not None and left >= 0 else ""), "note": "Hantar representasi bertulis ke pejabat JPPM yang terdekat dengan tempat kerja anda dalam 60 hari selepas dibuang kerja."},
            {"title": "JPPM mendamaikan", "sub": "perundingan", "note": "Pengarah Jeneral mengambil langkah perlu untuk penyelesaian cepat. Anda boleh mewakili diri sendiri."},
            {"title": "Menteri merujuk", "sub": "jika gagal", "note": "Jika tiada kemungkinan selesai, Menteri boleh merujuk kes kepada Mahkamah Perusahaan."},
            {"title": "Award", "sub": "Mahkamah Perusahaan", "note": "Mahkamah membuat award. Award menghalang tuntutan ganti rugi lain di mahkamah bagi pembuangan yang sama."}]}
    return None


def run(a, today=None):
    a = a or {}
    today = today or _today(a)
    p = _clean(a, today)
    wt, state = p["work_type"], p["state"]
    region = "sabah" if state == "Sabah" else "sarawak" if state == "Sarawak" else "semenanjung"
    tk = None
    secs, dls = [], []
    contacts_ids = []
    if wt == "gig":
        secs, dls = s_gig(p, today)
        contacts_ids = [("tpg", "Tribunal Pekerja Gig (selepas pendamaian)"), ("gig_eaduan", "Failkan aduan pekerja gig"),
                        ("jppm", "Pendamai aduan pekerja gig"), ("perkeso", "Perlindungan keselamatan sosial")]
        law = "Akta Pekerja Gig 2025 [Akta 872]"
        headline = ("Anda dilindungi Akta Pekerja Gig 2025" if p["nationality"] != "foreign" and p["platform"] != "non_platform"
                    else "Semak sama ada anda dilindungi Akta Pekerja Gig 2025")
    elif wt == "self":
        secs = s_self(p)
        contacts_ids = [("perkeso", "Skim keselamatan sosial pekerjaan sendiri"), ("tpg", "Jika anda pekerja gig")]
        law = "Tiada kontrak perkhidmatan; SKSPS [Akta 789]"
        headline = "Anda bekerja sendiri"
    else:
        if region != "semenanjung":
            secs = s_sabah_sarawak(p, tk)
            secs.append(s_minwage(p, domestic=(wt == "domestic")))
            secs.append(s_eis(p, tk))
            law = "Ordinan Buruh Sabah [Bab 67]" if region == "sabah" else "Ordinan Buruh Sarawak [Bab 76]"
            contacts_ids = [("jtksbh" if region == "sabah" else "jtkswk", "Kadar kerja lebih masa, cuti dan tuntutan gaji"), ("jppm", "Dibuang kerja"), ("perkeso", "SIP dan faedah PERKESO")]
        elif wt == "domestic":
            secs = s_domestic(p, tk)
            law = "Akta Kerja 1955 (sebahagian terpakai)"
            contacts_ids = [("jtksm", "Gaji tertunggak dan persetujuan kerja"), ("jppm", "Dibuang kerja"), ("perkeso", "SIP dan faedah PERKESO")]
        else:
            secs = s_employee_ea(p, tk)
            secs.append(s_eis(p, tk))
            law = "Akta Kerja 1955 [Akta 265]"
            contacts_ids = [("jtksm", "Gaji, lebih masa, cuti"), ("jppm", "Dibuang kerja"), ("perkeso", "SIP dan faedah PERKESO")]
        d, dl = s_dismissal(p, today)
        if d:
            secs.append(d)
            dls.append(dl)
            contacts_ids.sort(key=lambda c: c[0] != "jppm")
        headline = f"Anda ialah pekerja bergaji di {state}"
    ag = agencies()
    contacts = [contact(ag, k, r) for k, r in contacts_ids]
    n_warn = sum(s["status"] == "warn" for s in secs)
    profile = {"label": LABEL[wt], "work_type": wt, "state": state, "region": region, "law": law, "headline": headline,
               "covered": secs[0]["status"] == "ok" if secs else False, "warnings": n_warn, "generated": today.isoformat(),
               "answers": {k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in p.items()}}
    for s in secs:
        s["short"], s["key"] = _brief(s, {**p, "region": region})
    return {"profile": profile, "sections": secs, "deadlines": dls, "contacts": contacts, "stats": _stats(p, secs, dls),
            "route": _route(p, dls), "complaint_text": complaint_text(p, secs), "verified_on": RULES["verified_on"]}


@router.post("/check")
def check(body: Body):
    return run(body.answers)


# ---------- PDF ----------
STATUS = {"ok": ("SESUAI", "#127A3E"), "check": ("SEMAK", "#B45309"), "warn": ("AMARAN", "#C80E2F")}
DISCLAIMER = ("Ringkasan am berdasarkan jawapan anda dan teks undang-undang yang disemak pada {v}. Ini bukan nasihat guaman dan bukan keputusan rasmi. "
              "Prototaip KESUMA AI: sahkan dengan JTK, JPPM atau PERKESO sebelum bertindak.")


def _pdf_html(r, scale):
    e = html.escape
    f = 9.4 * scale
    css = (f"body{{font-family:sans-serif;font-size:{f:.2f}pt;color:#130D10}} "
           f"h2{{font-size:{f * 1.35:.2f}pt;color:#030E5D;margin:0 0 2pt 0}} "
           f"h3{{font-size:{f * 1.1:.2f}pt;color:#030E5D;margin:5pt 0 1pt 0}} "
           f"p{{margin:0 0 2pt 0}} .m{{color:#5B6275;font-size:{f * 0.9:.2f}pt}} "
           f"b.s{{font-size:{f * 0.85:.2f}pt}} .d{{background-color:#FDEDEF;color:#6B0A1B;padding:3pt;margin:3pt 0}}")
    pr = r["profile"]
    out = [f"<h2>{e(pr['headline'])}</h2>",
           f"<p class='m'>Profil: {e(pr['label'])}, {e(pr['state'])}. Undang-undang utama: {e(pr['law'])}.</p>"]
    for d in r["deadlines"]:
        if d["days_left"] is not None:
            msg = f"Baki {d['days_left']} hari (hingga {d['date']})" if d["days_left"] >= 0 else f"Tempoh tamat {-d['days_left']} hari lalu ({d['date']})"
            out.append(f"<p class='d'><b>TARIKH AKHIR:</b> {e(d['label'])}. {e(msg)}.</p>")
        else:
            out.append(f"<p class='d'><b>PERHATIAN:</b> {e(d['label'])}.</p>")
    for s in r["sections"]:
        lab, col = STATUS[s["status"]]
        txt = s["what_you_get"]
        out.append(f"<h3><b class='s' style='color:{col}'>[{lab}]</b> {e(s['title'])}</h3><p>{e(txt)}</p>")
    by_act = {}
    for s in r["sections"]:
        for b in s["basis"]:
            secs = by_act.setdefault(b["act"], [])
            sc = b["section"].split(" (")[0]
            if sc not in secs:
                secs.append(sc)
    refs = [f"{act}: {', '.join(v)}" for act, v in by_act.items()]
    out.append("<h3>Asas undang-undang</h3><p class='m'>" + e(" | ".join(refs)) + "</p>")
    out.append("<h3>Hubungi</h3><p class='m'>" + e("; ".join(
        f"{c['name']} ({c['url'].replace('https://', '').rstrip('/')}" + (f", {c['phone']}" if c["phone"] else "") + ")" for c in r["contacts"])) + "</p>")
    return "<body>" + "".join(out) + "</body>", css


def make_pdf(r):
    mb = pymupdf.paper_rect("a4")
    where = pymupdf.Rect(34, 92, mb.width - 34, mb.height - 56)
    data = None
    for scale in (1.0, 0.94, 0.88, 0.82, 0.76, 0.7, 0.64, 0.58):
        body, css = _pdf_html(r, scale)
        buf = io.BytesIO()
        writer = pymupdf.DocumentWriter(buf)
        story = pymupdf.Story(html=body, user_css=css)
        pages, more = 0, 1
        while more and pages < 4:
            dev = writer.begin_page(mb)
            more, _ = story.place(where)
            story.draw(dev)
            writer.end_page()
            pages += 1
        writer.close()
        data = buf.getvalue()
        if pages == 1 and not more:
            break
    doc = pymupdf.open("pdf", data)
    page = doc[0]
    navy, red = (3 / 255, 14 / 255, 93 / 255), (200 / 255, 14 / 255, 47 / 255)
    page.draw_rect(pymupdf.Rect(0, 0, mb.width, 74), color=None, fill=navy)
    page.draw_rect(pymupdf.Rect(0, 74, mb.width, 78), color=None, fill=red)
    page.insert_text((34, 32), "KESUMA", fontname="hebo", fontsize=20, color=(1, 1, 1))
    page.insert_text((34, 48), "Kementerian Sumber Manusia, Malaysia", fontname="helv", fontsize=8.5, color=(1, 1, 1))
    page.insert_text((34, 63), "SEMAK HAK SAYA  |  Ringkasan hak pekerja (prototaip KESUMA AI)", fontname="hebo", fontsize=9.5, color=(1, 1, 1))
    page.insert_text((mb.width - 150, 32), f"Dijana: {r['profile']['generated']}", fontname="helv", fontsize=8.5, color=(1, 1, 1))
    disc = DISCLAIMER.format(v=r["verified_on"])
    page.draw_line((34, mb.height - 52), (mb.width - 34, mb.height - 52), color=(0.8, 0.8, 0.85), width=0.6)
    page.insert_textbox(pymupdf.Rect(34, mb.height - 49, mb.width - 34, mb.height - 12), disc, fontname="helv", fontsize=7, color=(0.35, 0.38, 0.46))
    out = doc.tobytes()
    doc.close()
    return out


@router.post("/pdf")
def pdf(body: Body):
    r = run(body.answers)
    return Response(make_pdf(r), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="semak-hak-saya.pdf"'})


