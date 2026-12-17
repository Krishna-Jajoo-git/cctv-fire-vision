"""Score both ablation arms on the held-out D-Fire test set (run on the B200)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ultralytics import YOLO

home = Path.home()
data = home / "runs/attention/dfire_test.yaml"
images = home / "data/raw/d-fire/data"
data.write_text(
    f"train: {images}/train/images\nval: {images}/val/images\ntest: {images}/test/images\n"
    "nc: 2\nnames: ['smoke', 'fire']\n"
)
results = {}
for arm in ("baseline", "attention"):
    r = YOLO(str(home / f"runs/attention/{arm}/weights/best.pt")).val(
        data=str(data), split="test", imgsz=640, batch=64, workers=3, plots=False
    )
    results[arm] = {
        "mAP50": r.box.map50, "mAP50-95": r.box.map, "precision": r.box.mp, "recall": r.box.mr,
        "mAP50_smoke_fire": [float(v) for v in r.box.ap50],
    }
(home / "runs/attention/dfire_test.json").write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
