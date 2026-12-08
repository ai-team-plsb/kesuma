import sys
sys.path.insert(0, ".")
from app.features.complaints import analyse
T = "2026-12-07"
cases = [
 "Dah 3 bulan gaji tak masuk, majikan tak jawab call",
 "Gaji saya tak masuk sebulan",
 "OT tak dibayar, kerja 12 jam sehari di Kuching",
 "My boss holds my passport and won't let me leave",
 "Kena buang kerja semalam tanpa notis",
 "Terjatuh dari scaffold di tapak bina di Shah Alam, kaki patah",
 "Nak tuntut pampasan PERKESO selepas kemalangan kerja",
 "Majikan tak caruman PERKESO saya walaupun gaji dipotong",
 "Saya hilang kerja, nak claim SIP",
 "Grab deactivate akaun saya tanpa sebab",
 "Syarikat halang kami menubuhkan kesatuan sekerja",
 "老板拖欠我三个月工资",
 "আমার মালিক ৩ মাস ধরে বেতন দিচ্ছে না",
 "मेरो मालिकले ३ महिनादेखि तलब दिएको छैन",
 "3 மாதமாக சம்பளம் தரவில்லை",
 "ကျွန်တော့်လစာ ၃ လ မပေးဘူး",
 "Supervisor saya ganggu saya secara seksual dan sentuh badan saya",
 "Gaji tak masuk 2 bulan di Kota Kinabalu, Maju Jaya Sdn Bhd, RM4500, kami 20 orang pekerja",
 "Asrama pekerja sesak dan tiada air",
 "Gaji saya RM1200 sebulan sahaja",
 "My employer hasn't paid my wages for 2 weeks and won't answer calls",
 "Majikan potong gaji saya RM300 tanpa sebab",
 "Kena paksa resign pada 15 November 2026",
 "Dah 5 hari tak dapat cuti sakit padahal ada MC",
 "Saya diugut dan dipukul oleh majikan",
 "Kilang tutup, tak dapat faedah pemberhentian",
 "hello",
]
for c in cases:
    r = analyse(c, today=T)
    print(f"{r['category']:26} {r['agency']:8} {r['urgency']:9} {r['lang']} | {c[:55]}")
    if "-v" in sys.argv:
        print("    ", r["urgency_reasons"], r["facts"]["duration"], r["facts"]["employer"], r["facts"]["state"], [s["agency"] for s in r["secondary"]])
