"""The studio's voice engine. It keeps a model on the graphics card between requests, so the next line starts at once, and closes itself when idle.
Its file name ends in narrate.py on purpose: gpu_wait.py in other jobs then knows that the card is in use. Reads one JSON request per line, writes one JSON event per line."""
import json, os, queue, sys, threading, time, warnings
from pathlib import Path
H = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(H)); OUT = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1); os.dup2(2, 1); IN = os.fdopen(os.dup(0), encoding="utf-8"); os.dup2(os.open(os.devnull, os.O_RDONLY), 0); warnings.filterwarnings("ignore")   # library messages must not mix with events, and on Windows nothing else may touch the input while it is being read
say = lambda **e: OUT.write(json.dumps(e)+"\n"); Q = queue.Queue(); STOP = set(); IDLE = int(sys.argv[1]) if len(sys.argv) > 1 else 120
def reader():
    for l in IN:
        r = json.loads(l)
        if r["op"] == "stop": STOP.add(r["job"])
        else: Q.put(r)
    os._exit(0)   # the studio was closed
threading.Thread(target=reader, daemon=True).start(); say(ev="step", text="Starting the voice engine")
import numpy as np, soundfile as sf, torch
from qwen_tts import Qwen3TTSModel
from clean_score import score
from listen import hear, pitch, share, trim
from script_text import syl
M = {}; PROMPT = {}
def model(n):
    if n not in M:
        M.clear(); PROMPT.clear(); import gc; gc.collect(); torch.cuda.empty_cache(); say(ev="step", text="Loading the " + ("voice maker" if n == "qwen-design" else "script reader") + " (about a minute)"); t = time.time()
        M[n] = Qwen3TTSModel.from_pretrained(str(H/"models"/n), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa"); say(ev="step", text=f"Model ready in {time.time()-t:.0f} s")
    return M[n]
def prompt(v):
    m = model("qwen-base"); k = v["clip"]+v["text"]
    if k not in PROMPT: PROMPT[k] = m.create_voice_clone_prompt(ref_audio=v["clip"], ref_text=v["text"])
    return PROMPT[k]
def judge(f, x, sr, text, weight=8):
    c = score(x, sr)["hnr"]; c = 0. if c != c else c; h = hear({"x": f}).get("x", ""); w = share(text, h); rate = syl(text)/(len(x)/sr); few = len(text.split()) < 3; ok = (few or w >= .6) and (.8 if few else 2.2) <= rate <= 6.2
    return dict(clean=c, words=round(w, 2), heard=h, rate=round(rate, 1), ok=ok, q=round(c+weight*w-(0 if ok else 20), 2), seconds=round(len(x)/sr, 2), pitch=pitch(x, sr)[0])
def speak(r):
    o = r["opt"]; D = Path(r["dir"]); D.mkdir(parents=True, exist_ok=True); want = max(1, int(o.get("takes", 2))); goal = float(o.get("clear", 12)); T = float(o.get("expression", .8)); t0 = time.time(); made = 0
    for l in r["lines"]:
        if r["job"] in STOP: break
        p = prompt(l["voice"]); cap = min(900, int((syl(l["say"])/1.8+4)*12.5)); say(ev="line", job=r["job"], k=l["k"], state="recording"); best = None; n0 = int(l.get("from", 0)); done = 0
        while done < want + (1 if want > 1 and best and (not best["ok"] or best["clean"] < goal) else 0) and r["job"] not in STOP:
            b = min(2, want-done) if done < want else 1; last = done >= want; temp = .55 if last else T; torch.manual_seed(int(o.get("seed", 7)) + 101*(n0+done) + sum(map(ord, l["k"]))); torch.cuda.empty_cache()
            xs, sr = model("qwen-base").generate_voice_clone(text=[l["say"]]*b, language=["English"]*b, voice_clone_prompt=p, max_new_tokens=cap, temperature=temp, subtalker_temperature=temp, top_p=float(o.get("variety", 1.)), repetition_penalty=1.05)
            for x in xs:
                x = trim(np.asarray(x, "float32").squeeze(), sr); f = D/f"{l['k']}-{n0+done}.wav"; sf.write(f, x, sr); j = judge(f, x, sr, l["say"], float(o.get("weight", 8))); made += j["seconds"]; done += 1; say(ev="take", job=r["job"], k=l["k"], n=n0+done-1, file=str(f), **j)
                if best is None or j["q"] > best["q"]: best = j
        if done: say(ev="line", job=r["job"], k=l["k"], state="done")
    say(ev="done", job=r["job"], stopped=r["job"] in STOP, speech=round(made, 1), took=round(time.time()-t0, 1), memory=round(torch.cuda.max_memory_reserved()/1e9, 1))
def design(r):
    m = model("qwen-design"); D = Path(r["dir"]); D.mkdir(parents=True, exist_ok=True); t0 = time.time()
    for n in range(int(r["n"])):
        if r["job"] in STOP: break
        say(ev="version", job=r["job"], n=n, state="making"); torch.manual_seed(int(r.get("seed", 300))+n); w, sr = m.generate_voice_design(text=r["text"], language="English", instruct=r["about"]); x = np.asarray(w[0], "float32").squeeze(); f = D/f"v{n}.wav"; sf.write(f, x, sr); j = judge(f, x, sr, r["text"]); say(ev="version", job=r["job"], n=n, state="done", file=str(f), **j)
    say(ev="done", job=r["job"], stopped=r["job"] in STOP, took=round(time.time()-t0, 1))
say(ev="ready")
while True:
    try: r = Q.get(timeout=IDLE)
    except queue.Empty: say(ev="closed", text="The voice engine closed to free the graphics card"); break
    try: {"speak": speak, "design": design}[r["op"]](r)
    except Exception as e: say(ev="error", job=r["job"], text=("The graphics card ran out of memory. Close other programs that use it, or try a shorter line." if "out of memory" in str(e).lower() else f"{type(e).__name__}: {str(e)[:300]}"))
OUT.flush(); os._exit(0)
