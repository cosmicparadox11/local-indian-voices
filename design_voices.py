"""qwen/Scripts/python design_voices.py [library.json] [name ...]   makes new narrators from written descriptions.
1. Each voice is designed 4 to 10 times. A take must have the wanted pitch and clear words; the cleanest is kept.
2. It reads the test lines three times each; the cleanest clear take of each line is kept.
3. A voice that is clean enough is added to narrators/narrators.json and a levelled sample goes to compare/library/.
Finished takes are kept, so it can be stopped and started again."""
import difflib, gc, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import numpy as np, soundfile as sf
from clean_score import score
from gpu_wait import wait, others
H = Path(__file__).resolve().parent; a = sys.argv[1:]; lib = H/(a.pop(0) if a and a[0].endswith(".json") else "library.json"); D = json.loads(lib.read_text("utf-8")); pick = a or list(D["voices"]); O = H/"new-voices"/lib.stem; (O/"takes").mkdir(parents=True, exist_ok=True); OUT = H/"compare/library"; OUT.mkdir(parents=True, exist_ok=True)
GOOD = {"male": 12.5, "female": 16.5}; REPORT = O/"report.json"; rep = json.loads(REPORT.read_text("utf-8")) if REPORT.exists() else {}
def pitch(x, sr):
    n = int(sr*.05); F = np.lib.stride_tricks.sliding_window_view(np.asarray(x, "f8"), n)[::int(sr*.01)]; e = (F**2).mean(1); F = F[e > e.max()*.05]; c = np.fft.irfft(np.abs(np.fft.rfft(F*np.hanning(n), 2*n, axis=1))**2, axis=1); lo, hi = int(sr/400), int(sr/65); p = sr/(lo+c[:, lo:hi].argmax(1)); return [int(round(v)) for v in np.percentile(p, [50, 10, 90])]
def hear(files):
    d = Path(tempfile.mkdtemp())
    for k, f in files.items(): subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-ac", "1", "-ar", "16000", str(d/f"{k}.wav")], check=True)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(H/"hear.ps1"), str(d)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout; shutil.rmtree(d); return dict(l.split("\t", 1) for l in r.splitlines() if "\t" in l)
def same(t, h): A, B = [re.findall(r"[a-z']+", x.lower()) for x in (t, h)]; return sum(x.size for x in difflib.SequenceMatcher(None, A, B, False).get_matching_blocks())/max(len(A), 1)
def polite():
    if others(): wait(20)
wait(int(os.environ.get("QUIET", 90)))
import torch; from qwen_tts import Qwen3TTSModel
load = lambda n: Qwen3TTSModel.from_pretrained(str(H/"models"/n), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")
m = None; ref = {}
for v in pick:
    V = D["voices"][v]; best = None
    for t in range(10):
        f = O/f"takes/{v}-{t}.wav"
        if not f.exists():
            polite(); m = m or load("qwen-design"); torch.manual_seed(300+t); w, sr = m.generate_voice_design(text=D["ref"], language="English", instruct=V["about"]+D["clean"]); sf.write(f, w[0], sr)
        x, sr = sf.read(f, dtype="float32"); s = score(x, sr); p = pitch(x, sr); L = len(x)/sr; ok = V["pitch"][0] <= p[0] <= V["pitch"][1] and 10 < L < 20; w = round(same(D["ref"], hear({"x": f}).get("x", "")), 2) if ok else 0; ok = ok and w >= .8   # must be easy to understand
        print(f"design {v} {t} clean {s['hnr']} gap {s['gap']} pitch {p[0]} words {w} {L:.1f}s {'' if ok else '(not the wanted voice)'}", flush=True)
        if ok and (best is None or s["hnr"] > best[0]): best = (s["hnr"], t)
        if t >= 3 and best and best[0] >= GOOD[V["sex"]]+.5: break
    if best: ref[v] = O/f"takes/{v}-{best[1]}.wav"; print(f"chosen {v} take {best[1]} clean {best[0]}", flush=True)
    else: print(f"FAILED {v}: no take had the wanted pitch; change its description", flush=True)
del m; gc.collect(); torch.cuda.empty_cache(); m = load("qwen-base") if ref else None
for v, r in ref.items():
    p = m.create_voice_clone_prompt(ref_audio=str(r), ref_text=D["ref"]); best = {}; T = D["lines"]; tmp = Path(tempfile.mkdtemp())
    for n, c in enumerate((.9, .7, .55)):
        polite(); torch.manual_seed(50+n); xs, sr = m.generate_voice_clone(text=T, language=["English"]*len(T), voice_clone_prompt=p, max_new_tokens=700, temperature=c, subtalker_temperature=c); F = {}
        for i, x in enumerate(xs): F[f"{n}-{i}"] = tmp/f"{n}-{i}.wav"; sf.write(F[f"{n}-{i}"], np.asarray(x, "float32").squeeze(), sr)
        h = hear(F)
        for i in range(len(T)):
            x, _ = sf.read(F[f"{n}-{i}"], dtype="float32"); w = same(T[i], h.get(f"{n}-{i}", "")); q = score(x, sr)["hnr"] + 8*w
            if i not in best or q > best[i][0]: best[i] = (q, x, round(w, 2), h.get(f"{n}-{i}", ""))
    shutil.rmtree(tmp); g = np.zeros(int(.6*sr), "float32"); y = np.concatenate([z for i in range(len(T)) for z in (best[i][1], g)][:-1]); s = score(y, sr); P = pitch(y, sr); W = [best[i][2] for i in range(len(T))]; ok = s["hnr"] >= GOOD[D["voices"][v]["sex"]]-.5 and sum(W[:2])/2 >= .8   # the last line is Indian names, which the word check mishears
    sf.write(O/f"{v}.wav", y, sr); rep[v] = dict(ok=ok, clean=s["hnr"], gap=s["gap"], pitch=P[0], range=P[1:], words=[best[i][2] for i in range(len(T))], heard=[best[i][3] for i in range(len(T))], take=r.name); REPORT.write_text(json.dumps(rep, indent=1), "utf-8"); print("sample", v, rep[v], flush=True)
    if not ok: print(f"ROUGH {v}: not saved as a narrator", flush=True); continue
    A = f"highpass=f=65"; j = json.loads(re.findall(r"\{[^{}]+\}", subprocess.run(["ffmpeg", "-hide_banner", "-i", str(O/f"{v}.wav"), "-af", A+",loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr)[-1])
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(O/f"{v}.wav"), "-af", f"{A},volume={-16-float(j['input_i']):.2f}dB,alimiter=limit=0.84:level=false,aresample=48000", "-b:a", "256k", str(OUT/f"{v}.mp3")], check=True)
    shutil.copy(r, H/f"narrators/{v}.wav"); N = H/"narrators/narrators.json"; d = json.loads(N.read_text("utf-8")); d[v] = dict(clip=f"{v}.wav", text=D["ref"], made_from=D["voices"][v]["about"], clean=round(s["hnr"]-.8, 1)); t = N.with_suffix(".tmp"); t.write_text(json.dumps(d, indent=1, ensure_ascii=False), "utf-8"); os.replace(t, N)
print("done", {v: (rep[v]["clean"], rep[v]["pitch"], rep[v]["ok"]) for v in pick if v in rep})
