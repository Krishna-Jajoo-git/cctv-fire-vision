"""Spatiotemporal ConvLSTM head over YOLO11s spatial feature sequences."""

from typing import List, Optional, Tuple

import torch
import torch.nn as nn


class ConvLSTMCell(nn.Module):
    """Single 2D Convolutional LSTM cell."""

    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        kernel_size: int = 3,
    ) -> None:
        super().__init__()
        padding = kernel_size // 2
        self.in_channels = in_channels
        self.hidden_channels = hidden_channels
        self.conv = nn.Conv2d(
            in_channels=in_channels + hidden_channels,
            out_channels=4 * hidden_channels,
            kernel_size=kernel_size,
            padding=padding,
            bias=True,
        )

    def forward(
        self,
        x: torch.Tensor,
        state: Optional[Tuple[torch.Tensor, torch.Tensor]] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """Advance one temporal step.

        Args:
            x: Input tensor of shape (B, C_in, H, W).
            state: Optional tuple (h, c) each of shape (B, C_hidden, H, W).

        Returns:
            Tuple (h_next, c_next) of hidden and cell states.
        """
        batch, _, height, width = x.shape
        if state is None:
            h_cur = torch.zeros(
                batch,
                self.hidden_channels,
                height,
                width,
                device=x.device,
                dtype=x.dtype,
            )
            c_cur = torch.zeros_like(h_cur)
        else:
            h_cur, c_cur = state

        combined = torch.cat([x, h_cur], dim=1)
        gates = self.conv(combined)
        i_gate, f_gate, o_gate, g_gate = torch.chunk(gates, 4, dim=1)

        i = torch.sigmoid(i_gate)
        f = torch.sigmoid(f_gate)
        o = torch.sigmoid(o_gate)
        g = torch.tanh(g_gate)

        c_next = f * c_cur + i * g
        h_next = o * torch.tanh(c_next)
        return h_next, c_next


class TemporalConvLSTM(nn.Module):
    """Multi-layer ConvLSTM classifier for clip-level fire/smoke scoring."""

    def __init__(
        self,
        in_channels: int = 256,
        hidden_channels: int = 64,
        kernel_size: int = 3,
        num_layers: int = 2,
        num_classes: int = 3,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        if num_layers <= 0:
            raise ValueError("num_layers must be positive.")

        self.num_layers = num_layers
        layers: List[ConvLSTMCell] = []
        for idx in range(num_layers):
            layer_in = in_channels if idx == 0 else hidden_channels
            layers.append(
                ConvLSTMCell(
                    in_channels=layer_in,
                    hidden_channels=hidden_channels,
                    kernel_size=kernel_size,
                )
            )
        self.cells = nn.ModuleList(layers)
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.dropout = nn.Dropout(p=dropout)
        self.classifier = nn.Linear(hidden_channels, num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Compute clip-level logits from a sequence of spatial feature maps.

        Args:
            x: Tensor of shape (B, T, C, H, W).

        Returns:
            Logits tensor of shape (B, num_classes).
        """
        if x.ndim != 5:
            raise ValueError(
                f"Expected 5D input (B, T, C, H, W), got shape {tuple(x.shape)}."
            )

        _, time_steps, _, _, _ = x.shape
        states: List[Optional[Tuple[torch.Tensor, torch.Tensor]]] = [
            None
        ] * self.num_layers

        last_hidden: Optional[torch.Tensor] = None
        for t in range(time_steps):
            cur = x[:, t]
            for layer_idx, cell in enumerate(self.cells):
                h_next, c_next = cell(cur, states[layer_idx])
                states[layer_idx] = (h_next, c_next)
                cur = h_next
            last_hidden = cur

        assert last_hidden is not None
        pooled = self.pool(last_hidden).flatten(1)
        return self.classifier(self.dropout(pooled))
