"""Turn a camera's onboarding answers into gate and alarm settings for that place."""

import math
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

ENVIRONMENTS = ("indoor", "outdoor")
ROUTINE = ("none", "flame", "smoke", "both")
SENSITIVITY = ("low", "normal", "high")
MAX_NOTIFY_STAGE = 2  # detection is never switched off: growth always alerts
_EPS = 1e-9  # keeps 0.6 * 5 from rounding up to 4 frames


@dataclass(frozen=True)
class CameraAnswers:
    """What the user told us about the place a camera watches.

    ``place`` is free text (matched against ``place_to_preset``; unknown values and
    "other" use the balanced preset). ``environment`` is ``indoor`` or ``outdoor``.
    ``routine`` says which of flame or smoke is normal there. ``sensitivity`` is
    ``low``, ``normal`` or ``high``.
    """

    place: str = "other"
    environment: str = "indoor"
    routine: str = "none"
    sensitivity: str = "normal"

    def __post_init__(self) -> None:
        """Reject values outside the allowed answers.

        Raises:
            ValueError: If environment, routine or sensitivity is not allowed.
        """
        for field, value, allowed in (
            ("environment", self.environment, ENVIRONMENTS),
            ("routine", self.routine, ROUTINE),
            ("sensitivity", self.sensitivity, SENSITIVITY),
        ):
            if value not in allowed:
                raise ValueError(f"{field} must be one of {allowed}, got {value!r}")


@dataclass(frozen=True)
class LocationProfile:
    """Settings derived for one camera. Gate values are in frames, not seconds."""

    preset: str
    n_of_m_window: int
    n_of_m_required: int
    fire_threshold: float
    smoke_threshold: float
    growth_factor: float
    escalation_hold_frames: int
    fire_notify_stage: int
    smoke_notify_stage: int

    def gate_overrides(self) -> Dict[str, Any]:
        """Return the ``decision_gate`` keys this profile replaces.

        Returns:
            A mapping to merge over the ``decision_gate`` config before building a
            ``PersistenceGate``. Other gate settings keep their configured values.
        """
        return {
            "n_of_m_window": self.n_of_m_window,
            "n_of_m_required": self.n_of_m_required,
            "fire_threshold": self.fire_threshold,
            "smoke_threshold": self.smoke_threshold,
        }

    def notify_stage(self, active_class: Optional[str]) -> int:
        """Return the stage at which ``active_class`` first sends a phone alarm.

        Args:
            active_class: ``"fire"``, ``"smoke"`` or None.

        Returns:
            1 or 2. Anything that is not fire or smoke notifies at stage 1.
        """
        if active_class == "fire":
            return self.fire_notify_stage
        if active_class == "smoke":
            return self.smoke_notify_stage
        return 1


def _clamp(value: float, low: float, high: float) -> float:
    """Return ``value`` limited to ``[low, high]``."""
    return max(low, min(high, value))


def resolve_profile(
    answers: CameraAnswers, cfg: Mapping[str, Any], sample_fps: float
) -> LocationProfile:
    """Pick and adjust a preset from the onboarding answers.

    Order: the place chooses a preset; an outdoor camera on the balanced preset
    moves to the outdoor one; sensitivity scales time and thresholds; high
    sensitivity makes both classes alert at once; then anything the user called
    routine waits for growth. The result is clamped so no setting can disable
    detection.

    Args:
        answers: The user's answers for this camera.
        cfg: The ``location_profiles`` section of ``config.yaml``.
        sample_fps: Frames sampled per second (``data.sample_fps``), used to turn
            seconds into frames.

    Returns:
        The settings for this camera.

    Raises:
        ValueError: If the config has no preset for the chosen place.
    """
    presets = cfg["presets"]
    adjust = cfg["adjustments"]
    place = answers.place.strip().lower().replace(" ", "_")
    name = cfg.get("place_to_preset", {}).get(place, "balanced")
    if answers.environment == "outdoor" and name == "balanced":
        name = "outdoor"  # sunlight, fog and dust matter even where the place is unknown
    if name not in presets:
        raise ValueError(f"no preset named {name!r} in location_profiles.presets")
    base = presets[name]

    observation = float(base["observation_sec"])
    delta = 0.0
    fire_stage = int(base["fire_notify_stage"])
    smoke_stage = int(base["smoke_notify_stage"])

    if answers.sensitivity == "high":
        observation *= adjust["high_sensitivity"]["observation_scale"]
        delta = adjust["high_sensitivity"]["threshold_delta"]
        fire_stage = smoke_stage = 1  # early signs are wanted, so alert at once
    elif answers.sensitivity == "low":
        observation *= adjust["low_sensitivity"]["observation_scale"]
        delta = adjust["low_sensitivity"]["threshold_delta"]

    if answers.routine != "none":
        observation *= adjust["observation_scale_if_routine"]
        if answers.routine in ("flame", "both"):
            fire_stage = int(adjust["routine_notify_stage"])
        if answers.routine in ("smoke", "both"):
            smoke_stage = int(adjust["routine_notify_stage"])

    low, high = float(adjust["min_threshold"]), float(adjust["max_threshold"])
    observation = _clamp(observation, 1.0, float(adjust["max_observation_sec"]))
    window = max(3, math.ceil(observation * sample_fps - _EPS))
    required = _clamp(math.ceil(window * float(base["required_ratio"]) - _EPS), 2, window)
    hold = max(1, math.ceil(float(base["escalation_hold_sec"]) * sample_fps - _EPS))

    return LocationProfile(
        preset=name,
        n_of_m_window=window,
        n_of_m_required=int(required),
        fire_threshold=round(_clamp(float(base["fire_threshold"]) + delta, low, high), 4),
        smoke_threshold=round(_clamp(float(base["smoke_threshold"]) + delta, low, high), 4),
        growth_factor=float(base["growth_factor"]),
        escalation_hold_frames=hold,
        fire_notify_stage=int(_clamp(fire_stage, 1, MAX_NOTIFY_STAGE)),
        smoke_notify_stage=int(_clamp(smoke_stage, 1, MAX_NOTIFY_STAGE)),
    )
