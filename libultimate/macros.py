"""Multi-frame SSBU input macros for PortController and custom policies.

Macros represent deterministic frame-by-frame sequences of :class:`ControllerAction`s
(for example short-hopping, smash attacks, directional air-dodges, shield-grabs, and
recoveries) so bot authors don't need to hand-roll frame counters for common techniques.
"""
from __future__ import annotations

import collections
from dataclasses import dataclass
from typing import Deque, Iterable, List, Optional, Tuple

from .controller import ControllerAction, clamp
from .enums import Button, ControlMode


@dataclass(frozen=True, slots=True)
class MacroStep:
    """One action held for ``frames`` consecutive game frames."""

    action: ControllerAction
    frames: int = 1


class InputMacro:
    """Immutable sequence of :class:`MacroStep`s that expands to per-frame actions."""

    def __init__(self, steps: Iterable[MacroStep], *, name: str = ""):
        self.name = name
        self.steps: Tuple[MacroStep, ...] = tuple(s for s in steps if s.frames > 0)

    def expand(self) -> List[ControllerAction]:
        out: List[ControllerAction] = []
        for step in self.steps:
            act = step.action.normalized()
            for _ in range(step.frames):
                out.append(act)
        return out

    def __len__(self) -> int:
        return sum(s.frames for s in self.steps)

    def __add__(self, other: "InputMacro") -> "InputMacro":
        name = f"{self.name}+{other.name}" if (self.name and other.name) else (self.name or other.name)
        return InputMacro((*self.steps, *other.steps), name=name)


class MacroRunner:
    """FIFO frame queue that plays :class:`InputMacro`s one frame at a time."""

    def __init__(self) -> None:
        self._queue: Deque[ControllerAction] = collections.deque()

    @property
    def active(self) -> bool:
        return bool(self._queue)

    @property
    def remaining(self) -> int:
        return len(self._queue)

    def enqueue(self, macro: InputMacro, *, replace: bool = False) -> None:
        if replace:
            self._queue.clear()
        self._queue.extend(macro.expand())

    def cancel(self) -> None:
        self._queue.clear()

    def next_action(self) -> Optional[ControllerAction]:
        if not self._queue:
            return None
        return self._queue.popleft()


def wait_frames(frames: int = 1, *, stick_x: float = 0.0, stick_y: float = 0.0) -> InputMacro:
    """Hold neutral buttons (and optional stick) for ``frames`` frames."""
    return InputMacro(
        [MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, stick_x, stick_y), max(0, int(frames)))],
        name="wait",
    )


def hold_button(
    button: Button,
    frames: int = 1,
    *,
    stick_x: float = 0.0,
    stick_y: float = 0.0,
    release_frames: int = 1,
) -> InputMacro:
    """Hold ``button`` for ``frames`` frames, then release for ``release_frames`` frames."""
    steps = [
        MacroStep(ControllerAction(ControlMode.OVERRIDE, int(button), stick_x, stick_y), max(1, int(frames))),
    ]
    if release_frames > 0:
        steps.append(MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, stick_x, stick_y), int(release_frames)))
    return InputMacro(steps, name=f"hold_{int(button)}")


def short_hop(direction_x: float = 0.0) -> InputMacro:
    """SSBU 3-frame jumpsquat short hop (2f JUMP press + 1f release)."""
    dx = clamp(float(direction_x))
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.JUMP), dx, 0.0), 2),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, dx, 0.0), 1),
        ],
        name="short_hop",
    )


def full_hop(direction_x: float = 0.0) -> InputMacro:
    """SSBU full hop (5f JUMP hold past 3f jumpsquat + 1f release)."""
    dx = clamp(float(direction_x))
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.JUMP), dx, 0.0), 5),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, dx, 0.0), 1),
        ],
        name="full_hop",
    )


def short_hop_aerial(
    attack_x: float = 0.0,
    attack_y: float = 0.0,
    *,
    drift_x: float = 0.0,
    use_cstick: bool = True,
) -> InputMacro:
    """SSBU rising short-hop aerial macro (JUMP+ATTACK buffer or C-stick aerial)."""
    dx = clamp(float(drift_x))
    ax = clamp(float(attack_x))
    ay = clamp(float(attack_y))
    if use_cstick and (ax != 0.0 or ay != 0.0):
        return InputMacro(
            [
                MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.JUMP), dx, 0.0), 2),
                MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, dx, 0.0, ax, ay), 2),
                MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, dx, 0.0), 1),
            ],
            name="short_hop_aerial",
        )
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.JUMP | Button.ATTACK), ax or dx, ay), 2),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, dx, 0.0), 1),
        ],
        name="short_hop_aerial",
    )


def smash_attack(direction_x: float, direction_y: float = 0.0, *, charge_frames: int = 0) -> InputMacro:
    """Trigger a directional smash attack, optionally holding charge for ``charge_frames``."""
    sx = clamp(float(direction_x))
    sy = clamp(float(direction_y))
    hold = 2 + max(0, int(charge_frames))
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.ATTACK), sx, sy), hold),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, 0.0, 0.0), 1),
        ],
        name="smash_attack",
    )


def tilt_attack(direction_x: float, direction_y: float = 0.0) -> InputMacro:
    """Trigger a tilt attack using C-stick (or neutral jab if direction is zero)."""
    cx = clamp(float(direction_x))
    cy = clamp(float(direction_y))
    if cx == 0.0 and cy == 0.0:
        return hold_button(Button.ATTACK, frames=2, release_frames=1)
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, 0.0, 0.0, cx, cy), 2),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, 0.0, 0.0, 0.0, 0.0), 1),
        ],
        name="tilt_attack",
    )


def up_b_recovery(towards_x: float = 0.0, *, drift_frames: int = 12) -> InputMacro:
    """Up-Special recovery with horizontal drift toward stage center."""
    dx = clamp(float(towards_x))
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.SPECIAL), dx * 0.5, 1.0), 3),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, dx, 0.5), max(1, int(drift_frames))),
        ],
        name="up_b_recovery",
    )


def air_dodge(direction_x: float = 0.0, direction_y: float = 0.0) -> InputMacro:
    """Neutral or directional air-dodge."""
    dx = clamp(float(direction_x))
    dy = clamp(float(direction_y))
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.GUARD), dx, dy), 2),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, dx, dy), 1),
        ],
        name="air_dodge",
    )


def shield_grab() -> InputMacro:
    """Shield for 1 frame then trigger grab out of shield."""
    return InputMacro(
        [
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.GUARD)), 1),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, int(Button.GUARD | Button.GRAB)), 2),
            MacroStep(ControllerAction(ControlMode.OVERRIDE, 0), 1),
        ],
        name="shield_grab",
    )


def dash_dance(cycles: int = 2, *, dash_frames: int = 8) -> InputMacro:
    """Alternate left/right initial dashes for ``cycles`` back-and-forth cycles."""
    steps: List[MacroStep] = []
    n = max(1, int(dash_frames))
    for _ in range(max(1, int(cycles))):
        steps.append(MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, 1.0, 0.0), n))
        steps.append(MacroStep(ControllerAction(ControlMode.OVERRIDE, 0, -1.0, 0.0), n))
    return InputMacro(steps, name="dash_dance")


__all__ = [
    "MacroStep",
    "InputMacro",
    "MacroRunner",
    "wait_frames",
    "hold_button",
    "short_hop",
    "full_hop",
    "short_hop_aerial",
    "smash_attack",
    "tilt_attack",
    "up_b_recovery",
    "air_dodge",
    "shield_grab",
    "dash_dance",
]
