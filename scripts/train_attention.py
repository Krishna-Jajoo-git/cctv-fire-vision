"""Ablation: fine-tune the trained detector with and without spatial attention.

Usage on the B200, from the repo copy: python3 scripts/train_attention.py {baseline|attention} [--smoke] [--quick] [--lr-mult N]
Both arms use identical settings; only the attention layers differ. --lr-mult (attention
arm) raises the attention layers' learning rate and saves the run as attention_xN.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer

from model.detectors.attention import SpatialAttention, add_spatial_attention


class AttentionTrainer(DetectionTrainer):
    """Attentiontrainer."""
    def get_model(self, cfg=None, weights=None, verbose=True):
        # Load the pretrained weights first, then wrap, so no weight is lost.
        """Build the detector with pretrained weights, then add the attention layers."""
        return add_spatial_attention(super().get_model(cfg, weights, verbose))

    # Set by --lr-mult; 1 keeps every weight at the same learning rate.
    lr_mult = 1.0

    def build_optimizer(self, *args, **kwargs):
        """Build the usual optimizer, then give the attention weights their own faster group.

        The attention strength starts at 0 and barely moves at the fine-tuning rate, so its
        group gets lr_mult times that rate and no weight decay. Returns the optimizer.
        """
        optimizer = super().build_optimizer(*args, **kwargs)
        if self.lr_mult == 1.0:
            return optimizer
        attention = [
            p for m in self.model.modules() if isinstance(m, SpatialAttention)
            for p in (m.gamma, m.conv.weight)
        ]
        ids = {id(p) for p in attention}
        for group in optimizer.param_groups:
            group["params"] = [p for p in group["params"] if id(p) not in ids]
        optimizer.add_param_group({
            "params": attention, "lr": optimizer.param_groups[0]["lr"] * self.lr_mult,
            "weight_decay": 0.0, "param_group": "attention",
        })
        print(f"attention group: {len(attention)} tensors at x{self.lr_mult} learning rate")
        return optimizer


def main() -> None:
    """Run the script from the command line."""
    arm, smoke = sys.argv[1], "--smoke" in sys.argv
    if arm not in ("baseline", "attention"):
        raise SystemExit("arm must be 'baseline' or 'attention'")
    name = arm
    if "--lr-mult" in sys.argv:
        AttentionTrainer.lr_mult = float(sys.argv[sys.argv.index("--lr-mult") + 1])
        name = f"{arm}_x{AttentionTrainer.lr_mult:g}"
    # --quick is a short run (5 epochs, a quarter of the data) for both arms alike.
    quick = "--quick" in sys.argv
    if quick:
        name = f"{name}_quick"
    home = Path.home()
    model = YOLO(str(home / "runs/b200/full/weights/best_epoch42.pt"))
    model.train(
        trainer=AttentionTrainer if arm == "attention" else DetectionTrainer,
        data=str(home / "data/processed/merged_dfire_fasdd_fastval.yaml"),
        epochs=1 if smoke else 5 if quick else 10,
        fraction=0.005 if smoke else 0.25 if quick else 1.0,
        close_mosaic=2 if quick else 3,
        optimizer="SGD", lr0=0.002, warmup_epochs=1, seed=0,
        imgsz=640, batch=64, workers=3, device=0, plots=False,
        project=str(home / "runs/attention"), name=f"{name}_smoke" if smoke else name, exist_ok=True,
    )
    print(f"DONE {name}")


if __name__ == "__main__":
    main()
