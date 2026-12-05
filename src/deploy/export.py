"""ONNX and TensorRT export interfaces (Phase 2 handoff stubs)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ExportConfig:
    """Configuration for exporting spatial/temporal models."""

    onnx_opset: int = 17
    dynamic_axes: bool = True
    fp16: bool = False


def export_onnx(
    model: Any,
    path: Path,
    dummy_input: Any = None,
    config: ExportConfig = ExportConfig(),
) -> Path:
    """Export a PyTorch model to ONNX format.

    Phase 2 handoff stub: raises NotImplementedError in Phase 1.
    """
    raise NotImplementedError("export_onnx is a Phase 2 handoff stub.")


def build_tensorrt_engine(
    onnx_path: Path,
    engine_path: Path,
    fp16: bool = False,
) -> Path:
    """Compile an ONNX graph into a TensorRT engine for edge CCTV inference."""
    raise NotImplementedError("build_tensorrt_engine is a Phase 2 handoff stub.")
