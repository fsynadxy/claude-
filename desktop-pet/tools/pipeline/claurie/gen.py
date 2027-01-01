"""Draws the jobs with Codex's built-in image tool: [JOBS=path/to/jobs.py] python3 gen.py <workdir> name [name ...]
The workdir holds ref.png and raw/; each job is one non-interactive Codex run that saves one picture."""
import glob, importlib.util, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
_spec = importlib.util.spec_from_file_location("jobs", os.environ.get("JOBS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "jobs3.py")))
jobs3 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(jobs3)
W = os.path.abspath(sys.argv[1])
HOME = os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex"))

def run(name):
    prompt, refs, size = jobs3.build(name)
    ask = ("Use your built-in image generation tool exactly once to make one picture, using the attached image(s) as reference. "
           "Do not draw it with code, do not use any API key, do not edit or read other files, do not make variants. "
           f"Output size: {size}. Pass this prompt on in full:\n\n{prompt}\n\nWhen it is done just answer: done.")
    cmd = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only", "-C", W]
    for r in refs: cmd += ["-i", os.path.join(W, r)]
    t0 = time.time()
    p = subprocess.run(cmd + ["--", ask], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900)
    log = p.stdout + p.stderr
    open(f"{W}/logs/{name}.log", "w").write(log)
    sid = next((l.split(":", 1)[1].strip() for l in log.splitlines() if l.startswith("session id:")), None)
    pics = sorted(glob.glob(f"{HOME}/generated_images/{sid}/*.png"), key=os.path.getmtime) if sid else []
    if pics: shutil.copy(pics[-1], f"{W}/raw/{name}.png")
    return name, bool(pics), round(time.time() - t0), p.returncode

with ThreadPoolExecutor(3) as ex:
    for r in ex.map(run, sys.argv[2:]): print(*r, flush=True)
