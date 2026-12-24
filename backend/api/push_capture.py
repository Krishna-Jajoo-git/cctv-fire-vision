"""Frame source for a webcam that the browser captures and uploads.

The backend often runs on a server with no camera. ``PushCapture`` stands in for
``cv2.VideoCapture``, so ``CameraWorker`` handles uploaded frames like any other camera.
"""

import threading
from typing import Any, Optional, Tuple

BROWSER_PREFIX = "browser:"  # source string of a browser camera, e.g. "browser:1a2b3c4d"


def is_browser_source(source: Any) -> bool:
    """Return True if ``source`` names a browser-uploaded camera."""
    return isinstance(source, str) and source.startswith(BROWSER_PREFIX)


class PushCapture:
    """A minimal ``VideoCapture`` look-alike fed by ``push``; only the newest frame is kept."""

    def __init__(self, timeout_sec: float = 1.0) -> None:
        """``timeout_sec`` is how long ``read`` waits for a new frame before failing."""
        self.timeout_sec = timeout_sec
        self._ready = threading.Condition()
        self._frame: Optional[Any] = None
        self._closed = False

    def push(self, frame: Any) -> None:
        """Store a BGR frame ``(H, W, 3)``, replacing any frame not yet read."""
        with self._ready:
            self._frame = frame
            self._ready.notify_all()

    def read(self) -> Tuple[bool, Optional[Any]]:
        """Wait for the next frame. Returns ``(True, frame)``, or ``(False, None)`` on timeout."""
        with self._ready:
            self._ready.wait_for(lambda: self._frame is not None or self._closed, self.timeout_sec)
            frame, self._frame = self._frame, None
        return frame is not None, frame

    def isOpened(self) -> bool:
        """Return True until released."""
        return not self._closed

    def get(self, _prop: int) -> float:
        """Capture properties are unknown for uploaded frames; returns 0."""
        return 0.0

    def set(self, _prop: int, _value: float) -> bool:
        """Capture properties cannot be changed; returns False."""
        return False

    def release(self) -> None:
        """Close the source and wake a waiting ``read``."""
        with self._ready:
            self._closed = True
            self._ready.notify_all()
