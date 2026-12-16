"""Build a hard-negative image set from UCF-Crime normal TRAIN clips (test clips are never used).

Hard negatives = frames where the epoch-42 model detected fire or smoke on footage with no fire.
Each gets an empty label file, so training teaches the model that these are background.
A few random quiet frames are added so the set is not only trouble spots.
"""
import os, pickle, random, sys
from pathlib import Path
import cv2
sys.path.insert(0, str(Path.home() / "cctv-b200"))
home = Path.home()
src = home / "data/raw/ucf_normal"
train = {Path(l.strip()).name for l in open(src / "list_train.txt")}
items = pickle.load(open(home / "cctv-b200/outputs/ucf_new.pkl", "rb"))
out = home / "data/processed/ucf_hardneg"
img_dir, lab_dir = out / "images", out / "labels"
img_dir.mkdir(parents=True, exist_ok=True); lab_dir.mkdir(parents=True, exist_ok=True)
random.seed(0)
REPEAT_HARD, MAX_HARD, EASY = 8, 15, 5
n_hard = n_easy = clips = 0
for video, frames, _dur in items:
    name = Path(video.file).name
    if name not in train:
        continue
    clips += 1
    hard = [f.timestamp_sec for f in frames if f.fire_boxes or f.smoke_boxes]
    quiet = [f.timestamp_sec for f in frames if not (f.fire_boxes or f.smoke_boxes)]
    if len(hard) > MAX_HARD:
        step = len(hard) / MAX_HARD; hard = [hard[int(i * step)] for i in range(MAX_HARD)]
    easy = random.sample(quiet, min(EASY, len(quiet)))
    cap = cv2.VideoCapture(str(src / name))
    for kind, times in (("hard", hard), ("easy", easy)):
        for t in times:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                continue
            base = f"ucf_{Path(name).stem}_{int(t*1000)}_{kind}"
            cv2.imwrite(str(img_dir / f"{base}.jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            (lab_dir / f"{base}.txt").write_text("")
            reps = REPEAT_HARD if kind == "hard" else 1
            for r in range(1, reps):
                os.link(img_dir / f"{base}.jpg", img_dir / f"{base}_r{r}.jpg")
                (lab_dir / f"{base}_r{r}.txt").write_text("")
            n_hard += kind == "hard"; n_easy += kind == "easy"
print(f"train clips used: {clips}  hard frames: {n_hard} (x{REPEAT_HARD})  easy frames: {n_easy}  total images: {len(list(img_dir.glob('*.jpg')))}")
