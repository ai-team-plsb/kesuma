"""Generate the FICTIONAL sample CVs for the Career Copilot into app/data/career/ (PDF + text). Name, employers and phone are invented."""
import os
import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "data", "career")

OPERATOR = """MOHD AIZAT BIN ROSLAN
Operator Pengeluaran (SMT)
No. 12, Jalan Flora 3, Taman Bukit Perdana, 83000 Batu Pahat, Johor
Tel: 012-345 6789 | Emel: aizat.roslan@contoh.my | Tarikh lahir: 14 Mac 1994 | Warganegara Malaysia

RINGKASAN
Operator pengeluaran elektronik dengan 13 tahun pengalaman di kilang. Biasa dengan barisan SMT, pemeriksaan kualiti dan
kerja syif. Kilang tempat bekerja ditutup pada November 2026 dan semua pekerja diberhentikan (retrenched). Mencari
pekerjaan baharu di kawasan Batu Pahat / Johor Bahru dan bersedia mempelajari kemahiran baharu.

PENGALAMAN KERJA
Production Operator (SMT Line) - Sinar Kristal Electronics Sdn Bhd, Batu Pahat, Johor
Jun 2016 - Nov 2026
- Mengendalikan mesin SMT: solder paste printer, pick and place dan reflow oven pada barisan pengeluaran.
- Pemeriksaan visual dan QC mengikut piawaian IPC-A-610; menggunakan AOI untuk menyemak papan litar.
- Menjalankan kawalan ESD dan amalan 5S di barisan pengeluaran; menjadi ketua barisan sementara (line leader) ketika syif malam.
- Menyelesaikan masalah mesin kecil (troubleshooting) dan menukar bahan mentah; melatih operator baharu.
- Bekerja secara syif (pagi, petang, malam) dan mencapai sasaran pengeluaran harian.
Operator Pengeluaran - Jasa Plastik Moden Sdn Bhd, Pasir Gudang, Johor
Jan 2013 - Mei 2016
- Mengendalikan mesin pengacuan suntikan plastik dan memeriksa kualiti produk.
- Pembungkusan dan pelabelan produk siap.

PENDIDIKAN
SPM - SMK Sri Gading, Batu Pahat (2011), lulus Bahasa Melayu, Sejarah, Matematik dan Fizik
Sijil Kursus Keselamatan Pekerjaan Asas dan Bantuan Cemas (2019)

KEMAHIRAN
SMT, QC, pemeriksaan visual, IPC-A-610, ESD, AOI, mesin pengeluaran, 5S, kerja syif, microsoft office asas, bahasa inggeris asas

BAHASA
Bahasa Melayu (mahir), Bahasa Inggeris (sederhana), Mandarin (asas)
"""

PEMANDU = """ROSLI BIN HAMID
Pemandu Lori Berat
Alamat: 45 Lorong Jaya 2, Taman Sri Andalas, 41200 Klang, Selangor
Tel: 013-555 0100 | Umur: 41

PENGALAMAN
Pemandu Lori Berat (10 tan dan 20 tan), Syarikat Edaran Pantai Barat, Klang
2014 - sekarang
- Menghantar barang ke Pelabuhan Klang, Shah Alam dan Johor Bahru; memuat dan memunggah barang dengan forklift.
- Memastikan dokumen penghantaran lengkap dan menjaga keselamatan muatan.
Pemandu Van, Kedai Runcit Maju, Klang
2009 - 2014
- Penghantaran barang runcit ke kedai-kedai sekitar Klang.

LESEN
Lesen memandu Kelas D, Lesen GDL (Kelas E), Kursus Keselamatan Jalan Raya

PENDIDIKAN
SPM 2003
"""

KERANI = """Nurul Huda binti Samad
Admin Clerk
Alamat: Taman Mutiara, 75450 Ayer Keroh, Melaka
Email: huda.samad@contoh.my

Pengalaman
Admin Clerk - Syarikat Perdagangan Hasil Jaya Sdn Bhd, Melaka
Feb 2018 - Oktober 2026
- Mengurus fail dan dokumen pejabat, menaip surat dan kemasukan data ke dalam sistem.
- Menyediakan laporan menggunakan MS Excel dan MS Word; menjawab panggilan pelanggan.
- Membantu kerani akaun menyediakan invois dan menyemak bank reconciliation.
Pembantu Tadbir, Kedai Buku Pelita, Melaka
2015 - 2018

Pendidikan
Diploma Pentadbiran Perniagaan, Kolej Komuniti Melaka (2014)
SPM (2012)

Kemahiran
MS Office, Excel, data entry, filing, bahasa inggeris, khidmat pelanggan
"""


def pdf(text, path, lines_per_page=62):
    doc = pymupdf.open()
    lines = []
    for raw in text.split("\n"):
        while len(raw) > 95:
            cut = raw.rfind(" ", 0, 95)
            lines.append(raw[:cut])
            raw = "  " + raw[cut + 1:]
        lines.append(raw)
    for k in range(0, len(lines), lines_per_page):
        page = doc.new_page(width=595, height=842)
        y = 56
        for ln in lines[k:k + lines_per_page]:
            big = ln.isupper() and len(ln) < 40 and k == 0 and y < 70
            page.insert_text((48, y), ln, fontname="hebo" if (ln.isupper() and len(ln) < 40) else "helv", fontsize=15 if big else 10)
            y += 22 if big else 12.5
    doc.save(path)
    doc.close()


os.makedirs(OUT, exist_ok=True)
for name, txt in (("sample-cv", OPERATOR), ("sample-pemandu", PEMANDU), ("sample-kerani", KERANI)):
    with open(os.path.join(OUT, name + ".txt"), "w", encoding="utf-8") as f:
        f.write(txt)
pdf(OPERATOR, os.path.join(OUT, "sample-cv.pdf"))
print("ok")
