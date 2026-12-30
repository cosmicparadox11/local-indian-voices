"""Voice Studio: a local app for narrating scripts, recording, cleaning and changing a voice, and making new voices.
Start it with  python studio.py  (in the main folder). It opens in the browser and only answers this computer."""
import base64, io, json, mimetypes, os, queue, re, shutil, subprocess, sys, threading, time, uuid, webbrowser, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
HERE = Path(__file__).resolve().parent; H = HERE.parent; sys.path.insert(0, str(H)); PY = H/"qwen/Scripts/python.exe"
import addons, update
from clean_voice import EFFECTS, clean, load, report, tone
from finish import finish, with_music
from gpu_wait import others
from listen import hear, share, unwritten
from script_text import names, pieces, sentences, spoken
ME = H/"me"; PROJ, REC, VOI, NEW, MUS = (ME/x for x in ("projects", "recordings", "voices", "designs", "music"))   # private: never part of the public copy
for d in (PROJ, REC, VOI, NEW, MUS): d.mkdir(parents=True, exist_ok=True)
PORT = int(next((a[7:] for a in sys.argv if a.startswith("--port=")), 7860)); IDLE = int(next((a[7:] for a in sys.argv if a.startswith("--idle=")), 120)); LOCK = threading.RLock()
def read(p, d=None): return json.loads(Path(p).read_text("utf-8")) if Path(p).exists() else ({} if d is None else d)
def write(p, v): t = Path(p).with_suffix(f".{uuid.uuid4().hex[:6]}.tmp"); t.write_text(json.dumps(v, ensure_ascii=False, indent=1), "utf-8"); os.replace(t, p)
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]
def name_ok(s):
    if not re.fullmatch(r"[\w][\w .-]{0,80}", s or "") or ".." in s: raise ValueError("That name cannot be used.")
    return s
# ---- voices: the ones that come with the project, and the user's own
def voices():
    N = read(H/"narrators/narrators.json"); d = N.pop("default", {}); V = {}
    for k, v in N.items():
        if k in ("warm-male", "female"): continue
        V[k] = dict(name=k, clip=str(H/"narrators"/v["clip"]), text=v["text"], about=v.get("made_from", "").split(" Studio recording")[0], clean=v.get("clean", 12), sex="female" if k.endswith("female") else "male", mine=False, sample=f"/sample/{k}")
    for k, v in read(VOI/"voices.json").items(): V[k] = dict(v, name=k, clip=str(VOI/v["clip"]), mine=True, sample=f"/me/voices/{v['clip']}")
    s = read(ME/"settings.json"); D = {k: s.get("default", {}).get(k, d.get(k)) for k in ("male", "female")}; return V, {k: v if v in V else next(iter(V)) for k, v in D.items()}
def sample(k): return next((p for p in (H/f"samples/{k}.mp3", H/f"compare/library/{k}.mp3", H/f"narrators/{k}.wav") if p.exists()), None)
# ---- events to every open window
WIN = set(); LOG = []
def tell(**e):
    e["t"] = time.time()
    if e["ev"] in ("step", "error", "closed"): LOG.append(e); del LOG[:-60]
    for q in list(WIN):
        try: q.put_nowait(e)
        except queue.Full: WIN.discard(q)
# ---- the engine on the graphics card, one job at a time
class Engine:
    def __init__(s): s.p = None; s.jobs = []; s.now = None; s.wake = threading.Condition(); s.end = {}; s.busy = ""; s.kind = ""; threading.Thread(target=s.run, daemon=True).start()
    def add(s, r, on=None):
        r["job"] = r.get("job") or uuid.uuid4().hex[:8]; ev = threading.Event(); s.end[r["job"]] = [ev, None]
        with s.wake: s.jobs.append((r, on)); s.wake.notify()
        tell(ev="queue", jobs=len(s.jobs)); return r["job"]
    def stop(s, job=None):
        with s.wake: gone = [r for r, _ in s.jobs if job in (None, r["job"])]; s.jobs = [x for x in s.jobs if x[0] not in gone]
        for r in gone: s.finish(r["job"], "stopped"); tell(ev="done", job=r["job"], stopped=True)
        if s.now and job in (None, s.now): s.halt = True; s.send(dict(op="stop", job=s.now)); tell(ev="step", text="Stopping after the current take")
    def finish(s, job, err=None):
        e = s.end.get(job)
        if e: e[1] = err; e[0].set()
    def send(s, r):
        try: s.p.stdin.write(json.dumps(r)+"\n"); s.p.stdin.flush(); return True
        except (OSError, ValueError, AttributeError): return False
    def alive(s): return s.p is not None and s.p.poll() is None
    def shut(s):
        if s.alive():
            try: s.p.stdin.close(); s.p.wait(10)
            except (OSError, subprocess.TimeoutExpired): s.p.kill(); s.p.wait()
        s.p = None
    def start(s, kind):
        told = False
        while not s.halt:   # two voice models at once do not fit on the card
            o = others()
            if not o: break
            if not told: tell(ev="step", text="Waiting: another recording or render is using the graphics card"); told = True
            s.busy = "waiting"; time.sleep(6)
        if s.halt: return False
        s.busy = "loading"; s.kind = kind; s.err = open(ME/"engine.log", "w", encoding="utf-8"); s.p = subprocess.Popen([str(PY), str(HERE/f"{kind}_narrate.py"), str(IDLE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=s.err, text=True, encoding="utf-8", bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)); return True
    def run(s):
        while True:
            with s.wake:
                while not s.jobs:
                    s.busy = "ready" if s.alive() else ""; s.wake.wait(5)
                    if s.p and not s.alive(): s.p = None; tell(ev="closed", text="The voice engine closed to free the graphics card")
                r, on = s.jobs.pop(0); s.now = r["job"]; s.halt = False
            err = None; kind = "power" if r["op"] in ("clean", "change", "live") else "live"
            if s.alive() and s.kind != kind: s.shut()   # the two engines do not fit on the card together
            for go in (1, 2):   # the engine may close itself just as a job arrives; then it is started once more
                if not s.alive() and not s.start(kind): err = "stopped"; tell(ev="done", job=s.now, stopped=True); break
                s.busy = "working"; got = False; s.send(r); err = "lost"
                for l in s.p.stdout:
                    try: e = json.loads(l)
                    except ValueError: continue
                    if e.get("job") == s.now: got = True
                    if e["ev"] == "closed": continue
                    if e["ev"] in ("done", "error"):
                        err = e["text"] if e["ev"] == "error" else ("stopped" if e["stopped"] else None)
                        if on: on(e)
                        tell(**e); break
                    if on: on(e)
                    if e["ev"] != "pcm": tell(**e)
                if err != "lost" or got or go == 2: break
                s.p.wait(); s.p = None
            if err == "lost": s.p = None; tell(ev="error", job=s.now, text="The voice engine stopped unexpectedly. Details are in me/engine.log.")
            s.finish(s.now, err); s.now = None; tell(ev="queue", jobs=len(s.jobs))
E = Engine()
# ---- add-ons: separate downloads, and what they do
GET = {}
def download(k):
    if k not in addons.ADDONS: raise ValueError("There is no add-on with that name.")
    if k in GET or addons.fresh(k): return
    GET[k] = dict(done=0, stop=False)
    def go():
        last = [0.]
        def note(d, t):
            if time.time()-last[0] > .4 or d == t: last[0] = time.time(); GET[k]["done"] = d; tell(ev="addon", k=k, done=d, total=t)
        try: addons.get(k, note, lambda: GET[k]["stop"]); GET.pop(k); tell(ev="addon", k=k, ready=True); tell(ev="step", text=f"{addons.ADDONS[k]['title']} is ready to use")
        except Exception as e: halted = isinstance(e, InterruptedError); GET.pop(k); tell(ev="addon", k=k, stopped=True); tell(ev="step" if halted else "error", text=str(e) if halted or isinstance(e, RuntimeError) else f"The download of {addons.ADDONS[k]['title']} stopped. Check the connection, then press Download to continue.")
    threading.Thread(target=go, daemon=True).start()
def addon_list(): return [dict(k=k, title=x["title"], what=x["what"], model=x["model"], licence=x["licence"], page=x["page"], size=addons.size(k), ready=addons.ready(k), fresh=addons.fresh(k), done=GET.get(k, {}).get("done") if k in GET else None) for k, x in addons.ADDONS.items()]
def need(k):
    if not addons.ready(k): raise ValueError(f"Download {addons.ADDONS[k]['title']} on the Add-ons screen first.")
def work(op, src, out, **o):   # runs one add-on job and waits for it; the same request again is answered from the saved file
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime: return out
    j = E.add(dict(op=op, src=str(src), out=str(out), **o)); ev = E.end[j]
    if not ev[0].wait(3600): raise ValueError("That took too long.")
    if ev[1]: raise ValueError("Stopped." if ev[1] == "stopped" else ev[1])
    return out
class Live:   # one live session: microphone chunks in, the changed voice out
    now = None; focus = None
    def __init__(s, b):
        if b.get("voice"): need("changer")
        if b.get("focus"): need("focus")
        if Live.now: Live.now.close()
        s.id = uuid.uuid4().hex[:8]; s.q = queue.Queue(); s.ready = threading.Event(); s.n = 1280; s.i = 0; s.delay = .1; s.job = s.err = s.f = None; s.buf = b""; s.lock = threading.Lock(); s.rate = 16000; s.over = False
        if b.get("focus"):
            import power
            if Live.focus is None: tell(ev="step", text="Loading Live Focus"); Live.focus = power.Focus()
            s.f = Live.focus.live()
        if b.get("voice"):
            V, _ = voices()
            if b["voice"] not in V: raise ValueError("There is no voice with that name.")
            s.rate = 24000; s.job = "live"+s.id; E.add(dict(op="live", job=s.job, clip=V[b["voice"]]["clip"], chunk=max(.24, min(1., float(b.get("chunk", .32)))), steps=max(2, min(10, int(b.get("steps", 5))))), s.on)
        else: s.ready.set()
        Live.now = s
    def on(s, e):
        if e["ev"] == "live": s.n, s.delay = e["n"], e["delay"]; s.ready.set()
        if e["ev"] == "pcm": s.q.put((e["i"], base64.b64decode(e["pcm"]), e["took"]))
        if e["ev"] in ("done", "error"): s.over = True; s.err = e.get("text"); s.ready.set(); s.q.put((1 << 60, b"", 0))
    def push(s, b):
        with s.lock:
            if s.over: raise ValueError(s.err or "The live voice has stopped.")
            if s.f:
                import numpy as np; b = np.asarray(s.f.push(np.frombuffer(b, "<f4")), "<f4").tobytes()
            if not s.job: return b
            s.buf += b; out = b""; want = s.n*4; sent = 0
            while len(s.buf) >= want: c, s.buf = s.buf[:want], s.buf[want:]; E.send(dict(op="chunk", job=s.job, i=s.i, pcm=base64.b64encode(c).decode())); s.i += 1; sent += 1
            for _ in range(sent):
                try: i, y, t = s.q.get(timeout=5); s.took = t; out += y
                except queue.Empty: break
            return out
    def close(s):
        if s.job and not s.over: E.stop(s.job)
        s.over = True
        if Live.now is s: Live.now = None
# ---- projects: a script, its lines, every take, and the finished narration
MOODS = {"Natural": {}, "Documentary": dict(pace=.95, pause=1.2, warmth=3, expression=.75), "Storyteller": dict(pace=.92, pause=1.35, warmth=4, expression=.95), "News": dict(pace=1.05, pause=.85, clarity=3, expression=.6, even=50), "Excited": dict(pace=1.12, pause=.7, clarity=3, pitch=.6, expression=1.), "Calm": dict(pace=.88, pause=1.5, warmth=3, expression=.6), "Film trailer": dict(pace=.86, pause=1.6, warmth=6, pitch=-2, size=-1, even=60, expression=.8)}
FIN = dict(pace=1, pause=1, warmth=0, clarity=0, air=0, pitch=0, size=0, even=20, effect="none", loud=-16, music="", under=16, dip=9)
def proj(i): p = PROJ/name_ok(i)/"project.json"; return p, read(p)
def best(l): t = [x for x in l["takes"] if x["n"] == l.get("pick")] or sorted(l["takes"], key=lambda x: -x["q"]); return t[0] if t else None
def view(P): return dict(P, lines=[dict(l, best=(best(l) or {}).get("n"), takes=[{k: v for k, v in t.items() if k != "file"} | {"url": f"/me/projects/{P['id']}/takes/{Path(t['file']).name}"} for t in l["takes"]]) for l in P["lines"]])
def make(P, keys, more=False):
    V, _ = voices(); L = [dict(k=l["k"], say=l["say"], voice=dict(clip=V[l["v"]]["clip"], text=V[l["v"]]["text"]), **{"from": max([t["n"] for t in l["takes"]], default=-1)+1}) for l in P["lines"] if l["k"] in keys]
    if not L: return None
    def on(e):
        if e["ev"] == "take":
            with LOCK:
                p, Q = proj(P["id"]); l = next((x for x in Q["lines"] if x["k"] == e["k"]), None)
                if l: l["takes"].append({k: e[k] for k in ("n", "file", "clean", "words", "heard", "rate", "ok", "q", "seconds", "pitch")}); l["pick"] = e["n"] if more and e["ok"] and (l.get("pick") is None or e["q"] >= best(l)["q"]) else l.get("pick"); write(p, Q)
        if e["ev"] == "done" and not e["stopped"]:
            try: build(P["id"])
            except Exception as x: tell(ev="error", job=e["job"], text=f"The lines are recorded, but joining them failed: {x}")
    return E.add(dict(op="speak", dir=str(PROJ/P["id"]/"takes"), lines=L, opt=P["opt"]), on)
def build(i, o=None):
    with LOCK:
        p, P = proj(i); P["fin"] = {**FIN, **P.get("fin", {}), **(o or {})}; f = P["fin"]; L = [dict(f=best(l)["file"], s=l["s"], new=l["new"]) for l in P["lines"] if best(l)]
        if len(L) < len(P["lines"]): write(p, P); return view(P)
        out = PROJ/i/(P["file"]+".wav"); R = finish(L, out, float(f["loud"]), float(f["pace"]), float(f["pause"]), tone(dict(f, sss=0))); P["result"] = dict(R, at=[l["at"] for l in L], v=int(time.time()*1000), url=f"/me/projects/{i}/{P['file']}")
        if f["music"]:
            m = MUS/name_ok(f["music"])
            if m.exists(): P["result"]["mix"] = dict(with_music(out, m, PROJ/i/(P["file"]+"-with-music.wav"), float(f["loud"]), float(f["under"]), float(f["dip"])), url=f"/me/projects/{i}/{P['file']}-with-music")
            else: f["music"] = ""
        write(p, P)
    tell(ev="built", id=i); return view(P)
def speak(b):
    V, D = voices(); one = b.get("voice") or D["male"]; pair = {"M": b.get("male") or D["male"], "F": b.get("female") or D["female"]}
    for v in (one, *pair.values()):
        if v not in V: raise ValueError(f"There is no voice called {v}.")
    L = pieces(b.get("script", ""), one, pair)
    if not L: raise ValueError("Write something to read first.")
    i = b.get("id") or time.strftime("%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:4]; p, P = proj(i); old = {}
    for l in P.get("lines", []): old.setdefault((l["v"], l["say"]), []).append(l)
    title = (b.get("title") or " ".join(L[0]["s"][0].split()[:6])).strip()[:60]; n = P.get("count", 0); lines = []
    for l in L:   # a line that has not changed keeps its takes
        q = old.get((l["v"], l["say"]))
        if q: k = q.pop(0); lines.append(dict(k, s=l["s"], new=l["new"]))
        else: n += 1; lines.append(dict(l, k=f"l{n:03d}", takes=[]))
    P = dict(id=i, title=title, file=slug(title) or "narration", script=b["script"], count=n, voice=one, male=pair["M"], female=pair["F"], opt=b.get("opt", {}), fin={**FIN, **b.get("fin", {})}, lines=lines, at=time.time())
    with LOCK: (PROJ/i/"takes").mkdir(parents=True, exist_ok=True); write(p, P)
    todo = [l["k"] for l in lines if not l["takes"]]; return dict(project=view(P), job=make(P, todo)) if todo else dict(project=build(i), job=None)
# ---- requests
def post(path, b):
    if path == "/api/speak": return speak(b)
    if path == "/api/check": V, D = voices(); return [dict(v=l["v"], say=l["say"]) for l in pieces(b["script"], b.get("voice") or D["male"], {"M": b.get("male") or D["male"], "F": b.get("female") or D["female"]})]
    if path == "/api/line":
        with LOCK:
            p, P = proj(b["id"]); l = next(x for x in P["lines"] if x["k"] == b["k"]); P["opt"] = {**P["opt"], **b.get("opt", {})}
            if b.get("say") and b["say"].strip() != l["say"]: l.update(say=spoken(b["say"].strip()), takes=[], pick=None)
            if "voice" in b and b["voice"] != l["v"]:
                if b["voice"] not in voices()[0]: raise ValueError("There is no voice with that name.")
                l.update(v=b["voice"], takes=[], pick=None)
            write(p, P)
        return dict(project=view(P), job=make(P, [b["k"]], True))
    if path == "/api/pick":
        with LOCK: p, P = proj(b["id"]); l = next(x for x in P["lines"] if x["k"] == b["k"]); l["pick"] = int(b["n"]); write(p, P)
        return build(b["id"])
    if path == "/api/finish": return build(b["id"], {k: v for k, v in b["fin"].items() if k in FIN})
    if path == "/api/stop": E.stop(b.get("job")); return {}
    if path == "/api/say":   # for other programs: text in, finished audio out
        r = speak(dict(script=b["text"], voice=b.get("voice"), male=b.get("voice"), female=b.get("voice"), title="Quick line", opt=dict(takes=int(b.get("takes", 1)), expression=float(b.get("expression", .8))), fin=b.get("fin", {}))); i = r["project"]["id"]
        if r["job"]:
            ev = E.end[r["job"]]
            if not ev[0].wait(1800): raise ValueError("That took too long.")
            if ev[1]: raise ValueError(ev[1])
        P = proj(i)[1]; return dict(id=i, wav=P["result"]["url"]+".wav", mp3=P["result"]["url"]+".mp3", seconds=P["result"]["seconds"], unsure=[l["say"] for l in P["lines"] if not (best(l) or {}).get("ok")])
    if path == "/api/clean":
        s = REC/name_ok(b["file"]); o = {k: v for k, v in b.get("opt", {}).items()}
        if not s.exists(): raise ValueError("That recording is gone.")
        src = s; keep = o.pop("keep", ""); who = o.pop("voice", ""); steps = max(4, min(20, int(o.pop("steps", 10))))
        if keep in ("me", "everyone"): need("cleaner"); src = work("clean", src, REC/f"{s.stem}.clean-{keep}.wav", everyone=keep == "everyone")
        if who:
            need("changer"); V, _ = voices()
            if who not in V: raise ValueError("There is no voice with that name.")
            src = work("change", src, REC/f"{s.stem}.clean-{keep or 'all'}-{who}-{steps}.wav", clip=V[who]["clip"], steps=steps)
        out = REC/f"{s.stem}.clean.wav"; r = clean(src, out, o); return dict(r, url=f"/me/recordings/{out.name}", v=int(time.time()*1000))
    if path == "/api/addon":
        if b.get("stop"): GET.get(b["k"], {})["stop"] = True
        else: download(b["k"])
        return {}
    if path == "/api/addon/show":   # opens the folder with the cable installer; the person runs it
        need("cable"); subprocess.Popen(["explorer", str(addons.path("cable")/"setup")]); return {}
    if path == "/api/live/start": L = Live(b); return dict(id=L.id)
    if path == "/api/live/state":
        L = Live.now
        if not L or L.id != b["id"] or L.over: raise ValueError((L and L.err) or "The live voice has stopped.")
        return dict(ready=L.ready.is_set(), n=L.n, delay=L.delay, rate=L.rate)
    if path == "/api/live/stop":
        if Live.now and Live.now.id == b["id"]: Live.now.close()
        return {}
    if path == "/api/preset":   # the person's own settings: script, record or live
        k, n = b["kind"], " ".join(str(b["name"]).split())[:40]
        if k not in ("script", "record", "live") or not n: raise ValueError("Give the preset a name.")
        with LOCK:
            s = read(ME/"settings.json"); d = s.setdefault("presets", {}).setdefault(k, {})
            if b.get("remove"): d.pop(n, None)
            elif len(json.dumps(b["set"])) < 4000: d[n] = b["set"]
            write(ME/"settings.json", s); return s["presets"]
    if path == "/api/project/name":
        with LOCK: p, P = proj(b["id"]); P["title"] = " ".join(b["title"].split())[:60] or P["title"]; write(p, P)
        return view(P)
    if path == "/api/project/drop":   # moved aside, not erased
        d = PROJ/name_ok(b["id"])
        if E.now or E.jobs: raise ValueError("Wait until the current work has finished, or press Stop first.")
        if not (d/"project.json").exists(): raise ValueError("That script is gone.")
        (ME/"removed").mkdir(exist_ok=True); shutil.move(d, ME/"removed"/f"{int(time.time())}-{d.name}"); return {}
    if path == "/api/project/record":   # a finished narration becomes a recording, to clean or change it there
        P = proj(b["id"])[1]; f = f"{P['file'][:30]}-{time.strftime('%H%M%S')}-{uuid.uuid4().hex[:3]}.wav"; shutil.copy(PROJ/P["id"]/(P["file"]+".wav"), REC/f); return dict(file=f)
    if path == "/api/show":   # opens the folder of a finished narration, or of the recordings
        d = PROJ/name_ok(b["id"]) if b.get("id") else REC
        if d.is_dir(): subprocess.Popen(["explorer", str(d)])
        return {}
    if path == "/api/music/drop":
        f = MUS/name_ok(b["file"]); d = ME/"removed"; d.mkdir(exist_ok=True)
        if f.exists(): shutil.move(f, d/f"{int(time.time())}-{f.name}")
        return {}
    if path == "/api/health": return dict(list=update.health(), version=update.here())
    if path == "/api/update/check":
        try: return dict(update.newest(), now=update.here())
        except (OSError, ValueError): raise ValueError("GitHub could not be reached. Check the connection and try again.")
    if path == "/api/update":
        if E.now or E.jobs or GET: raise ValueError("Wait until the current work has finished, then update.")
        if not update.update_studio(lambda t: tell(ev="step", text=t)): raise ValueError("The studio is already up to date.")
        return dict(version=update.here())
    if path == "/api/restart":
        if E.now or E.jobs or GET: raise ValueError("Something is still being made. Wait for it, or press Stop first.")
        (ME/"restart").write_text("1"); threading.Timer(.4, lambda: (E.alive() and E.p.stdin.close(), os._exit(75))).start(); return {}
    if path == "/api/hear": return dict(text=hear({"x": REC/name_ok(b["file"])}).get("x", ""))
    if path == "/api/drop":   # moved aside, not erased
        s = REC/name_ok(b["file"]); d = ME/"removed"; d.mkdir(exist_ok=True)
        for f in (s, *REC.glob(f"{s.stem}.clean*.wav")):
            if f.exists(): shutil.move(f, d/f"{int(time.time())}-{f.name}")
        return {}
    if path == "/api/voice/save":
        n = slug(b["name"]); V, _ = voices(); src = (REC/name_ok(b["file"])) if b.get("file") else NEW/name_ok(b["design"])/name_ok(b["version"])
        if not n or n in V or n == "default": raise ValueError("Choose another name: this one is empty or already used.")
        if b.get("file") and not b.get("consent"): raise ValueError("Confirm that this is your voice, or that its owner has agreed.")
        c = REC/f"{src.stem}.clean.wav"; src = c if b.get("file") and b.get("cleaned") and c.exists() else src; t = " ".join(b.get("text", "").split())
        if len(t.split()) < 6: raise ValueError("Write down exactly what is said in the recording, at least 6 words.")
        x = load(src, 24000); r = report(x, 24000)
        if not 3 <= r["seconds"] <= 40: raise ValueError(f"Use a recording of 5 to 25 seconds. This one is {r['seconds']:.0f} seconds.")
        if b.get("file") and not b.get("sure"):   # a voice whose text does not match its recording reads nonsense
            said = hear({"x": src}).get("x", ""); a, z = unwritten(t, said); more = [f'before your text: "{a}"'] * (len(a.split()) > 1) + [f'after your text: "{z}"'] * (len(z.split()) > 1)
            if said and (more or share(t, said) < .5): return dict(ask=("The recording has more words " + " and ".join(more) if more else f'The recording sounds different from your text. We heard: "{said[:300]}"') + ". The text must cover every word, or the voice reads nonsense. Save it as it is?")
        import soundfile as sf
        with LOCK: sf.write(VOI/f"{n}.wav", x, 24000); D = read(VOI/"voices.json"); D[n] = dict(clip=f"{n}.wav", text=t, about=b.get("about", "")[:400], sex=b.get("sex", "male"), clean=max(8, (r["clearness"] or 12)-1), made="recorded" if b.get("file") else "designed"); write(VOI/"voices.json", D)
        return dict(name=n)
    if path == "/api/voice/remove":
        with LOCK:
            D = read(VOI/"voices.json"); v = D.pop(b["name"], None)
            if not v: raise ValueError("Only voices you added can be removed.")
            d = ME/"removed"; d.mkdir(exist_ok=True); shutil.move(VOI/v["clip"], d/f"{int(time.time())}-{v['clip']}"); write(VOI/"voices.json", D)
        return {}
    if path == "/api/default":
        if b["name"] not in voices()[0] or b["as"] not in ("male", "female"): raise ValueError("There is no voice with that name.")
        s = read(ME/"settings.json"); s.setdefault("default", {})[b["as"]] = b["name"]; write(ME/"settings.json", s); return {}
    if path == "/api/design":
        i = time.strftime("%Y%m%d-%H%M%S"); D = read(H/"library.json"); a = " ".join(b["about"].split())[:900]
        if len(a.split()) < 4: raise ValueError("Describe the voice in a few more words.")
        return dict(design=i, text=D["ref"], job=E.add(dict(op="design", dir=str(NEW/i), n=max(1, min(10, int(b.get("n", 4)))), seed=int(b.get("seed", 300)), text=D["ref"], about=a+D["clean"])))
    if path == "/api/words": d = {str(k).strip()[:60]: str(v).strip()[:120] for k, v in b["words"].items() if str(k).strip() and str(v).strip()}; write(ME/"say-as.json", d); return d
    raise KeyError(path)
def state():
    V, D = voices(); P = sorted((p for p in (read(p) for p in PROJ.glob("*/project.json")) if p.get("lines") and p["title"] != "Quick line"), key=lambda p: -p.get("at", 0))[:40]
    R = [dict(file=f.name, seconds=round((f.stat().st_size-44)/96000, 1), at=f.stat().st_mtime, clean=(REC/f"{f.stem}.clean.wav").exists()) for f in sorted(REC.glob("*.wav"), key=lambda f: -f.stat().st_mtime) if ".clean" not in f.name and ".part" not in f.name]
    return dict(voices=[{k: v for k, v in x.items() if k != "clip"} for x in V.values()], default=D, projects=[dict(id=p["id"], title=p["title"], at=p["at"], done=bool(p.get("result")), seconds=(p.get("result") or {}).get("seconds")) for p in P], recordings=R, moods=MOODS, fin=FIN, effects=list(EFFECTS), words=names(), log=LOG[-20:], engine=E.busy, jobs=len(E.jobs)+bool(E.now), job=E.now, passage=read(H/"library.json")["ref"], addons=addon_list(), presets=read(ME/"settings.json").get("presets", {}), music=[dict(file=f.name, seconds=round((f.stat().st_size-44)/192000)) for f in sorted(MUS.glob("*.wav"))], version=update.here())
def card():
    old = None
    while True:
        if WIN:
            r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) if shutil.which("nvidia-smi") else None
            g = [int(x) for x in r.stdout.split("\n")[0].split(",")] if r and r.returncode == 0 else None; n = dict(card=g, engine=E.busy, jobs=len(E.jobs)+bool(E.now), job=E.now)
            if n != old: tell(ev="card", **n); old = n
        time.sleep(2)
class Web(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; wbufsize = 1 << 16; disable_nagle_algorithm = True
    def log_message(s, *a): pass
    def local(s):   # only pages of this app may talk to it, so a website open in another tab cannot
        o = s.headers.get("Origin"); h = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}; return s.headers.get("Host") in h and (not o or o in {f"http://{x}" for x in h})
    def out(s, code, body, kind="application/json"):
        s.send_response(code); s.send_header("Content-Type", kind); s.send_header("Content-Length", str(len(body))); s.send_header("Cache-Control", "no-store"); s.send_header("X-Content-Type-Options", "nosniff"); s.end_headers(); s.wfile.write(body)
    def js(s, v, code=200): s.out(code, json.dumps(v, ensure_ascii=False).encode())
    def file(s, p, root, name=None):
        p = Path(p).resolve()
        if not p.is_relative_to(root.resolve()) or not p.is_file(): return s.js(dict(error="Not found"), 404)
        n = p.stat().st_size; a, b = 0, n-1; r = re.fullmatch(r"bytes=(\d*)-(\d*)", s.headers.get("Range", "")); part = bool(r and n and (r[1] or r[2]))
        if part: a, b = (int(r[1]), min(int(r[2] or n-1), n-1)) if r[1] else (max(0, n-int(r[2])), n-1)
        if part and a > b: s.send_response(416); s.send_header("Content-Range", f"bytes */{n}"); s.send_header("Content-Length", "0"); s.end_headers(); return
        s.send_response(206 if part else 200); s.send_header("Content-Type", {".js": "text/javascript", ".wav": "audio/wav", ".vtt": "text/vtt", ".srt": "text/plain; charset=utf-8"}.get(p.suffix) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"); s.send_header("Content-Length", str(b-a+1)); s.send_header("Accept-Ranges", "bytes"); s.send_header("Cache-Control", "no-cache"); s.send_header("X-Content-Type-Options", "nosniff")
        if part: s.send_header("Content-Range", f"bytes {a}-{b}/{n}")
        if name: s.send_header("Content-Disposition", f'attachment; filename="{p.name}"')
        if p.suffix == ".html": s.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        s.end_headers()
        with open(p, "rb") as f:
            f.seek(a); left = b-a+1
            while left > 0:
                d = f.read(min(left, 1 << 18))
                if not d: break
                s.wfile.write(d); left -= len(d)
    def do_GET(s):
        try:
            if not s.local(): return s.js(dict(error="This app only answers this computer."), 403)
            u = urlparse(s.path); p = unquote(u.path)
            if p == "/api/state": return s.js(state())
            if p == "/api/project": P = proj(parse_qs(u.query)["id"][0])[1]; return s.js(view(P)) if P else s.js(dict(error="That project is gone."), 404)
            if p == "/api/bundle": return s.bundle(parse_qs(u.query)["id"][0])
            if p == "/api/events": return s.events()
            if p.startswith("/me/"): return s.file(ME/p[4:], ME, "download" in u.query)
            if p.startswith("/sample/"):
                f = sample(name_ok(p[8:])); return s.file(f, H) if f else s.js(dict(error="Not found"), 404)
            return s.file(HERE/"web"/(p.lstrip("/") or "index.html"), HERE/"web")
        except (ConnectionError, TimeoutError): pass
        except Exception as e: s.js(dict(error=str(e)), 400)
    def bundle(s, i):   # everything an editor needs, in one ZIP
        P = proj(i)[1]; R = P.get("result")
        if not R: return s.js(dict(error="Generate the narration first."), 404)
        b = io.BytesIO(); n = P["file"]; D = PROJ/P["id"]
        with zipfile.ZipFile(b, "w", zipfile.ZIP_STORED) as z:
            for x in (f"{n}.wav", f"{n}.mp3", f"{n}.srt", f"{n}.vtt", *((f"{n}-with-music.wav", f"{n}-with-music.mp3") if R.get("mix") else ())): z.write(D/x, x)
            z.writestr("script.txt", P["script"]); T = []
            for k, (l, at) in enumerate(zip(P["lines"], R["at"]), 1): f = f"lines/{k:03d}-{l['v']}.wav"; z.write(best(l)["file"], f); T.append(dict(line=k, voice=l["v"], start=round(at[0], 3), end=round(at[1], 3), text=" ".join(l["s"]), file=f))
            z.writestr("timings.json", json.dumps(dict(title=P["title"], seconds=round(R["seconds"], 3), lines=T, captions=[dict(text=t, start=a, end=e) for t, a, e in R["captions"]]), ensure_ascii=False, indent=1))
        b = b.getvalue(); s.send_response(200); s.send_header("Content-Type", "application/zip"); s.send_header("Content-Length", str(len(b))); s.send_header("Content-Disposition", f'attachment; filename="{n}.zip"'); s.end_headers(); s.wfile.write(b)
    def events(s):
        q = queue.Queue(500); WIN.add(q); s.send_response(200); s.send_header("Content-Type", "text/event-stream"); s.send_header("Cache-Control", "no-store"); s.send_header("Connection", "close"); s.end_headers(); s.close_connection = True
        try:
            while True:
                try: e = q.get(timeout=15); s.wfile.write(f"data: {json.dumps(e, ensure_ascii=False)}\n\n".encode())
                except queue.Empty: s.wfile.write(b": still here\n\n")
                s.wfile.flush()
        except OSError: pass
        finally: WIN.discard(q)
    def do_POST(s):
        try:
            n = int(s.headers.get("Content-Length", 0)); u = urlparse(s.path)
            if not s.local() or s.headers.get("X-Studio") != "1": s.close_connection = True; return s.js(dict(error="This app only answers this computer."), 403)
            if n > 400_000_000: s.close_connection = True; return s.js(dict(error="That file is too large."), 413)
            if u.path == "/api/live":
                L = Live.now; d = s.rfile.read(n)
                if not L or L.id != parse_qs(u.query)["id"][0]: raise ValueError("The live voice has stopped.")
                return s.out(200, L.push(d), "application/octet-stream")
            if u.path == "/api/upload":   # any sound file; saved as 48 kHz mono
                f = slug(parse_qs(u.query).get("name", ["take"])[0]) or "take"; tune = parse_qs(u.query).get("as") == ["music"]; f = f"{f}.wav" if tune else f"{f}-{time.strftime('%H%M%S')}-{uuid.uuid4().hex[:3]}.wav"; t = REC/(f+f"{uuid.uuid4().hex[:4]}.part")
                try:
                    with open(t, "wb") as o:
                        while n > 0:
                            d = s.rfile.read(min(n, 1 << 18))
                            if not d: break
                            o.write(d); n -= len(d)
                    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(t), "-vn", "-ac", "2" if tune else "1", "-ar", "48000", "-c:a", "pcm_s16le", str((MUS if tune else REC)/f)], capture_output=True, text=True, errors="replace")
                    if r.returncode: raise ValueError("That file could not be read as sound.")
                finally: t.unlink(missing_ok=True)
                if tune: return s.js(dict(file=f))
                x = load(REC/f); return s.js(dict(file=f, url=f"/me/recordings/{f}", report=report(x, 48000)))
            s.js(post(u.path, json.loads(s.rfile.read(n) or b"{}")))
        except (ConnectionError, TimeoutError): pass
        except KeyError as e: s.js(dict(error=f"Missing or unknown: {e}"), 400)
        except StopIteration: s.js(dict(error="That line is gone."), 404)
        except Exception as e: s.js(dict(error=str(e) or type(e).__name__), 400)
class Server(ThreadingHTTPServer):
    daemon_threads = True; allow_reuse_address = False
    def handle_error(s, *a):   # a closed browser tab is not an error
        if not isinstance(sys.exc_info()[1], OSError): super().handle_error(*a)
if __name__ == "__main__":
    try: S = Server(("127.0.0.1", PORT), Web)
    except OSError: print(f"Voice Studio is already open, or another program uses port {PORT}. Opening http://127.0.0.1:{PORT}"); webbrowser.open(f"http://127.0.0.1:{PORT}"); sys.exit()
    threading.Thread(target=card, daemon=True).start(); print(f"Voice Studio is open at http://127.0.0.1:{PORT}\nKeep this window open. Press Ctrl+C to close the studio.", flush=True)
    again = (ME/"restart").exists(); (ME/"restart").unlink(missing_ok=True)   # after a restart the open page reloads itself
    if "--no-window" not in sys.argv and not again: webbrowser.open(f"http://127.0.0.1:{PORT}")
    try: S.serve_forever()
    except KeyboardInterrupt: print("Closed.")
    finally:
        if E.alive(): E.p.stdin.close()
