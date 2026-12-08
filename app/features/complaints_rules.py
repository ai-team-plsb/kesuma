"""Rules for Aduan Pintar: categories, routing, keywords, documents and next steps.

All text the user sees is Bahasa Melayu. Everything here is deterministic (no external AI).
Legal anchors (verify before changing): Employment Act 1955 (Akta 265) via JTK; Industrial Relations Act 1967
s.20 (60 days to file a dismissal representation) via JPPM; OSHA 1994 via JKKP; Gig Workers Act 2025 (Akta 872)
via JPPM conciliator -> Tribunal Pekerja Gig; Trade Unions Act 1959 via JHEKS.
"""

MIN_WAGE_RM = 1700  # Minimum Wages Order 2024, in force 1 Feb 2025 (source: KESUMA, https://www.mohr.gov.my/)
DISMISSAL_DAYS = 60  # IR Act 1967 s.20(1A)

# ---- shared word lists (ms / en / zh / ta / bn / ne / my) ------------------------------------------------
_NEG_MS = r"\b(?:tak|tidak|x|xde|xda|takde|tiada|belum|masih belum|lewat|lambat|tertunggak|tertangguh|ditahan|kena tahan|tahan|kurang|susah)\b"
_SAL_MS = r"(?:gaji|upah|bayaran|duit gaji)"
_NEG_EN = r"(?:not|never|haven'?t|hasn'?t|didn'?t|doesn'?t|don'?t|won'?t|no|unpaid|late|delay\w*|withh?eld?|owe[sd]?)"
_SAL_EN = r"(?:salary|salaries|wages?|pay|paid|payment|paycheck|payslip)"

# category key -> dict(label, agency rule, patterns [(regex, weight)], docs, steps, expected result)
# agency: 'jtk' (state based) or an agency id
CATS = {}


def _c(key, label, agency, patterns, reason, result, docs, steps, rank):
    CATS[key] = dict(label=label, agency=agency, patterns=patterns, reason=reason, result=result, docs=docs, steps=steps, rank=rank)


_DOC_ID = ("Salinan kad pengenalan / pasport", "Untuk mengesahkan identiti anda sebagai pengadu.")
_DOC_CONTRACT = ("Surat tawaran / kontrak kerja", "Membuktikan jawatan, gaji dan syarat kerja yang dipersetujui.")
_DOC_PAYSLIP = ("Slip gaji dan penyata akaun bank (3-6 bulan)", "Menunjukkan bila gaji terakhir dibayar dan berapa jumlahnya.")
_DOC_MSG = ("Tangkapan skrin WhatsApp / rekod panggilan dengan majikan", "Bukti anda telah cuba menghubungi majikan.")
_DOC_EMPLOYER = ("Maklumat majikan (nama syarikat, alamat, no. SSM jika ada)", "Pegawai perlu tahu siapa yang diadu dan di mana mencarinya.")
_DOC_ATT = ("Kad kerja / rekod kehadiran", "Membuktikan anda benar-benar bekerja pada tempoh tersebut.")

# --- Employment Act matters -> JTK -------------------------------------------------------------------------
_c("gaji_tidak_dibayar", "Gaji tidak dibayar / lewat dibayar", "jtk", [
    (rf"{_SAL_MS}.{{0,22}}{_NEG_MS}\W*(?:masuk|dibayar|bayar|dapat|terima|dijelaskan|diberi|jelas)", 6),
    (rf"{_NEG_MS}\s*(?:di)?\s*(?:bayar|beri|bagi)\s*{_SAL_MS}", 6),
    (rf"{_SAL_MS}.{{0,14}}(?:tertunggak|ditahan|kena tahan|lewat|lambat|belum masuk|tak masuk|tak jelas)", 6),
    (r"tunggakan gaji|gaji tertunggak|tak dapat gaji|belum dapat gaji|tiada gaji|x ?de gaji|takde gaji|tak ada gaji|gaji kena tahan|tahan gaji", 6),
    (rf"{_SAL_EN}.{{0,25}}{_NEG_EN}|{_NEG_EN}.{{0,25}}{_SAL_EN}", 4),
    (r"unpaid (?:salary|wages?)|owe[sd]? me|owing (?:salary|wages)|(?:no|without) (?:salary|pay)\b", 6),
    (r"欠薪|拖欠.{0,4}(?:工资|薪)|没发工资|没有发工资|不发工资|工资.{0,8}(?:没|未|不)(?:发|给|付)", 7),
    (r"சம்பளம்.{0,25}(?:தரவில்லை|கொடுக்கவில்லை|வரவில்லை|தரல|தரலை)", 7),
    (r"বেতন.{0,25}(?:দেয়নি|দেয়নি|পাইনি|দেয় না|দিচ্ছে না|দিচ্ছে না|দেননি|পাচ্ছি না)", 7),
    (r"तलब.{0,25}(?:दिएन|पाएन|दिँदैन|दिंदैन|आएन|दिएको छैन|पाएको छैन)", 7),
    (r"လစာ.{0,25}(?:မပေး|မရ|မထုတ်|မရသေး)", 7),
    (r"slip gaji", 1),
], "Isu gaji tidak dibayar atau lewat dibayar dikuatkuasakan oleh Jabatan Tenaga Kerja di bawah Akta Kerja 1955.",
   "Majikan membayar gaji tertunggak dan JTK mengambil tindakan penguatkuasaan mengikut Akta Kerja 1955.",
   [_DOC_ID, _DOC_CONTRACT, _DOC_PAYSLIP, _DOC_MSG, _DOC_EMPLOYER, _DOC_ATT],
   ["Simpan semua bukti: slip gaji, penyata bank, mesej dan rekod panggilan dengan majikan.",
    "Hantar aduan ini ke Jabatan Tenaga Kerja. Pegawai akan menghubungi majikan dan boleh mengadakan siasatan atau pertanyaan.",
    "Tanya pegawai JTK sebelum anda membuat keputusan berhenti kerja."], 10)

_c("potongan_gaji", "Potongan gaji tidak sah", "jtk", [
    (r"potong(?:an)?\s*(?:gaji|upah)|gaji\s*(?:di|kena\s*)?potong|dipotong|kena potong|potongan (?:haram|tanpa|yang tak)|didenda|denda (?:gaji|rm)|potong (?:untuk|bayar) (?:hostel|levi|alat|agen)", 6),
    (r"deduct(?:ed|ions?)?|(?:cut|fined|penalt\w+).{0,15}(?:salary|wages?|pay)|(?:salary|wages?|pay).{0,15}(?:cut|fined|deduct)", 6),
    (r"扣(?:工资|薪)|罚款", 6), (r"சம்பளத்தில்.{0,12}பிடித்த|சம்பளம்.{0,10}பிடிப்பு", 6),
    (r"বেতন.{0,12}কেটে|কর্তন", 6), (r"तलब.{0,12}(?:काट|कटौती)", 6), (r"လစာ.{0,12}ဖြတ်", 6),
], "Potongan gaji dihadkan oleh Akta Kerja 1955 dan disiasat oleh Jabatan Tenaga Kerja.",
   "Potongan yang tidak sah dipulangkan dan majikan dinasihatkan mematuhi Akta Kerja 1955.",
   [_DOC_ID, _DOC_PAYSLIP, _DOC_CONTRACT, ("Bukti potongan (slip gaji, mesej, notis denda)", "Menunjukkan apa yang dipotong, bila dan atas sebab apa."), _DOC_EMPLOYER],
   ["Bandingkan slip gaji beberapa bulan dan tandakan potongan yang tidak anda setujui.",
    "Hantar aduan ke JTK. Pegawai menyemak sama ada potongan itu dibenarkan."], 20)

_c("gaji_minimum", "Gaji di bawah gaji minimum", "jtk", [
    (r"gaji minimum|minimum wages?|最低工资|குறைந்தபட்ச ஊதிய|ন্যূনতম মজুরি|न्यूनतम (?:तलब|ज्याला)|အနည်းဆုံးလုပ်ခ", 7),
    (r"(?:bawah|kurang dari|kurang daripada|less than|below)\s*(?:gaji\s*)?(?:rm\s*)?1[ ,]?[0-6]\d\d\b", 6),
    (r"(?:tak|tidak|bukan)\s*(?:cukup|sampai)\s*(?:gaji )?minimum", 6),
], "Pematuhan gaji minimum di bawah Perintah Gaji Minimum dikuatkuasakan oleh Jabatan Tenaga Kerja.",
   "Majikan membayar gaji sekurang-kurangnya setara gaji minimum dan menjelaskan kekurangan bayaran.",
   [_DOC_ID, _DOC_CONTRACT, _DOC_PAYSLIP, _DOC_EMPLOYER],
   ["Semak slip gaji: gaji pokok dan jam bekerja.", "Hantar aduan ke JTK untuk disiasat."], 30)

_c("kerja_lebih_masa", "Kerja lebih masa / waktu kerja", "jtk", [
    (r"\bot\b|kerja lebih ?masa|lebih masa|overtime|over time|over-time", 6),
    (r"(?:kerja|bekerja|work\w*)\s*(?:sehingga|sampai|until)?\s*(?:1[0-9]|9)\s*jam|(?:1[0-9]|9)\s*(?:jam|hours?)\s*(?:sehari|sehari|a day|per day|setiap hari)|waktu kerja|working hours|long hours|hari rehat|rest day|tak (?:ada|dapat) rehat|tiada rehat|lebih 45 jam", 5),
    (r"加班|超时|வேலை நேரம்|கூடுதல் நேரம்|ওভারটাইম|অতিরিক্ত সময়|ओभरटाइम|अतिरिक्त समय|အချိန်ပိုလုပ်", 6),
], "Waktu kerja dan bayaran kerja lebih masa diatur oleh Akta Kerja 1955 dan dikuatkuasakan oleh Jabatan Tenaga Kerja.",
   "Majikan membayar kerja lebih masa yang tertunggak dan mematuhi waktu kerja yang dibenarkan.",
   [_DOC_ID, _DOC_CONTRACT, _DOC_PAYSLIP, ("Rekod waktu kerja (kad punch, jadual syif, gambar)", "Membuktikan jam kerja sebenar dan jam lebih masa."), _DOC_EMPLOYER],
   ["Catat tarikh dan jam kerja lebih masa anda setiap hari.", "Hantar aduan ke JTK. Pegawai akan menyemak rekod kehadiran dan bayaran."], 40)

_c("cuti", "Hak cuti (tahunan, sakit, bersalin, umum)", "jtk", [
    (r"\bcuti\b|annual leave|sick leave|maternity|paternity|public holiday|\bmc\b.{0,15}(?:tak|tidak)|产假|病假|年假|விடுப்பு|ছুটি|बिदा|ခွင့်", 5),
    (r"tak (?:bagi|beri|dapat|bagi) cuti|tidak (?:diberi|dibenarkan) cuti|leave (?:not|denied|refused)", 6),
], "Hak cuti diatur oleh Akta Kerja 1955 dan dikuatkuasakan oleh Jabatan Tenaga Kerja.",
   "Majikan memberi atau membayar ganti hak cuti yang dinafikan.",
   [_DOC_ID, _DOC_CONTRACT, ("Surat cuti / MC / permohonan cuti", "Menunjukkan cuti yang dimohon atau dinafikan."), _DOC_MSG, _DOC_EMPLOYER],
   ["Simpan salinan permohonan cuti dan jawapan majikan.", "Hantar aduan ke JTK."], 50)

_c("faedah_penamatan", "Faedah penamatan / ganti notis / pemberhentian (retrenchment)", "jtk", [
    (r"retrench\w*|lay-?off|laid off|faedah (?:pemberhentian|penamatan)|gaji ganti notis|ganti notis|notis (?:penamatan|berhenti)|pampasan (?:berhenti|pemberhentian)|kilang tutup|syarikat tutup|company clos\w+|termination (?:benefit|pay)|severance|pesaraan paksa|vss\b", 6),
    (r"裁员|遣散费|ஆட்குறைப்பு|ছাঁটাই|कटौती गर्न|ဖြတ်သိမ်း.{0,6}လျော်ကြေး", 6),
], "Faedah penamatan dan pemberhentian di bawah Akta Kerja 1955 dikuatkuasakan oleh Jabatan Tenaga Kerja.",
   "Majikan membayar faedah penamatan atau pemberhentian dan gaji ganti notis yang menjadi hak anda.",
   [_DOC_ID, _DOC_CONTRACT, ("Surat penamatan / notis pemberhentian", "Menunjukkan tarikh dan sebab perkhidmatan ditamatkan."), _DOC_PAYSLIP, _DOC_EMPLOYER],
   ["Minta surat penamatan secara bertulis.", "Hantar aduan ke JTK untuk tuntutan faedah. Jika anda rasa pemberhentian tidak adil, JPPM juga boleh membantu."], 60)

_c("pekerja_asing", "Isu pekerja asing", "jtk", [
    (r"pekerja asing|pekerja migran|foreign worker|migrant worker|pekerja bangladesh|pekerja nepal|pekerja myanmar|pekerja indonesia|bangladeshi|nepali|\bagen\b.{0,20}(?:pekerja|kerja)|levi pekerja|levy|plks|permit kerja|work permit|visa kerja|外劳|外籍(?:工人|劳工)|வெளிநாட்டு தொழிலாளர்|প্রবাসী|বিদেশি শ্রমিক|विदेशी (?:कामदार|श्रमिक)|နိုင်ငံခြားသား", 5),
], "Isu pekerja asing di bawah Akta Kerja 1955 dikendalikan oleh Jabatan Tenaga Kerja. Pekerja asing mempunyai hak yang sama untuk membuat aduan.",
   "Isu pekerja asing diselesaikan dan hak anda dilindungi di bawah Akta Kerja 1955.",
   [_DOC_ID, ("Salinan pasport dan permit kerja", "Mengesahkan status pekerjaan anda yang sah."), _DOC_CONTRACT, _DOC_PAYSLIP, _DOC_EMPLOYER],
   ["Simpan salinan pasport dan permit. Jangan serahkan dokumen asal kepada majikan atau ejen.",
    "Hantar aduan ke JTK. Aduan boleh dibuat dalam bahasa anda dan pegawai akan membantu."], 70)

_c("pasport_buruh_paksa", "Pasport ditahan / tanda buruh paksa", "jtk", [
    (r"(?:pasport|passport|paspot).{0,40}(?:tahan|ditahan|simpan|disimpan|ambil|diambil|pegang|dipegang|rampas|tak (?:bagi|pulang)|hold|holds|held|keep|keeps|kept|confiscat\w+|retain\w*|withh?eld|take[ns]?|took)", 8),
    (r"(?:tahan|simpan|ambil|pegang|rampas|hold|holds|keeps?|kept|confiscat\w+|retain\w*|took|takes?|taken).{0,25}(?:pasport|passport|paspot)", 8),
    (r"dikurung|dikunci|kena kurung|tak boleh keluar|tidak boleh keluar|tak dibenarkan keluar|paksa kerja|dipaksa kerja|forced (?:labou?r|to work)|locked (?:in|up)|can'?t leave|cannot leave|won'?t let me leave|debt bondage|hutang (?:agen|majikan)|bonded|trafficking|pemerdagangan orang|tak boleh berhenti", 8),
    (r"护照.{0,10}(?:扣|押|没收|不还)|扣(?:了)?护照|强迫劳动|கடவுச்சீட்டு.{0,15}(?:வைத்|பறி)|பாஸ்போர்ட்.{0,15}(?:வைத்|பறி|எடுத்)|পাসপোর্ট.{0,15}(?:রেখে|আটকে|কেড়ে|নিয়ে)|राहदानी.{0,15}(?:राख|खोस|लग)|पासपोर्ट.{0,15}(?:राख|खोस|लग)|နိုင်ငံကူးလက်မှတ်.{0,15}(?:ထိန်း|သိမ်း|မပေး|ယူ)", 9),
], "Menahan pasport pekerja ialah kesalahan dan tanda buruh paksa perlu disiasat segera. Jabatan Tenaga Kerja menerima aduan ini.",
   "Pasport dipulangkan dan pegawai menyiasat kemungkinan buruh paksa serta memberi perlindungan segera.",
   [("Maklumat majikan dan lokasi anda sekarang", "Pegawai perlu mengetahui di mana anda berada dan siapa yang menahan dokumen anda."),
    ("Salinan atau gambar pasport (jika ada)", "Mengesahkan identiti dan tarikh dokumen ditahan."), _DOC_CONTRACT,
    _DOC_MSG, ("Nombor telefon yang selamat untuk dihubungi", "Supaya pegawai boleh menghubungi anda tanpa diketahui majikan.")],
   ["Jika anda dalam bahaya sekarang, hubungi polis di 999.",
    "Hantar aduan ini segera. Kes ini ditanda TINGGI kerana kemungkinan buruh paksa.",
    "Jangan serahkan pasport asal lagi. Jika sudah ditahan, nyatakan di mana ia disimpan dan oleh siapa."], 3)

_c("perumahan_pekerja", "Perumahan dan kemudahan pekerja", "jtk", [
    (r"rumah pekerja|asrama|hostel|kuarters|penginapan|dormitor\w+|accommodation|tempat tinggal.{0,25}(?:sempit|kotor|teruk|sesak|tiada air|tak ada air)|sesak|tiada air|tak ada air|tandas (?:rosak|kotor)|workers'? housing|akta 446|宿舍|தங்குமிடம்|বাসস্থান|আবাসন|बासस्थान|ဆောင်", 6),
], "Perumahan dan kemudahan pekerja diatur oleh Akta Standard Minimum Perumahan, Penginapan dan Kemudahan Pekerja 1990 (Akta 446) dan dikuatkuasakan oleh Jabatan Tenaga Kerja.",
   "Majikan memperbaiki penginapan dan kemudahan pekerja mengikut standard minimum.",
   [_DOC_ID, ("Gambar atau video penginapan", "Menunjukkan keadaan sebenar tempat tinggal."), _DOC_CONTRACT, _DOC_EMPLOYER],
   ["Ambil gambar atau video penginapan (tarikh kelihatan jika boleh).", "Hantar aduan ke JTK. Pegawai boleh membuat pemeriksaan."], 80)

_c("gangguan_seksual", "Gangguan seksual di tempat kerja", "jtk", [
    (r"gangguan seksual|sexual(?:ly)? harass\w*|harass\w*.{0,20}sex|diraba|raba|dirogol|diperkosa|rogol|ajak tidur|mesej lucah|gambar lucah|sentuh.{0,20}(?:tak senang|tanpa izin|badan)|(?:touch|grop)\w*.{0,20}(?:me|body)|unwanted (?:touch|advances)|molest\w*|性骚扰|性侵|பாலியல் (?:தொல்லை|துன்புறுத்தல்)|যৌন (?:হয়রানি|নির্যাতন)|यौन (?:उत्पीडन|दुर्व्यवहार)|လိင်ပိုင်းဆိုင်ရာ.{0,10}(?:နှောင့်ယှက်|ရက်စက်)", 9),
], "Aduan gangguan seksual di tempat kerja disiasat oleh Jabatan Tenaga Kerja di bawah Akta Kerja 1955.",
   "Siasatan terhadap gangguan seksual dijalankan dan majikan diarahkan mengambil tindakan.",
   [("Catatan kejadian (tarikh, masa, tempat, apa yang berlaku)", "Membantu pegawai menyiasat dengan tepat."), ("Mesej, gambar atau rakaman sebagai bukti", "Bukti menyokong aduan anda."),
    ("Nama saksi (jika ada)", "Saksi boleh mengesahkan kejadian."), _DOC_ID, _DOC_EMPLOYER],
   ["Jika anda dalam bahaya, hubungi polis di 999.", "Catat kejadian dan simpan bukti. Maklumat anda dirahsiakan.",
    "Hantar aduan ini segera. Kes ini ditanda TINGGI."], 4)

_c("diskriminasi", "Diskriminasi di tempat kerja", "jtk", [
    (r"diskriminasi|discriminat\w*|pilih kasih|didiskriminasi|bias (?:kaum|agama|jantina)|(?:hamil|mengandung|pregnan\w*).{0,30}(?:buang|tamat|berhenti|dismiss|fired|terminat\w+)|kerana (?:kaum|bangsa|agama|jantina|umur|kecacatan|oku)|because of my (?:race|religion|gender|age|disability)|歧视|பாகுபாடு|বৈষম্য|भेदभाव|ခွဲခြားဆက်ဆံ", 7),
], "Diskriminasi dalam pekerjaan dikendalikan oleh Jabatan Tenaga Kerja di bawah Akta Kerja 1955.",
   "Majikan menghentikan layanan diskriminasi dan tindakan diambil mengikut Akta Kerja 1955.",
   [_DOC_ID, _DOC_CONTRACT, ("Bukti layanan berbeza (mesej, e-mel, saksi)", "Menunjukkan anda dilayan berbeza daripada pekerja lain."), _DOC_EMPLOYER],
   ["Catat contoh layanan berbeza dengan tarikh.", "Hantar aduan ke JTK."], 90)

# --- Dismissal / trade disputes -> JPPM --------------------------------------------------------------------
_c("buang_kerja", "Dibuang kerja tidak adil / dipaksa berhenti", "jppm", [
    (r"kena buang|dibuang kerja|dibuang|diberhentikan|berhentikan saya|dipecat|kena pecat|dipecat|tamatkan perkhidmatan saya|ditamatkan|dihentikan kerja|disuruh berhenti|kena berhenti|dipaksa (?:berhenti|resign|letak jawatan)|paksa (?:berhenti|resign|letak jawatan)|kena paksa resign|dipaksa resign|force[sd]? (?:me )?to resign|constructive dismissal|fired|sacked|dismiss\w*|terminated my|i was terminated|let go|kicked out|pertikaian perusahaan|trade dispute|unfair dismissal", 7),
    (r"被(?:开除|解雇|辞退)|开除|解雇|辞退|被迫辞职|வேலையிலிருந்து நீக்க|பணிநீக்க|চাকরি(?:চ্যুত| থেকে বাদ| থেকে ছাঁটাই)|বরখাস্ত|जागिरबाट (?:निकाल|हटा)|निकाल्|အလုပ်မှ(?:ထုတ်|ရပ်)|အလုပ်ထုတ်", 8),
], "Pembuangan kerja tidak adil dan pertikaian perusahaan dikendalikan oleh Jabatan Perhubungan Perusahaan Malaysia (JPPM) di bawah Akta Perhubungan Perusahaan 1967. Representasi perlu dibuat dalam masa 60 hari.",
   "JPPM menjalankan perdamaian dan, jika perlu, merujuk kes ke Mahkamah Perusahaan untuk dikembalikan bekerja atau diberi pampasan.",
   [_DOC_ID, ("Surat penamatan / mesej pemberhentian", "Menunjukkan tarikh dan sebab anda dibuang kerja. Tarikh ini mengira had 60 hari."), _DOC_CONTRACT, _DOC_PAYSLIP,
    ("Surat amaran / rekod prestasi (jika ada)", "Menunjukkan sama ada majikan mempunyai alasan yang sah."), _DOC_EMPLOYER],
   ["Tulis tarikh anda dibuang kerja. Representasi mesti dikemukakan dalam 60 hari dari tarikh itu.",
    "Hantar aduan ke JPPM atau pejabat JPPM terdekat secepat mungkin.",
    "Simpan surat penamatan dan semua mesej dengan majikan."], 15)

# --- Safety / health -> JKKP; compensation -> PERKESO ------------------------------------------------------
_c("tempat_kerja_tidak_selamat", "Tempat kerja tidak selamat", "jkkp", [
    (r"tak selamat|tidak selamat|berbahaya|bahaya|unsafe|dangerous|hazard\w*|tiada (?:alat|peralatan) keselamatan|tak ada (?:alat|peralatan) keselamatan|tiada ppe|tiada topi keselamatan|tiada helmet|scaffold\w*|perancah|bahan kimia|chemical\w*|gas bocor|gas leak|runtuh|tiada pagar|mesin (?:rosak|tak ada pelindung)|tiada pelindung|bising melampau|panas melampau|asap|habuk|kebakaran|fire exit|tiada pintu kecemasan|不安全|危险|பாதுகாப்பற்ற|ஆபத்து|অনিরাপদ|বিপজ্জনক|असुरक्षित|खतरा|အန္တရာယ်", 6),
], "Keselamatan dan kesihatan di tempat kerja dikuatkuasakan oleh JKKP di bawah Akta Keselamatan dan Kesihatan Pekerjaan 1994.",
   "JKKP memeriksa tempat kerja dan mengarahkan majikan membaiki risiko keselamatan.",
   [("Gambar atau video keadaan tidak selamat", "Menunjukkan risiko sebenar kepada pegawai."), ("Alamat tepat tempat kerja", "Pegawai perlu tahu lokasi untuk pemeriksaan."), _DOC_EMPLOYER,
    ("Nama pekerja lain yang terdedah (jika ada)", "Menunjukkan berapa ramai terjejas.")],
   ["Jangan teruskan kerja yang anda rasa boleh menyebabkan kecederaan serius.", "Hantar aduan ke JKKP. Identiti anda boleh dirahsiakan."], 8)

_c("kemalangan_kerja", "Kemalangan atau kecederaan di tempat kerja", "jkkp", [
    (r"kemalangan|accident\w*|terjatuh|jatuh dari|terhimpit|tercedera|cedera|kecederaan|injur\w*|terputus|putus jari|renjat|kena api|terbakar|patah (?:kaki|tangan|tulang)|broken (?:leg|arm|bone)|pengsan|mati di tempat kerja|meninggal|maut|killed|died at work|tidak sedarkan diri|工伤|受伤|事故|காயம்|விபத்து|আহত|দুর্ঘটনা|चोट|दुर्घटना|ထိခိုက်|မတော်တဆ", 6),
], "Kemalangan di tempat kerja perlu dilaporkan kepada JKKP (Akta Keselamatan dan Kesihatan Pekerjaan 1994). Tuntutan faedah kecederaan dibuat kepada PERKESO.",
   "JKKP menyiasat punca kemalangan dan PERKESO menilai faedah kecederaan anda.",
   [("Laporan kemalangan / laporan polis", "Membuktikan kemalangan dan tarikhnya."), ("Laporan perubatan dan resit hospital", "Menunjukkan jenis kecederaan dan rawatan."),
    ("Gambar tempat kejadian (jika boleh)", "Membantu JKKP mengenal pasti punca."), _DOC_ID, _DOC_EMPLOYER, _DOC_PAYSLIP],
   ["Dapatkan rawatan perubatan dahulu. Dalam kecemasan hubungi 999.",
    "Minta majikan melaporkan kemalangan kepada JKKP dan PERKESO. Jika majikan enggan, anda boleh melapor sendiri.",
    "Simpan semua dokumen perubatan dan resit."], 5)

_c("penyakit_pekerjaan", "Penyakit akibat pekerjaan", "jkkp", [
    (r"penyakit (?:pekerjaan|akibat kerja|kerana kerja)|occupational (?:disease|illness|poisoning)|work-related (?:disease|illness)|silicosis|asbestosis|keracunan|poisoning|hilang pendengaran|asma (?:kerana|akibat) kerja|dermatitis kerja|职业病|தொழில் நோய்|পেশাগত রোগ|व्यावसायिक रोग", 8),
], "Penyakit pekerjaan dilaporkan kepada JKKP dan tuntutan faedah dibuat kepada PERKESO.",
   "JKKP menilai punca penyakit di tempat kerja dan PERKESO menilai tuntutan anda.",
   [("Laporan doktor yang mengaitkan penyakit dengan kerja", "Asas untuk JKKP dan PERKESO menilai kes."), ("Rekod tempat kerja dan bahan yang terdedah", "Menunjukkan punca pendedahan."), _DOC_ID, _DOC_EMPLOYER],
   ["Dapatkan laporan doktor dan nyatakan jenis kerja anda.", "Hantar aduan ke JKKP dan tanya PERKESO tentang tuntutan."], 6)

_c("tuntutan_kecederaan", "Pampasan / tuntutan faedah kecederaan", "perkeso", [
    (r"(?:pampasan|compensation|ganti rugi).{0,40}(?:kemalangan|cedera|kecederaan|accident|injur\w*|ilat|perkeso|socso|sakit|kerja)|(?:kemalangan|cedera|kecederaan|accident|injur\w*|ilat|perkeso|socso).{0,40}(?:pampasan|compensation|ganti rugi)", 7),
    (r"tuntut\w*.{0,12}(?:perkeso|socso)|(?:perkeso|socso).{0,25}(?:tuntut|claim|faedah|bayar|kelulusan|tolak)|claim.{0,12}(?:perkeso|socso)|faedah (?:bencana|kecederaan|ilat|orang tanggungan)|ilat\b|invalidity|elaun kecederaan|赔偿|工伤赔偿|இழப்பீடு|ক্ষতিপূরণ|क्षतिपूर्ति|လျော်ကြေး", 7),
], "Tuntutan pampasan kecederaan dan faedah keselamatan sosial dikendalikan oleh PERKESO.",
   "PERKESO menilai dan meluluskan faedah kecederaan atau ilat yang layak.",
   [("Laporan perubatan dan resit rawatan", "PERKESO menilai tuntutan berdasarkan rekod perubatan."), ("Laporan kemalangan majikan / laporan polis", "Membuktikan kecederaan berpunca daripada kerja."), _DOC_ID, _DOC_PAYSLIP, _DOC_EMPLOYER],
   ["Dapatkan laporan perubatan lengkap.", "Hubungi PERKESO atau hantar aduan ini. Pegawai akan memberitahu borang tuntutan yang diperlukan."], 7)

_c("caruman_perkeso", "Caruman PERKESO tidak dibayar", "perkeso", [
    (r"caruman.{0,25}(?:perkeso|socso)|(?:perkeso|socso).{0,30}(?:tak|tidak|belum|x)\s*(?:di)?(?:bayar|caruman|potong|daftar|masukkan|serah)|(?:perkeso|socso).{0,15}(?:tak|tiada|xde|takde)|tak (?:daftar|ada|dibayar)\s*(?:perkeso|socso)|tak ada perkeso|(?:socso|perkeso) (?:contribution\w*|not (?:paid|registered|registered))|not (?:registered|enrolled).{0,20}(?:socso|perkeso)|potong (?:caruman|perkeso|socso).{0,25}(?:tak|tidak) (?:bayar|serah|masuk)|社保|劳工保险", 7),
], "Caruman keselamatan sosial yang tidak dibayar majikan dikuatkuasakan oleh PERKESO.",
   "PERKESO menyiasat dan memaksa majikan menjelaskan caruman yang tertunggak.",
   [_DOC_ID, _DOC_PAYSLIP, ("Penyata caruman PERKESO (i-Akaun / MySejahtera PERKESO)", "Menunjukkan bulan caruman yang tidak dibayar."), _DOC_CONTRACT, _DOC_EMPLOYER],
   ["Semak penyata caruman anda melalui akaun PERKESO.", "Hantar aduan ke PERKESO dengan bukti slip gaji yang menunjukkan potongan."], 25)

_c("sip_hilang_kerja", "Tuntutan SIP (hilang pekerjaan)", "perkeso", [
    (r"\bsip\b|\beis\b|insurans pekerjaan|employment insurance|sistem insurans pekerjaan|elaun hilang pekerjaan|jobseeker|job seeker|hilang kerja.{0,40}(?:perkeso|socso|sip|elaun|tuntut|claim)|(?:perkeso|socso|sip).{0,40}hilang kerja|失业保险|வேலையிழப்பு காப்பீடு|চাকরি হারানো.{0,20}বীমা|रोजगार बीमा|အလုပ်လက်မဲ့အာမခံ", 8),
], "Tuntutan Sistem Insurans Pekerjaan (SIP) selepas hilang kerja dikendalikan oleh PERKESO.",
   "PERKESO menilai kelayakan dan membayar faedah SIP yang layak.",
   [_DOC_ID, ("Surat penamatan / bukti hilang pekerjaan", "Syarat utama tuntutan SIP."), ("Penyata caruman SIP", "Menunjukkan kelayakan caruman anda."), ("Butiran akaun bank", "Untuk bayaran faedah jika diluluskan.")],
   ["Buat tuntutan SIP secepat mungkin selepas hilang kerja.", "Hantar aduan atau pertanyaan ini ke PERKESO."], 26)

_c("gig_keselamatan_sosial", "Keselamatan sosial pekerja gig / bekerja sendiri", "perkeso", [
    (r"(?:gig|grab|e-?hailing|rider|penghantar|foodpanda|lalamove|bekerja sendiri|self[- ]employed|freelanc\w*).{0,40}(?:perkeso|socso|sksps|keselamatan sosial|caruman)|(?:perkeso|socso|keselamatan sosial|caruman).{0,40}(?:gig|grab|e-?hailing|rider|penghantar|foodpanda|lalamove|bekerja sendiri|self[- ]employed|freelanc\w*)|sksps|skim keselamatan sosial pekerja bekerja sendiri", 9),
], "Keselamatan sosial pekerja gig dan bekerja sendiri ditadbir oleh PERKESO.",
   "PERKESO membantu pendaftaran dan menjelaskan perlindungan keselamatan sosial anda.",
   [_DOC_ID, ("Bukti pendapatan (penyata platform / bank)", "Menunjukkan kelayakan dan jumlah caruman."), ("Bukti pendaftaran platform", "Menunjukkan anda bekerja melalui platform.")],
   ["Semak pendaftaran dan caruman anda dengan PERKESO.", "Hantar pertanyaan atau aduan ke PERKESO."], 27)

# --- Trade unions -> JHEKS; gig platform -> TPG ------------------------------------------------------------
_c("kesatuan_sekerja", "Hal ehwal kesatuan sekerja", "jheks", [
    (r"kesatuan sekerja|kesatuan|trade union|\bunion\b|union busting|pemilihan kesatuan|pendaftaran kesatuan|dihalang.{0,20}kesatuan|dibuang dari kesatuan|工会|தொழிற்சங்க|ট্রেড ইউনিয়ন|ট্রেড ইউনিয়ন|ट्रेड युनियन|ကြက်ခြေ|သမဂ္ဂ", 8),
], "Pendaftaran dan hal ehwal kesatuan sekerja ditadbir oleh JHEKS di bawah Akta Kesatuan Sekerja 1959.",
   "JHEKS menyemak aduan dan mengambil tindakan mengikut Akta Kesatuan Sekerja 1959.",
   [_DOC_ID, ("Dokumen kesatuan (perlembagaan, minit mesyuarat, surat)", "Menunjukkan isu yang dibangkitkan."), _DOC_EMPLOYER],
   ["Kumpulkan surat atau mesej yang berkaitan kesatuan.", "Hantar aduan ke JHEKS."], 95)

_c("pekerja_gig_platform", "Pertikaian pekerja gig dengan platform", "tpg", [
    (r"pekerja gig|gig worker|\bgig\b|e-?hailing|\bgrab\b|foodpanda|grabfood|shopee ?food|lalamove|\bbolt\b|\bmaxim\b|\brider\b|penghantar makanan|platform.{0,25}(?:gantung|sekat|deactivate|banned|suspend)|(?:akaun|account).{0,25}(?:digantung|disekat|deactivat\w*|suspend\w*|banned|ditamatkan)|deactivat\w*|komisen|commission|insentif.{0,15}(?:tak|tidak)|tip.{0,10}(?:tak|tidak|not)|零工|கிக் தொழிலாளர்|গিগ|गिग|ဂစ်", 7),
], "Pertikaian pekerja gig dan platform diputuskan oleh Tribunal Pekerja Gig di bawah Akta Pekerja Gig 2025. Kes dirujuk melalui Pendamai di JPPM, bukan aduan terus kepada tribunal.",
   "Pertikaian diselesaikan melalui perdamaian JPPM dan, jika gagal, dirujuk kepada Tribunal Pekerja Gig.",
   [_DOC_ID, ("Tangkapan skrin akaun platform dan bayaran", "Membuktikan hubungan kerja dan jumlah yang dipertikai."), ("Mesej atau e-mel daripada platform", "Menunjukkan keputusan platform (contoh: akaun digantung)."), ("Penyata pendapatan 3-6 bulan", "Menunjukkan bayaran yang diterima dan yang dituntut.")],
   ["Simpan tangkapan skrin akaun, bayaran dan mesej platform.",
    "Pertikaian dirujuk kepada Tribunal Pekerja Gig melalui Pendamai di JPPM. Tribunal tidak menerima aduan terus."], 85)

# --- fallback -----------------------------------------------------------------------------------------------
CAT_OTHER = dict(label="Aduan lain berkaitan pekerjaan", agency="kesuma", reason="Isu ini tidak dapat dipadankan dengan satu agensi tertentu, jadi ia dihantar kepada KESUMA melalui SISPAA untuk disaring dan diarahkan.",
                 result="KESUMA menyaring aduan anda dan mengarahkannya kepada agensi yang betul.",
                 docs=[_DOC_ID, ("Dokumen sokongan yang berkaitan", "Membantu pegawai memahami isu anda.")],
                 steps=["Terangkan masalah anda dengan lebih jelas (siapa, bila, di mana).", "Hantar aduan. Pegawai KESUMA akan mengarahkannya ke agensi yang sesuai."])

# ---- negative signal helpers ---------------------------------------------------------------------------------
THREAT = r"ugut|diugut|ancam|diancam|pukul|dipukul|tampar|ditampar|belasah|dibelasah|serang|diserang|kasar|dera|didera|bunuh|violence|violent|threat\w*|beat(?:en|ing)? (?:me|up)|hit me|assault\w*|abus\w+|殴打|威胁|打我|அடித்|மிரட்ட|মারধর|হুমকি|कुटपिट|धम्की|ရိုက်|ခြိမ်းခြောက်"
FORCED = r"dikurung|dikunci|kena kurung|tak boleh keluar|tidak boleh keluar|paksa kerja|dipaksa kerja|forced (?:labou?r|to work)|locked (?:in|up)|can'?t leave|cannot leave|won'?t let me leave|debt bondage|trafficking|pemerdagangan|强迫劳动"
PASSPORT = r"(?:pasport|passport|paspot).{0,40}(?:tahan|ditahan|simpan|disimpan|ambil|diambil|pegang|dipegang|rampas|hold|holds|held|keep|keeps|kept|confiscat\w+|retain\w*|took|take[ns]?)|(?:tahan|simpan|ambil|pegang|rampas|hold|holds|keeps?|kept|confiscat\w+|retain\w*|took|takes?|taken).{0,25}(?:pasport|passport|paspot)|护照.{0,10}(?:扣|押|没收)|扣护照"
INJURY = r"kemalangan|accident|terjatuh|jatuh dari|tercedera|cedera|kecederaan|injur\w*|terputus|renjat|terbakar|patah|pengsan|meninggal|maut|killed|died|tidak sedarkan diri|工伤|受伤|事故|காயம்|விபத்து|আহত|দুর্ঘটনা|चोट|दुर्घटना|မတော်တဆ"
SAFETY = r"tak selamat|tidak selamat|berbahaya|unsafe|dangerous|gas bocor|gas leak|runtuh|perancah|scaffold|tiada (?:alat|peralatan) keselamatan|tiada ppe|bahan kimia|chemical|kebakaran|不安全|危险|பாதுகாப்பற்ற|অনিরাপদ|असुरक्षित"

# ---- states and towns -> SISPAA state option --------------------------------------------------------------
STATE_OPT = {
    "johor": "JOHOR DARUL TAKZIM", "kedah": "KEDAH DARUL AMAN", "kelantan": "KELANTAN DARUL NAIM", "melaka": "MELAKA",
    "negeri sembilan": "NEGERI SEMBILAN DARUL KHUSUS", "pahang": "PAHANG DARUL MAKMUR", "pulau pinang": "PULAU PINANG",
    "perak": "PERAK DARUL RIDZUAN", "perlis": "PERLIS", "selangor": "SELANGOR DARUL EHSAN", "terengganu": "TERENGGANU DARUL IMAN",
    "sabah": "SABAH", "sarawak": "SARAWAK", "labuan": "W.PERSEKUTUAN LABUAN", "putrajaya": "W.PERSEKUTUAN PUTRAJAYA",
    "kuala lumpur": "WILAYAH PERSEKUTUAN",
}
STATE_LABEL = {"johor": "Johor", "kedah": "Kedah", "kelantan": "Kelantan", "melaka": "Melaka", "negeri sembilan": "Negeri Sembilan", "pahang": "Pahang",
               "pulau pinang": "Pulau Pinang", "perak": "Perak", "perlis": "Perlis", "selangor": "Selangor", "terengganu": "Terengganu", "sabah": "Sabah",
               "sarawak": "Sarawak", "labuan": "Labuan", "putrajaya": "Putrajaya", "kuala lumpur": "Kuala Lumpur"}
PLACES = {  # lower-case word(s) -> state key
    "johor": "johor", "johor bahru": "johor", "jb": "johor", "skudai": "johor", "iskandar puteri": "johor", "muar": "johor", "batu pahat": "johor", "kluang": "johor", "pasir gudang": "johor", "senai": "johor",
    "kedah": "kedah", "alor setar": "kedah", "sungai petani": "kedah", "kulim": "kedah", "langkawi": "kedah",
    "kelantan": "kelantan", "kota bharu": "kelantan", "kota bahru": "kelantan",
    "melaka": "melaka", "malacca": "melaka", "negeri sembilan": "negeri sembilan", "seremban": "negeri sembilan", "nilai": "negeri sembilan",
    "pahang": "pahang", "kuantan": "pahang", "temerloh": "pahang", "bentong": "pahang",
    "pulau pinang": "pulau pinang", "penang": "pulau pinang", "georgetown": "pulau pinang", "george town": "pulau pinang", "butterworth": "pulau pinang", "bayan lepas": "pulau pinang", "bukit mertajam": "pulau pinang", "perai": "pulau pinang",
    "perak": "perak", "ipoh": "perak", "taiping": "perak", "teluk intan": "perak", "lumut": "perak",
    "perlis": "perlis", "kangar": "perlis",
    "selangor": "selangor", "shah alam": "selangor", "klang": "selangor", "petaling jaya": "selangor", "pj": "selangor", "subang": "selangor", "subang jaya": "selangor", "puchong": "selangor", "kajang": "selangor", "rawang": "selangor", "cheras": "kuala lumpur", "ampang": "selangor", "sepang": "selangor", "bangi": "selangor", "banting": "selangor", "seri kembangan": "selangor",
    "terengganu": "terengganu", "kuala terengganu": "terengganu", "kemaman": "terengganu", "dungun": "terengganu",
    "sabah": "sabah", "kota kinabalu": "sabah", "kk": "sabah", "sandakan": "sabah", "tawau": "sabah", "lahad datu": "sabah", "keningau": "sabah",
    "sarawak": "sarawak", "kuching": "sarawak", "miri": "sarawak", "sibu": "sarawak", "bintulu": "sarawak", "sri aman": "sarawak",
    "labuan": "labuan", "putrajaya": "putrajaya",
    "kuala lumpur": "kuala lumpur", "kl": "kuala lumpur", "bangsar": "kuala lumpur", "kepong": "kuala lumpur", "setapak": "kuala lumpur", "wangsa maju": "kuala lumpur",
}

SECTORS = [
    (r"kilang|factory|pengeluaran|manufactur\w*|工厂", "Pembuatan"), (r"restoran|restaurant|kafe|cafe|warung|mamak|kedai makan|dapur|餐厅", "Makanan dan minuman"),
    (r"tapak bina|binaan|construction|kontraktor|建筑", "Pembinaan"), (r"ladang|estet|sawit|plantation|kebun", "Perladangan"),
    (r"hotel|resort|homestay", "Hospitaliti"), (r"pengawal keselamatan|security guard|guard", "Pengawal keselamatan"),
    (r"pembersihan|cleaner|cleaning|tukang cuci", "Pembersihan"), (r"grab|foodpanda|e-?hailing|rider|penghantar|lalamove|gig", "Ekonomi gig"),
    (r"sekolah|tadika|tuisyen|guru", "Pendidikan"), (r"hospital|klinik|jururawat|nurse", "Kesihatan"),
    (r"lori|pemandu|driver|logistik|logistic\w*|gudang|warehouse", "Pengangkutan dan logistik"), (r"kedai|pasar raya|supermarket|mall|retail|jualan", "Runcit"),
    (r"call ?cent\w*|bpo|pusat panggilan", "Pusat panggilan"), (r"software|aplikasi|\bit\b|syarikat teknologi", "ICT"),
]

# ---- plain status timeline (simulated) ---------------------------------------------------------------------
STAGES = [  # key, title, offset seconds (demo speed), text template ({agency} = short name)
    ("diterima", "Aduan diterima", 0, "Aduan anda telah diterima dan nombor rujukan dikeluarkan."),
    ("disemak", "Disemak", 20, "Maklumat dan dokumen anda disemak. Jika ada yang kurang, anda akan dihubungi."),
    ("ditugaskan", "Ditugaskan kepada pegawai", 55, "Aduan anda diberikan kepada pegawai {agency} yang bertanggungjawab."),
    ("siasatan", "{work_title}", 110, "{work_text}"),
    ("keputusan", "Keputusan dimaklumkan", 200, "Keputusan dan langkah seterusnya dimaklumkan kepada anda dalam bahasa yang mudah."),
]
WORK = {
    "jtk": ("Siasatan / pertanyaan oleh JTK", "Pegawai menghubungi majikan dan mengumpul keterangan. Anda mungkin dipanggil untuk memberi keterangan."),
    "jppm": ("Perdamaian oleh JPPM", "Pegawai JPPM mengatur sesi perdamaian antara anda dan majikan."),
    "jkkp": ("Pemeriksaan oleh JKKP", "Pegawai JKKP memeriksa tempat kerja dan menyiasat punca masalah."),
    "perkeso": ("Penilaian oleh PERKESO", "Pegawai PERKESO menilai tuntutan dan rekod caruman anda."),
    "tpg": ("Rujukan melalui JPPM kepada tribunal", "Pendamai JPPM cuba menyelesaikan pertikaian. Jika gagal, ia dirujuk kepada Tribunal Pekerja Gig."),
    "jheks": ("Semakan oleh JHEKS", "Pegawai JHEKS menyemak dokumen kesatuan dan pihak yang terlibat."),
    "kesuma": ("Disaring oleh KESUMA", "Pegawai KESUMA menyaring aduan dan mengarahkannya ke agensi yang sesuai."),
}

