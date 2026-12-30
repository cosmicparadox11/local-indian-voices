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
import json, subprocess, sys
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
from script_text import pieces
L = pieces(S.read_text("utf-8-sig"), one, V)
if not L: sys.exit("The script has no lines to read.")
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
from finish import finish
pace = float(opt.get("pace", 1)); out = O/f"{S.stem}.wav"; R = finish(L, out, float(opt.get("loud", -16)), pace)
print(f"\nDone: {out}\n      {out.with_suffix('.mp3').name} and {out.with_suffix('.srt').name} are beside it\n{R['seconds']:.0f} seconds, {R['lufs']:.1f} LUFS, peak {R['peak']:.1f} dB, {len(R['captions'])} captions")
for v in dict.fromkeys(l["v"] for l in L): print(f"{v}: clearness {np.median([l['r'].get('clean', 0) for l in L if l['v'] == v]):.1f} dB (higher is cleaner)")
bad = [l for l in L if not l["r"]["ok"] or l["r"]["words_heard"] < .7]
if bad: print("Please listen to these; the word check was not sure:"); [print(f"  {l['v']} {l['k']}: {l['say']}  (heard: {l['r']['heard']})") for l in bad]
