"""python tools/make_images.py   measures the samples and draws docs/images/*.svg and spectrograms, and writes docs/measurements.json. Needs numpy, scipy, soundfile and ffmpeg."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); from clean_score import score
T = json.loads((R/"docs/design-takes.json").read_text("utf-8")); N = json.loads((R/"narrators/narrators.json").read_text("utf-8")); IMG = R/"docs/images"; SR = 24000
INK, SOFT, GRID, BLUE, ORANGE, GREY = "#191919", "#666666", "#e6e6e6", "#257de0", "#f47230", "#b9b9b9"
def load(f): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, "<f4")
def pitch(x, sr=SR):
    n = int(sr*.05); F = np.lib.stride_tricks.sliding_window_view(np.asarray(x, "f8"), n)[::int(sr*.01)]; e = (F**2).mean(1); F = F[e > e.max()*.05]; c = np.fft.irfft(np.abs(np.fft.rfft(F*np.hanning(n), 2*n, axis=1))**2, axis=1); lo, hi = int(sr/400), int(sr/65); p = sr/(lo+c[:, lo:hi].argmax(1)); return [int(round(v)) for v in np.percentile(p, [50, 10, 90])]
M = {}
for v in [k for k in N if k != "default"]:
    x = load(R/f"samples/{v}.mp3"); s = score(x, SR); m, lo, hi = pitch(x); M[v] = dict(clearness=s["hnr"], pause_level=s["gap"], pitch=m, pitch_range=[lo, hi], seconds=round(len(x)/SR, 1))
(R/"docs/measurements.json").write_text(json.dumps(M, indent=1)+"\n", "utf-8")
t = lambda x, y, s, size=13, fill=INK, a="start", w=400: f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{a}" font-weight="{w}">{s}</text>'
def save(name, w, h, body, label): (IMG/name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}" font-family="Segoe UI, Helvetica, Arial, sans-serif"><rect width="{w}" height="{h}" fill="#ffffff"/>{"".join(body)}</svg>\n', "utf-8")
# 1. every design take and the one that was kept
male = [v for v in T if v.endswith("-male")]; fem = [v for v in T if v.endswith("female")]; X = lambda d: 150+(d-7)/(21-7)*690; b = [t(24, 32, "Every version made for each voice, and the one that was kept", 18, w=600), t(24, 54, "Clearness in dB: voice against noise. Further right is cleaner.", 13, SOFT)]
b += [f'<circle cx="30" cy="77" r="5" fill="{BLUE}"/>', t(42, 81.5, "kept"), f'<circle cx="96" cy="77" r="4.5" fill="{GREY}"/>', t(108, 81.5, "right voice, less clean"), f'<circle cx="264" cy="77" r="4" fill="#fff" stroke="{GREY}" stroke-width="1.5"/>', t(276, 81.5, "wrong pitch, or unclear words"), f'<line x1="476" x2="476" y1="69" y2="85" stroke="{INK}" stroke-dasharray="3 3"/>', t(484, 81.5, "target for stopping early")]; y = 116
for title, vs, goal in (("Male", male, 13.0), ("Female", fem, 17.0)):
    top = y; b.append(t(24, y+4, title, 13, SOFT, w=600)); b.append(t(862, y+4, "kept", 12, SOFT, "end")); y += 26
    for g in range(8, 21, 2): b.append(f'<line x1="{X(g):.1f}" x2="{X(g):.1f}" y1="{top+8}" y2="{top+26+len(vs)*34-10}" stroke="{GRID}"/>')
    b.append(f'<line x1="{X(goal):.1f}" x2="{X(goal):.1f}" y1="{top+8}" y2="{top+26+len(vs)*34-10}" stroke="{INK}" stroke-dasharray="3 3"/>')
    for v in vs:
        b.append(t(138, y+4.5, v, 13, INK, "end")); keep = max((q for q in T[v] if q["usable"]), key=lambda q: q["clearness"])
        for q in sorted(T[v], key=lambda q: (q is keep, q["usable"])): b.append(f'<circle cx="{X(q["clearness"]):.1f}" cy="{y}" r="{7 if q is keep else 5}" ' + (f'fill="{BLUE}" stroke="#fff" stroke-width="2"/>' if q is keep else f'fill="{GREY}" stroke="#fff" stroke-width="1.5"/>' if q["usable"] else f'fill="#fff" stroke="{GREY}" stroke-width="1.5"/>'))
        b.append(t(862, y+4.5, f'{keep["clearness"]:.1f}', 13, INK, "end", 600)); y += 34
    y += 8
for g in range(8, 21, 4): b.append(t(X(g), y-2, f"{g} dB", 12, SOFT, "middle"))
save("design-takes.svg", 880, y+16, b, "Dot plot of the clearness of every design take for eight voices")
# 2. pitch
O = sorted(M, key=lambda v: M[v]["pitch"]); X = lambda p: 170+(p-60)/(340-60)*660; b = [t(24, 32, "How high or low each voice is", 18, w=600), t(24, 54, "Dot: middle pitch. Bar: the range that covers 80% of the speech.", 13, SOFT), f'<circle cx="30" cy="77" r="5" fill="{BLUE}"/>', t(42, 81.5, "male"), f'<circle cx="96" cy="77" r="5" fill="{ORANGE}"/>', t(108, 81.5, "female")]; y = 116
for g in range(100, 341, 50): b += [f'<line x1="{X(g):.1f}" x2="{X(g):.1f}" y1="98" y2="{y+len(O)*32-14}" stroke="{GRID}"/>', t(X(g), y+len(O)*32+4, f"{g} Hz", 12, SOFT, "middle")]
for v in O:
    c = ORANGE if v.endswith("female") else BLUE; m = M[v]; lo, hi = m["pitch_range"]; b += [t(158, y+4.5, v, 13, INK, "end", 600 if v in N["default"].values() else 400), f'<line x1="{X(lo):.1f}" x2="{X(hi):.1f}" y1="{y}" y2="{y}" stroke="{c}" stroke-opacity=".35" stroke-width="8" stroke-linecap="round"/>', f'<circle cx="{X(m["pitch"]):.1f}" cy="{y}" r="6.5" fill="{c}" stroke="#fff" stroke-width="2"/>', t(X(hi)+12, y+4.5, str(m["pitch"]), 12, SOFT)]; y += 32
save("pitch.svg", 880, y+22, b, "Pitch range of the ten voices")
# 3. how it works
b = [t(24, 34, "Make a voice (once)", 17, w=600), t(24, 216, "Narrate a script (every time)", 17, w=600)]
def row(y, cells, c):
    w, g = 148, 24
    for i, (h, *ls) in enumerate(cells):
        x = 24+i*(w+g); b.append(f'<rect x="{x}" y="{y}" width="{w}" height="116" rx="8" fill="#fff" stroke="{c}" stroke-width="1.5"/>'); b.append(t(x+12, y+26, h, 14, w=600)); b.extend(t(x+12, y+50+k*18, l, 12, SOFT) for k, l in enumerate(ls))
        if i < len(cells)-1: b.append(f'<path d="M{x+w+4} {y+58}h14m-5 -5l5 5l-5 5" fill="none" stroke="{INK}" stroke-width="1.5"/>')
row(52, [("Description", "Age, tone, accent", "and mood of an", "invented person"), ("4 to 10 versions", "Qwen3-TTS", "VoiceDesign, one", "seed for each"), ("Three checks", "Right pitch", "Clear words", "Clean sound"), ("Test reading", "Three film lines,", "read three times", "each"), ("Saved voice", "A 13 to 19 s clip", "and its text, used", "for all scripts")], BLUE)
row(234, [("Your script", "Plain text, one", "or two voices"), ("Words", "₹60 crore, 1989,", "F404 and names", "spelled as spoken"), ("2 or 3 takes", "Qwen3-TTS Base", "reads every line", "in the saved voice"), ("Best take", "Scored for clean", "sound, words", "and speed"), ("Finished audio", "Even loudness,", "real pauses,", "WAV, MP3, SRT")], ORANGE)
save("how-it-works.svg", 884, 374, b, "The two parts of the pipeline: making a voice once, then narrating scripts with it")
for v in N["default"].values(): subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(R/f"samples/{v}.mp3"), "-lavfi", "showspectrumpic=s=1200x300:legend=0:scale=log:fscale=lin:stop=10000:color=viridis:drange=90", str(IMG/f"spectrogram-{v}.png")], check=True)
for v in M: print(v, M[v])
