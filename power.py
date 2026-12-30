"""The larger add-on models: Voice Cleaner (keep one voice), Voice Changer (speak in a saved voice) and Live Focus.
Used by the studio, and on its own:
  python power.py clean  in.wav out.wav [--everyone]          keep the main speaker, or everyone who is talking
  python power.py change in.wav out.wav --voice=young-male    the same words, timing and acting in a saved voice"""
import sys, types
from pathlib import Path
H = Path(__file__).resolve().parent
import numpy as np
import addons
def sound(p, sr):
    from clean_voice import load
    return load(p, sr)
def device():
    import torch; return "cuda" if torch.cuda.is_available() else "cpu"
class Cleaner:
    def __init__(s, dev=None):
        d = addons.use("cleaner"); from inworld.voice_isolation import VoiceIsolator; s.m = VoiceIsolator(str(d/"denoiser.safetensors"), device=dev or device())
    def run(s, x, everyone=False):
        "48 kHz mono in and out, same length."
        s.m.policy = "both" if everyone else "foreground"; y = s.m.isolate(np.asarray(x, "float32"), 48000); return np.asarray(y, "float32")[:len(x)]
class Changer:
    SR = 24000
    def __init__(s, dev=None):
        import torch; s.t = torch; s.dev = dev or device(); d = addons.use("changer"); L = d/"lib"
        # only the conversion half is needed, so the text-to-speech half and its packages are never loaded
        for n in ("chatterbox", "chatterbox.models"): m = types.ModuleType(n); m.__path__ = [str(L/n.replace(".", "/"))]; sys.modules.setdefault(n, m)
        for n, a in (("omegaconf", "DictConfig"), ("onnx", None)):
            try: __import__(n)
            except ImportError:
                m = types.ModuleType(n); sys.modules[n] = m
                if a: setattr(m, a, dict)
        from chatterbox.models.s3gen import S3Gen; from safetensors.torch import load_file
        s.m = S3Gen(); s.m.load_state_dict(load_file(d/"s3gen.safetensors"), strict=False); s.m.to(s.dev).eval(); s.ref = {}; s.mark = None
    def voice(s, clip):
        if clip not in s.ref:
            with s.t.inference_mode(): s.ref[clip] = s.m.embed_ref(sound(clip, s.SR)[:10*s.SR], s.SR)
        return s.ref[clip]
    def piece(s, x16, clip, steps=10):
        with s.t.inference_mode():
            tok, _ = s.m.tokenizer(s.t.from_numpy(np.ascontiguousarray(x16, "float32")).to(s.dev)[None]); y, _ = s.m.inference(tok, ref_dict=dict(s.voice(clip)), n_cfm_timesteps=steps); return y.squeeze(0).float().cpu().numpy()
    def run(s, x16, clip, steps=10, tell=lambda i, n: None):
        "16 kHz in, 24 kHz out. Long recordings are split in their quietest places, and every part stays at its own time."
        cut = [0]; n = len(x16); w = 1600; e = np.convolve(x16**2, np.ones(w)/w, "same")
        while n-cut[-1] > 20*16000: a = cut[-1]+12*16000; cut.append(a+int(np.argmin(e[a:cut[-1]+20*16000])))
        cut.append(n); out = np.zeros(int(n*1.5)+s.SR, "float32")
        for i, (a, b) in enumerate(zip(cut, cut[1:])):
            tell(i, len(cut)-1); y = s.piece(x16[a:b], clip, steps); p = int(a*1.5); k = min(len(y), int((b-a)*1.5), len(out)-p); f = min(240, k//2); y = y[:k].copy()
            if f: y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
            out[p:p+k] += y
        return s.watermark(out[:int(n*1.5)])
    def watermark(s, y):
        "Resemble's inaudible mark says that the sound was made by AI. It stays on, as its makers intended."
        if s.mark is None: import perth; s.mark = perth.PerthImplicitWatermarker()
        return np.asarray(s.mark.apply_watermark(y, sample_rate=s.SR), "float32")
class LiveChange:
    """Converts speech as it arrives: each new chunk is read together with the last seconds, and the new part is joined to the
    old where the two waves match best. ahead: sound after the played part, which the model needs to finish a syllable."""
    def __init__(s, c, clip, chunk=.4, past=1.6, ahead=.12, steps=5):
        s.c, s.clip, s.steps = c, clip, steps; s.n = int(chunk*16000)//640*640; s.past = int(past*16000)//640*640; s.ah = int(ahead*16000); s.x = np.zeros(s.past+s.n, "float32"); s.tail = None; s.quiet = 0; s.f = 480; c.voice(clip)
        for _ in range(2): c.piece(s.x+np.random.randn(len(s.x)).astype("float32")*1e-3, clip, steps)   # warm up, so the first words are not late
    def push(s, new):
        "exactly n samples at 16 kHz in, about 1.5 n samples at 24 kHz out"
        s.x = np.concatenate([s.x, new])[-(s.past+s.n):]; m = s.n*3//2; f = s.f; search = 240
        s.quiet = 0 if np.sqrt(np.mean(new**2)) > .003 else s.quiet+1
        if s.quiet*s.n > s.ah+s.n and s.tail is not None:   # silence stays silent, and costs nothing
            y = np.zeros(m, "float32"); y[:f] = s.tail*np.linspace(1, 0, f); s.tail = np.zeros(f, "float32"); return y
        y = s.c.piece(s.x, s.clip, s.steps); end = len(s.x)*3//2-s.ah*3//2; a = end-m-f; y = np.pad(y, (0, max(0, end+search-len(y))))
        if s.tail is not None and np.abs(s.tail).max() > 1e-4:   # slide by up to 10 ms to where the waves agree
            z = y[a-search:a+search+f]; c = np.correlate(z, s.tail, "valid"); e = np.sqrt(np.convolve(z**2, np.ones(f), "valid")+1e-6); a += int(np.argmax(c/e))-search
        o = y[a:a+m+f].copy()
        if s.tail is not None: r = np.linspace(0, 1, f, dtype="float32"); o[:f] = o[:f]*r+s.tail*(1-r)
        s.tail = o[m:].copy(); return o[:m]
class Focus:
    "Live Focus, on the processor. 16 kHz in and out, 24 ms behind. It learns the main voice in the first seconds of speech."
    def __init__(s):
        d = addons.use("focus"); import voxlock; s.v = voxlock.VoxLock(model_dir=d/"onnx/v2", threads=4)
    def live(s, sample=None): return s.v.stream(sample) if sample is not None else s.v.live()
if __name__ == "__main__":
    a = [v for v in sys.argv[1:] if not v.startswith("--")]; o = dict((v[2:].split("=", 1)+["1"])[:2] for v in sys.argv[1:] if v.startswith("--"))
    if len(a) != 3 or a[0] not in ("clean", "change"): sys.exit(__doc__)
    import soundfile as sf, gpu_wait
    if device() == "cuda": gpu_wait.wait(10)
    if a[0] == "clean": sf.write(a[2], Cleaner().run(sound(a[1], 48000), "everyone" in o), 48000)
    else:
        from narrate import V
        if o.get("voice") not in V: sys.exit("Choose a voice with --voice=: " + ", ".join(V))
        sf.write(a[2], Changer().run(sound(a[1], 16000), str(H/"narrators"/V[o["voice"]]["clip"])), 24000)
    print("saved", a[2])
