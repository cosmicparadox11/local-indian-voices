"""python voice-local/say.py <script.txt> [options]   turns a script into one clean narration, with subtitles.
  --voice=NAME       one voice for everything (default: default-male)
  --male=NAME --female=NAME   the two voices for lines that start with M: and F: (default: the two default voices)
  --pace=1.1         faster (above 1) or slower (below 1), same pitch
  --loud=-16         loudness in LUFS; -14 for a voice-only YouTube video
  --out=FOLDER       where to save (default: voice-local/said/<script name>)
  --voices           list the voices and stop
  --check            show how the script will be read and stop; nothing is recorded
Script: plain text. An empty line makes a longer pause. Lines starting with # or [ are notes and are not read.
Words that are said wrong: add them to say-as.json, "written": "how to say it". Run the same command again after a change: only changed lines are recorded again."""
import json, re, subprocess, sys
from pathlib import Path
H = Path(__file__).resolve().parent; PY = H/"qwen/Scripts/python.exe"
if "--in" not in sys.argv: sys.exit(subprocess.run([str(PY), str(Path(__file__).resolve()), *sys.argv[1:], "--in"]).returncode)
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np, soundfile as sf
sys.path.insert(0, str(H)); opt = {k[2:]: v for k, _, v in (x.partition("=") for x in sys.argv[1:] if x.startswith("--"))}; arg = [x for x in sys.argv[1:] if not x.startswith("--")]
N = json.loads((H/"narrators/narrators.json").read_text("utf-8")); name = lambda v: N["default"][v[8:]] if v.startswith("default-") else v
if "voices" in opt:
    for k, v in N.items():
        if k != "default": print(f"{k:14s}{'DEFAULT  ' if k in N['default'].values() else ''}{v['made_from'].split(' Studio')[0]}")
    sys.exit()
if not arg: sys.exit(__doc__)
S = Path(arg[0]); one = name(opt.get("voice", "default-male")); V = {"M": name(opt.get("male", "default-male")), "F": name(opt.get("female", "default-female"))}
for v in (one, *V.values()):
    if v not in N: sys.exit(f"There is no voice called {v}. Choose from: {', '.join(k for k in N if k != 'default')}")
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
def spoken(t):
    for k, v in json.loads((H/"say-as.json").read_text("utf-8")).items(): t = re.sub(rf"\b{re.escape(k)}\b", v, t)
    t = re.sub(rf"([$₹€£])\s?({X})((?:\s(?:hundred|thousand|lakh crore|lakh|crore|million|billion|trillion))?)", lambda m: plain(m[2]) + m[3] + " " + CUR[m[1]], t)
    t = re.sub(r"\b(\d+)(st|nd|rd|th)\b", lambda m: ordinal(int(m[1])), t); t = re.sub(rf"({X})\s?%", lambda m: plain(m[1]) + " percent", t)
    t = re.sub(r"\b(1[1-9]\d\d|20\d\d)s\b", lambda m: (lambda y: y[:-1]+"ies" if y.endswith("y") else y+"s")(year(int(m[1]))), t); t = re.sub(r"(?<![\d,.])(1[1-9]\d\d|20\d\d)(?!,?\d|\.\d)", lambda m: year(int(m[1])), t)
    t = re.sub(r"\b([A-Za-z]{1,3})-?(\d)([0-9])(\d)\b", lambda m: f"{m[1]} {U[int(m[2])]} {'oh' if m[3] == '0' else U[int(m[3])]} {U[int(m[4])]}", t)   # F404
    for u, w in dict(nm="nanometres", km="kilometres", kg="kilograms", mm="millimetres", cm="centimetres", GHz="gigahertz", MW="megawatts", GW="gigawatts").items(): t = re.sub(rf"(?<=\d)\s?{u}\b", " "+w, t)
    t = re.sub(r"(?<=\d)-(?=[A-Za-z])", " ", t); t = re.sub(r"(?<=\d)[-–](?=\d)", " to ", t); t = re.sub(rf"(?<=[A-Za-z])-?(?=\d)", " ", t); t = re.sub(X, lambda m: plain(m[0].rstrip(",")) + ("," if m[0].endswith(",") else "") + " ", t)
    t = t.replace("&", " and ").replace("—", ", ").replace("…", ".").replace("“", "").replace("”", "").replace('"', "").replace("’", "'"); return re.sub(r"\s+([,.?!:;])", r"\1", re.sub(r"\s+", " ", t)).strip()
# ---- the script, in pieces of a sentence or three
def sentences(t): return [s for s in re.split(r"(?<!\bMr\.)(?<!\bDr\.)(?<!\bMrs\.)(?<!\bNo\.)(?<=[.?!])\s+(?=[\"“'A-Z0-9$₹€£])", t.strip()) if s]
L = []; tag = None; first = True; two = False
for raw in S.read_text("utf-8-sig").splitlines():
    r = raw.strip()
    if not r: first = True; tag = None; continue
    if r[0] in "#[": first = True; continue
    m = re.match(r"\**([MF])\s*:\**\s*(.*)", r)
    if m: tag = m[1]; r = m[2]; two = True
    r = re.sub(r"[*_`]", "", r); cur = []
    if not r: continue
    for s in sentences(r):
        if cur and len(" ".join(cur + [s]).split()) > 28: L.append([tag, cur, first]); first = False; cur = []
        cur.append(s)
    L.append([tag, cur, first]); first = False
if not L: sys.exit("The script has no lines to read.")
L = [dict(v=V[t] if t else one, s=s, say=" ".join(spoken(x) if spoken(x)[-1] in ".?!" else spoken(x) + "." for x in s), new=f) for t, s, f in L]
print(f"{len(L)} pieces, {sum(len(l['say'].split()) for l in L)} words, about {sum(len(l['say'].split()) for l in L)/138/float(opt.get('pace', 1)):.1f} minutes, voices: {', '.join(dict.fromkeys(l['v'] for l in L))}", flush=True)
if "check" in opt:
    for l in L: print(f"  {l['v']}: {l['say']}")
    sys.exit()
O = Path(opt["out"]) if opt.get("out") else H/"said"/S.stem; O.mkdir(parents=True, exist_ok=True); from gpu_wait import wait; waited = False
for v in dict.fromkeys(l["v"] for l in L):
    W = O/"lines"/v; W.mkdir(parents=True, exist_ok=True); mine = [l for l in L if l["v"] == v]; old = json.loads((W/"lines.json").read_text("utf-8")) if (W/"lines.json").exists() else {}
    for i, l in enumerate(mine): l["k"] = f"p{i//8+1:03d}-{i%8}"; l["f"] = W/f"lines/{l['k']}.wav"
    J = dict(scenes=[dict(id=f"p{i//8+1:03d}", lines=[dict(say=l["say"]) for l in mine[i:i+8]]) for i in range(0, len(mine), 8)]); (W/"script.json").write_text(json.dumps(J, ensure_ascii=False, indent=1), "utf-8")
    redo = [l["k"] for l in mine if l["f"].exists() and old.get(l["k"], {}).get("text") != l["say"]]
    if redo or not all(l["f"].exists() for l in mine):
        if not waited: wait(int(opt.get("quiet", 20))); waited = True
        print("recording", v, flush=True); q = subprocess.run([str(PY), str(H/"narrate.py"), str(W/"script.json"), v, str(W), *([f"--redo={','.join(redo)}"] if redo else [])], capture_output=True, text=True, encoding="utf-8", errors="replace"); (W/"log.txt").write_text(q.stdout + q.stderr, "utf-8")
        if q.returncode: sys.exit(f"Recording stopped. The last lines of {W/'log.txt'}:\n{q.stderr[-700:]}")
    rep = json.loads((W/"lines.json").read_text("utf-8"))
    for l in mine: l["r"] = rep[l["k"]]
# ---- join: same loudness for every voice, soft edges, real pauses; captions follow the pauses
def syl(t): return max(1, sum(max(1, len(re.findall(r"[aeiouy]+", w.lower()))) for w in re.findall(r"[\w']+", t)))
def level(x, sr): n = sr//50; e = (x[:len(x)//n*n].reshape(-1, n)**2).mean(1); return float(np.sqrt(e[e > e.max()*.02].mean()))
def pauses(x, sr):
    n = sr//100; r = 10*np.log10((x[:len(x)//n*n].reshape(-1, n)**2).mean(1)+1e-12); on = np.flatnonzero(r > np.percentile(r, 90)-30); return on[0]/100, on[-1]/100+.01, [(u/100+.01, w/100) for u, w in zip(on, on[1:]) if w-u >= 10]
def split(parts, says, a, b, P):   # put each split on the pause that fits the length of the words best
    if len(parts) == 1: return [(a, b)]
    c = np.cumsum([syl(s) for s in says])/sum(syl(s) for s in says); talk = (b-a) - sum(w-u for u, w in P); best = {-1: (0, [])}
    for k in range(len(parts)-1):
        want = c[k]*talk; new = {}
        for j, (u, w) in enumerate(P):
            t = u - a - sum(q-p for p, q in P[:j]); o = [x for i, x in best.items() if i < j]
            if o: y = min(o, key=lambda z: z[0]); new[j] = (y[0] + abs(t-want) - .9*min(w-u, .7), y[1]+[(u, w)])
        best = new
    if not best: e = a + (b-a)*np.r_[0, c]; return list(zip(e, e[1:]))
    g = min(best.values(), key=lambda z: z[0])[1]; return list(zip([a]+[w for _, w in g], [u for u, _ in g]+[b]))
def bits(s):   # a long sentence becomes captions of up to 11 words, cut at commas where possible
    w = s.split(); out = []
    while len(w) > 11:
        c = [i for i in range(3, 11) if w[i-1][-1] in ",;:" and len(w)-i > 2]; i = c[-1] if c else min(10, -(-len(w)//(-(-len(w)//11)))); out.append(" ".join(w[:i])); w = w[i:]
    return out + [" ".join(w)]
Y = []; C = []; t = .25; sr = None; pace = float(opt.get("pace", 1))
for i, l in enumerate(L):
    x, sr = sf.read(l["f"], dtype="float32"); x = x*(.08/level(x, sr)); f = int(.008*sr); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    gap = .25 if i == 0 else (.85 if l["new"] else .5); g = np.zeros(int(gap*sr), "float32"); Y += [g, x]; t = sum(map(len, Y))/sr - len(x)/sr; a, b, P = pauses(x, sr)
    for s, (u, w) in zip(l["s"], split(l["s"], [spoken(s) for s in l["s"]], a, b, P)):
        q = bits(s); c = np.r_[0, np.cumsum([syl(spoken(z)) for z in q])]/sum(syl(spoken(z)) for z in q); e = u + (w-u)*c
        for k in range(1, len(e)-1):   # move a cut to a real pause close by
            n = [p for p in P if abs((p[0]+p[1])/2-e[k]) < .45]; e[k] = (max(n, key=lambda p: p[1]-p[0])[1]) if n else e[k]
        C += [[z, t+e[k], t+e[k+1]] for k, z in enumerate(q)]
y = np.concatenate(Y + [np.zeros(int(.4*sr), "float32")]); raw = O/"joined.wav"; sf.write(raw, y, sr)
F = "highpass=f=65" + (f",rubberband=tempo={pace}:pitchq=quality:transients=smooth" if pace != 1 else ""); I = float(opt.get("loud", -16))
def meter(p, f="anull"): e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", f+",ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr; return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)[-1])
out = O/f"{S.stem}.wav"; gain = I - meter(raw, F)[0]
for _ in range(4):   # later rounds make up for what the limiter took away
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", f"{F},volume={gain:.2f}dB,aresample=96000,alimiter=limit=0.82:attack=2:release=60:level=false,aresample=48000", "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True); m = meter(out)
    if abs(m[0]-I) < .2: break
    gain += I - m[0]
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out), "-b:a", "256k", str(out.with_suffix(".mp3"))], check=True); raw.unlink()
st = lambda v: (lambda ms: f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}")(int(round(v*1000)))
for i, c in enumerate(C): c[1] /= pace; c[2] = c[2]/pace + .3
for a, b in zip(C, C[1:]): a[2] = min(a[2], b[1]-.07)
out.with_suffix(".srt").write_text("\n".join(f"{i+1}\n{st(max(0, a-.05))} --> {st(b)}\n{z}\n" for i, (z, a, b) in enumerate(C)), "utf-8")
from clean_score import score
print(f"\nDone: {out}\n      {out.with_suffix('.mp3').name} and {out.with_suffix('.srt').name} are beside it\n{len(y)/sr/pace:.0f} seconds, {m[0]:.1f} LUFS, peak {m[1]:.1f} dB, {len(C)} captions")
for v in dict.fromkeys(l["v"] for l in L): print(f"{v}: clearness {np.median([l['r'].get('clean', 0) for l in L if l['v'] == v]):.1f} dB (higher is cleaner)")
bad = [l for l in L if not l["r"]["ok"] or l["r"]["words_heard"] < .7]
if bad: print("Please listen to these; the word check was not sure:"); [print(f"  {l['v']} {l['k']}: {l['say']}  (heard: {l['r']['heard']})") for l in bad]
