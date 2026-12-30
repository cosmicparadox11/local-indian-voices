// Live voice shifter (pitch-synchronous overlap-add). Pitch and voice size move separately, with about 45 ms of delay.
export class Shifter {
  constructor(sr) {
    this.sr = sr; this.N = 1 << 15; this.x = new Float32Array(this.N); this.y = new Float32Array(this.N); this.w = new Float32Array(this.N);
    this.i = 0; this.s = 0; this.mark = 0; this.T = sr * .005; this.voiced = false; this.pitch = 1; this.size = 1; this.next = 0;
    this.max = Math.round(sr / 70); this.delay = Math.round(this.max * 2.1); this.D = Math.max(1, Math.round(sr / 12000)); this.f0 = 0;
  }
  at(k) { return this.x[k & (this.N - 1)]; }
  find() { // autocorrelation on a thinned copy of the last 45 ms
    const D = this.D, sr = this.sr / D, n = Math.round(sr * .03), hi = Math.round(sr / 70), lo = Math.round(sr / 420), a = new Float32Array(n + hi), st = this.i - (n + hi) * D;
    let e = 0; for (let k = 0; k < a.length; k++) { let v = 0; for (let d = 0; d < D; d++) v += this.at(st + k * D + d); a[k] = v / D; e += a[k] * a[k]; }
    if (st < 0 || e / a.length < 1e-6) { this.voiced = false; this.f0 = 0; return; }
    const r = new Float32Array(hi + 2); let best = 0;
    for (let l = lo; l <= hi; l++) { let c = 0, p = 0, q = 0; for (let k = 0; k < n; k++) { const u = a[k], v = a[k + l]; c += u * v; p += u * u; q += v * v; } r[l] = c / Math.sqrt(p * q + 1e-12); if (r[l] > best) best = r[l]; }
    if (best < .6) { this.voiced = false; this.f0 = 0; return; }
    let l = lo; while (l < hi && !(r[l] > best * .9 && r[l] >= r[l + 1] && r[l] >= r[l - 1])) l++;
    const p = r[l - 1], q = r[l + 1], sh = l > lo && l < hi ? .5 * (p - q) / (p - 2 * r[l] + q - 1e-9) : 0, T = (l + sh) * D;
    this.T = this.voiced && Math.abs(T / this.T - 1) < .25 ? this.T * .5 + T * .5 : T; this.voiced = true; this.f0 = this.sr / this.T;
  }
  grain() {
    const v = this.voiced, T = v ? this.T : this.sr * .005, step = v ? T / this.pitch : T, c = this.s; let m;
    if (v) { // stay on the rhythm of the voice: whole periods from the last mark, then the strongest point nearby
      m = this.mark + Math.round((c - this.mark) / T) * T; const r = Math.round(T * .2); let b = -1, bm = Math.round(m); for (let k = -r; k <= r; k++) { const a = this.at(Math.round(m) + k) * (1 - Math.abs(k) / r * .3); if (a > b) { b = a; bm = Math.round(m) + k; } } m = bm;
    } else m = Math.round(c);
    this.mark = m; const f = v ? this.size : 1, L = Math.min(Math.round(Math.max(T, step)), this.max), o = Math.round(c);
    for (let k = -L; k <= L; k++) { const g = .5 + .5 * Math.cos(Math.PI * k / L), p = m + k * f, j = Math.floor(p), t = p - j, q = (o + k) & (this.N - 1); this.y[q] += g * (this.at(j) * (1 - t) + this.at(j + 1) * t); this.w[q] += g; }
    this.s += step;
  }
  run(inp, out) {
    const n = inp.length, M = this.N - 1; for (let k = 0; k < n; k++) this.x[(this.i + k) & M] = inp[k]; this.i += n;
    if (this.i >= this.next) { this.find(); this.next = this.i + this.sr * .008; }
    const end = this.i - this.delay; if (this.s < end - this.max * 4) this.s = Math.max(0, end - this.max);
    while (this.s - this.max < end) { if (this.s + this.max * Math.max(1, this.size) + 2 > this.i) break; this.grain(); }
    for (let k = 0; k < n; k++) { const p = end - n + k - this.max; if (p < 0) { out[k] = 0; continue; } const q = p & M; out[k] = this.y[q] / Math.max(this.w[q], .35); this.y[q] = 0; this.w[q] = 0; }
  }
  get latency() { return (this.delay + this.max) / this.sr; }
}
