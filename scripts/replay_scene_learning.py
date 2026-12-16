"""Replay a video through the live camera logic (motion filter, then scene learning) and compare gate alarms with and without scene learning."""
import sys, time, yaml
sys.path.insert(0, ".")
import cv2
from ultralytics import YOLO
from backend.decision.scene_baseline import SceneBaseline
from backend.decision.smoke_motion import SmokeMotionCheck
from backend.decision.location_profile import CameraAnswers, resolve_profile
from model.eval.video_eval import FrameDetections, VideoLabel, score_video

path, minutes = sys.argv[1], float(sys.argv[2])
cfg = yaml.safe_load(open("shared/configs/config.yaml"))
sf = float(cfg["data"]["sample_fps"]); conf = float(cfg["spatial_detector"].get("conf_threshold", 0.25)); size = int(cfg["data"]["image_size"][0])
model = YOLO("models/best.pt")
motion = SmokeMotionCheck.from_config(cfg["physics"]["smoke_motion"])
cap = cv2.VideoCapture(path); nxt = 0.0; rec = []; t0 = time.time()
while cap.grab():
    now = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
    if now > minutes * 60: break
    if now < nxt: continue
    nxt = now + 1.0 / sf
    ok, img = cap.retrieve()
    if not ok: break
    motion.add(img, now)
    r = model.predict(img, conf=conf, imgsz=size, verbose=False)[0]
    fire, smoke = [], []
    for b in r.boxes:
        name = str(r.names[int(b.cls)]).lower(); x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]; c = float(b.conf)
        if name == "fire": fire.append((x1, y1, x2, y2, c))
        elif name == "smoke":
            box = (int(x1), int(y1), int(x2), int(y2))
            passes = motion.is_moving(box, c)          # live worker: drops static borderline smoke
            static = not motion.is_moving(box, 0.0)    # live worker: used by scene learning
            smoke.append(((x1, y1, x2, y2, c), passes, static))
    rec.append((now, fire, smoke))
print(f"replayed {len(rec)} frames ({minutes:.0f} min) in {time.time()-t0:.0f}s")

def build(use_scene):
    scene = SceneBaseline.from_config(cfg["scene_baseline"]) if use_scene else None
    frames = []
    for ts, fire, smoke in rec:
        kept, learned = [], []
        for box, passes, static in smoke:
            ib = tuple(int(v) for v in box[:4])
            if not passes:
                if scene is not None and scene.learning: learned.append((ib, True))
                continue
            if scene is not None:
                if scene.learning:
                    learned.append((ib, static))
                    if static: continue
                elif scene.is_background(ib, static):
                    continue
            kept.append(box)
        if scene is not None and scene.learning: scene.observe(ts, learned)
        frames.append(FrameDetections(ts, tuple(fire), tuple(kept)))
    return frames, scene

dur = rec[-1][0]; hours = dur / 3600
label = VideoLabel(file="mall", label="normal")
gate = {**cfg["decision_gate"], "auto_threshold": False}
for name in ("balanced", "tolerant"):
    trial = {**cfg["location_profiles"], "place_to_preset": {"__eval__": name}}
    prof = resolve_profile(CameraAnswers("__eval__", "indoor", "none", "normal"), trial, sf)
    run = {**gate, **prof.gate_overrides()}
    for use_scene in (False, True):
        frames, scene = build(use_scene)
        o = score_video(label, frames, dur, "gate_fixed", run)
        extra = f"  (learned {scene.region_count} background spots)" if scene else ""
        print(f"{name}/normal  scene learning {'ON ' if use_scene else 'OFF'}: false alarms {o.false_alarms:>3} in {dur/60:.0f} min = {o.false_alarms/hours:.1f}/h{extra}")
