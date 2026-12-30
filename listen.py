"""Checks on a recording: which words are heard, how much of the script that is, and the pitch."""
import difflib, re, shutil, subprocess, tempfile
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
NUM = set("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion and a".split())
def hear(files):
    """{name: wav} -> {name: text}, with the offline recogniser built into Windows"""
    d = Path(tempfile.mkdtemp())
    try:
        for k, f in files.items(): subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-ac", "1", "-ar", "16000", str(d/f"{k}.wav")], check=True)
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(H/"hear.ps1"), str(d)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    finally: shutil.rmtree(d, ignore_errors=True)
    return dict(l.split("\t", 1) for l in r.splitlines() if "\t" in l)
def share(text, heard):
    A, B = [[w for w in re.findall(r"[a-z']+", x.lower()) if w not in NUM] for x in (text, heard)]
    return 1. if not A else sum(x.size for x in difflib.SequenceMatcher(None, A, B, False).get_matching_blocks())/len(A)
def unwritten(text, heard):
    """The words heard before and after the written text. A voice whose text leaves out words of its recording reads nonsense, so these are worth asking about."""
    W = lambda x: re.findall(r"[a-z0-9']+", x.lower()); A, B = W(text), W(heard); m = [x for x in difflib.SequenceMatcher(None, A, B, False).get_matching_blocks() if x.size]
    if not m: return " ".join(B), ""
    a, z = m[0], m[-1]; return " ".join(B[:max(0, a.b-a.a)]), " ".join(B[z.b+z.size+len(A)-z.a-z.size:])
def pitch(x, sr):
    """[middle, low, high] in Hz"""
    n = int(sr*.05); x = np.asarray(x, "f8")
    if len(x) < n*2: return [0, 0, 0]
    F = np.lib.stride_tricks.sliding_window_view(x, n)[::int(sr*.01)]; e = (F**2).mean(1); F = F[e > e.max()*.05]; c = np.fft.irfft(np.abs(np.fft.rfft(F*np.hanning(n), 2*n, axis=1))**2, axis=1); lo, hi = int(sr/400), int(sr/65); p = sr/(lo+c[:, lo:hi].argmax(1)); return [int(round(v)) for v in np.percentile(p, [50, 10, 90])]
def trim(x, sr):
    """tidies the ends, and shortens any pause over 0.9 s to 0.7 s"""
    n = sr//100; e = np.sqrt((x[:len(x)//n*n].reshape(-1, n)**2).mean(1)); on = np.flatnonzero(e > max(e.max()*.02, 1e-4)); out = []
    if not len(on): return x
    p = max(on[0]-5, 0)
    for u, v in zip(on, on[1:]):
        if v-u > 90: out += [x[p*n:(u+35)*n]]; p = v-35
    return np.concatenate(out + [x[p*n:(on[-1]+12)*n]])
