"""Train the ConvLSTM on detector features and compare it with a persistence rule.

Run on the B200 from the repo copy: python3 scripts/train_temporal.py [--smoke]
Only counts predictions; nothing here raises an alarm or sends a notification.
"""

import json
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from ultralytics import YOLO
from ultralytics.data.augment import LetterBox

from model.temporal.temporal_convlstm import TemporalConvLSTM

HOME = Path.home()
RAW = HOME / "data/raw"
OUT = HOME / "runs/temporal"
CLASSES = ["neither", "fire", "smoke"]
STEPS, STRIDE, SAMPLE_FPS, FEATURE_LAYER, GRID = 8, 4, 2.5, 19, 20
MAX_WINDOWS = {"kmu": 40, "furg": 40, "ucf": 6}
RULE_CONF, RULE_HITS = 0.25, 3


def furg_flags(video: Path):
    """Per-frame 'flame present' flags from the FURG XML, or None if there is no XML."""
    matches = [p for p in video.parent.glob("*.xml") if p.stem.lower() == video.stem.lower()]
    if not matches:
        return None
    flags = {}
    for frame in ET.parse(matches[0]).getroot().find("frames"):
        boxes = frame.find("annotations")
        flags[int(frame.findtext("frameNumber"))] = boxes is not None and len(boxes) > 0
    return flags


def videos():
    """Yield (source, path, video-level label or None, per-frame flags or None)."""
    kmu = RAW / "temporal/kmu"
    for folder in sorted(p for p in kmu.iterdir() if p.is_dir()):
        name = folder.name.lower()
        label = 0 if "moving_object" in name else 2 if "smoke" in name else 1
        for path in sorted(folder.glob("*.avi")):
            yield "kmu", path, label, None
    for path in sorted((RAW / "temporal/furg/repo").glob("*.mp4")):
        if path.stem.startswith("non_fire"):
            yield "furg", path, 0, None
        else:
            flags = furg_flags(path)
            if flags:
                yield "furg", path, None, flags
    # Only the mirror's train list; its test list stays unseen.
    for line in (RAW / "ucf_normal/list_train.txt").read_text().split():
        path = RAW / "ucf_normal" / Path(line).name
        if path.exists():
            yield "ucf", path, 0, None


def windows(source, path, label, flags):
    """Return [(frames, label)] with frames spread across the video."""
    cap = cv2.VideoCapture(str(path))
    total, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, round(fps / SAMPLE_FPS))
    starts = list(range(0, max(0, total - step * (STEPS - 1)), step * STRIDE))
    cap_count = MAX_WINDOWS[source]
    if len(starts) > cap_count:
        starts = [starts[int(i)] for i in np.linspace(0, len(starts) - 1, cap_count)]
    result = []
    for start in starts:
        indices = [start + step * k for k in range(STEPS)]
        if flags is None:
            target = label
        else:
            hits = sum(flags.get(i, False) for i in indices)
            if 0 < hits < STEPS // 2:
                continue  # ambiguous: flame appears in only a few frames
            target = 1 if hits else 0
        cap.set(cv2.CAP_PROP_POS_FRAMES, start)
        frames = []
        for offset in range(step * (STEPS - 1) + 1):
            ok = cap.grab()
            if not ok:
                break
            if offset % step == 0:
                frames.append(cap.retrieve()[1])
        if len(frames) == STEPS:
            result.append((frames, target))
    cap.release()
    return result


class Extractor:
    """Extractor."""
    def __init__(self):
        """Set up the object from the given settings."""
        yolo = YOLO(str(HOME / "runs/b200/full/weights/best_epoch42.pt"))
        self.names = yolo.names  # {0: smoke, 1: fire}
        self.yolo = yolo
        self.net = yolo.model.float().cuda().eval()
        self.features = None
        self.net.model[FEATURE_LAYER].register_forward_hook(self._keep)
        self.letterbox = LetterBox((640, 640), auto=False)

    def _keep(self, _module, _inputs, output):
        """Hook that keeps the latest feature map."""
        self.features = output

    @torch.no_grad()
    def __call__(self, frames):
        """Return (T, 256, 20, 20) features and (T, 2) top score per class for T frames."""
        batch = np.stack([self.letterbox(image=f) for f in frames])[..., ::-1].copy()
        x = torch.from_numpy(batch).permute(0, 3, 1, 2).float().cuda() / 255
        raw = self.net(x)
        pred = raw[0] if isinstance(raw, (tuple, list)) else raw
        feats = F.adaptive_avg_pool2d(self.features, GRID).half().cpu()
        # Highest score per class per frame, for the rule baseline.
        if pred.shape[-1] == 6:  # end-to-end head: x1 y1 x2 y2 conf class
            conf = torch.stack([(pred[..., 4] * (pred[..., 5] == c)).amax(1) for c in (0, 1)], 1)
        else:  # (batch, 4 + classes, anchors)
            conf = pred[:, 4:6].amax(2)
        return feats, conf.cpu()


def build(smoke: bool):
    """Extract features for every window; returns (items, detector class names)."""
    extract, data, seen = Extractor(), [], {}
    for source, path, label, flags in videos():
        seen[source] = seen.get(source, 0) + 1
        if smoke and seen[source] > 2:
            continue
        for frames, target in windows(source, path, label, flags):
            feats, conf = extract(frames)
            data.append({"video": f"{source}/{path.name}", "source": source, "y": target,
                         "x": feats, "conf": conf})
    return data, extract.names


def split_by_video(data):
    """60/20/20 split of whole videos, stratified by source and main label."""
    groups = {}
    for item in data:
        groups.setdefault(item["video"], []).append(item["y"])
    strata = {}
    for video, labels in groups.items():
        strata.setdefault((video.split("/")[0], max(set(labels), key=labels.count)), []).append(video)
    part = {}
    rng = random.Random(0)
    for key in sorted(strata):
        names = sorted(strata[key])
        rng.shuffle(names)
        for i, video in enumerate(names):
            part[video] = ("train", "val", "test", "train", "train")[i % 5]
    return {p: [d for d in data if part[d["video"]] == p] for p in ("train", "val", "test")}


def scores(truth, pred):
    """Return macro F1, per-class precision and recall, and the confusion matrix."""
    matrix = np.zeros((3, 3), int)
    for t, p in zip(truth, pred):
        matrix[t, p] += 1
    report, f1s = {}, []
    for c, name in enumerate(CLASSES):
        tp, support, called = matrix[c, c], matrix[c].sum(), matrix[:, c].sum()
        precision = tp / called if called else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        report[name] = {"precision": round(float(precision), 3), "recall": round(float(recall), 3),
                        "windows": int(support)}
        if support:
            f1s.append(f1)
    negatives = matrix[0].sum()
    return {"macro_f1": round(float(np.mean(f1s)), 3),
            "false_alert_windows": int(negatives - matrix[0, 0]), "negative_windows": int(negatives),
            "per_class": report, "confusion_true_by_pred": matrix.tolist()}


def rule_predict(item, names):
    """Detector plus persistence: a class needs a hit in RULE_HITS of the 8 frames."""
    hits = (item["conf"] >= RULE_CONF).sum(0)
    if hits.max() < RULE_HITS:
        return 0
    return CLASSES.index(names[int(hits.argmax())])


@torch.no_grad()
def predict(model, items):
    """Return the predicted class index for each item."""
    model.eval()
    out = []
    for i in range(0, len(items), 32):
        x = torch.stack([d["x"] for d in items[i:i + 32]]).float().cuda()
        out += model(x).argmax(1).cpu().tolist()
    return out


def main():
    """Run the script from the command line."""
    smoke = "--smoke" in sys.argv
    torch.manual_seed(0)
    random.seed(0)
    OUT.mkdir(parents=True, exist_ok=True)
    data, names = build(smoke)
    parts = split_by_video(data)
    for name, items in parts.items():
        counts = [sum(d["y"] == c for d in items) for c in range(3)]
        print(name, "videos", len({d["video"] for d in items}), "windows per class", counts, flush=True)

    train = parts["train"]
    counts = np.array([max(1, sum(d["y"] == c for d in train)) for c in range(3)])
    weight = torch.tensor(len(train) / (3 * counts), dtype=torch.float32).cuda()
    model = TemporalConvLSTM(in_channels=256).cuda()
    optimiser = torch.optim.AdamW(model.parameters(), lr=5e-4, weight_decay=1e-2)
    best = -1.0
    for epoch in range(1 if smoke else 30):
        model.train()
        random.shuffle(train)
        total = 0.0
        for i in range(0, len(train), 16):
            batch = train[i:i + 16]
            x = torch.stack([d["x"] for d in batch]).float().cuda()
            y = torch.tensor([d["y"] for d in batch]).cuda()
            loss = F.cross_entropy(model(x), y, weight=weight)
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()
            total += loss.item() * len(batch)
        val = scores([d["y"] for d in parts["val"]], predict(model, parts["val"]))["macro_f1"]
        print(f"epoch {epoch + 1} loss {total / len(train):.3f} val_macro_f1 {val}", flush=True)
        if val > best:
            best = val
            torch.save(model.state_dict(), OUT / "convlstm_64ch.pt")

    model.load_state_dict(torch.load(OUT / "convlstm_64ch.pt"))
    test = parts["test"]
    truth = [d["y"] for d in test]
    results = {}
    for label, pred in (("convlstm", predict(model, test)),
                        ("persistence_rule", [rule_predict(d, names) for d in test])):
        results[label] = scores(truth, pred)
        for source in ("kmu", "furg", "ucf"):
            idx = [i for i, d in enumerate(test) if d["source"] == source]
            results[label][f"accuracy_{source}"] = (
                round(float(np.mean([truth[i] == pred[i] for i in idx])), 3) if idx else None)
    results["test_videos"] = sorted({d["video"] for d in test})
    (OUT / ("results_smoke.json" if smoke else "results.json")).write_text(json.dumps(results, indent=2))
    print(json.dumps({k: v for k, v in results.items() if k != "test_videos"}, indent=2))


if __name__ == "__main__":
    main()
