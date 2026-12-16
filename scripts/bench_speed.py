"""Latency of the final model: per frame and per 8-frame window (the project target is under 80 ms per window)."""
import time, statistics as st
from pathlib import Path
import cv2, torch
from ultralytics import YOLO
home = Path.home()
cap = cv2.VideoCapture(str(home / "data/raw/ucf_normal/Normal_Videos_923_x264.mp4"))
frames = []
while len(frames) < 64:
    ok, f = cap.read()
    if not ok: break
    frames.append(cv2.resize(f, (640, 480)))
model = YOLO(str(home / "runs/b200/full/weights/best_epoch42.pt"))
def timeit(batch, half, n=30):
    for _ in range(5): model.predict(batch, imgsz=640, half=half, verbose=False, device=0)
    ts = []
    for _ in range(n):
        torch.cuda.synchronize(); t = time.perf_counter()
        model.predict(batch, imgsz=640, half=half, verbose=False, device=0)
        torch.cuda.synchronize(); ts.append((time.perf_counter() - t) * 1000)
    return st.median(ts), max(ts)
print(f"GPU: {torch.cuda.get_device_name(0)}")
for half in (False, True):
    for size in (1, 8):
        med, mx = timeit(frames[:size], half)
        tag = "per frame" if size == 1 else "per 8-frame window"
        print(f"fp{'16' if half else '32'}  {tag:<20} median {med:6.1f} ms   worst {mx:6.1f} ms   -> {med/size:5.1f} ms per frame")
