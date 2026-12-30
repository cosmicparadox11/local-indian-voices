"""Turns a script into lines that can be spoken: numbers, money, units and names become words, and long paragraphs become short pieces."""
import json, re
from pathlib import Path
H = Path(__file__).resolve().parent
# ---- how numbers are said
U = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(); TT = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()
def num(n):
    if n < 20: return U[n]
    if n < 100: return TT[n//10] + ("-"+U[n%10] if n%10 else "")
    if n < 1000: return U[n//100] + " hundred" + (" and "+num(n%100) if n%100 else "")
    for d, w in ((10**9, "billion"), (10**6, "million"), (1000, "thousand")):
        if n >= d: r = n % d; return num(n//d) + " " + w + ((" and " if r < 100 else " ") + num(r) if r else "")
def ordinal(n):
    w = num(n); h, s, l = w.rpartition("-") if "-" in w.split()[-1] else w.rpartition(" "); return h + s + {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}.get(l, l[:-1]+"ieth" if l.endswith("y") else l+"th")
def year(n): return num(n) if n % 1000 < 10 else num(n//100) + (" hundred" if n % 100 == 0 else " " + ("oh " if n % 100 < 10 else "") + num(n%100))
def plain(t): a, _, b = t.replace(",", "").partition("."); return num(int(a)) + (" point " + " ".join(U[int(c)] for c in b) if b else "")
CUR = {"$": "dollars", "₹": "rupees", "€": "euros", "£": "pounds"}; X = r"\d[\d,]*(?:\.\d+)?"
def names():   # the names that come with the project, then the person's own in me/say-as.json
    p = H/"me/say-as.json"; return json.loads((p if p.exists() else H/"say-as.json").read_text("utf-8"))
def spoken(t):
    for k, v in names().items(): t = re.sub(rf"\b{re.escape(k)}\b", v, t)
    t = re.sub(rf"([$₹€£])\s?({X})((?:\s(?:hundred|thousand|lakh crore|lakh|crore|million|billion|trillion))?)", lambda m: plain(m[2]) + m[3] + " " + CUR[m[1]], t)
    t = re.sub(r"\b(\d+)(st|nd|rd|th)\b", lambda m: ordinal(int(m[1])), t); t = re.sub(rf"({X})\s?%", lambda m: plain(m[1]) + " percent", t)
    t = re.sub(r"\b(1[1-9]\d\d|20\d\d)s\b", lambda m: (lambda y: y[:-1]+"ies" if y.endswith("y") else y+"s")(year(int(m[1]))), t); t = re.sub(r"(?<![\d,.])(1[1-9]\d\d|20\d\d)(?!,?\d|\.\d)", lambda m: year(int(m[1])), t)
    t = re.sub(r"\b([A-Za-z]{1,3})-?(\d)([0-9])(\d)\b", lambda m: f"{m[1]} {U[int(m[2])]} {'oh' if m[3] == '0' else U[int(m[3])]} {U[int(m[4])]}", t)   # F404
    for u, w in dict(nm="nanometres", km="kilometres", kg="kilograms", mm="millimetres", cm="centimetres", GHz="gigahertz", MW="megawatts", GW="gigawatts").items(): t = re.sub(rf"(?<=\d)\s?{u}\b", " "+w, t)
    t = re.sub(r"(?<=\d)-(?=[A-Za-z])", " ", t); t = re.sub(r"(?<=\d)[-–](?=\d)", " to ", t); t = re.sub(rf"(?<=[A-Za-z])-?(?=\d)", " ", t); t = re.sub(X, lambda m: plain(m[0].rstrip(",")) + ("," if m[0].endswith(",") else "") + " ", t)
    t = t.replace("&", " and ").replace("—", ", ").replace("…", ".").replace("“", "").replace("”", "").replace('"', "").replace("’", "'"); return re.sub(r"\s+([,.?!:;])", r"\1", re.sub(r"\s+", " ", t)).strip()
# ---- the script, in pieces of a sentence or three
def sentences(t): return [s for s in re.split(r"(?<!\bMr\.)(?<!\bDr\.)(?<!\bMrs\.)(?<!\bNo\.)(?<=[.?!])\s+(?=[\"“'A-Z0-9$₹€£])", t.strip()) if s]
def syl(t): return max(1, sum(max(1, len(re.findall(r"[aeiouy]+", w.lower()))) for w in re.findall(r"[\w']+", t)))
def pieces(script, one, V):
    """script text -> [{v: voice, s: sentences as written, say: words to speak, new: starts a paragraph}]. V = {"M": voice, "F": voice}; one = voice for lines without a tag."""
    L = []; tag = None; first = True
    for raw in script.splitlines():
        r = raw.strip()
        if not r: first = True; tag = None; continue
        if r[0] in "#[": first = True; continue
        m = re.match(r"\**([MF])\s*:\**\s*(.*)", r)
        if m: tag = m[1]; r = m[2]
        r = re.sub(r"[*_`]", "", r); cur = []
        if not r: continue
        for s in sentences(r):
            if cur and len(" ".join(cur + [s]).split()) > 28: L.append([tag, cur, first]); first = False; cur = []
            cur.append(s)
        L.append([tag, cur, first]); first = False
    return [dict(v=V[t] if t else one, s=s, say=" ".join(spoken(x) if spoken(x)[-1:] in tuple(".?!") else spoken(x) + "." for x in s), new=f) for t, s, f in L]
