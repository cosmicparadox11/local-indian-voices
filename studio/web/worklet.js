import { Shifter } from "./shifter.js";
// noise gate, then the shifter, then an optional robot tone
registerProcessor("voice", class extends AudioWorkletProcessor {
  constructor() { super(); this.s = new Shifter(sampleRate); this.g = 1; this.e = 0; this.hold = 0; this.p = { gate: -100, robot: 0, on: true }; this.ph = 0; this.c = 0; this.o = new Float32Array(128); this.port.onmessage = e => { const { pitch, size, ...r } = e.data; if (pitch != null) this.s.pitch = pitch; if (size != null) this.s.size = size; Object.assign(this.p, r); }; this.port.postMessage({ latency: this.s.latency }); }
  process(I, O) {
    const x = I[0][0], y = O[0][0]; if (!x) { y.fill(0); return true; }
    const th = Math.pow(10, this.p.gate / 20), z = this.o; if (z.length !== x.length) this.o = new Float32Array(x.length);
    for (let k = 0; k < x.length; k++) { const a = Math.abs(x[k]); this.e = a > this.e ? a : this.e * .9995; if (this.e > th) this.hold = sampleRate * .12; else if (this.hold > 0) this.hold--; const t = this.hold > 0 ? 1 : .02; this.g += (t - this.g) * (t > this.g ? .01 : .0006); this.o[k] = x[k] * this.g; }
    if (this.p.on) this.s.run(this.o, y); else y.set(this.o);
    if (this.p.robot) { const w = 2 * Math.PI * 70 / sampleRate; for (let k = 0; k < y.length; k++) { this.ph += w; y[k] = y[k] * (1 - this.p.robot) + y[k] * Math.sin(this.ph) * 1.6 * this.p.robot; } if (this.ph > 1e4) this.ph %= 2 * Math.PI; }
    if (++this.c % 24 === 0) this.port.postMessage({ f0: this.s.f0, open: this.hold > 0 });
    return true;
  }
});
// a low-pass filter for changing the sample rate: k is 3 between 48 and 16 kHz, 2 between 48 and 24 kHz
const lowpass = k => { const n = 24 * k + 1, h = new Float32Array(n); let s = 0; for (let i = 0; i < n; i++) { const t = i - (n - 1) / 2, x = Math.PI * t * .92 / k; h[i] = (t ? Math.sin(x) / x : 1) * (.5 - .5 * Math.cos(2 * Math.PI * (i + .5) / n)); s += h[i]; } return h.map(v => v / s); };
// microphone to the studio: 48 kHz to 16 kHz, in pieces of 80 ms
registerProcessor("feed", class extends AudioWorkletProcessor {
  constructor() { super(); this.h = lowpass(3); this.z = new Float32Array(this.h.length); this.p = 0; this.c = 0; this.b = new Float32Array(1280); this.n = 0; }
  process(I) { const x = I[0][0], { h, z } = this, N = h.length; if (x) for (const v of x) { z[this.p] = v; this.p = (this.p + 1) % N; if (++this.c === 3) { this.c = 0; let s = 0, q = this.p; for (let i = 0; i < N; i++) { s += h[i] * z[q]; if (++q === N) q = 0; } this.b[this.n++] = s; if (this.n === 1280) { this.port.postMessage(this.b.slice()); this.n = 0; } } } return true; }
});
// the studio's answer to the speaker: a small store evens out the pieces, and is shortened when it grows
registerProcessor("play", class extends AudioWorkletProcessor {
  constructor(o) { super(); const { rate, wait } = o.processorOptions; this.k = Math.round(sampleRate / rate); this.h = lowpass(this.k); this.L = Math.ceil(this.h.length / this.k); this.z = new Float32Array(this.L); this.w = wait * rate; this.q = []; this.at = 0; this.have = 0; this.go = false; this.f = 0; this.r = rate; this.c = 0; this.late = 0; this.port.onmessage = e => { this.q.push(e.data); this.have += e.data.length; }; }
  next() { while (this.q.length && this.at >= this.q[0].length) { this.q.shift(); this.at = 0; } if (!this.q.length) return null; this.have--; return this.q[0][this.at++]; }
  process(I, O) {
    const y = O[0][0], { k, h, z, L } = this; if (!this.go && this.have >= this.w) this.go = true;
    if (this.have > this.w + this.r * .7) while (this.have > this.w + this.r * .25) this.next();
    for (let i = 0; i < y.length; i++) { if (this.f === 0) { let v = this.go ? this.next() : 0; if (v === null) { this.go = false; this.late++; v = 0; } z.copyWithin(1, 0); z[0] = v; } let s = 0; for (let j = 0; j < L; j++) { const t = j * k + this.f; if (t < h.length) s += h[t] * z[j]; } y[i] = s * k; this.f = (this.f + 1) % k; }
    if (++this.c % 60 === 0) this.port.postMessage({ held: this.have / this.r, late: this.late }); return true;
  }
});
// hands the sound to the page, for recording
registerProcessor("tap", class extends AudioWorkletProcessor {
  constructor() { super(); this.b = new Float32Array(4096); this.n = 0; this.on = false; this.port.onmessage = e => { if (this.on && !e.data) { this.port.postMessage(this.b.slice(0, this.n)); this.port.postMessage("end"); } this.on = e.data; this.n = 0; }; }
  process(I) { const x = I[0][0]; if (x && this.on) { this.b.set(x, this.n); this.n += x.length; if (this.n + 128 > this.b.length) { this.port.postMessage(this.b.slice(0, this.n)); this.n = 0; } } return true; }
});
