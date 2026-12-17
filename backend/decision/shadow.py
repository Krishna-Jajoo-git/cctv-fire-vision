"""Count-only verification by optical flow and the ConvLSTM.

Nothing here can raise or block an alert. It records what the two checks would
have said, so their value can be measured before either is allowed to decide.
"""

import logging
import threading
from collections import deque
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np

from model.physics.optical_flow import OpticalFlowAnalyzer

logger = logging.getLogger(__name__)

CLASSES = ("neither", "fire", "smoke")
Box = Tuple[int, int, int, int]


class TemporalScorer:
    """ConvLSTM over detector features, prepared exactly as in training."""

    FEATURE_LAYER, GRID, SIZE = 19, 20, 640

    def __init__(self, yolo: Any, weights: Path, model_cfg: Dict[str, Any], lock: threading.Lock) -> None:
        """Set up the object from the given settings."""
        import torch

        from model.temporal.temporal_convlstm import TemporalConvLSTM

        keys = ("in_channels", "hidden_channels", "kernel_size", "num_layers", "num_classes", "dropout")
        self.head = TemporalConvLSTM(**{k: model_cfg[k] for k in keys if k in model_cfg})
        self.head.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
        self.head.eval()
        self.yolo = yolo
        self.lock = lock

    def features(self, frame: Any) -> Any:
        """Return the detector feature map (256, 20, 20) for one BGR frame."""
        import torch
        import torch.nn.functional as F
        from ultralytics.data.augment import LetterBox

        image = LetterBox((self.SIZE, self.SIZE), auto=False)(image=frame)[..., ::-1].copy()
        with self.lock, torch.no_grad():
            net = self.yolo.model.eval()
            weight = next(net.parameters())
            x = torch.from_numpy(image).permute(2, 0, 1)[None].to(weight.device, weight.dtype) / 255
            kept = {}
            hook = net.model[self.FEATURE_LAYER].register_forward_hook(
                lambda _m, _i, out: kept.update(value=out)
            )
            try:
                net(x)
            finally:
                hook.remove()
            return F.adaptive_avg_pool2d(kept["value"], self.GRID)[0].float().cpu()

    def predict(self, window: Any) -> Tuple[str, float]:
        """Classify a stack of feature maps (T, 256, 20, 20)."""
        import torch

        with torch.no_grad():
            probs = self.head(window[None]).softmax(1)[0]
        index = int(probs.argmax())
        return CLASSES[index], float(probs[index])


class ShadowVerifier:
    """Per-camera history and counters for the count-only checks."""

    def __init__(
        self,
        flow: Optional[OpticalFlowAnalyzer] = None,
        temporal: Optional[TemporalScorer] = None,
        window_size: int = 8,
    ) -> None:
        """Set up the object from the given settings."""
        self.flow = flow
        self.temporal = temporal
        self._window: deque = deque(maxlen=window_size)
        self.counts: Dict[str, int] = {
            "frames": 0, "windows_neither": 0, "windows_fire": 0, "windows_smoke": 0,
            "flow_checked": 0, "flow_consistent": 0, "alerts": 0,
            "alerts_temporal_agrees": 0, "alerts_flow_consistent": 0, "errors": 0,
        }
        self.reset()

    def reset(self) -> None:
        """Forget the frame history. Counters are kept."""
        self._window.clear()
        self._previous: Optional[Tuple[Any, Optional[Box], float]] = None
        self.last: Dict[str, Any] = {}

    def update(self, frame: Any, box: Optional[Box], ts_sec: float) -> None:
        """Score one sampled frame. Errors are counted and logged, never raised."""
        try:
            self._update(frame, box, ts_sec)
        except Exception:
            if not self.counts["errors"]:
                logger.exception("Count-only verification failed; detection is unaffected.")
            self.counts["errors"] += 1
            self.last = {}

    def _update(self, frame: Any, box: Optional[Box], ts_sec: float) -> None:
        """Run both checks on one BGR frame and count the outcomes."""
        self.counts["frames"] += 1
        self.last = {}
        previous = self._previous
        self._previous = (np.array(frame, copy=True), box, ts_sec)

        if self.flow is not None and box is not None and previous is not None:
            old_frame, old_box, old_ts = previous
            if old_frame.shape == frame.shape and ts_sec > old_ts:
                result = self.flow.compute_buoyancy_prior(old_frame, frame, box, old_box, ts_sec - old_ts)
                self.counts["flow_checked"] += 1
                self.counts["flow_consistent"] += int(result.is_consistent)
                self.last["flow_consistent"] = result.is_consistent
                self.last["flow_mean_vy"] = round(result.mean_vy, 3)

        if self.temporal is not None:
            import torch

            self._window.append(self.temporal.features(frame))
            if len(self._window) == self._window.maxlen:
                label, probability = self.temporal.predict(torch.stack(list(self._window)))
                self.counts[f"windows_{label}"] += 1
                self.last["temporal_class"] = label
                self.last["temporal_probability"] = round(probability, 3)

    def on_alert(self, active_class: Optional[str]) -> Optional[Dict[str, Any]]:
        """Count an alert and return what the checks said about it."""
        self.counts["alerts"] += 1
        self.counts["alerts_temporal_agrees"] += int(self.last.get("temporal_class") == active_class)
        self.counts["alerts_flow_consistent"] += int(bool(self.last.get("flow_consistent")))
        return dict(self.last) or None
