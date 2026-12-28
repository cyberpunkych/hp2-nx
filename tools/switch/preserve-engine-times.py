#!/usr/bin/env python3
from pathlib import Path
import hashlib, json, os, subprocess, sys

root = Path(__file__).resolve().parents[2]
engine = root / "src/engine"
build = root / os.environ.get("SWITCH_BUILD", "build-switch")
state = build / "engine-source-times.json"

def files():
    out = subprocess.check_output(["git", "-C", str(engine), "ls-files", "-z", "--cached", "--others", "--exclude-standard"])
    for name in sorted(set(out.decode().split("\0"))):
        if name:
            p = engine / name
            if p.is_file() and not p.is_symlink():
                yield name, p

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

if sys.argv[1] == "save":
    build.mkdir(parents=True, exist_ok=True)
    data = {}
    for name, p in files():
        st = p.stat()
        data[name] = [digest(p), st.st_atime_ns, st.st_mtime_ns]
    state.write_text(json.dumps(data))
else:
    data = json.loads(state.read_text())
    changed = 0
    for name, p in files():
        old = data.get(name)
        if old and old[0] == digest(p):
            os.utime(p, ns=(old[1], old[2]))
        else:
            changed += 1
    state.unlink()
    print(f"engine files changed: {changed}")
