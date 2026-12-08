"""One-off: write verified contact fields into app/data/agencies.json (verified 2026-12-07)."""
import json, os
P = os.path.join(os.path.dirname(__file__), "..", "..", "..", "app", "data", "agencies.json")
SIS = "https://mohr.spab.gov.my/eApps/system/index.do"
PUT = "Pusat Pentadbiran Kerajaan Persekutuan, 62530 Putrajaya"
D = {
    "jtksm": dict(phone="03-8000 8000", email="jtksm@mohr.gov.my",
        address="Aras 5, Setia Perkasa 3, Kompleks Setia Perkasa, " + PUT, complaint_url=SIS,
        source="https://jtksm.gov.my/ms/hubungi-kami/alamat-ibu-pejabat-dan-cawangan ; aduan: https://jtksm.gov.my/ms/perkhidmatan/aduan"),
    "jtksbh": dict(phone="088-238755 / 233820", email="jtknsabah@mohr.gov.my",
        address="Tingkat 1, Blok C & D, Bangunan KWSP, Peti Surat 14557, 88852 Kota Kinabalu, Sabah",
        complaint_url="https://enores.jtksabah.gov.my/aduan",
        source="https://www.jtksabah.gov.my/utama/ (footer) ; https://www.jtksabah.gov.my/utama/perkhidmatan-kami/aduan-buruh-dan-khidmat-nasihat/"),
    "jtkswk": dict(phone="082-242261 / 414062", email="jtknsarawak@mohr.gov.my",
        address="Tingkat 13, Bangunan Sultan Iskandar, Jalan Simpang Tiga, 93532 Kuching, Sarawak", complaint_url="",
        source="https://www.jtkswk.gov.my/v2/ (footer) ; https://www.jtksabah.gov.my/utama/perkhidmatan-kami/aduan-buruh-dan-khidmat-nasihat/"),
    "jppm": dict(phone="03-8886 5434", email="jppm@mohr.gov.my",
        address="Aras 9, Blok Setia Perkasa 4, Kompleks Setia Perkasa, " + PUT,
        complaint_url="https://jpp.mohr.gov.my/daftar-aduan/", source="https://jpp.mohr.gov.my/hubungi-kami/"),
    "jkkp": dict(phone="03-8886 5342", email="",
        address="Aras 5 (Kaunter Utama), Setia Perkasa 4, Kompleks Setia Perkasa, " + PUT,
        complaint_url="https://dosh.gov.my/wordpress/aduan-pertanyaan-perkhidmatan/",
        source="https://dosh.gov.my/my/hubungi-kami/ ; https://dosh.gov.my/wordpress/aduan-pertanyaan-perkhidmatan/"),
    "perkeso": dict(phone="1-300-22-8000", email="", address="Menara PERKESO, 281, Jalan Ampang, 50538 Kuala Lumpur",
        complaint_url="", source="https://www.perkeso.gov.my/ (footer)"),
    "jheks": dict(phone="03-8886 5499", email="jheks@mohr.gov.my",
        address="Aras 2, Blok Setia Perkasa 4, Kompleks Setia Perkasa, " + PUT, complaint_url="", source="https://jheks.mohr.gov.my/ (footer)"),
    "tpg": dict(phone="03-8091 5545", email="tpg@mohr.gov.my",
        address="Aras 6-12, Menara PERKESO Putrajaya, No. 6, Persiaran Perdana, Presint 2, 62100 W.P. Putrajaya",
        complaint_url="", source="https://www.mohr.gov.my/tpg/ (footer dan Soalan Lazim: pertikaian dirujuk melalui Pendamai JPPM atau Menteri)",
        note_ms="Pekerja gig tidak boleh mengadu terus kepada tribunal. Pertikaian dirujuk melalui Pendamai di JPPM atau oleh Menteri (Akta 872, Bahagian IV)."),
    "mp": dict(phone="03-9236 5000", email="mpm@mohr.gov.my",
        address="Level 14, Wisma PERKESO, No. 155, Jalan Tun Razak, 50400 Kuala Lumpur", complaint_url="",
        source="https://www.mp.gov.my/index.php?option=com_sppagebuilder&view=page&id=48&Itemid=192&lang=ms"),
    "jtm": dict(phone="03-8886 5555", email="jtm@mohr.gov.my", address="", complaint_url="", source="https://www.jtm.gov.my/2015v3/ (footer, alamat belum disahkan)"),
    "ptpk": dict(phone="03-4051 6000", email="skillsfund@ptpk.gov.my",
        address="Aras 11, 12C, 15-19 & 27, Menara Dato' Onn, World Trade Centre Kuala Lumpur, 45 Jalan Tun Ismail, 50530 Kuala Lumpur",
        complaint_url="", source="https://www.ptpk.gov.my/ (footer)"),
    "jpk": dict(phone="03-8886 5589", email="jpk@mohr.gov.my",
        address="Aras 7 & 8, Setia Perkasa 4, Kompleks Setia Perkasa, 62530 Putrajaya", complaint_url="", source="https://www.dsd.gov.my/index.php (footer)"),
    "myfuturejobs": dict(phone="", email="myfuturejobs@perkeso.gov.my", address="", complaint_url="", source="https://www.myfuturejobs.gov.my/"),
}
j = json.load(open(P, encoding="utf-8"))
for k, v in D.items():
    j[k].update(v)
json.dump(j, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(len(j), "agencies written")
