"""clean_score.score(x, sr): how clean a voice is. hnr = tone over noise in voiced sound (dB, higher is cleaner); gap = level between words against speech (dB, lower is cleaner); air = 5-10 kHz against 100-1000 Hz"""
import numpy as np, sys
from scipy.signal import resample_poly
def score(x, sr):
    x = np.asarray(x, 'f8').squeeze(); y = resample_poly(x, 16000, sr); n = 640; h = 160; F = np.lib.stride_tricks.sliding_window_view(y, n)[::h]; e = 10*np.log10((F**2).mean(1)+1e-12); top = np.percentile(e, 90)
    V = F[e > top-12] - F[e > top-12].mean(1, keepdims=True); w = np.hanning(n); S = np.fft.irfft(np.abs(np.fft.rfft(V*w, 2*n, axis=1))**2, axis=1); W = np.fft.irfft(np.abs(np.fft.rfft(w, 2*n))**2); a = S[:, 40:267]/S[:, :1]*(W[0]/W[40:267]); r = np.clip(a.max(1), 1e-3, .9999); r = r[r > .6]; hnr = float(np.median(10*np.log10(r/(1-r))))
    k = 1024; G = np.lib.stride_tricks.sliding_window_view(x, k)[::k//2]*np.hanning(k); P = (np.abs(np.fft.rfft(G, axis=1))**2); f = np.fft.rfftfreq(k, 1/sr); ee = 10*np.log10(P.sum(1)+1e-12); T = np.percentile(ee, 90); q = P[ee > T-15].mean(0); b = lambda a, c: 10*np.log10(q[(f >= a)&(f < c)].mean()+1e-15)
    lo = ee[(ee < T-20)&(ee > -90)]; return dict(hnr=round(hnr, 1), gap=round(float(np.median(lo)-T), 1) if len(lo) else None, air=round(b(5000, 10000)-b(100, 1000), 1), voiced=round(len(r)/len(V), 2))
if __name__ == '__main__':
    import soundfile as sf
    for p in sys.argv[1:]: x, sr = sf.read(p, dtype='float32'); x = x if x.ndim == 1 else x.mean(1); print(f'{p[-40:]:40s}', sr, score(x, sr))
