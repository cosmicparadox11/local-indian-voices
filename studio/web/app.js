import { $, h, api, store, toast, audio, A, later } from "./ui.js";
import script from "./script.js"; import record from "./record.js"; import live from "./live.js"; import voices from "./voices.js"; import extras from "./addons.js";
export const S = { state: null, on: new Set() }; // on: listeners for engine events
export async function refresh() { S.state = await api("state"); document.dispatchEvent(new Event("state")); return S.state; }
const PAGES = { Script: script, Record: record, Live: live, Voices: voices, "Add-ons": extras }, made = {}; let cur;
export function go(p, arg) { if (!PAGES[p]) p = "Script"; cur = p; store("page", p); [...$("#nav").children].forEach(b => b.setAttribute("aria-selected", b.textContent === p)); made[p] ||= PAGES[p](S); $("#main").replaceChildren(made[p]); made[p].show?.(arg); scrollTo(0, 0); }
$("#nav").append(...Object.keys(PAGES).map(p => h("button", { role: "tab", onclick: () => go(p) }, p)));
const theme = t => { document.documentElement.dataset.theme = t; $("#theme").textContent = t === "dark" ? "Light" : "Dark"; store("theme", t); }; theme(store("theme") || "dark"); $("#theme").onclick = () => { theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"); dispatchEvent(new Event("resize")); };
// ---- the strip at the bottom: what is happening right now
const spin = h("span", { className: "spin", hidden: true }), txt = h("span"), bar = h("i"), mem = h("span"), stop = h("button", { className: "small", hidden: true, onclick: () => api("stop", {}) }, "Stop"), log = h("div", { id: "log", hidden: true }), more = h("button", { className: "quiet small", "aria-expanded": "false", onclick: () => { log.hidden = !log.hidden; more.setAttribute("aria-expanded", !log.hidden); } }, "History");
$("#foot").append(h("div", { className: "now" }, spin, txt), stop, h("div", { className: "mem", title: "Memory in use on the graphics card, by all programs" }, mem, h("div", { className: "bar" }, bar)), more, log);
const note = (t, bad) => { log.prepend(h("div", { className: bad ? "warn" : "" }, `${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}  ${t}`)); while (log.children.length > 80) log.lastChild.remove(); };
let step = "", was = false; const NAME = { "": "Ready", ready: "Ready. The voice model is loaded", loading: "Loading the voice model (about a minute)", waiting: "Waiting for another job to free the graphics card", working: "Working" };
const status = e => { const busy = e.jobs > 0; spin.hidden = stop.hidden = !busy; if (!busy && was) step = ""; was = busy; txt.textContent = step || (busy && !e.engine ? "Starting" : NAME[e.engine] ?? "Ready"); if (e.card) { mem.textContent = `Card ${(e.card[0] / 1024).toFixed(1)} of ${(e.card[1] / 1024).toFixed(0)} GB`; bar.style.width = e.card[0] / e.card[1] * 100 + "%"; } else if ("card" in e) mem.textContent = "No NVIDIA card"; };
export const now = t => { step = t === "Ready" ? "" : t; txt.textContent = t; };
let st = { jobs: 0, engine: "" }; function hear(e) {
  if (e.ev === "card") { st = { ...st, ...e }; status(st); } if (e.ev === "queue") { st.jobs = e.jobs || (e.jobs === 0 ? 0 : st.jobs); if (e.jobs) status({ ...st, jobs: e.jobs }); }
  if (e.ev === "step") { note(e.text); now(e.text); } if (e.ev === "closed") note(e.text); if (e.ev === "error") { note(e.text, true); toast(e.text); }
  if (e.ev === "take") note(`${e.k.replace(/^l0*/, "Line ")}, take ${e.n + 1}: clearness ${e.clean} dB, ${Math.round(e.words * 100)}% of words heard`);
  if (e.ev === "version" && e.state === "making") now(`Making version ${e.n + 1}`); if (e.ev === "done") { note(e.stopped ? "Stopped" : `Finished in ${Math.round(e.took)} s`); }
  if (e.ev === "addon") { const a = S.state.addons.find(x => x.k === e.k); a.done = e.done ?? null; if (e.ready) { a.ready = a.fresh = true; refresh(); } }
  S.on.forEach(f => f(e));
}
function connect() { const s = new EventSource("/api/events"); s.onmessage = m => hear(JSON.parse(m.data)); s.onerror = () => { txt.textContent = "Reconnecting to the studio"; }; s.onopen = async () => { await refresh(); st = { ...st, jobs: S.state.jobs, engine: S.state.engine }; status(st); }; }
addEventListener("keydown", e => { if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable || e.ctrlKey || e.metaKey || e.altKey) return; const p = Object.keys(PAGES)[e.key - 1]; if (p) go(p); else if (e.key === " " && e.target === document.body) { e.preventDefault(); if (audio.url) A.paused ? A.play() : A.pause(); } else if (e.key === "r" && cur === "Record" && e.target.getAttribute("role") !== "slider") made.Record.toggle(); });
export const has = k => S.state.addons.find(a => a.k === k)?.ready; // or takes the person to the download
export const want = k => has(k) || (toast(`This needs ${S.state.addons.find(a => a.k === k).title}, a separate download.`), go("Add-ons"), false);
export const allPresets = v => (v ? S.state.presets = v : S.state.presets);
// ---- drop a script or a sound anywhere
const cover = h("div", { id: "drop", hidden: true }, h("span")); document.body.append(cover); let over; const isScript = f => /\.(txt|md|srt|vtt)$/i.test(f.name);
addEventListener("dragover", e => { if (![...(e.dataTransfer?.types || [])].includes("Files")) return; e.preventDefault(); cover.firstChild.textContent = cur === "Script" ? "Drop a script, or music to put under the voice" : "Drop a script or a sound file"; cover.hidden = false; clearTimeout(over); over = setTimeout(() => { cover.hidden = true; }, 200); });
addEventListener("drop", async e => { const f = e.dataTransfer?.files[0]; if (!f) return; e.preventDefault(); cover.hidden = true; try { if (isScript(f)) { let t = await f.text(); if (/\.(srt|vtt)$/i.test(f.name)) t = t.replace(/\r/g, "").split(/\n\n+/).map(b => b.split("\n").filter(l => !/^(\d+|WEBVTT.*)$|-->/.test(l)).join(" ")).filter(Boolean).join(" "); go("Script", { script: t.replace(/^\uFEFF/, "") }); } else if (/^(audio|video)\//.test(f.type)) { if (cur === "Script") await made.Script.music(f); else { go("Record"); await made.Record.open(f); } } else toast("Drop a text file, subtitles, or a sound file."); } catch (x) { if (x) { console.error(x); toast("That file could not be opened."); } } });
// ---- the tab's title shows the work when the window is behind others
new MutationObserver(() => { document.title = spin.hidden ? "Voice Studio" : `${txt.textContent} · Voice Studio`; }).observe(txt, { childList: true, characterData: true, subtree: true }); new MutationObserver(() => { if (spin.hidden) document.title = "Voice Studio"; }).observe(spin, { attributes: true });
export { later };
await refresh(); S.state.log.forEach(e => note(e.text, e.ev === "error")); go(store("page") || "Script"); connect();
