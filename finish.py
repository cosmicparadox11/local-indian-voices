"""Joins recorded lines into one finished narration: same loudness for every voice, soft edges, real pauses, tone, speed, and subtitles that follow the pauses."""
import re, subprocess
from pathlib import Path
import numpy as np, soundfile as sf
from script_text import spoken, syl
def level(x, sr): n = sr//50; e = (x[:len(x)//n*n].reshape(-1, n)**2).mean(1); return float(np.sqrt(e[e > e.max()*.02].mean()))
def pauses(x, sr):
    n = sr//100; r = 10*np.log10((x[:len(x)//n*n].reshape(-1, n)**2).mean(1)+1e-12); on = np.flatnonzero(r > np.percentile(r, 90)-30); return on[0]/100, on[-1]/100+.01, [(u/100+.01, w/100) for u, w in zip(on, on[1:]) if w-u >= 10]
def split(parts, says, a, b, P):   # put each split on the pause that fits the length of the words best
    if len(parts) == 1: return [(a, b)]
    c = np.cumsum([syl(s) for s in says])/sum(syl(s) for s in says); talk = (b-a) - sum(w-u for u, w in P); best = {-1: (0, [])}
    for k in range(len(parts)-1):
        want = c[k]*talk; new = {}
        for j, (u, w) in enumerate(P):
            t = u - a - sum(q-p for p, q in P[:j]); o = [x for i, x in best.items() if i < j]
            if o: y = min(o, key=lambda z: z[0]); new[j] = (y[0] + abs(t-want) - .9*min(w-u, .7), y[1]+[(u, w)])
        best = new
    if not best: e = a + (b-a)*np.r_[0, c]; return list(zip(e, e[1:]))
    g = min(best.values(), key=lambda z: z[0])[1]; return list(zip([a]+[w for _, w in g], [u for u, _ in g]+[b]))
def bits(s):   # a long sentence becomes captions of up to 11 words, cut at commas where possible
    w = s.split(); out = []
    while len(w) > 11:
        c = [i for i in range(3, 11) if w[i-1][-1] in ",;:" and len(w)-i > 2]; i = c[-1] if c else min(10, -(-len(w)//(-(-len(w)//11)))); out.append(" ".join(w[:i])); w = w[i:]
    return out + [" ".join(w)]
def meter(p, f="anull"):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", f+",ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr; n = lambda r: [float(x) if "inf" not in x else -99. for x in re.findall(r, e)][-1]
    return n(r"I:\s+(-?[\d.]+|-inf) LUFS"), n(r"Peak:\s+(-?[\d.]+|-inf) dBFS")
st = lambda v, c=",": (lambda ms: f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d}{c}{ms%1000:03d}")(int(round(v*1000)))
def master(src, out, chain, loud=-16., rate=48000):
    """applies an ffmpeg filter chain, brings the result to the wanted loudness and keeps peaks below -1 dB. Returns (LUFS, peak dB)."""
    gain = loud - meter(src, chain)[0]
    if gain > 60: raise ValueError("The recording is silent.")
    for _ in range(4):   # later rounds make up for what the limiter took away
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", f"{chain},volume={gain:.2f}dB,aresample=96000,alimiter=limit=0.82:attack=2:release=60:level=false,aresample={rate}", "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True); m = meter(out)
        if abs(m[0]-loud) < .2: break
        gain += loud - m[0]
    return m
def finish(L, out, loud=-16., pace=1., pause=1., tone=""):
    """L = [{f: wav file, s: sentences, new: starts a paragraph}] -> out.wav, .mp3, .srt and .vtt. pause stretches the gaps between lines; tone is an extra ffmpeg filter chain."""
    out = Path(out); Y = []; C = []; sr = None
    for i, l in enumerate(L):
        x, sr = sf.read(l["f"], dtype="float32"); x = x*(.08/level(x, sr)); f = int(.008*sr); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        gap = .25 if i == 0 else (.85 if l["new"] else .5)*pause; Y += [np.zeros(int(gap*sr), "float32"), x]; t = sum(map(len, Y))/sr - len(x)/sr; a, b, P = pauses(x, sr); l["at"] = [t/pace, (t+len(x)/sr)/pace]
        for s, (u, w) in zip(l["s"], split(l["s"], [spoken(s) for s in l["s"]], a, b, P)):
            q = bits(s); c = np.r_[0, np.cumsum([syl(spoken(z)) for z in q])]/sum(syl(spoken(z)) for z in q); e = u + (w-u)*c
            for k in range(1, len(e)-1):   # move a cut to a real pause close by
                n = [p for p in P if abs((p[0]+p[1])/2-e[k]) < .45]; e[k] = (max(n, key=lambda p: p[1]-p[0])[1]) if n else e[k]
            C += [[z, t+e[k], t+e[k+1]] for k, z in enumerate(q)]
    y = np.concatenate(Y + [np.zeros(int(.4*sr), "float32")]); raw = out.with_name(out.stem + ".joined.wav"); sf.write(raw, y, sr)
    m = master(raw, out, "highpass=f=65" + (f",rubberband=tempo={pace}:pitchq=quality:transients=smooth" if pace != 1 else "") + ("," + tone if tone else ""), loud); raw.unlink()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out), "-b:a", "256k", str(out.with_suffix(".mp3"))], check=True)
    for c in C: c[1] /= pace; c[2] = c[2]/pace + .3
    for a, b in zip(C, C[1:]): a[2] = min(a[2], b[1]-.07)
    out.with_suffix(".srt").write_text("\n".join(f"{i+1}\n{st(max(0, a-.05))} --> {st(b)}\n{z}\n" for i, (z, a, b) in enumerate(C)), "utf-8"); out.with_suffix(".vtt").write_text("WEBVTT\n\n" + "\n".join(f"{st(max(0, a-.05), '.')} --> {st(b, '.')}\n{z}\n" for z, a, b in C), "utf-8")
    return dict(seconds=len(y)/sr/pace, lufs=m[0], peak=m[1], captions=[[z, round(float(a), 2), round(float(b), 2)] for z, a, b in C])
def with_music(voice, music, out, loud=-16., under=16., dip=9.):
    """puts music under a finished narration: it loops to the full length, stays `under` dB below the voice, dips up to `dip` dB more while someone speaks, and fades in and out"""
    out = Path(out); n = sf.info(str(voice)).duration; m = meter(music)[0]
    if m < -60: raise ValueError("That music file is silent.")
    end = n+2.5; g = loud-under-m; mix = out.with_name(out.stem+".mix.wav")
    f = f"[0:a]aresample=48000,apad=pad_dur=2.5,aformat=channel_layouts=stereo,asplit=2[v][k];[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={g:.2f}dB,atrim=0:{end:.3f},afade=t=in:d=1.2,afade=t=out:st={end-2.5:.3f}:d=2.5[m];[m][k]sidechaincompress=threshold={max(.001, 10**((loud-4-dip)/20)):.4f}:ratio=20:attack=60:release=700:knee=2[d];" if dip > 0 else f"[0:a]aresample=48000,apad=pad_dur=2.5,aformat=channel_layouts=stereo[v];[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={g:.2f}dB,atrim=0:{end:.3f},afade=t=in:d=1.2,afade=t=out:st={end-2.5:.3f}:d=2.5[d];"
    up = 0.
    for _ in range(3):   # the music changes the loudness a little, so the whole mix is set again
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(voice), "-stream_loop", "-1", "-i", str(music), "-filter_complex", f+f"[v][d]amix=inputs=2:duration=first:normalize=0,volume={up:.2f}dB,aresample=96000,alimiter=limit=0.82:attack=2:release=60:level=false,aresample=48000[o]", "-map", "[o]", "-t", f"{end:.3f}", "-c:a", "pcm_s16le", str(mix)], check=True, stdin=subprocess.DEVNULL); a = meter(mix)
        if abs(a[0]-loud) < .2: break
        up += loud-a[0]
    mix.replace(out)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out), "-b:a", "256k", str(out.with_suffix(".mp3"))], check=True, stdin=subprocess.DEVNULL); return dict(seconds=end, lufs=a[0], peak=a[1])
