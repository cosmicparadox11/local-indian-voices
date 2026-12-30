"""Optional downloads for Voice Studio. Each one is separate, and everything else works without them.

  python addons.py                 what there is, and what is already here
  python addons.py get cleaner     download one add-on (or several, or "all")

Every file comes from its maker's own page at a fixed version, and is checked against a known SHA-256 before use.
Files go in the addons folder. To remove an add-on, delete its folder."""
import hashlib, json, os, shutil, sys, urllib.request, zipfile
from pathlib import Path
H = Path(__file__).resolve().parent; A = H/"addons"; UA = {"User-Agent": "voice-studio"}
_hf = lambda repo, rev, f: f"https://huggingface.co/{repo}/resolve/{rev}/{f}"
_py = "https://files.pythonhosted.org/packages/"
# files: (address, saved as, bytes, sha256). A .whl is a zip of Python code and is unpacked into the add-on's lib folder.
ADDONS = {
 "cleaner": dict(title="Voice Cleaner", what="Keeps your voice and removes other people, traffic, clatter and music from a recording.",
    model="Voice Isolator 1.5 by Inworld", licence="Apache 2.0", page="https://huggingface.co/inworld/voice-isolator-v1.5", files=[
    (_hf("inworld/voice-isolator-v1.5", "14391577db79d697cd9128bf04d0cb8ce511c2b9", "denoiser.safetensors"), "denoiser.safetensors", 523727752, "1cd585365e4a1666c8ea6b016eaabf083bba4bf580ba97ef1f44965e0c890744"),
    (_py+"85/f4/5a9e1bb7c61deb12582740d9302f17b3231d6e3f9c88f26a82b009ba3a7b/inworld_voice_isolation-1.5.0-py3-none-any.whl", "code.whl", 91828, "2e32dfc7ac8441640b4aa1108a9debd4ddc68107cea98e8ad5a7457b3019859c")]),
 "changer": dict(title="Voice Changer", what="Turns your voice into a saved voice and keeps your own timing and acting. Works on recordings and live.",
    model="Chatterbox voice conversion by Resemble AI", licence="MIT", page="https://huggingface.co/ResembleAI/chatterbox", files=[
    (_hf("ResembleAI/chatterbox", "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18", "s3gen.safetensors"), "s3gen.safetensors", 1056484620, "2b78103c654207393955e4900aac14a12de8ef25f4b09424f1ef91941f161d4e"),
    (_py+"54/37/11a7f06983bfd5ebba71eb2caa6660941b17b31f3c49d4a5fe9e1e804d31/chatterbox_tts-0.1.7-py3-none-any.whl", "chatterbox.whl", 108543, "83782500e3ad4e7c919132e9d7eb8755f29f57c5bde5ec48c655ca23a4eb113c"),
    (_py+"6b/8f/ceddf749baf17405e755643e4d33c7c85bbb609a0c8cf43fc12aaea1c7ab/s3tokenizer-0.3.0-py3-none-any.whl", "s3tokenizer.whl", 226368, "c9e93b1892a124a2c4d958ab53610a1b4433fcb4172056e2f2bd3c09cfe249a6"),
    (_py+"77/cc/73226dd776f8e9c2975f64f4efc22988fb37e5b185ba5cccd6f2e7196954/resemble_perth-1.0.1-py3-none-any.whl", "perth.whl", 34404578, "65e9c37531b1a128a4a56226b75dece4521683cf3611b0b2a5ffe234f00c9342"),
    (_py+"2a/2e/38d9824f8c6bb048c5ba21c6d4da54c29c162a46b58b3ef907a360a76d3e/diffusers-0.35.2-py3-none-any.whl", "diffusers.whl", 4121649, "d50d5e74fdd6dcf55e5c1d304bc52cc7c2659abd1752740d736d7b54078b4db5"),
    (_py+"3f/7d/714601ab8d790d77d4158af743895fb999216cb02fc6283ab8e54911a887/conformer-0.3.2-py3-none-any.whl", "conformer.whl", 4260, "b957faa683e9e75061257f77407318428f2ad0fb5262bfc2e9b55fc2fffdfa03")]),
 "focus": dict(title="Live Focus", what="Removes other people's voices while you speak live. It runs on the processor, not the graphics card.",
    model="VoxLock 1.4 by Arbaz Siddiqui", licence="Apache 2.0", page="https://huggingface.co/arbazsiddiqui/voxlock", files=[
    (_hf("arbazsiddiqui/voxlock", "6a064f44eea3181d1e14bdf677667934f6c5714a", "onnx/v2/chunk_int8.onnx"), "onnx/v2/chunk_int8.onnx", 56560589, "c50ffdc8d723fd4f91cb08889f3d0143491f95967b705f35c444a0b4afe88172"),
    (_hf("arbazsiddiqui/voxlock", "6a064f44eea3181d1e14bdf677667934f6c5714a", "onnx/v2/enroll.onnx"), "onnx/v2/enroll.onnx", 21023799, "81f305c9b7a32f13d1401f53bb4c6301826a607c9e807e60912f36ef1b9fae29"),
    (_py+"64/e2/9f64014536b77ee77c698326bd8d368f6eefaf29c3f6d04b2903ae52b1cd/voxlock-1.4.0-py3-none-any.whl", "code.whl", 27459, "bdfba75e361120ea702fbd977e079aae9cced4a8eafb25fe84b262b223df6e29")]),
 "cable": dict(title="Virtual Cable", what="Sends your live voice to Zoom, Meet, OBS or a game. You run the installer yourself, as it adds a Windows sound driver.",
    model="VB-CABLE by VB-Audio", licence="Free, donations welcome", page="https://vb-audio.com/Cable/", files=[
    ("https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack45.zip", "VBCABLE_Driver_Pack45.zip", 1318877, "b950e39f01af1d04ea623c8f6d8eb9b6ea5c477c637295fabf20631c85116bfb")]),
}
def size(k): return sum(f[2] for f in ADDONS[k]["files"])
def stamp(k): return hashlib.sha256(json.dumps([f[1:] for f in ADDONS[k]["files"]]).encode()).hexdigest()[:16]
def ready(k): return (A/k/"ready").exists()
def fresh(k): return ready(k) and (A/k/"ready").read_text().strip() == stamp(k)   # False after an update names newer files
def path(k): return A/k
def use(k):
    "Make an add-on's code importable."
    if not ready(k): raise RuntimeError(f"Download the {ADDONS[k]['title']} add-on first")
    p = str(A/k/"lib")
    if p not in sys.path: sys.path.append(p)   # last, so nothing here can replace the packages the voices use
    return A/k
def digest(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    return h.hexdigest()
def get(k, tell=lambda done, total: None, stop=lambda: False):
    d = A/k; total = size(k); before = 0
    if fresh(k): return d
    if ready(k): (d/"ready").unlink(); shutil.rmtree(d/"lib", ignore_errors=True)   # newer files are coming
    for url, name, n, want in ADDONS[k]["files"]:
        out = d/name; out.parent.mkdir(parents=True, exist_ok=True); part = out.with_name(out.name + ".part")
        if out.exists():   # a file saved here by hand, or from an older version, is checked like any other
            if out.stat().st_size == n and digest(out) == want: part.unlink(missing_ok=True); os.replace(out, part)
            else: out.unlink()
        at = part.stat().st_size if part.exists() else 0
        if at > n: part.unlink(); at = 0
        if at < n:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA | ({"Range": f"bytes={at}-"} if at else {})), timeout=60)
            if at and r.status != 206: at = 0   # the server cannot resume, so start this file again
            with r, open(part, "ab" if at else "wb") as f:
                while b := r.read(1 << 20):
                    if stop(): raise InterruptedError("Download stopped. It will continue from here next time")
                    f.write(b); at += len(b); tell(before + at, total)
        if part.stat().st_size != n or digest(part) != want: part.unlink(); raise RuntimeError(f"{name} did not match its checksum, so it was not used. Try again")
        os.replace(part, out)
        if name.endswith((".whl", ".zip")): zipfile.ZipFile(out).extractall(d/("lib" if name.endswith(".whl") else "setup"))
        before += n; tell(before, total)
    (d/"ready").write_text(stamp(k)); return d
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] != ["get"]:
        print(__doc__, "\n")
        for k, x in ADDONS.items(): print(f"  {k:8} {('downloaded' if k == 'cable' else 'installed') if ready(k) else f'{size(k)/1e6:,.0f} MB':>10}  {x['what']}\n{'':21} {x['model']}. {x['licence']}. {x['page']}")
        sys.exit()
    names = list(ADDONS) if a[1:] == ["all"] else a[1:]
    if not names or any(k not in ADDONS for k in names): sys.exit("Choose from: " + ", ".join(ADDONS) + ", all")
    for k in names:
        last = [-1]
        def tell(d, t):
            if d*20//t != last[0]: last[0] = d*20//t; print(f"\r{ADDONS[k]['title']}: {d/1e6:,.0f} of {t/1e6:,.0f} MB", end="", flush=True)
        print(f"\r{ADDONS[k]['title']}: ready in {get(k, tell)}      ")
    if "cable" in names: print("Virtual Cable: open addons/cable/setup, right-click VBCABLE_Setup_x64.exe and choose Run as administrator. Then restart Windows.")
