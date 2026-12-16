#!/bin/bash
cd ~/cctv-b200
D=~/data/raw/ucf_normal
python3 - <<PY
import cv2, glob, csv
rows=[p for p in sorted(glob.glob("$D/*.mp4")) if cv2.VideoCapture(p).get(7) > 0]
with open("$D/labels_ucf_normal.csv","w") as fh:
    w=csv.writer(fh); w.writerow(["file","label"]); [w.writerow([p.split("/")[-1],"normal"]) for p in rows]
print("videos in label file:", len(rows))
PY
python3 scripts/eval_presets.py --model ~/runs/b200/full/weights/best_epoch42.pt --cache outputs/ucf_new.pkl --out outputs/ucf_new_eval.json --set $D=$D/labels_ucf_normal.csv > outputs/ucf_new_run.log 2>&1
python3 scripts/eval_presets.py --model ~/cctv-b200/models/best.pt --cache outputs/ucf_old.pkl --out outputs/ucf_old_eval.json --set $D=$D/labels_ucf_normal.csv > outputs/ucf_old_run.log 2>&1
echo ALL_DONE > outputs/ucf_done.flag
