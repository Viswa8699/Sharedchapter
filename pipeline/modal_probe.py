"""Tiny Modal check: does a CPU container start, and does a GPU container start? Prints the time each takes."""
import time

import modal

app = modal.App("sharedchapter-probe")
img = modal.Image.debian_slim(python_version="3.11")


def hello(kind):
    import subprocess
    gpu = subprocess.run(["sh", "-c", "nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null"],
                         capture_output=True, text=True).stdout.strip()
    return f"{kind} container ran; gpu={gpu or 'none'}"


cpu_f = app.function(image=img, timeout=300, name="cpu")(hello)
t4_f = app.function(image=img, gpu="T4", timeout=300, name="t4")(hello)
l4_f = app.function(image=img, gpu="L4", timeout=300, name="l4")(hello)


@app.local_entrypoint()
def main():
    for name, f in (("cpu", cpu_f), ("T4", t4_f), ("L4", l4_f)):
        t0 = time.time()
        print(f"calling {name} ...", flush=True)
        try:
            print(f.remote(name), f"({time.time() - t0:.0f}s)", flush=True)
        except Exception as e:
            print(f"{name} failed after {time.time() - t0:.0f}s: {e!r}", flush=True)
