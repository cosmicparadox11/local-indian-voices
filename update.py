"""Installs, updates and adds features to Voice Studio. Double-click "Install or Update.bat", or run:

  python update.py              look only: what is here, what is missing, what is newer
  python update.py all          install or update everything, and get every add-on
  python update.py studio       update the studio itself from GitHub
  python update.py base         install the voice engine and its two models (about 15 GB in all)
  python update.py addons       get or update every add-on (or name them: cleaner changer focus cable)
  python update.py shortcut     put a Voice Studio shortcut on the desktop

Your own recordings, voices, scripts, presets and settings (the me folder) are never changed.
Program files that an update replaces are kept in the backup folder."""
import io, json, os, re, shutil, subprocess, sys, time, urllib.request, zipfile
from pathlib import Path
H = Path(__file__).resolve().parent; PY = H/"qwen/Scripts/python.exe"; REPO = "cosmicparadox11/local-indian-voices"; WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
KEEP = {"me", "addons", "models", "qwen", "said", "backup", ".git", "compare", "new-voices"}   # never written by an update
MODELS = {"qwen-base": ("Qwen/Qwen3-TTS-12Hz-1.7B-Base", "Script reader"), "qwen-design": ("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Voice maker")}
TORCH = ("torch==2.11.0", "torchaudio==2.11.0", "--index-url", "https://download.pytorch.org/whl/cu128")
def web(u, t=30): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "voice-studio", "Cache-Control": "no-cache"}), timeout=t).read()
def num(v): return tuple(int(x) for x in re.findall(r"\d+", v)[:3])
def here(): p = H/"VERSION"; return p.read_text("utf-8").strip() if p.exists() else "0"
def newest():
    "The version on GitHub, and what changed in it. This is the only thing the check sends out: a plain page request."
    v = web(f"https://raw.githubusercontent.com/{REPO}/main/VERSION").decode().strip()
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", v): raise ValueError("The version on GitHub could not be read")
    t = web(f"https://raw.githubusercontent.com/{REPO}/main/CHANGELOG.md").decode("utf-8", "replace"); s = re.split(r"^## ", t, flags=re.M)[1:]; new = [x for x in s if num(x.split("\n")[0]) > num(here())]
    return dict(version=v, newer=num(v) > num(here()), notes=[l[2:].strip() for x in new for l in x.split("\n") if l.startswith("- ")][:12])
def update_studio(say=print):
    n = newest()
    if not n["newer"]: say(f"Voice Studio {here()} is the newest version"); return False
    if (H/".git").exists():   # a copy made with git is updated with git, which refuses to overwrite changed files
        r = subprocess.run(["git", "-C", str(H), "pull", "--ff-only"], capture_output=True, text=True, creationflags=WIN)
        if r.returncode: raise RuntimeError("Git could not update this copy, because files here were changed. Nothing was replaced")
        say(f"Updated to {here()}"); return True
    say(f"Downloading Voice Studio {n['version']}")
    try: z = zipfile.ZipFile(io.BytesIO(web(f"https://codeload.github.com/{REPO}/zip/refs/heads/main", 180))); bad = z.testzip()
    except zipfile.BadZipFile: bad = True
    if bad: raise RuntimeError("The download was damaged. Try again")
    old = H/"backup"/f"{here()}-{time.strftime('%Y%m%d-%H%M%S')}"; todo = []
    for i in z.infolist():
        rel = Path(*Path(i.filename).parts[1:]); parts = rel.parts
        if i.is_dir() or not parts or parts[0].lower() in KEEP: continue
        out = (H/rel).resolve()
        if not out.is_relative_to(H) or ".." in parts: raise RuntimeError("The download holds a file outside the studio folder, so nothing was changed")
        b = z.read(i)
        if rel.as_posix() == "narrators/narrators.json" and out.exists():   # new voices are added, the ones already here stay
            mine = json.loads(out.read_text("utf-8")); b = json.dumps({**json.loads(b), **mine}, indent=1, ensure_ascii=False).encode()+b"\n"
        if not out.exists() or out.read_bytes() != b: todo.append((rel, out, b))
    if not any(r.as_posix() == "studio/studio.py" for r, _, _ in todo) and not (H/"studio/studio.py").exists(): raise RuntimeError("The download is not complete, so nothing was changed")
    todo.sort(key=lambda x: x[0].name == "VERSION")   # the version is written last, so an update that breaks off is done again
    try:
        for rel, out, b in todo:
            if out.exists(): (old/rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(out, old/rel)
            out.parent.mkdir(parents=True, exist_ok=True); t = out.with_name(out.name+".new"); t.write_bytes(b); os.replace(t, out)
    except OSError:
        for rel, out, b in todo:   # put everything back
            if (old/rel).exists(): shutil.copy2(old/rel, out)
        raise
    say(f"Updated to {n['version']}: {len(todo)} files. The old ones are in {old.relative_to(H)}"); return True
# ---- the voice engine
def need():
    "Packages that are missing or have another version than the tested one."
    f = H/"requirements.txt"; want = dict(l.split("==") for l in f.read_text("utf-8").split() if "==" in l) if f.exists() else {}; want["torch"] = "2.11.0"; want["torchaudio"] = "2.11.0"
    if not PY.exists(): return want
    c = "import json,sys,importlib.metadata as m\nr={}\nfor k in json.loads(sys.argv[1]):\n    try: r[k]=m.version(k)\n    except Exception: r[k]=None\nprint(json.dumps(r))"
    got = json.loads(subprocess.run([str(PY), "-c", c, json.dumps(list(want))], capture_output=True, text=True, creationflags=WIN).stdout or "{}"); return {k: v for k, v in want.items() if (got.get(k) or "").split("+")[0] != v}
def model_ok(k): d = H/"models"/k; return (d/"config.json").exists() and sum(f.stat().st_size for f in d.rglob("*.safetensors")) > 3e9
def ffmpeg():
    if not shutil.which("ffmpeg"): return ""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, errors="replace", creationflags=WIN).stdout; return "ok" if "rubberband" in r and "alimiter" in r else "old"
def cable():
    "Is the virtual cable installed in Windows?"
    r = subprocess.run(["powershell", "-NoProfile", "-c", "@(Get-CimInstance Win32_SoundDevice | ? { $_.Name -match 'VB-Audio.*Cable' }).Count"], capture_output=True, text=True, creationflags=WIN).stdout.strip(); return r not in ("", "0")
def run(*a):
    if subprocess.run([str(x) for x in a]).returncode: raise RuntimeError("That step failed. The message above says why")
def base(say=print):
    if ffmpeg() != "ok": say("ffmpeg is " + ("missing" if not ffmpeg() else "too old") + ". Install it with:  winget install Gyan.FFmpeg   then open a new window")
    if not PY.exists():
        if sys.version_info[:2] != (3, 11): raise RuntimeError("The voice engine needs Python 3.11. Install it with:  winget install Python.Python.3.11   then run:  py -3.11 update.py base")
        say("Making the Python environment"); run(sys.executable, "-m", "venv", H/"qwen")
    n = need()
    if n:
        say("Installing: " + ", ".join(n)); pip = [sys.executable, "-m", "pip", "--python", PY, "install", "--disable-pip-version-check"]
        if {"torch", "torchaudio"} & set(n): run(*pip, *TORCH)
        if set(n) - {"torch", "torchaudio"}: run(*pip, "-r", H/"requirements.txt")
    for k, (repo, t) in MODELS.items():
        if model_ok(k): continue
        free = shutil.disk_usage(H).free/1e9
        if free < 8: raise RuntimeError(f"Only {free:.0f} GB of disk space is free. Each voice model needs about 5 GB")
        say(f"Downloading the {t.lower()} model, about 4.5 GB"); run(PY, "-c", "import sys; from huggingface_hub import snapshot_download as d; d(sys.argv[1], local_dir=sys.argv[2])", repo, H/"models"/k)
    say("The voice engine is ready")
def extras(names, say=print):
    import addons
    for k in names:
        if addons.fresh(k): say(f"{addons.ADDONS[k]['title']}: up to date"); continue
        last = [-1]
        def tell(d, t):
            if d*20//t != last[0]: last[0] = d*20//t; print(f"\r{addons.ADDONS[k]['title']}: {d/1e6:,.0f} of {t/1e6:,.0f} MB   ", end="", flush=True)
        addons.get(k, tell); print(); say(f"{addons.ADDONS[k]['title']}: ready")
    if "cable" in names and not cable(): say("To finish the Virtual Cable: open addons\\cable\\setup, right-click VBCABLE_Setup_x64.exe, choose Run as administrator, then restart Windows")
def shortcut(say=print):
    q = lambda s: str(s).replace("'", "''"); c = f"$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Voice Studio.lnk')); $s.TargetPath='{q(H/'Voice Studio.bat')}'; $s.WorkingDirectory='{q(H)}'; $s.WindowStyle=7; $s.IconLocation='{q(H/'studio/icon.ico')}'; $s.Save()"
    if subprocess.run(["powershell", "-NoProfile", "-c", c], creationflags=WIN).returncode: raise RuntimeError("Windows did not make the shortcut")
    say("There is now a Voice Studio shortcut on the desktop")
def health():
    "Everything the studio needs, for the screen and for the look-only run."
    import addons; g = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, creationflags=WIN).stdout.strip().split("\n")[0].split(", ") if shutil.which("nvidia-smi") else [""]; f = ffmpeg(); n = need(); c = cable(); L = []
    add = lambda name, ok, text, fix="": L.append(dict(name=name, ok=ok, text=text, fix="" if ok else fix))
    add("Graphics card", len(g) > 1 and int(g[1]) > 7000, f"{g[0]}, {int(g[1])/1024:.0f} GB" if len(g) > 1 else "No NVIDIA card found", "An NVIDIA card with 8 GB is needed")
    add("ffmpeg", f == "ok", {"ok": "Ready", "old": "This version lacks a needed part", "": "Not found"}[f], "winget install Gyan.FFmpeg")
    add("Voice engine", not n, "Ready" if not n else f"{len(n)} packages differ from the tested versions", "python update.py base")
    for k, (_, t) in MODELS.items(): add(t+" model", model_ok(k), "Ready" if model_ok(k) else "Not downloaded", "python update.py base")
    add("Virtual cable", c, "Installed in Windows" if c else "Downloaded, not installed yet" if addons.ready("cable") else "Optional, not installed", "")
    free = shutil.disk_usage(H).free/1e9; add("Free disk space", free > 10, f"{free:.0f} GB", "Free some space before big downloads"); return L
def look():
    import addons; print(f"Voice Studio {here()}\n")
    for l in health(): print(f"  {'ok ' if l['ok'] else '-- '} {l['name']:20} {l['text']}" + (f"   ({l['fix']})" if l["fix"] else ""))
    print()
    for k, x in addons.ADDONS.items(): print(f"  {'ok ' if addons.fresh(k) else '-- '} {x['title']:20} {'Ready' if addons.fresh(k) else 'An update is available' if addons.ready(k) else f'Not downloaded, {addons.size(k)/1e6:,.0f} MB'}")
    try: n = newest(); print("\n  " + (f"Version {n['version']} is available:\n    - " + "\n    - ".join(n["notes"]) if n["newer"] else "The studio is up to date"))
    except Exception as e: print("\n  Could not check GitHub for a newer version")
def main(a):
    import addons; ask = "--ask" in a; a = [x for x in a if x != "--ask"]
    if ask:
        look(); print("\n  1  Install or update everything, with all add-ons\n  2  Update the studio only\n  3  Install the voice engine only\n  4  Get or update the add-ons only\n  5  Put a shortcut on the desktop\n  Enter  Close"); a = {"1": ["all"], "2": ["studio"], "3": ["base"], "4": ["addons"], "5": ["shortcut"]}.get(input("\nType a number: ").strip(), [])
        if not a: return
    if not a: print(__doc__, "\n"); return look()
    if any(x not in {"all", "studio", "base", "addons", "shortcut", *addons.ADDONS} for x in a): sys.exit(__doc__)
    if "all" in a or "studio" in a:
        try: changed = update_studio()
        except OSError as e: print(f"The studio was not updated: {e}"); changed = False
        if changed and ("all" in a or len(a) > 1): sys.exit(subprocess.run([sys.executable, str(H/"update.py"), *(["base", "addons"] if "all" in a else [x for x in a if x != "studio"])]).returncode)   # go on with the new script
    if "all" in a or "base" in a: base()
    names = list(addons.ADDONS) if {"all", "addons"} & set(a) else [k for k in addons.ADDONS if k in a]
    if names: extras(names)
    if "shortcut" in a: shortcut()
if __name__ == "__main__":
    sys.path.insert(0, str(H))
    try: main(sys.argv[1:])
    except (RuntimeError, ValueError, OSError) as e: sys.exit(f"\n{e}")
    except KeyboardInterrupt: sys.exit("\nStopped. Run it again to continue.")
