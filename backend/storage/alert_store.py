"""Where confirmed alerts are kept. Swap the backend without touching detection."""

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

from backend.api.schemas import AlertEventSchema

logger = logging.getLogger(__name__)


class AlertStore(Protocol):
    """Alertstore."""
    def add(self, alert: AlertEventSchema) -> None: ...

    def recent(self) -> List[AlertEventSchema]: ...


class MemoryAlertStore:
    """Keeps the newest ``limit`` alerts until the process stops."""

    def __init__(self, limit: int = 500) -> None:
        """Set up the object from the given settings."""
        self.limit = limit
        self._alerts: List[AlertEventSchema] = []
        self._lock = threading.Lock()

    def add(self, alert: AlertEventSchema) -> None:
        """Store one confirmed alert."""
        with self._lock:
            self._alerts.append(alert)
            del self._alerts[: -self.limit]

    def recent(self) -> List[AlertEventSchema]:
        """Return the stored alerts, oldest first."""
        with self._lock:
            return list(self._alerts)


class JsonlAlertStore(MemoryAlertStore):
    """Also appends each alert to a file, so alerts survive a restart."""

    def __init__(self, path: Path, limit: int = 500) -> None:
        """Set up the object from the given settings."""
        super().__init__(limit)
        self.path = path
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
                try:
                    super().add(AlertEventSchema(**json.loads(line)))
                except ValueError:
                    logger.warning("Skipping an unreadable alert line in %s", path)

    def add(self, alert: AlertEventSchema) -> None:
        """Store one confirmed alert."""
        super().add(alert)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(alert.model_dump_json() + "\n")
        except OSError:
            logger.exception("Could not write the alert to %s", self.path)


def build_alert_store(cfg: Dict[str, Any], override: Optional[str] = None) -> AlertStore:
    """Build the store named by ``override`` or ``storage.backend`` (local or memory)."""
    backend = (override or cfg.get("backend") or "local").lower()
    if backend == "memory":
        return MemoryAlertStore()
    if backend == "local":
        return JsonlAlertStore(Path(cfg.get("path", "outputs/alert_events.jsonl")))
    raise ValueError(f"Unknown storage backend: {backend}")
