"""Controller interfaces: libmelee-style PortController plus low-level ActionPacket builder."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, List, Optional, Union

from .enums import ActionFlags, Button, ControlMode, Port, Stick
from .gamestate import (
    ACTION_PACKET_SIZE,
    IPC_ACTION_MAGIC,
    IPC_VERSION,
    NUM_PORTS,
    _ACTION_HEADER_STRUCT,
    _PORT_ACTION_STRUCT,
)

if TYPE_CHECKING:
    from .console import Console
    from .macros import InputMacro, MacroRunner


def clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def _resolve_button(button: Union[Button, int, str]) -> int:
    if isinstance(button, str):
        key = button.strip().upper()
        if not hasattr(Button, key):
            raise ValueError(f"unknown button name: {button!r}")
        return int(getattr(Button, key))
    return int(button) & int(Button.ALL)


def _validate_port(port: Union[Port, int]) -> Port:
    idx = int(port)
    if idx < 0 or idx >= NUM_PORTS:
        raise ValueError(f"port must be Port.P1 (0) or Port.P2 (1), got {port!r}")
    return Port(idx)


@dataclass(slots=True)
class ControllerAction:
    """One port's logical ControlModule override payload.

    Stick axes use signed ``[-1.0, +1.0]`` coordinates with ``(0.0, 0.0)`` as neutral.
    """

    mode: int = ControlMode.OVERRIDE
    buttons: int = Button.NONE
    stick_x: float = 0.0
    stick_y: float = 0.0
    cstick_x: float = 0.0
    cstick_y: float = 0.0

    def normalized(self) -> "ControllerAction":
        return ControllerAction(
            mode=int(self.mode),
            buttons=int(self.buttons) & int(Button.ALL),
            stick_x=clamp(float(self.stick_x)),
            stick_y=clamp(float(self.stick_y)),
            cstick_x=clamp(float(self.cstick_x)),
            cstick_y=clamp(float(self.cstick_y)),
        )

    @classmethod
    def passthrough(cls) -> "ControllerAction":
        return cls(mode=ControlMode.PASSTHROUGH)

    def with_buttons(self, **kwargs: bool) -> "ControllerAction":
        """Return a copy with button bits set/cleared from keyword flags."""
        bits = int(self.buttons)
        for name, value in kwargs.items():
            bit = _resolve_button(name)
            if value:
                bits |= bit
            else:
                bits &= ~bit
        return ControllerAction(
            self.mode,
            bits & int(Button.ALL),
            self.stick_x,
            self.stick_y,
            self.cstick_x,
            self.cstick_y,
        )


class PortController:
    """libmelee-style stateful controller bound to one player port (P1 or P2).

    Inputs persist across frames until changed or cleared via :meth:`release_all` or
    :meth:`passthrough`. Stick values use signed ``[-1.0, +1.0]`` with ``(0.0, 0.0)``
    as neutral (unlike libmelee's GameCube ``[0.0, 1.0]`` range).

    Example::

        p1 = console.controller(Port.P1)
        while (state := console.step()) is not None:
            p1.release_all()
            if state.in_game:
                p1.tilt_analog(Stick.MAIN, 1.0, 0.0)
                p1.press_button(Button.ATTACK)
            p1.flush()
    """

    def __init__(self, console: Optional["Console"] = None, port: Union[Port, int] = Port.P1):
        self.port: Port = _validate_port(port)
        self.console: Optional["Console"] = console
        self._action: ControllerAction = ControllerAction.passthrough()
        self._macros: Optional["MacroRunner"] = None
        if console is not None:
            console._register_controller(self)

    @property
    def has_macro(self) -> bool:
        """True if a queued multi-frame :class:`InputMacro` still has frames remaining."""
        return self._macros is not None and self._macros.active

    def queue_macro(self, macro: "InputMacro", *, replace: bool = False) -> "PortController":
        """Enqueue a multi-frame :class:`InputMacro` to execute via :meth:`step_macro`."""
        if self._macros is None:
            from .macros import MacroRunner
            self._macros = MacroRunner()
        self._macros.enqueue(macro, replace=replace)
        return self

    def cancel_macro(self) -> "PortController":
        """Clear any queued multi-frame macro steps."""
        if self._macros is not None:
            self._macros.cancel()
        return self

    def step_macro(self) -> bool:
        """Apply the next queued macro frame to this controller (returns True if applied)."""
        if self._macros is None:
            return False
        act = self._macros.next_action()
        if act is None:
            return False
        self._action = act
        return True

    @property
    def current(self) -> ControllerAction:
        """Snapshot of the currently staged action for this port."""
        return self._action.normalized()

    @property
    def is_passthrough(self) -> bool:
        return int(self._action.mode) == int(ControlMode.PASSTHROUGH)

    def press_button(self, button: Union[Button, int, str]) -> "PortController":
        """Hold ``button`` on this port (switches port to OVERRIDE mode)."""
        self._action.mode = int(ControlMode.OVERRIDE)
        self._action.buttons = (int(self._action.buttons) | _resolve_button(button)) & int(Button.ALL)
        return self

    def release_button(self, button: Union[Button, int, str]) -> "PortController":
        """Release ``button`` on this port."""
        self._action.buttons = int(self._action.buttons) & ~_resolve_button(button)
        return self

    def tilt_analog(self, stick: Union[Stick, int], x: float, y: float) -> "PortController":
        """Tilt ``Stick.MAIN`` or ``Stick.C`` to ``(x, y)`` in ``[-1.0, +1.0]``."""
        self._action.mode = int(ControlMode.OVERRIDE)
        cx, cy = clamp(float(x)), clamp(float(y))
        st = Stick(int(stick))
        if st == Stick.MAIN:
            self._action.stick_x = cx
            self._action.stick_y = cy
        elif st == Stick.C:
            self._action.cstick_x = cx
            self._action.cstick_y = cy
        else:
            raise ValueError(f"unsupported stick: {stick!r}")
        return self

    def tilt_analog_unit(self, stick: Union[Stick, int], x: float, y: float) -> "PortController":
        """Tilt ``stick`` along the unit vector in direction ``(x, y)``."""
        mag = math.hypot(float(x), float(y))
        if mag < 1e-9:
            return self.tilt_analog(stick, 0.0, 0.0)
        return self.tilt_analog(stick, float(x) / mag, float(y) / mag)

    def tilt_main(self, x: float, y: float) -> "PortController":
        """Shorthand for ``tilt_analog(Stick.MAIN, x, y)``."""
        return self.tilt_analog(Stick.MAIN, x, y)

    def tilt_cstick(self, x: float, y: float) -> "PortController":
        """Shorthand for ``tilt_analog(Stick.C, x, y)``."""
        return self.tilt_analog(Stick.C, x, y)

    def simple_press(
        self,
        x: float,
        y: float,
        button: Optional[Union[Button, int, str]] = None,
    ) -> "PortController":
        """Release all inputs, tilt the main stick to ``(x, y)``, and optionally press ``button``."""
        self.release_all()
        self.tilt_main(x, y)
        if button is not None:
            self.press_button(button)
        return self

    def release_all(self) -> "PortController":
        """Set neutral sticks and no buttons while remaining in OVERRIDE mode."""
        self._action = ControllerAction(mode=int(ControlMode.OVERRIDE))
        return self

    def passthrough(self) -> "PortController":
        """Hand control of this port back to the game (human / built-in CPU)."""
        self._action = ControllerAction.passthrough()
        return self

    def set_action(self, action: Optional[ControllerAction]) -> "PortController":
        """Directly replace this port's staged :class:`ControllerAction`."""
        self._action = (action or ControllerAction.passthrough()).normalized()
        return self

    def to_action(self) -> ControllerAction:
        """Return a normalized copy of this port's :class:`ControllerAction`."""
        return self._action.normalized()

    def flush(self, flags: Union[ActionFlags, int] = ActionFlags.NONE) -> bool:
        """Commit this port's staged input to the connected :class:`Console`.

        When a single :class:`PortController` is attached to the console, this immediately
        sends the 56-byte ``ActionPacket`` for the current frame. When both P1 and P2
        controllers are attached, the packet is sent once both ports have flushed.

        Returns ``True`` if the packet was transmitted to the engine on this call.
        """
        if self.console is None:
            raise RuntimeError("PortController is not attached to a Console")
        return self.console._flush_port(self.port, self._action.normalized(), flags=flags)

    def disconnect(self) -> None:
        """Detach this controller from its console."""
        if self.console is not None:
            self.console._unregister_controller(self)
            self.console = None


class Controller:
    """Builds and parses the 56-byte two-port ``ActionPacket`` for P1/P2."""

    def __init__(self, p1: Optional[ControllerAction] = None, p2: Optional[ControllerAction] = None):
        self.players: List[ControllerAction] = [
            p1.normalized() if p1 is not None else ControllerAction.passthrough(),
            p2.normalized() if p2 is not None else ControllerAction.passthrough(),
        ]

    def set(self, port: Union[Port, int], action: Optional[ControllerAction]) -> None:
        idx = int(_validate_port(port))
        self.players[idx] = (action or ControllerAction.passthrough()).normalized()

    def set_passthrough(self, port: Optional[Union[Port, int]] = None) -> None:
        if port is None:
            for i in range(NUM_PORTS):
                self.players[i] = ControllerAction.passthrough()
        else:
            self.set(port, ControllerAction.passthrough())

    def override(
        self,
        port: Union[Port, int],
        *,
        buttons: int = 0,
        stick_x: float = 0.0,
        stick_y: float = 0.0,
        cstick_x: float = 0.0,
        cstick_y: float = 0.0,
    ) -> None:
        self.set(
            port,
            ControllerAction(ControlMode.OVERRIDE, buttons, stick_x, stick_y, cstick_x, cstick_y),
        )

    def press(self, port: Union[Port, int], *button_names: Union[Button, int, str]) -> None:
        idx = int(_validate_port(port))
        bits = 0
        for b in button_names:
            bits |= _resolve_button(b)
        self.players[idx].buttons |= bits
        self.players[idx].mode = int(ControlMode.OVERRIDE)

    def release(self, port: Union[Port, int], *button_names: Union[Button, int, str]) -> None:
        idx = int(_validate_port(port))
        bits = 0
        for b in button_names:
            bits |= _resolve_button(b)
        self.players[idx].buttons &= ~bits

    def to_bytes(self, frame: int = 0, flags: int = ActionFlags.NONE) -> bytes:
        hdr = _ACTION_HEADER_STRUCT.pack(
            IPC_ACTION_MAGIC,
            IPC_VERSION,
            ACTION_PACKET_SIZE,
            int(frame) & 0xFFFFFFFF,
            int(flags) & 0xFFFFFFFF,
        )
        parts = [hdr]
        for action in self.players[:NUM_PORTS]:
            a = action.normalized()
            parts.append(
                _PORT_ACTION_STRUCT.pack(
                    int(a.mode) & 0xFF,
                    int(a.buttons) & int(Button.ALL),
                    a.stick_x,
                    a.stick_y,
                    a.cstick_x,
                    a.cstick_y,
                )
            )
        data = b"".join(parts)
        assert len(data) == ACTION_PACKET_SIZE
        return data

    @classmethod
    def from_bytes(cls, raw: bytes) -> "Controller":
        if len(raw) != ACTION_PACKET_SIZE:
            raise ValueError(f"ActionPacket must be {ACTION_PACKET_SIZE} bytes, got {len(raw)}")
        magic, version, size, _frame, _flags = _ACTION_HEADER_STRUCT.unpack_from(raw, 0)
        if magic != IPC_ACTION_MAGIC or version != IPC_VERSION or size != ACTION_PACKET_SIZE:
            raise ValueError("bad ActionPacket header")
        off = _ACTION_HEADER_STRUCT.size
        actions = []
        for i in range(NUM_PORTS):
            mode, buttons, sx, sy, csx, csy = _PORT_ACTION_STRUCT.unpack_from(
                raw, off + i * _PORT_ACTION_STRUCT.size
            )
            actions.append(ControllerAction(mode, buttons & int(Button.ALL), sx, sy, csx, csy))
        return cls(actions[0], actions[1])

    @classmethod
    def passthrough_packet(cls, frame: int = 0, flags: int = ActionFlags.NONE) -> bytes:
        return cls().to_bytes(frame, flags)


def make_action_packet(
    frame: int,
    p1: Optional[ControllerAction] = None,
    p2: Optional[ControllerAction] = None,
    flags: int = ActionFlags.NONE,
) -> bytes:
    return Controller(p1, p2).to_bytes(frame, flags)


__all__ = [
    "clamp",
    "ControllerAction",
    "PortController",
    "Controller",
    "make_action_packet",
]
