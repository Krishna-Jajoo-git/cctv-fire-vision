"""Fine-tune best.pt on D-Fire + FASDD for 42 epochs; resumes automatically from last.pt.

Runs on the B200 lab server (home folder layout: ~/data/..., ~/runs/b200/..., ~/cctv-b200/...).
Paths use Path.home(), so run it from ~/cctv-b200 on that server, not on a laptop.

On the server this file is ~/cctv-b200/train_full.py.
Start (or resume): cd ~/cctv-b200 && nohup python3 train_full.py > ~/data/logs/full.log 2>&1 < /dev/null &
If ~/runs/b200/full/weights/last.pt exists the run resumes with its saved settings, so do not change them.
Workers are set to 3 because the server has 16 GB of RAM; 8 workers ran out of memory.
"""
import random
from pathlib import Path
from ultralytics import YOLO
home = Path.home()
run = home / "runs/b200/full"
last = run / "weights/last.pt"
if last.exists():
    YOLO(str(last)).train(resume=True)  # continue an interrupted run with its saved settings
    raise SystemExit
# Fixed validation subset: 2,000 images from each source, so epochs are fast and comparable.
random.seed(0)
subset = []
for d in (home / "data/raw/d-fire/data/val/images", home / "data/processed/fasdd_cv_yolo/valid/images"):
    files = sorted(str(p) for p in d.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    subset += random.sample(files, 2000)
(home / "data/processed/val_subset.txt").write_text("\n".join(subset) + "\n")
yaml = home / "data/processed/merged_dfire_fasdd_fastval.yaml"
yaml.write_text(
    "train:\n  - %s\n  - %s\nval: %s\nnc: 2\nnames: ['smoke', 'fire']\n" % (
        home / "data/raw/d-fire/data/train/images", home / "data/processed/fasdd_cv_yolo/train/images",
        home / "data/processed/val_subset.txt"))
m = YOLO(str(home / "cctv-b200/models/best.pt"))
m.train(data=str(yaml), epochs=42, imgsz=640, batch=64, workers=3, device=0, project=str(home / "runs/b200"),
        name="full", exist_ok=True, plots=False, patience=15)
print("TRAIN_FULL_DONE")
