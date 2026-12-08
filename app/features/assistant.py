"""Feature 1: KESUMA AI multilingual assistant (BM, EN, zh, ta, bn, ne, my).

Local and deterministic: script-based language detection, keyword/phrase scoring plus BM25 over the topic texts,
answers and Act citations from app/data/assistant/*.json. No external AI.
"""
import json
import math
import os
import re
import unicodedata
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi

router = APIRouter(prefix="/api/assistant")

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
LANGS = ["ms", "en", "zh", "ta", "bn", "ne", "my"]

# ---------------------------------------------------------------- text helpers
_DIGITS = {}
for _base in (0x09E6, 0x0966, 0x1040, 0x0BE6):  # Bengali, Devanagari, Myanmar, Tamil digits
    for _i in range(10):
        _DIGITS[_base + _i] = str(_i)
# Traditional -> Simplified for the characters our keywords use (shortcut: not a full converter).
_TRAD = str.maketrans(dict(zip(
    "護薪資開傷險費錢時間沒發請訴嚴舉報勞動證準與週約職離辭懷產規條償賠歲長當體學會兒計設難話說誰麼錯還頭買賣點從過給讓對經員們這個為說嗎應該麼誰邊裡",
    "护薪资开伤险费钱时间没发请诉严举报劳动证准与周约职离辞怀产规条偿赔岁长当体学会儿计设难话说谁么错还头买卖点从过给让对经员们这个为说吗应该么谁边里")))
_ZW = re.compile("[\u200b-\u200d\ufeff]")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").casefold().translate(_DIGITS).translate(_TRAD)
    s = _ZW.sub("", s)
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    s = "".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in s)
    return " ".join(s.split())


def _ns(s: str) -> str:
    return s.replace(" ", "")


_SCRIPTS = [
    ("bn", (0x0980, 0x09FF)), ("ta", (0x0B80, 0x0BFF)), ("my", (0x1000, 0x109F)),
    ("ne", (0x0900, 0x097F)), ("zh", (0x3400, 0x4DBF)), ("zh", (0x4E00, 0x9FFF)),
]
_MS_WORDS = set("""saya aku tak tidak tiada bukan gaji majikan kerja bulan dah sudah belum ada nak apa bagaimana macam mana boleh dan yang untuk
dengan ini itu kami kena cuti hari bayar pekerja tolong bila kenapa dia mereka di ke dari pada akta aduan pasport dibuang dipecat cedera
kemalangan berapa lewat potong rumah upah kerana tanpa sebab telah masih lagi juga sahaja oleh jika kalau atau semasa selepas sebelum
lebih masa hak cara buat minta bantuan kita awak anda encik puan pegang simpan tahan masuk lambat sakit hamil bersalin berhenti notis
dapat kilang tempat dalam sampai kat dekat sekarang betul salah""".split())
_EN_WORDS = set("""my the is are not salary employer work months have has what how can and for with this that we leave day pay worker please when why
boss holding i me was were been did do does no hurt fired wages paid unpaid help complaint wage of to in on at by from they he she it you
your am will would should could got get without reason injury accident factory job company months weeks days hours late keeps kept took
taken take wrongly sick pregnant minimum""".split())


def detect_lang(text: str):
    """(code, latin_tie). Script decides bn/ta/my/ne/zh; Latin text is Malay or English by word lists."""
    counts = {}
    latin = 0
    for ch in text:
        o = ord(ch)
        hit = False
        for code, (a, b) in _SCRIPTS:
            if a <= o <= b:
                counts[code] = counts.get(code, 0) + 1
                hit = True
                break
        if not hit and ch.isalpha() and o < 0x250:
            latin += 1
    if counts:
        code, n = max(counts.items(), key=lambda kv: kv[1])
        if n >= 2 or n >= latin:
            return code, False
    words = re.findall(r"[a-z]+", text.lower())
    ms = sum(1 for w in words if w in _MS_WORDS and w not in _EN_WORDS)
    en = sum(1 for w in words if w in _EN_WORDS and w not in _MS_WORDS)
    if ms > en:
        return "ms", False
    if en > ms:
        return "en", False
    return "en", True


def _is_latin(s: str) -> bool:
    return all(ord(c) < 0x250 for c in s)


def _tokens(text: str, lang: str):
    t = norm(text)
    words = t.split()
    out = list(words)
    if lang == "zh":
        s = _ns(t)
        out += [s[i:i + 2] for i in range(len(s) - 1)]
    elif lang != "ms" and lang != "en":
        for w in words:
            out += [w[i:i + 3] for i in range(len(w) - 2)]
    return out


# ---------------------------------------------------------------- data
_cache = {"stamp": None}


def _load():
    paths = [os.path.join(DATA, "assistant", "acts.json"), os.path.join(DATA, "assistant", "topics.json")]
    stamp = tuple(os.path.getmtime(p) for p in paths)
    if _cache["stamp"] == stamp:
        return _cache
    acts = json.load(open(paths[0], encoding="utf-8"))
    tp = json.load(open(paths[1], encoding="utf-8"))
    sections = {s["id"]: s for s in acts["sections"]}
    topics = {t["id"]: t for t in tp["topics"]}
    kws = []  # (topic id, lang, keyword, normalised, no-space, latin-regex or None, weight)
    for t in tp["topics"]:
        for lang, lst in t["keywords"].items():
            for k in lst:
                n = norm(k)
                if not n:
                    continue
                ns = _ns(n)
                latin = _is_latin(n)
                rx = None
                if latin:
                    # up to two filler words may sit between the words of a phrase ("gaji saya tak masuk")
                    pat = r"(?<![a-z0-9])" + r"(?:\s+[a-z0-9]+){0,2}?\s+".join(re.escape(x) for x in n.split())
                    if len(n) <= 3:
                        pat += r"(?![a-z0-9])"
                    rx = re.compile(pat)
                kws.append((t["id"], lang, n, ns, rx, 1 + min(2.0, len(ns) / 8)))
    bm = {}
    order = [t["id"] for t in tp["topics"]]
    for lang in LANGS:
        docs = []
        for t in tp["topics"]:
            a = t["answer"][lang]
            docs.append(_tokens(" ".join([t["title"][lang], " ".join(t["keywords"][lang]), a["summary"], " ".join(a["steps"])]), lang))
        bm[lang] = BM25Okapi(docs)
    _cache.update(stamp=stamp, acts=acts, sections=sections, topics=topics, gists=tp["gists"], kws=kws, bm=bm, order=order)
    return _cache


def _agencies():
    with open(os.path.join(DATA, "agencies.json"), encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- scoring
def score_topics(text: str, lang: str):
    d = _load()
    t = norm(text)
    tns = _ns(t)
    per = {}
    for tid, kl, n, ns, rx, w in d["kws"]:
        hit = bool(rx.search(t)) if rx else (ns in tns)
        if hit:
            per.setdefault(tid, []).append((n, kl, w * (1.0 if kl == lang else 0.8)))
    kw_score, lang_votes = {}, {}
    for tid, hits in per.items():
        hits.sort(key=lambda h: -len(h[0]))
        kept = []
        for h in hits:  # a keyword inside a longer matched keyword counts once
            if not any(h[0] in k[0] for k in kept):
                kept.append(h)
        kw_score[tid] = sum(h[2] for h in kept)
        lang_votes[tid] = {}
        for h in kept:
            lang_votes[tid][h[1]] = lang_votes[tid].get(h[1], 0) + h[2]
    langs = ["ms", "en"] if lang in ("ms", "en") else [lang]
    bm_raw = {tid: 0.0 for tid in d["order"]}
    toks = {l: _tokens(text, l) for l in langs}
    for l in langs:
        if not toks[l]:
            continue
        for tid, sc in zip(d["order"], d["bm"][l].get_scores(toks[l])):
            bm_raw[tid] = max(bm_raw[tid], float(sc))
    final = {}
    for tid in d["order"]:
        final[tid] = kw_score.get(tid, 0.0) + min(1.5, max(0.0, bm_raw[tid]) / 8.0)
    return final, kw_score, lang_votes


# ---------------------------------------------------------------- texts per language
NO_MATCH = {
    "ms": "Maaf, saya belum faham soalan itu. Cuba tulis dengan ayat yang lebih ringkas, atau pilih salah satu topik di bawah.",
    "en": "Sorry, I did not understand that. Try a shorter sentence, or choose one of the topics below.",
    "zh": "抱歉，我没有听懂。请用更简短的句子再试一次，或选择下面的一个主题。",
    "ta": "மன்னிக்கவும், எனக்குப் புரியவில்லை. சுருக்கமான வாக்கியத்தில் மீண்டும் முயலுங்கள் அல்லது கீழே உள்ள தலைப்புகளில் ஒன்றைத் தேர்ந்தெடுங்கள்.",
    "bn": "দুঃখিত, আমি বুঝতে পারিনি। ছোট বাক্যে আবার লিখুন, অথবা নিচের একটি বিষয় বেছে নিন।",
    "ne": "माफ गर्नुहोस्, मैले बुझिनँ। छोटो वाक्यमा फेरि लेख्नुहोस्, वा तलका विषयमध्ये एउटा छान्नुहोस्।",
    "my": "စိတ်မကောင်းပါ၊ နားမလည်ပါ။ ဝါကျတိုတိုဖြင့် ထပ်ရေးပါ၊ သို့မဟုတ် အောက်ပါခေါင်းစဉ်တစ်ခုကို ရွေးပါ။",
}
DISCLAIMER = {
    "ms": "Maklumat am, bukan nasihat guaman. Rujuk pegawai KESUMA untuk kes anda.",
    "en": "General information, not legal advice. Ask a KESUMA officer about your case.",
    "zh": "这是一般资料，不是法律意见。您的个案请咨询KESUMA官员。",
    "ta": "இது பொதுவான தகவல், சட்ட ஆலோசனை அல்ல. உங்கள் வழக்குக்கு KESUMA அதிகாரியிடம் கேளுங்கள்.",
    "bn": "এটি সাধারণ তথ্য, আইনি পরামর্শ নয়। আপনার ঘটনার জন্য KESUMA কর্মকর্তার সঙ্গে কথা বলুন।",
    "ne": "यो सामान्य जानकारी हो, कानुनी सल्लाह होइन। आफ्नो मुद्दाको लागि KESUMA अधिकृतसँग सोध्नुहोस्।",
    "my": "ဤသည်မှာ ယေဘုယျအချက်အလက်ဖြစ်ပြီး ဥပဒေအကြံဉာဏ် မဟုတ်ပါ။ သင့်ကိစ္စအတွက် KESUMA အရာရှိကို မေးပါ။",
}
SECTION_WORD = {
    "section": {"ms": "Seksyen {}", "en": "Section {}", "zh": "第{}条", "ta": "பிரிவு {}", "bn": "ধারা {}", "ne": "दफा {}", "my": "ပုဒ်မ {}"},
    "paragraph": {"ms": "Perenggan {}", "en": "Paragraph {}", "zh": "第{}段", "ta": "பத்தி {}", "bn": "অনুচ্ছেদ {}", "ne": "अनुच्छेद {}", "my": "စာပိုဒ် {}"},
    "regulation": {"ms": "Peraturan {}", "en": "Regulation {}", "zh": "第{}条规定", "ta": "விதி {}", "bn": "বিধি {}", "ne": "नियम {}", "my": "စည်းမျဉ်း {}"},
}
SUGGEST = ["passport", "unpaid_wages", "min_wage", "dismissal", "accident", "complain"]

SAMPLES = {
    "ms": ["Majikan saya pegang pasport saya.", "Gaji saya tak masuk dah 3 bulan.", "Berapa gaji minimum sekarang?",
           "Saya dibuang kerja tanpa sebab. Apa saya boleh buat?", "Saya cedera semasa bekerja di kilang."],
    "en": ["My boss is holding my passport.", "My employer has not paid my salary for 3 months.", "What is the minimum wage?",
           "I was fired without reason. What can I do?", "I got hurt at work in the factory."],
    "zh": ["老板扣着我的护照不还。", "老板已经三个月没发工资了。", "最低工资是多少？", "我被无故开除了，该怎么办？", "我在工厂上班时受伤了。"],
    "ta": ["என் முதலாளி என் கடவுச்சீட்டை வைத்திருக்கிறார்.", "3 மாதமாக எனக்குச் சம்பளம் கொடுக்கவில்லை.", "குறைந்தபட்ச ஊதியம் எவ்வளவு?",
           "காரணம் இல்லாமல் என்னை வேலையிலிருந்து நீக்கிவிட்டார்கள்.", "தொழிற்சாலையில் வேலை செய்யும்போது எனக்குக் காயம் ஏற்பட்டது."],
    "bn": ["আমার মালিক আমার পাসপোর্ট আটকে রেখেছে।", "তিন মাস ধরে আমাকে বেতন দেয়নি।", "ন্যূনতম মজুরি কত?",
           "কোনো কারণ ছাড়াই আমাকে চাকরি থেকে বের করে দিয়েছে।", "কারখানায় কাজ করতে গিয়ে আমি আহত হয়েছি।"],
    "ne": ["मेरो रोजगारदाताले मेरो राहदानी राखेको छ।", "तीन महिनादेखि मलाई तलब दिएको छैन।", "न्यूनतम तलब कति हो?",
           "मलाई कुनै कारण बिना कामबाट निकालियो।", "कारखानामा काम गर्दा म घाइते भएँ।"],
    "my": ["ကျွန်တော့်အလုပ်ရှင်က ကျွန်တော့်ပတ်စပို့ကို သိမ်းထားတယ်။", "သုံးလလုံး လစာမရသေးပါဘူး။", "အနည်းဆုံးလုပ်ခလစာက ဘယ်လောက်လဲ။",
           "အကြောင်းမရှိဘဲ အလုပ်ထုတ်ခံရတယ်။", "စက်ရုံမှာ အလုပ်လုပ်နေတုန်း ဒဏ်ရာရခဲ့တယ်။"],
}
DEMO = {"lang": "bn", "text": "আমার মালিক আমার পাসপোর্ট আটকে রেখেছে।", "duration": "0:05"}


# ---------------------------------------------------------------- response building
def _agency(aid, ag, lang):
    a = ag[aid]
    return {
        "id": aid, "short": a["short"], "name": a["name_ms"] if lang == "ms" else a["name_en"],
        "scope": a["scope_ms"] if lang == "ms" else a["scope_en"],
        "phone": a.get("phone", ""), "email": a.get("email", ""), "url": a.get("url", ""),
        "complaint_url": a.get("complaint_url", ""), "address": a.get("address", ""),
    }


def _citation(sid, lang, d):
    s = d["sections"][sid]
    act = d["acts"]["acts"][s["act"]]
    use_ms = lang == "ms" and bool(s.get("quote_ms"))
    word = SECTION_WORD[s.get("kind", "section")][lang].format(s["section"])
    return {
        "id": sid,
        "act": f'{act["name_ms"]} ({act["no_ms"]})' if lang == "ms" else f'{act["name_en"]} ({act["no"]})',
        "act_en": f'{act["name_en"]} ({act["no"]})', "act_ms": f'{act["name_ms"]} ({act["no_ms"]})',
        "section": word, "section_no": s["section"],
        "title": s["title_ms"] if lang == "ms" else s["title_en"],
        "quote": s["quote_ms"] if use_ms else s["quote_en"],
        "quote_lang": "ms" if use_ms else "en",
        "gist": d["gists"].get(sid, {}).get(lang, ""),
        "url": (s.get("source_url_ms") if use_ms and s.get("source_url_ms") else s["source_url"]),
        "as_at": s["as_at"], "note": s.get("note", ""),
    }


def _speak(ans):
    parts = [ans["summary"]] + [f"{i}. {x}" for i, x in enumerate(ans["steps"], 1)]
    if ans.get("warning"):
        parts.append(ans["warning"])
    return " ".join(parts)


def _chips(ids, lang, d):
    return [{"topic": i, "label": d["topics"][i]["title"][lang]} for i in ids if i in d["topics"]]


def _handoff(text, lang):
    return f"/kesuma-ai/aduan?text={quote(text, safe='')}&lang={lang}"


def answer(text: str, lang_req: Optional[str] = None, topic: Optional[str] = None):
    d = _load()
    text = (text or "").strip()
    detected, tie = detect_lang(text)
    lang = lang_req if lang_req in LANGS else detected
    # the keyword lists of every language are searched; the detected language only changes weights
    final, kw, votes = score_topics(text, detected if not tie else "en")
    ranked = sorted(final.items(), key=lambda kv: -kv[1])
    top_id, top = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    if topic in d["topics"]:  # a follow-up chip: the topic is already known
        top_id, top, second = topic, 9.0, 0.0
        kw = {topic: 9.0}
    if tie and lang_req not in LANGS:  # Latin text with no clear Malay/English words: follow the keywords that matched
        v = votes.get(top_id, {})
        detected = lang = "ms" if v.get("ms", 0) > v.get("en", 0) else "en"
    ag = _agencies()
    base = {"lang": lang, "detected_lang": detected, "disclaimer": DISCLAIMER[lang]}
    if top < 1.4 or kw.get(top_id, 0) < 0.9:
        sug = _chips(SUGGEST, lang, d)
        a = {"summary": NO_MATCH[lang], "steps": [], "warning": None}
        a["speak_text"] = NO_MATCH[lang]
        return {**base, "topic": None, "topic_title": None, "confidence": 0.0, "answer": a, "citations": [], "agencies": [],
                "handoff_url": _handoff(text, lang) if len(text) > 12 else None, "followups": sug, "urgent": False}
    t = d["topics"][top_id]
    a = dict(t["answer"][lang])
    a["speak_text"] = _speak(a)
    margin = (top - second) / top if top else 0
    conf = round(min(0.99, 1 - math.exp(-top / 3.0)) * (0.7 + 0.3 * margin), 2)
    return {
        **base, "topic": top_id, "topic_title": t["title"][lang], "confidence": conf, "answer": a,
        "citations": [_citation(s, lang, d) for s in t["cites"]],
        "agencies": [_agency(x, ag, lang) for x in t["agencies"] if x in ag],
        "handoff_url": _handoff(text, lang) if t["complaint"] else None,
        "followups": _chips(t["followups"], lang, d), "urgent": bool(t.get("urgent")),
    }


# ---------------------------------------------------------------- API
class Ask(BaseModel):
    text: str = Field(..., max_length=2000)
    lang: Optional[str] = None
    topic: Optional[str] = None  # set by follow-up chips


@router.post("/ask")
def ask(body: Ask):
    if not body.text.strip():
        raise HTTPException(400, "text is empty")
    if body.lang not in (None, "", "auto") and body.lang not in LANGS:
        raise HTTPException(400, f"lang must be one of {', '.join(LANGS)} or auto")
    return answer(body.text, body.lang, body.topic)


@router.get("/samples")
def samples():
    return {"samples": SAMPLES, "demo": DEMO, "langs": LANGS}


@router.get("/topics")
def topics(lang: str = "ms"):
    if lang not in LANGS:
        raise HTTPException(400, "unknown lang")
    d = _load()
    return {"topics": [{"id": t["id"], "title": t["title"][lang]} for t in d["topics"].values()]}


@router.get("/sources")
def sources():
    d = _load()
    used = {}
    for t in d["topics"].values():
        for sid in t["cites"]:
            used.setdefault(d["sections"][sid]["act"], set()).add(d["sections"][sid]["section"])
    out = []
    for k, a in d["acts"]["acts"].items():
        if k in used:
            out.append({"id": k, "name_ms": a["name_ms"], "name_en": a["name_en"], "no": a["no"], "as_at": a["as_at"], "as_at_note": a["as_at_note"],
                        "url": a["url_en"], "url_ms": a.get("url_ms"), "sections": sorted(used[k])})
    return {"sources": out}
