"""The studio's second engine, for the add-on models. It works like live_narrate.py, and only one of the two runs at a time.
Its file name ends in narrate.py on purpose: gpu_wait.py in other jobs then knows that the graphics card is in use."""
import base64, json, os, queue, sys, threading, time, warnings
from pathlib import Path
H = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(H)); OUT = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1); os.dup2(2, 1); IN = os.fdopen(os.dup(0), encoding="utf-8"); os.dup2(os.open(os.devnull, os.O_RDONLY), 0); warnings.filterwarnings("ignore")
say = lambda **e: OUT.write(json.dumps(e)+"\n"); Q = queue.Queue(); LIVE = queue.Queue(); STOP = set(); IDLE = int(sys.argv[1]) if len(sys.argv) > 1 else 120
def reader():
    for l in IN:
        r = json.loads(l)
        if r["op"] == "stop": STOP.add(r["job"]); LIVE.put(None)
        elif r["op"] == "chunk": LIVE.put(r)
        else: Q.put(r)
    os._exit(0)   # the studio was closed
threading.Thread(target=reader, daemon=True).start(); say(ev="step", text="Starting the add-on")
import numpy as np, soundfile as sf, torch
import power
M = {}
def model(n):
    if n not in M:
        M.clear(); import gc; gc.collect(); torch.cuda.empty_cache(); say(ev="step", text="Loading the " + {"cleaner": "Voice Cleaner", "changer": "Voice Changer"}[n]); t = time.time(); M[n] = {"cleaner": power.Cleaner, "changer": power.Changer}[n](); say(ev="step", text=f"Ready in {time.time()-t:.0f} s")
    return M[n]
def save(p, x, sr): t = p+".part"; sf.write(t, x, sr, format="WAV", subtype="PCM_16"); os.replace(t, p)
def clean(r): m = model("cleaner"); say(ev="step", text="Separating the voices"); save(r["out"], m.run(power.sound(r["src"], 48000), r["everyone"]), 48000)
def change(r): m = model("changer"); save(r["out"], m.run(power.sound(r["src"], 16000), r["clip"], int(r.get("steps", 10)), lambda i, n: say(ev="step", text=f"Changing the voice, part {i+1} of {n}")), m.SR)
def live(r):
    while not LIVE.empty(): LIVE.get()
    m = model("changer"); L = power.LiveChange(m, r["clip"], chunk=r.get("chunk", .32), steps=int(r.get("steps", 5))); say(ev="live", job=r["job"], n=L.n, delay=round(L.n/16000+L.ah/16000+.01, 2)); say(ev="step", text="Live voice is on")
    while r["job"] not in STOP:
        try: c = LIVE.get(timeout=15)
        except queue.Empty: break   # the page was closed
        if c is None or c["job"] != r["job"]: continue
        t = time.time(); y = L.push(np.frombuffer(base64.b64decode(c["pcm"]), "<f4").astype("float32")); say(ev="pcm", job=r["job"], i=c["i"], took=round(time.time()-t, 3), pcm=base64.b64encode(y.astype("<f4").tobytes()).decode())
say(ev="ready")
while True:
    try: r = Q.get(timeout=IDLE)
    except queue.Empty: say(ev="closed", text="The add-on closed to free the graphics card"); break
    t0 = time.time()
    try: {"clean": clean, "change": change, "live": live}[r["op"]](r); say(ev="done", job=r["job"], stopped=False, took=round(time.time()-t0, 1), memory=round(torch.cuda.max_memory_reserved()/1e9, 1) if torch.cuda.is_available() else 0)
    except Exception as e: say(ev="error", job=r["job"], text=("The graphics card ran out of memory. Close other programs that use it, then try again." if "out of memory" in str(e).lower() else f"{type(e).__name__}: {str(e)[:300]}"))
OUT.flush(); os._exit(0)
