"""Extract the SISPAA public complaint form (saved sispaa_add.html) into app/data/complaints/sispaa.json."""
import json, os
from bs4 import BeautifulSoup

HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, "..", "..", "..", "app", "data", "complaints", "sispaa.json")
s = BeautifulSoup(open(os.path.join(HERE, "sispaa_add.html"), encoding="utf-8-sig").read(), "lxml")


def opts(name):
    el = s.find("select", attrs={"name": name})
    return [o.get_text(strip=True) for o in el.find_all("option") if o.get("value") not in (None, "", "null") and "Pilih" not in o.get_text()]


LABELS = [  # (name, label, kind, required, section)
    ("cpTyp", "Jenis", "select", True, "aduan"), ("cpSubject", "Tajuk", "text", True, "aduan"),
    ("cpDetail", "Butiran", "textarea", True, "aduan"), ("cpExpResult", "Hasil yang dikehendaki", "textarea", False, "aduan"),
    ("cpTarget1", "Agensi", "select", True, "aduan"), ("cpTarget2", "Agensi (peringkat seterusnya)", "text", True, "aduan"),
    ("rqName", "Nama", "text", True, "peribadi"), ("rqCompName", "Nama Syarikat/Agensi", "text", False, "peribadi"),
    ("rqDocTyp", "Jenis pengenalan", "select", True, "peribadi"), ("rqDocNo", "No. Pengenalan", "text", True, "peribadi"),
    ("rqGender", "Jantina", "select", True, "peribadi"), ("rqAge", "Umur", "select", False, "peribadi"),
    ("rqNation", "Kewarganegaraan", "select", True, "peribadi"), ("rqOccp", "Pekerjaan", "select", False, "peribadi"),
    ("rqPhone", "No. telefon", "text", False, "peribadi"), ("rqMobile", "No. telefon bimbit", "text", False, "peribadi"),
    ("rqEmail", "E-mel", "text", False, "peribadi"), ("rqAddr", "Alamat", "textarea", False, "peribadi"),
    ("rqPostcode", "Poskod", "text", False, "peribadi"), ("rqCountry", "Negara", "select", False, "peribadi"),
    ("rqState", "Negeri", "select", False, "peribadi"),
]
out = {"source": "https://mohr.spab.gov.my/eApps/sdmscasepool/SdmsCasePool/add.do (borang aduan awam, dibaca 2026-12-07)",
       "fields": [], "options": {}}
for name, label, kind, req, sec in LABELS:
    out["fields"].append({"name": name, "label": label, "kind": kind, "required": req, "section": sec})
    if kind == "select" and s.find("select", attrs={"name": name}):
        out["options"][name] = opts(name)
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print({k: len(v) for k, v in out["options"].items()})
