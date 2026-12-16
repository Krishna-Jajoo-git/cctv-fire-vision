"""Wait until N epochs are logged, then stop training cleanly and verify the resume checkpoint.

Runs on the B200 lab server (home folder layout: ~/data/..., ~/runs/b200/..., ~/cctv-b200/...).
Paths use Path.home(), so run it from ~/cctv-b200 on that server, not on a laptop.

On the server this file is ~/cctv-b200/stop_after.py.
Usage: cd ~/cctv-b200 && USER=labuser-AI-12 setsid nohup python3 stop_after.py 21 > /dev/null 2>&1 < /dev/null &
Stopping right after an epoch is logged loses no work; the next run resumes from last.pt.
"""
import csv, os, signal, subprocess, sys, time
N = int(sys.argv[1]); home = os.path.expanduser("~")
res = f"{home}/runs/b200/full/results.csv"; last = f"{home}/runs/b200/full/weights/last.pt"
log = open(f"{home}/data/logs/stop_after.log", "a")
def say(m): log.write(m + "\n"); log.flush()
while True:
    try: rows = sum(1 for _ in csv.reader(open(res))) - 1
    except Exception: rows = 0
    if rows >= N: break
    time.sleep(10)
say(f"epoch {rows} logged; waiting for checkpoint write")
time.sleep(12)  # last.pt is written right after the epoch row
out = subprocess.run(["ps", "-u", os.environ.get("USER", "labuser-AI-12"), "-o", "pid=,rss=,cmd="], capture_output=True, text=True).stdout
procs = [l.split(None, 2) for l in out.splitlines() if "python3 train_full" in l]
procs.sort(key=lambda p: -int(p[1]))
if procs:
    os.kill(int(procs[0][0]), signal.SIGTERM); say(f"sent SIGTERM to main pid {procs[0][0]}")
    time.sleep(8)
    out = subprocess.run(["ps", "-u", os.environ.get("USER", "labuser-AI-12"), "-o", "pid=,cmd="], capture_output=True, text=True).stdout
    for l in out.splitlines():
        if "python3 train_full" in l: os.kill(int(l.split()[0]), signal.SIGKILL)
time.sleep(3)
import torch
c = torch.load(last, map_location="cpu", weights_only=False)
say(f"STOPPED. last.pt epoch={c.get('epoch')} optimizer={'yes' if c.get('optimizer') else 'no'} size_mb={os.path.getsize(last)/1e6:.1f}")
