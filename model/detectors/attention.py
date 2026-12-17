"""Spatial attention added to the YOLO11s feature maps that feed the detection head."""

import torch
import torch.nn as nn


class SpatialAttention(nn.Module):
    """Runs a wrapped block, then re-weights its output by image location.

    gamma starts at 0, so a freshly wrapped model behaves exactly like the original.
    """

    def __init__(self, block: nn.Module, kernel_size: int = 7) -> None:
        """Set up the object from the given settings."""
        super().__init__()
        self.block = block
        self.conv = nn.Conv2d(2, 1, kernel_size, padding=kernel_size // 2, bias=False)
        self.gamma = nn.Parameter(torch.zeros(1))
        # Ultralytics routes layers through these attributes.
        self.i, self.f, self.type, self.np = block.i, block.f, block.type, block.np

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Return the block output re-weighted by location, same shape (B, C, H, W)."""
        y = self.block(x)
        pooled = torch.cat([y.mean(1, keepdim=True), y.amax(1, keepdim=True)], dim=1)
        return y * (1 + self.gamma * (2 * torch.sigmoid(self.conv(pooled)) - 1))


def add_spatial_attention(detection_model: nn.Module) -> nn.Module:
    """Wrap the P3, P4 and P5 layers that the Detect head reads."""
    layers = detection_model.model
    for index in layers[-1].f:
        if not isinstance(layers[index], SpatialAttention):
            layers[index] = SpatialAttention(layers[index])
    return detection_model
