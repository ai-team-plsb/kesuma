"""Build app/data/assistant/acts.json from the official PDFs in this folder.

Run from the project root:  .venv\\Scripts\\python -X utf8 data\\raw\\assistant\\build_acts.py
Every text_en / text_ms is cut verbatim from the extracted official PDF text (footnote asterisks and page furniture removed).
quote_en / quote_ms are verbatim excerpts of that text (paragraph ranges), joined by " [...] ".
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sections import section  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "app", "data", "assistant", "acts.json")
AGC = "https://lom.agc.gov.my/ilims/upload/portal/akta/"
SRC = json.load(open(os.path.join(HERE, "_sources.json")))

ACTS = {
    "ea": dict(no="Act 265", no_ms="Akta 265", en="Employment Act 1955", ms="Akta Kerja 1955", en_file="a265_en", ms_file=None,
               as_at="2023-08-01", as_at_note="AGC reprint 'As at 1 August 2023' (incorporates Act A1651, in force 1 January 2023)",
               url_en=SRC["a265_en"], url_ms=None),
    "pa": dict(no="Act 150", no_ms="Akta 150", en="Passports Act 1966", ms="Akta Pasport 1966", en_file="a150_en", ms_file=None,
               as_at="2006-01-01", as_at_note="AGC reprint incorporating all amendments up to 1 January 2006 (the BM PDF is a scanned image without text)",
               url_en=SRC["a150_en"], url_ms=None),
    "ira": dict(no="Act 177", no_ms="Akta 177", en="Industrial Relations Act 1967", ms="Akta Perhubungan Perusahaan 1967", en_file="a177_en", ms_file=None,
                as_at="2021-11-01", as_at_note="AGC updated text 'As at 1 November 2021'", url_en=SRC["a177_en"], url_ms=None),
    "osha": dict(no="Act 514", no_ms="Akta 514", en="Occupational Safety and Health Act 1994", ms="Akta Keselamatan dan Kesihatan Pekerjaan 1994",
                 en_file="a514new_en", ms_file="a514new_ms", as_at="2024-06-01",
                 as_at_note="AGC updated text 'As at 1 June 2024' (incorporates Act A1648), as published by DOSH",
                 url_en="http://dosh.gov.my/wp-content/uploads/2025/11/1-BI.pdf", url_ms="http://dosh.gov.my/wp-content/uploads/2025/11/1-BM.pdf"),
    "nadopod": dict(no="P.U.(A) 128/2004", no_ms="P.U.(A) 128/2004", en="Occupational Safety and Health (Notification of Accident, Dangerous Occurrence, Occupational Poisoning and Occupational Disease) Regulations 2004",
                    ms="Peraturan-Peraturan Keselamatan dan Kesihatan Pekerjaan (Pemberitahuan Kemalangan, Kejadian Berbahaya, Keracunan Pekerjaan dan Penyakit Pekerjaan) 2004",
                    en_file=None, ms_file=None, as_at="2004-04-22", as_at_note="Federal Government Gazette 22 April 2004 (English text)",
                    url_en="https://cdn1.npcdn.net/userfiles/28826/download/1788848177_d584b7d5a85fe909cb8ee2ace1e9c772/OCCUPATIONAL_SAFETY_AND_HEALTH_(NOTIFICATION_OF_ACCIDENT,_DANGEROUS_OCCURRENCE,_OCCUPATIONAL_POISONING_AND_OCCUPATIONAL_DISEASE)_REGULATIONS.pdf",
                    url_ms=None),
    "mwo": dict(no="P.U.(A) 376/2024", no_ms="P.U.(A) 376/2024", en="Minimum Wages Order 2024", ms="Perintah Gaji Minimum 2024",
                en_file=None, ms_file=None, as_at="2024-12-04", as_at_note="Federal Government Gazette 4 December 2024 (made 2 December 2024)",
                url_en="https://amcham.com.my/wp-content/uploads/PUA-376.pdf", url_ms="https://amcham.com.my/wp-content/uploads/PUA-376.pdf"),
    "gwa": dict(no="Act 872", no_ms="Akta 872", en="Gig Workers Act 2025", ms="Akta Pekerja Gig 2025", en_file="a872_en", ms_file="a872_ms",
                as_at="2025-12-31", as_at_note="AGC text as published in the Gazette 31 December 2025 (Royal Assent 16 December 2025)",
                url_en=SRC["a872_en"], url_ms=SRC["a872_ms"]),
    "eisa": dict(no="Act 800", no_ms="Akta 800", en="Employment Insurance System Act 2017", ms="Akta Sistem Insurans Pekerjaan 2017", en_file="a800_en", ms_file="a800_ms",
                 as_at="2022-09-01", as_at_note="AGC updated text 'As at 1 September 2022'", url_en=SRC["a800_en"], url_ms=SRC["a800_ms"]),
    "emshaa": dict(no="Act 446", no_ms="Akta 446", en="Employees' Minimum Standards of Housing, Accommodations and Amenities Act 1990",
                   ms="Akta Standard Minimum Perumahan, Penginapan dan Kemudahan Pekerja 1990", en_file="a446_en", ms_file="a446_ms",
                   as_at="2021-02-01", as_at_note="AGC reprint 'As at 1 February 2021'", url_en=SRC["a446_en"], url_ms=SRC["a446_ms"]),
    "essa": dict(no="Act 4", no_ms="Akta 4", en="Employees' Social Security Act 1969", ms="Akta Keselamatan Sosial Pekerja 1969", en_file="a4_en", ms_file="a4_ms",
                 as_at="2024-10-01", as_at_note="AGC updated text 'As at 1 October 2024'", url_en=SRC["a4_en"], url_ms=SRC["a4_ms"]),
}

# id, act, section number in the PDF, label, title_en, title_ms, excerpts (inclusive paragraph ranges)
S = [
    ("pa-12-1-f", "pa", "12", "12(1)(f)", "Offences", "Kesalahan", [(0, 0), (6, 6), (10, 10)]),
    ("ea-12", "ea", "12", "12", "Termination of contract by notice", "Penamatan kontrak dengan notis", [(0, 5)]),
    ("ea-19", "ea", "19", "19", "Time of payment of wages", "Masa pembayaran upah", [(0, 1)]),
    ("ea-20", "ea", "20", "20", "Payment on normal termination of contract", "Pembayaran apabila kontrak ditamatkan secara biasa", [(0, 0)]),
    ("ea-24", "ea", "24", "24", "Deductions from wages", "Potongan daripada upah", [(0, 1), (18, 18)]),
    ("ea-37", "ea", "37", "37", "Maternity leave and allowance", "Cuti bersalin dan elaun bersalin", [(0, 2), (10, 10), (19, 20)]),
    ("ea-59", "ea", "59", "59", "Rest day", "Hari rehat", [(0, 0)]),
    ("ea-60", "ea", "60", "60", "Work on rest day", "Kerja pada hari rehat", [(0, 0), (9, 9)]),
    ("ea-60a", "ea", "60a", "60A", "Hours of work and overtime", "Waktu bekerja dan kerja lebih masa", [(0, 4), (21, 21)]),
    ("ea-60d", "ea", "60d", "60D", "Paid public holidays", "Cuti umum bergaji", [(0, 7), (18, 19), (21, 21)]),
    ("ea-60e", "ea", "60e", "60E", "Annual leave", "Cuti tahunan", [(0, 3)]),
    ("ea-60f", "ea", "60f", "60F", "Sick leave", "Cuti sakit", [(0, 0), (3, 7), (11, 13)]),
    ("ea-60fa", "ea", "60fa", "60FA", "Paternity leave", "Cuti paterniti", [(0, 0)]),
    ("ea-69", "ea", "69", "69", "Director General's power to inquire into complaints", "Kuasa Ketua Pengarah menyiasat aduan", [(0, 3)]),
    ("ea-81b", "ea", "81b", "81B", "Inquiry into complaints of sexual harassment", "Siasatan terhadap aduan gangguan seksual", [(0, 0), (5, 5)]),
    ("ea-90b", "ea", "90b", "90B", "Forced labour", "Buruh paksa", [(0, 0)]),
    ("ea-91", "ea", "91", "91", "Offences under Parts III and IV (wages)", "Kesalahan di bawah Bahagian III dan IV (upah)", [(0, 3)]),
    ("ira-20", "ira", "20", "20", "Reinstatement in employment", "Pengembalian semula ke dalam pekerjaan", [(0, 2)]),
    ("osha-32", "osha", "32", "32", "Notification of accidents, dangerous occurrence, occupational poisoning and occupational diseases", "Pemberitahuan kemalangan, kejadian berbahaya, keracunan pekerjaan dan penyakit pekerjaan", [(0, 0)]),
    ("eisa-29", "eisa", "29", "29", "Determination of period for making claim for benefits", "Penentuan tempoh untuk membuat tuntutan faedah", [(0, 1)]),
    ("eisa-30", "eisa", "30", "30", "Loss of employment", "Kehilangan pekerjaan", [(0, 6)]),
    ("eisa-34", "eisa", "34", "34", "Job search allowance", "Elaun mencari kerja", [(0, 2)]),
    ("gwa-2-gigworker", "gwa", "2", "2", "Interpretation (gig worker)", "Tafsiran (pekerja gig)", "GIGDEF"),
    ("gwa-8", "gwa", "8", "8", "Rights of gig worker", "Hak pekerja gig", [(0, 8)]),
    ("gwa-12", "gwa", "12", "12", "Deduction of earnings, tip and gratuities", "Potongan pendapatan, tip dan ganjaran", [(0, 3)]),
    ("gwa-14", "gwa", "14", "14", "Deactivation under service agreement", "Penyahaktifan di bawah perjanjian perkhidmatan", [(0, 2)]),
    ("gwa-24", "gwa", "24", "24", "Establishment of Tribunal", "Penubuhan Tribunal", [(0, 0)]),
    ("gwa-33", "gwa", "33", "33", "Jurisdiction and power of Tribunal", "Bidang kuasa dan kuasa Tribunal", [(0, 0)]),
    ("gwa-82", "gwa", "82", "82", "Rights of gig worker under this Part", "Hak pekerja gig di bawah Bahagian ini", [(0, 2)]),
    ("emshaa-24d", "emshaa", "24d", "24D", "Accommodation to be certified with Certificate for Accommodation", "Penginapan hendaklah diperakukan dengan Perakuan Penginapan", [(0, 0)]),
    ("emshaa-24f", "emshaa", "24f", "24F", "Accommodation to comply with minimum standards", "Penginapan hendaklah mematuhi standard minimum", [(0, 0)]),
    ("emshaa-24g", "emshaa", "24g", "24G", "Deductions in respect of rent or charge for accommodation", "Potongan berkenaan dengan sewa atau bayaran penginapan", [(0, 0)]),
    ("essa-5", "essa", "5", "5", "All employees to be insured", "Semua pekerja hendaklah diinsuranskan", [(0, 0)]),
    ("essa-15", "essa", "15", "15", "Benefits", "Faedah", [(0, 0), (2, 2), (7, 7)]),
    ("essa-53", "essa", "53", "53", "Employer not to dismiss or punish employee during period of temporary disablement", "Majikan tidak boleh membuang kerja atau menghukum pekerja semasa tempoh hilang upaya sementara", [(0, 1)]),
]

MWO_EN = [
    "1. (2) Except for paragraphs 4 and 5, this Order comes into operation on 1 February 2025.",
    "5. (1) The minimum wages rates payable to an employee with effect from 1 August 2025 shall be as follows: [Table] Monthly RM1,700; Hourly RM8.72; Daily (number of working days in a week: 6 / 5 / 4) RM65.38 / RM78.46 / RM98.08.",
    "3. (3) This paragraph shall apply to an employee employed by— (a) an employer who employs five or more employees; and (b) regardless of the number of employees employed, an employer who carries out a professional activity classified under the Malaysia Standard Classification of Occupations (MASCO) as published officially by the Ministry of Human Resources.",
    "5. (3) This paragraph shall apply to employee employed by an employer who employs less than five employees other than an employer referred to in subsubparagraph 3(3)(b).",
    "2. This Order shall not apply to a domestic servant as defined under subsection 2(1) of the Employment Act 1955 [Act 265], subsection 2(1) of the Sabah Labour Ordinance [Cap. 67] and subsection 2(1) of the Sarawak Labour Ordinance [Cap. 76].",
]
MWO_MS = [
    "1. (2) Kecuali bagi perenggan 4 dan 5, Perintah ini mula berkuat kuasa pada 1 Februari 2025.",
    "5. (1) Kadar gaji minimum yang kena dibayar kepada seseorang pekerja berkuat kuasa mulai 1 Ogos 2025 hendaklah seperti yang berikut: [Jadual] Bulanan RM1,700; Setiap jam RM8.72; Harian (bilangan hari bekerja dalam seminggu: 6 / 5 / 4) RM65.38 / RM78.46 / RM98.08.",
    "3. (3) Perenggan ini terpakai bagi pekerja yang diambil kerja oleh— (a) seseorang majikan yang mengambil kerja lima orang pekerja atau lebih; dan (b) tanpa mengira bilangan pekerja yang diambil bekerja, majikan yang menjalankan suatu aktiviti profesional yang dikelaskan di bawah Piawaian Pengelasan Pekerjaan Malaysia (MASCO) sebagaimana yang diterbitkan secara rasmi oleh Kementerian Sumber Manusia.",
    "5. (3) Perenggan ini hendaklah terpakai bagi pekerja yang diambil kerja oleh seseorang majikan yang mengambil kerja kurang daripada lima orang pekerja selain majikan yang disebut dalam subsubperenggan 3(3)(b).",
    "2. Perintah ini tidak terpakai bagi pekerja domestik sebagaimana yang ditakrifkan di bawah subseksyen 2(1) Akta Kerja 1955 [Akta 265], subseksyen 2(1) Ordinan Buruh Sabah [Bab 67] dan subseksyen 2(1) Ordinan Buruh Sarawak [Bab 76].",
]
# Gazette says "pekhidmat domestik" in the BM text; keep the gazette's own word.
MWO_MS[4] = MWO_MS[4].replace("pekerja domestik", "pekhidmat domestik")


def read(name):
    return open(os.path.join(HERE, name + ".txt"), encoding="utf-8").read()


def nadopod_reg5():
    t = read("nadopod")
    i = t.index("Notification and reporting of accident and dangerous occurrence\n5. (1)")
    j = t.index("(2) Whenever any accident", i)
    block = t[i:j]
    k = block.index("(1) Whenever")
    txt = re.sub(r"\s*\n\s*", " ", block[k:]).strip()
    txt = re.sub(r"\s*\((aa|bb)\)", r"\n(\1)", txt)
    return txt.replace(" (a) death; or (b)", "\n(a) death; or\n(b)").replace(" or where a dangerous", "\nor where a dangerous")


def gigdef(lang):
    t = section(read("a872_" + lang), "2")
    if lang == "en":
        a, b = "“gig worker” means an individual who—", "(c) receives earnings for the service;"
    else:
        a, b = "“pekerja gig” ertinya seseorang individu yang—", "(c) menerima pendapatan bagi perkhidmatan itu;"
    i = t.index(a)
    j = t.index(b, i) + len(b)
    return t[i:j]


def slice_paras(paras, ranges):
    return " [...] ".join("\n".join(paras[a:b + 1]) for a, b in ranges)


def main():
    sections = []
    warn = []
    for sid, ak, num, label, t_en, t_ms, ex in S:
        a = ACTS[ak]
        en = section(read(a["en_file"]), num)
        ms = section(read(a["ms_file"]), num) if a["ms_file"] else None
        if en is None:
            raise SystemExit(f"missing {sid}")
        if ex == "GIGDEF":
            qen, qms = gigdef("en"), gigdef("ms")
            qen = qen.replace("\n", "\n")
        else:
            pe = en.split("\n")
            qen = slice_paras(pe, ex)
            qms = None
            if ms:
                pm = ms.split("\n")
                hi = max(b for _, b in ex)
                mark = lambda x: x.split(" ")[0] if x[:1] == "(" else ""
                if len(pm) > hi and all(mark(pm[i]) == mark(pe[i]) for i in range(hi + 1)):
                    qms = slice_paras(pm, ex)
                else:
                    warn.append(f"{sid}: para count en {len(pe)} vs ms {len(pm)}; ms quote omitted")
        sections.append(dict(id=sid, act=ak, kind="section", section=label, title_en=t_en, title_ms=t_ms, text_en=en, text_ms=ms,
                             quote_en=qen, quote_ms=qms, source_url=a["url_en"], source_url_ms=a["url_ms"], as_at=a["as_at"]))
    # Hand-built entries
    a = ACTS["nadopod"]
    r5 = nadopod_reg5()
    sections.append(dict(id="nadopod-5", act="nadopod", section="5(1)", kind="regulation", title_en="Notification and reporting of accident and dangerous occurrence",
                         title_ms="Pemberitahuan dan pelaporan kemalangan dan kejadian berbahaya", text_en=r5, text_ms=None, quote_en=r5, quote_ms=None,
                         source_url=a["url_en"], source_url_ms=None, as_at=a["as_at"]))
    a = ACTS["mwo"]
    sections.append(dict(id="mwo-5", act="mwo", section="1(2), 5(1)", kind="paragraph", title_en="Minimum wages rates (RM1,700 a month, RM8.72 an hour)",
                         title_ms="Kadar gaji minimum (RM1,700 sebulan, RM8.72 sejam)", text_en="\n".join(MWO_EN), text_ms="\n".join(MWO_MS),
                         quote_en="\n".join(MWO_EN[:2]), quote_ms="\n".join(MWO_MS[:2]), source_url=a["url_en"], source_url_ms=a["url_ms"], as_at=a["as_at"],
                         note="Table transcribed to a line; text_en/text_ms give paragraphs 1(2), 5(1), 3(3), 5(3) and 2 of the Order in that order. Rates apply to all employers from 1 August 2025; employers with five or more employees (and employers of MASCO professional activities) from 1 February 2025."))
    out = {"_note": "Texts copied verbatim from official sources (AGC updated texts/reprints, Federal Gazette). Footnote asterisks and page furniture removed. See source_url and as_at per section.",
           "acts": {k: {x: v for x, v in a.items() if x not in ("en_file", "ms_file")} for k, a in ACTS.items()}, "sections": sections}
    for k, v in out["acts"].items():
        v["name_en"], v["name_ms"] = v.pop("en"), v.pop("ms")
    # integrity: quotes are substrings of the full text
    for s in sections:
        for ql, tl in (("quote_en", "text_en"), ("quote_ms", "text_ms")):
            if s[ql] and s[tl]:
                for part in s[ql].split(" [...] "):
                    if part not in s[tl]:
                        raise SystemExit(f"quote not verbatim: {s['id']} {ql}")
        for k in ("text_en", "text_ms"):
            if s[k] and re.search(r"Laws of Malaysia|Undang-Undang Malaysia|\bACT \d+\b|=====PAGE", s[k]):
                warn.append(f"{s['id']} {k}: page furniture left")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", OUT, len(sections), "sections")
    for w in warn:
        print("WARN", w)


if __name__ == "__main__":
    main()

