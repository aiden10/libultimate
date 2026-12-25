"""Tests for PortController (libmelee-style) and low-level Controller."""
from __future__ import annotations

import math
import pytest

import libultimate as ult


def test_port_controller_inputs_and_clamping():
    p1 = ult.PortController(console=None, port=ult.Port.P1)
    assert p1.is_passthrough

    p1.tilt_analog(ult.Stick.MAIN, 2.5, -3.0)
    assert not p1.is_passthrough
    act = p1.to_action()
    assert act.stick_x == pytest.approx(1.0)
    assert act.stick_y == pytest.approx(-1.0)

    p1.press_button(ult.Button.ATTACK).press_button("shield")
    assert p1.to_action().buttons == int(ult.Button.ATTACK | ult.Button.GUARD)

    p1.release_button(ult.Button.A)
    assert p1.to_action().buttons == int(ult.Button.GUARD)

    p1.tilt_analog_unit(ult.Stick.C, 3.0, 4.0)
    act = p1.to_action()
    assert act.cstick_x == pytest.approx(0.6)
    assert act.cstick_y == pytest.approx(0.8)
    assert math.hypot(act.cstick_x, act.cstick_y) == pytest.approx(1.0)

    p1.simple_press(-0.5, 1.0, ult.Button.SPECIAL)
    act = p1.to_action()
    assert act.buttons == int(ult.Button.SPECIAL)
    assert act.stick_x == pytest.approx(-0.5)
    assert act.stick_y == pytest.approx(1.0)
    assert act.cstick_x == pytest.approx(0.0)
    assert act.cstick_y == pytest.approx(0.0)

    p1.release_all()
    act = p1.to_action()
    assert act.mode == int(ult.ControlMode.OVERRIDE)
    assert act.buttons == 0
    assert act.stick_x == 0.0

    p1.passthrough()
    assert p1.is_passthrough


def test_port_controller_requires_console_for_flush():
    p1 = ult.PortController(console=None, port=ult.Port.P1)
    with pytest.raises(RuntimeError, match="not attached"):
        p1.flush()


def test_controller_press_release_and_validation():
    ctrl = ult.Controller()
    ctrl.press(ult.Port.P2, "attack", ult.Button.GRAB)
    assert ctrl.players[1].mode == int(ult.ControlMode.OVERRIDE)
    assert ctrl.players[1].buttons == int(ult.Button.ATTACK | ult.Button.GRAB)
    ctrl.release(ult.Port.P2, "grab")
    assert ctrl.players[1].buttons == int(ult.Button.ATTACK)

    with pytest.raises(ValueError, match="port"):
        ctrl.set(2, None)
