"""qwen/Scripts/python narrate.py <script.json> <voice> <out folder> [c01 c02 ...] [--redo=c01-2,...]
Reads a film script line by line in one saved narrator. --pace=0.87 slows the result without changing the pitch. Finished lines are kept, so it can be stopped and started again.
<voice> is a name from narrators/narrators.json, or default-male / default-female (the voices for every new video).
Each line is read at least twice (--takes=3 at most) and the cleanest good take is kept. Every line is checked for pace, gaps and words; a bad one is read again, up to 3 times, and the best is kept.
Writes lines/*.wav, one wav per chapter, and lines.json with exact times."""
import difflib, json, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import numpy as np, soundfile as sf
from clean_score import score
TAKES = int(next((x[8:] for x in sys.argv if x.startswith("--takes=")), 3))
H = Path(__file__).resolve().parent; a = [x for x in sys.argv[1:] if not x.startswith("--")]; redo = next((x[7:].split(",") for x in sys.argv if x.startswith("--redo=")), [])
D = json.loads(Path(a[0]).read_text("utf-8")); N = json.loads((H/"narrators/narrators.json").read_text("utf-8")); N = N[N["default"][a[1][8:]] if a[1].startswith("default-") else a[1]]; O = Path(a[2]); (O/"lines").mkdir(parents=True, exist_ok=True); pick = a[3:]
L = [(f"{s['id']}-{i}", s["id"], l["say"]) for s in D["scenes"] if not pick or s["id"] in pick for i, l in enumerate(s["lines"])]
rep = json.loads((O/"lines.json").read_text("utf-8")) if (O/"lines.json").exists() else {}
G = int(next((x[8:] for x in sys.argv if x.startswith("--group=")), 2))
PACE = float(next((x[7:] for x in sys.argv if x.startswith('--pace=')), 1))  # 0.87 = a little slower, same pitch
NUM = set("one two three four five six seven eight nine ten eleven twelve twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million and a metres meters m".split())
W = lambda t: [w for w in re.findall(r"[a-z']+", t.lower()) if w not in NUM]
def syl(t): return sum(max(1, len(re.findall(r'[aeiouy]+', w.lower())) - (w.lower().endswith('e') and len(re.findall(r'[aeiouy]+', w.lower())) > 1)) for w in re.findall(r"[\w'-]+", t))
def hear(files):
    d = Path(tempfile.mkdtemp())
    for k, f in files.items(): subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-ac", "1", "-ar", "16000", str(d/f"{k}.wav")], check=True)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(H/"hear.ps1"), str(d)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout; shutil.rmtree(d)
    return dict(l.split("\t", 1) for l in r.splitlines() if "\t" in l)
def trim(x, sr):  # tidy the ends, and shorten any pause over 0.9 s to 0.7 s
    n = sr//100; e = np.sqrt((x[:len(x)//n*n].reshape(-1, n)**2).mean(1)); on = np.flatnonzero(e > max(e.max()*.02, 1e-4)); out = []; p = max(on[0]-5, 0)
    for u, v in zip(on, on[1:]):
        if v-u > 90: out += [x[p*n:(u+35)*n]]; p = v-35
    return np.concatenate(out + [x[p*n:(on[-1]+12)*n]])
todo = [l for l in L if l[0] in redo or not (O/f"lines/{l[0]}.wav").exists()]
if todo:
    import torch; from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained(str(H/"models/qwen-base"), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa"); p = m.create_voice_clone_prompt(ref_audio=str(H/"narrators"/N["clip"]), ref_text=N["text"])
    best = {}; t0 = time.time(); made = 0
    for ch in dict.fromkeys(l[1] for l in todo):  # a chapter at a time, saved as soon as it is checked
        left = [l for l in todo if l[1] == ch]
        for turn in range(TAKES):
            tmp = Path(tempfile.mkdtemp()); got = {}
            left = sorted(left, key=lambda l: len(l[2]))
            for b in range(0, len(left), G):  # G at a time, similar lengths together
                B = left[b:b+G]; torch.cuda.empty_cache(); torch.manual_seed(7 + turn*100 + b); S = [re.split(r"(?<=[.?!])\s+", l[2]) if l[0] in best and not best[l[0]][0] else [l[2]] for l in B]; flat = sum(S, []); w = []  # second try on: one sentence at a time, which stops rushing
                for q in range(0, len(flat), G): z, sr = m.generate_voice_clone(text=flat[q:q+G], language=["English"]*len(flat[q:q+G]), voice_clone_prompt=p, max_new_tokens=900, temperature=(.9, .7, .55)[turn % 3], subtalker_temperature=(.9, .7, .55)[turn % 3]); w += [trim(np.asarray(x, "float32").squeeze(), sr) for x in z]
                wav = []
                for s in S: wav.append(np.concatenate([v for x in w[:len(s)] for v in (x, np.zeros(int(.45*sr), "float32"))][:-1])); w = w[len(s):]
                for l, x in zip(B, wav): x = trim(np.asarray(x, "float32").squeeze(), sr); sf.write(tmp/f"{l[0]}.wav", x, sr); got[l[0]] = len(x)/sr; made += len(x)/sr
            clean = {k: score(*sf.read(tmp/f"{k}.wav", dtype="float32"))["hnr"] for k in got}; clean = {k: v if v == v else 0. for k, v in clean.items()}
            H_ = hear({k: tmp/f"{k}.wav" for k in got}); bad = []
            for k, c, t in left:
                wpm = len(t.split())/got[k]*60; A, B2 = W(t), W(H_.get(k, "")); sc = sum(x.size for x in difflib.SequenceMatcher(None, A, B2, False).get_matching_blocks())/max(len(A), 1); rate = syl(t)/got[k]; ok = sc >= .6 and 2.4 <= rate <= 5.6  # syllables a second, so short words don't look rushed
                q = clean[k] + 8*sc  # clean sound first, but not at the price of unclear words
                if k not in best or (ok, q) > best[k][:2]: best[k] = (ok, q, clean[k]); shutil.copy(tmp/f"{k}.wav", O/f"lines/{k}.wav"); rep[k] = {"text": t, "words_heard": round(sc, 2), "clean": clean[k], "wpm": round(wpm), "syllables_per_s": round(rate, 2), "ok": ok, "heard": H_.get(k, "")}
                bad.append((k, c, t))
            shutil.rmtree(tmp); left = [l for l in bad if turn == 0 or not best[l[0]][0] or best[l[0]][2] < N.get("clean", 12)]
            if not left: break
        (O/"lines.json").write_text(json.dumps(rep, indent=1), "utf-8"); print(time.strftime("%H:%M:%S"), ch, "recorded", flush=True)
    print(f"{len(todo)} lines, {made:.0f}s of speech made in {time.time()-t0:.0f}s ({(time.time()-t0)/made:.1f}s per second), GPU peak {torch.cuda.max_memory_reserved()/1e9:.1f} GB")
for c in dict.fromkeys(l[1] for l in L):
    y = []; t = 0
    for k, _, _ in [l for l in L if l[1] == c]:
        x, sr = sf.read(O/f"lines/{k}.wav", dtype="float32")
        if PACE != 1: x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(O/f"lines/{k}.wav"), "-af", f"rubberband=tempo={PACE}:pitchq=quality:transients=smooth", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout, "<f4")
        rep[k].update(a=round(t, 3), b=round(t+len(x)/sr, 3)); g = np.zeros(int(.8*sr), "float32"); y += [x, g]; t += len(x)/sr+.8
    sf.write(O/f"{c}.wav", np.concatenate(y[:-1]), sr); print(c, f"{t-.8:.1f}s")
(O/"lines.json").write_text(json.dumps(rep, indent=1), "utf-8")
for k, _, t in L:
    if not rep[k]["ok"]: print("LISTEN", k, rep[k]["words_heard"], rep[k]["wpm"], "wpm |", t, "| heard:", rep[k]["heard"])
