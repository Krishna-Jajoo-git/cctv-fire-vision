"""Make a YOLO copy of FASDD_CV with class ids swapped to our order (0 smoke, 1 fire).

Runs on the B200 lab server (home folder layout: ~/data/..., ~/runs/b200/..., ~/cctv-b200/...).
Paths use Path.home(), so run it from ~/cctv-b200 on that server, not on a laptop.

FASDD uses 0 fire, 1 smoke; D-Fire and this project use 0 smoke, 1 fire. On the server this file is ~/cctv-b200/prep_fasdd.py. Images are hard-linked (cp -al) by
hand afterwards, NOT symlinked: Ultralytics resolves symlinks and would read the original unswapped labels.
"""
import os
from pathlib import Path
src = Path.home() / "data/raw/fasdd/cv"
dst = Path.home() / "data/processed/fasdd_cv_yolo"
swap = {"0": "1", "1": "0"}  # FASDD: 0 fire, 1 smoke -> ours: 0 smoke, 1 fire
for split in ("train", "valid", "test"):
    (dst / split).mkdir(parents=True, exist_ok=True)
    link = dst / split / "images"
    if not link.exists():
        link.symlink_to(src / split / "images")  # reuse the images, no copy
    out = dst / split / "labels"; out.mkdir(exist_ok=True)
    n = 0
    for f in (src / split / "labels").glob("*.txt"):
        lines = []
        for line in f.read_text().splitlines():
            parts = line.split()
            if parts:
                parts[0] = swap[parts[0]]  # swap only the class id
                lines.append(" ".join(parts))
        (out / f.name).write_text("\n".join(lines) + ("\n" if lines else ""))
        n += 1
    print(split, n, "label files")
(dst / "data.yaml").write_text(
    f"path: {dst}\ntrain: train/images\nval: valid/images\ntest: test/images\nnc: 2\nnames: ['smoke', 'fire']\n")
print("wrote", dst / "data.yaml")
