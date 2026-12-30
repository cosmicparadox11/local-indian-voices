"""waits until no other voice, render or AI job is using the graphics card. Two voice models at once fill its 8 GB."""
import os, subprocess, time
JOBS = r"narrate\.py|render\.mjs|design\.py|_voices\.py|read_samples\.py|gen\.py|try_voices"
def others():
    q = "Get-CimInstance Win32_Process | ? {$_.Name -match '^(python|node)' -and $_.CommandLine -match '" + JOBS + "'} | % { \"$($_.ProcessId) $($_.ParentProcessId) $($_.CommandLine)\" }"
    r = subprocess.run(["powershell", "-NoProfile", "-c", q], capture_output=True, text=True, errors="replace")
    if r.returncode: return ["could not check"]
    me = {str(os.getpid()), str(os.getppid())}; return [l for l in r.stdout.splitlines() if l.strip() and l.split()[0] not in me and l.split()[1] not in me]
def wait(quiet=90, say=True):
    t = time.time(); told = False
    while time.time() - t < quiet:
        if others():
            t = time.time()
            if say and not told: print("waiting: another job is using the graphics card", flush=True); told = True
        time.sleep(min(10, max(1, quiet/6)))
