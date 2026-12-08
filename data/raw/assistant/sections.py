"""Cut one section out of an extracted AGC PDF text (verbatim words; page furniture and hard line wraps removed)."""
import re

NOISE = [
    r"^=====PAGE \d+=====$", r"^WJW\S*.*\.indd\s+\d+$", r"^\d{2}/\d{2}/\d{4}\s+\d+:\d+\s*[AP]M$",
    r"^(Laws of Malaysia|Undang-Undang Malaysia)$", r"^(Act|Akta|ACT|AKTA)\s+[A-Z]?\d+\s*$", r"^\d{1,3}$",
    r"^(Employment|Pekerjaan|Industrial Relations|Perhubungan Perusahaan|Occupational Safety and Health|Keselamatan dan Kesihatan Pekerjaan|"
    r"Gig Workers|Pekerja Gig|Employment Insurance System|Sistem Insurans Pekerjaan|Passports|Pasport|Kerja|"
    r"Workers' Minimum Standards of Housing, Accommodations and Amenities|Standard Minimum Perumahan, Penginapan dan Kemudahan Pekerja|"
    r"Minimum Standards of Housing, Accommodations and Amenities)$",
]
NOISE_RE = [re.compile(p) for p in NOISE]
SECSTART = re.compile(r"^(\d+[A-Za-z]{0,2})\.(?:\s|$)", re.U)
PARA = re.compile(r"^(shall be guilty|commits an offence|\(\w{1,4}\)|Provided|And provided|Dengan syarat|Dan dengan syarat|\d+[A-Za-z]{0,2}\.)", re.U)
END_OK = tuple(".;:,â€”-)â€\"â€™")


def lines_of(text):
    out, skip_note = [], False
    for ln in text.splitlines():
        s = re.sub(r"[\t\u2002\u2003\u00a0 ]+", " ", ln).strip()
        s = re.sub(r"\s*\b\d+ (Laws of Malaysia|Undang-Undang Malaysia) (ACT|AKTA|Act|Akta) \d+\b\s*|\s*(Industrial Relations|Employment Insurance System|Sistem Insurans Pekerjaan) \d+\s*$", " ", s).strip()
        if s.startswith("*NOTE") or s.startswith("*NOTA"):
            skip_note = True
            continue
        s = re.sub(r"\*", "", s)  # AGC footnote asterisks (after the *NOTE check)
        if skip_note:
            if not s:
                skip_note = False
            continue
        if any(r.match(s) for r in NOISE_RE):
            continue
        out.append(s)
    return [s for s in out if s]


def section(text, num, split_defs=False):
    """Verbatim text of section `num` (e.g. '60a'), paragraphs joined, trailing headings removed."""
    ls = lines_of(text)
    cands = [i for i, s in enumerate(ls) if SECSTART.match(s) and SECSTART.match(s).group(1).lower() == num.lower()]
    cands = [i for i in cands if not (i + 1 < len(ls) and SECSTART.match(ls[i + 1]))]
    best, bestkey = None, None
    for start in cands:
        j = start + 1
        while j < len(ls) and not SECSTART.match(ls[j]):
            j += 1
        block = ls[start:j]
        while block and not block[-1].endswith(END_OK):  # drop next section's heading / Part title
            block.pop()
        key = (SECSTART.sub("", block[0]).lstrip().startswith("(") if block else False, len(" ".join(block)))
        if len(" ".join(block)) >= 50 and (best is None or key > bestkey):
            best, bestkey = block, key
    if best is None:
        return None
    block = best
    paras = []
    for s in block:
        if not paras or PARA.match(s) and not s.endswith("-"):
            paras.append(s)
        else:
            paras[-1] += " " + s
    if split_defs:
        paras = [q for para in paras for q in re.split(r"(?<=;) (?=[?\"])", para)]
    first = paras[0]
    paras[0] = re.sub(r"^\d+[A-Za-z]{0,2}\.\s*", "", first)
    return "\n".join(paras)



