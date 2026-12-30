"""python clean_voice.py <recording> [--hiss=60 --echo=0 --hum=1 --sss=30 --warmth=0 --clarity=0 --air=0 --even=40 --pitch=0 --size=0 --speed=1 --effect=none --pauses=0 --loud=-16]
Cleans a recording and changes the voice. Every dial is optional. The original is never changed; the result is saved beside it as <name>-clean.wav.
hiss, echo, sss (sharp "s" sounds), even (loud and quiet parts closer): 0 to 100.  warmth, clarity, air: -10 to 10.  pitch, size: semitones, below 0 is deeper or bigger."""
import subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.ndimage import minimum_filter1d, uniform_filter
from scipy.signal import istft, stft
EFFECTS = {"none": "", "radio": "highpass=f=420,lowpass=f=3200,acompressor=threshold=-24dB:ratio=6,asoftclip=type=tanh:threshold=0.6", "robot": "afftfilt=real='hypot(re,im)':imag='0':win_size=512:overlap=0.75", "hall": "aecho=0.85:0.8:37|61|89|131:0.28|0.22|0.17|0.12", "cave": "aecho=0.8:0.85:120|260|430:0.4|0.28|0.18", "double": "chorus=0.7:0.85:28|41:0.4|0.32:0.25|0.4:1.6|2.1", "whisper": "afftfilt=real='hypot(re,im)*cos((random(0)*2-1)*2*3.14)':imag='hypot(re,im)*sin((random(1)*2-1)*2*3.14)':win_size=512:overlap=0.75"}
DEFAULT = dict(hiss=60, echo=0, hum=1, sss=30, warmth=0, clarity=0, air=0, even=40, pitch=0, size=0, speed=1, effect="none", pauses=0, loud=-16)
def load(f, sr=48000): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout, "<f4").copy()
def find_hum(x, sr):
    """the tones of mains hum (50 or 60 Hz and its multiples) that are clearly there, or an empty list. Hum never stops, so it is looked for in the quietest half seconds."""
    n = sr//2; F = np.lib.stride_tricks.sliding_window_view(x, n)[::sr//10] if len(x) >= n else x[:0].reshape(0, n)
    if len(F) < 4: return []
    e = (F**2).mean(1); F = F[e > 1e-9]; e = e[e > 1e-9]
    if len(F) < 4: return []
    P = np.median(np.abs(np.fft.rfft(F[np.argsort(e)[:max(4, len(F)//8)]]*np.hanning(n), axis=1))**2, 0); best = []
    for f in (50, 60):
        h = [k*f for k in range(1, 11) if P[k*f//2-1:k*f//2+2].max()/np.median(np.r_[P[k*f//2-8:k*f//2-3], P[k*f//2+4:k*f//2+9]]) > 12]
        if sum(v <= 4*f for v in h) >= 2 and len(h) > len(best): best = h
    return best
def denoise(x, sr, hiss=60, echo=0):
    """steady noise: learned from the quietest moments in each band, then removed with a smoothed Wiener filter. echo: the tail of earlier sound is subtracted."""
    if hiss <= 0 and echo <= 0: return x
    n = 2048; f, _, Z = stft(x, sr, nperseg=n, noverlap=n*3//4); P = np.abs(Z)**2 + 1e-14; G = np.ones_like(P)
    if hiss > 0:
        S = uniform_filter(P, (3, 9)); e = 10*np.log10(P.sum(0)); live = e > e.max()-90; Q = S[:, live] if live.sum() > 20 else S; quiet = np.percentile(Q, 8, axis=1)*1.35   # digital silence says nothing about the room
        w = max(20, int(3*sr/(n//4))); roll = minimum_filter1d(S, w, axis=1)*1.6; N = np.clip(roll, quiet[:, None]*.7, quiet[:, None]*4)   # follows a noise that slowly changes
        over = 1+hiss/100*2.2; floor = 10**(-(6+hiss*.3)/20); g = np.ones(P.shape[0]); prev = np.zeros(P.shape[0])
        for t in range(P.shape[1]):
            post = P[:, t]/(N[:, t]*over); pri = .94*prev + .06*np.maximum(post-1, 0); pri = np.maximum(pri, .0032); g = pri/(1+pri); prev = g**2*post; G[:, t] = np.maximum(g, floor)
        G = uniform_filter(G, (3, 1))
    if echo > 0:
        d = max(1, int(.05*sr/(n//4))); a = .32*echo/100; late = np.zeros_like(P); acc = np.zeros(P.shape[0]); k = np.exp(-6*n/4/sr/.35)
        for t in range(P.shape[1]):
            acc = k*acc + (1-k)*(P[:, t-d] if t >= d else 0); late[:, t] = acc
        G *= np.maximum(np.sqrt(np.maximum(1-a*8*late/P, 0)), 10**(-(4+echo*.12)/20))
    _, y = istft(Z*G, sr, nperseg=n, noverlap=n*3//4); return np.pad(y, (0, max(0, len(x)-len(y))))[:len(x)].astype("float32")
def tone(o):
    """the ffmpeg part: pitch, size, warmth, clarity, air, sharp sounds, evenness and effect"""
    o = {**DEFAULT, **o}; F = []; num = lambda k, lo, hi: float(min(hi, max(lo, float(o[k])))); p, s = num("pitch", -12, 12), num("size", -7, 7)
    if s: F.append(f"rubberband=pitch={2**(s/12):.5f}:formant=shifted:pitchq=quality"); p -= s   # move everything, then bring the melody back
    if p: F.append(f"rubberband=pitch={2**(p/12):.5f}:formant=preserved:pitchq=quality")
    w, c, a = num("warmth", -10, 10), num("clarity", -10, 10), num("air", -10, 10)
    if w: F.append(f"equalizer=f=170:t=q:w=0.9:g={w*.6:.2f}")
    if c: F += [f"equalizer=f=350:t=q:w=1.1:g={-c*.3:.2f}", f"equalizer=f=3600:t=q:w=0.9:g={c*.5:.2f}"]
    if a: F.append(f"treble=g={a*.6:.2f}:f=9000")
    if num("sss", 0, 100): F.append(f"deesser=i={num('sss', 0, 100)/100*.8:.2f}")
    e = num("even", 0, 100)
    if e: F.append(f"acompressor=threshold={-14-e*.14:.1f}dB:ratio={1+e*.04:.2f}:attack=8:release=160")
    if EFFECTS.get(o["effect"]): F.append(EFFECTS[o["effect"]])
    return ",".join(F)
def report(x, sr):
    from clean_score import score
    from listen import pitch
    p = float(np.abs(x).max()) if len(x) else 0.
    try: s = score(x, sr)
    except Exception: s = dict(hnr=None, gap=None)
    ok = lambda v: None if v is None or v != v else v
    return dict(seconds=round(len(x)/sr, 1), clearness=ok(s["hnr"]), pause_level=ok(s["gap"]), pitch=pitch(x, sr), peak=round(20*np.log10(p+1e-9), 1), clipped=bool((np.abs(x) > .985).sum() > 20), silent=p < .003)
def clean(src, out, o=None):
    from finish import master
    o = {**DEFAULT, **(o or {})}; sr = 48000; x = load(src, sr); before = report(x, sr)
    if before["silent"]: raise ValueError("Nothing was recorded. Check that the right microphone is chosen and not muted.")
    hum = find_hum(x, sr) if float(o["hum"]) else []; y = x*min(10**(-3/20)/max(np.abs(x).max(), 1e-6), 30)
    tmp = Path(out).with_suffix(".part.wav"); H = "highpass=f=70" + "".join(f",bandreject=f={f}:t=h:w=2.5" for f in hum); sf.write(tmp, y, sr, subtype="FLOAT")
    try:
        y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp), "-af", H, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout, "<f4").copy()
        y = denoise(y, sr, float(o["hiss"]), float(o["echo"]))
        if float(o["pauses"]):
            from listen import trim
            y = trim(y, sr)
        sf.write(tmp, y, sr, subtype="FLOAT"); v = float(o["speed"]); chain = ",".join(c for c in (tone(o), f"rubberband=tempo={v}:pitchq=quality:transients=smooth" if v != 1 else "") if c) or "anull"
        lufs, peak = master(tmp, out, chain, float(o["loud"]))
    finally: tmp.unlink(missing_ok=True)
    after = report(load(out, sr), sr); after.update(lufs=lufs, peak=peak); return dict(before=before, after=after, hum=0 if not hum else 60 if all(f % 60 == 0 for f in hum) else 50)
if __name__ == "__main__":
    a = [v for v in sys.argv[1:] if not v.startswith("--")]
    if not a: sys.exit(__doc__)
    o = dict(v[2:].split("=", 1) for v in sys.argv[1:] if v.startswith("--") and "=" in v); s = Path(a[0]); out = s.with_name(s.stem+"-clean.wav"); r = clean(s, out, o); print(out); print("before", r["before"]); print("after ", r["after"]); print("mains hum:", f"{r['hum']} Hz removed" if r["hum"] else "none found")
