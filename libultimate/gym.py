"""Optional Gymnasium-compatible RL environment wrapper around :class:`libultimate.Console`.

Install optional dependencies with::

    pip install libultimate[gym]

Works cleanly with Stable-Baselines3, CleanRL, and custom RL loops while keeping core
``libultimate`` zero-dependency.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Tuple, Union

try:
    import numpy as np
except ImportError as exc:  # pragma: no cover - optional extra
    raise ImportError(
        "libultimate.gym requires numpy (and optionally gymnasium). "
        "Install with: pip install libultimate[gym]"
    ) from exc

try:
    import gymnasium as gym
    from gymnasium import spaces

    _EnvBase: type = gym.Env
    HAS_GYMNASIUM = True
except ImportError:  # pragma: no cover - optional extra
    gym = None  # type: ignore[assignment]
    spaces = None  # type: ignore[assignment]
    _EnvBase = object
    HAS_GYMNASIUM = False

from .config import ConsoleConfig
from .console import Console
from .controller import Controller, ControllerAction, clamp
from .enums import Button, ControlMode, Port
from .gamestate import GameState
from .match import MatchConfig

OBS_DIM = 36
ACTION_DIM = 9  # [stick_x, stick_y, cstick_x, cstick_y, atk, spc, jmp, grd, grb]


def encode_observation(state: GameState, port: Union[Port, int] = Port.P1) -> np.ndarray:
    """Encode a :class:`GameState` into a normalized 36-D float32 observation vector.

    Layout:
      * 0..15:  self fighter features
      * 16..31: opponent fighter features
      * 32..35: relative features ``[dx/100, dy/100, dist/100, self_edge_dist/100]``
    """
    me = state.player(port)
    opp = state.opponent(port)
    out = np.zeros((OBS_DIM,), dtype=np.float32)

    for offset, p in ((0, me), (16, opp)):
        out[offset + 0] = p.x / 100.0
        out[offset + 1] = p.y / 100.0
        out[offset + 2] = p.vx
        out[offset + 3] = p.vy
        out[offset + 4] = p.percent / 100.0
        out[offset + 5] = p.shield_hp / 50.0
        out[offset + 6] = p.stocks / 3.0
        out[offset + 7] = p.jumps_left / 2.0
        out[offset + 8] = float(p.facing)
        out[offset + 9] = 1.0 if p.grounded else 0.0
        out[offset + 10] = 1.0 if p.offstage else 0.0
        out[offset + 11] = 1.0 if p.invincible else 0.0
        out[offset + 12] = 1.0 if p.in_hitstun else 0.0
        out[offset + 13] = 1.0 if p.is_shielding else 0.0
        out[offset + 14] = min(float(p.status_frame), 120.0) / 60.0
        out[offset + 15] = 1.0 if p.can_cancel else 0.0

    dx = opp.x - me.x
    dy = opp.y - me.y
    out[32] = dx / 100.0
    out[33] = dy / 100.0
    out[34] = float(np.hypot(dx, dy)) / 100.0
    edge = me.distance_to_edge
    out[35] = (edge / 100.0) if edge is not None else 0.0
    return out


def decode_action(action: Any) -> ControllerAction:
    """Convert a Gymnasium action (9-float vector, dict, or ControllerAction) to ControllerAction."""
    if isinstance(action, ControllerAction):
        return action.normalized()
    if isinstance(action, dict):
        sticks = np.asarray(action.get("sticks", (0.0, 0.0, 0.0, 0.0)), dtype=np.float32).reshape(-1)
        btns = np.asarray(action.get("buttons", (0, 0, 0, 0, 0)), dtype=np.float32).reshape(-1)
        mask = 0
        for i in range(min(5, len(btns))):
            if btns[i] > 0.5:
                mask |= 1 << i
        return ControllerAction(
            mode=ControlMode.OVERRIDE,
            buttons=mask & int(Button.ALL),
            stick_x=clamp(float(sticks[0])) if len(sticks) > 0 else 0.0,
            stick_y=clamp(float(sticks[1])) if len(sticks) > 1 else 0.0,
            cstick_x=clamp(float(sticks[2])) if len(sticks) > 2 else 0.0,
            cstick_y=clamp(float(sticks[3])) if len(sticks) > 3 else 0.0,
        )
    vec = np.asarray(action, dtype=np.float32).reshape(-1)
    if vec.size != ACTION_DIM:
        raise ValueError(f"expected action of length {ACTION_DIM}, got shape {vec.shape}")
    mask = 0
    for i in range(5):
        if vec[4 + i] > 0.0:
            mask |= 1 << i
    return ControllerAction(
        mode=ControlMode.OVERRIDE,
        buttons=mask & int(Button.ALL),
        stick_x=clamp(float(vec[0])),
        stick_y=clamp(float(vec[1])),
        cstick_x=clamp(float(vec[2])),
        cstick_y=clamp(float(vec[3])),
    )


def default_reward(
    prev: Optional[GameState],
    curr: GameState,
    port: Union[Port, int] = Port.P1,
) -> float:
    """Simple stock + damage-delta dense shaping reward."""
    if prev is None:
        return 0.0
    p = Port(int(port))
    me_prev, opp_prev = prev.player(p), prev.opponent(p)
    me, opp = curr.player(p), curr.opponent(p)

    reward = 0.0
    dmg_dealt = max(0.0, float(opp.percent) - float(opp_prev.percent))
    dmg_taken = max(0.0, float(me.percent) - float(me_prev.percent))
    reward += 0.01 * dmg_dealt - 0.01 * dmg_taken

    if opp.stocks < opp_prev.stocks:
        reward += 1.0 * (opp_prev.stocks - opp.stocks)
    if me.stocks < me_prev.stocks:
        reward -= 1.0 * (me_prev.stocks - me.stocks)

    if curr.is_results and curr.winner_port in (0, 1):
        reward += 0.5 if curr.winner_port == int(p) else -0.5
    return float(reward)


class UltimateEnv(_EnvBase):
    """Gymnasium-compatible single-agent SSBU environment driven by :class:`Console`.

    Supports both launching OpenSmash automatically on ``reset()`` and attaching to an
    already-configured ``console_factory`` (for custom worker pools or offline mock tests).
    """

    metadata = {"render_modes": ["human", "none"]}

    def __init__(
        self,
        config: Optional[ConsoleConfig] = None,
        match: Optional[MatchConfig] = None,
        *,
        agent_port: Union[Port, int] = Port.P1,
        opponent_policy: Optional[Callable[[GameState], Optional[ControllerAction]]] = None,
        obs_fn: Callable[[GameState, Port], np.ndarray] = encode_observation,
        reward_fn: Callable[[Optional[GameState], GameState, Port], float] = default_reward,
        max_steps: int = 25_200,
        headless: bool = True,
        console_factory: Optional[Callable[[ConsoleConfig, MatchConfig], Console]] = None,
        require_gymnasium: bool = False,
    ):
        if require_gymnasium and not HAS_GYMNASIUM:  # pragma: no cover
            raise ImportError("gymnasium is required; install with: pip install libultimate[gym]")
        self.config = (config or ConsoleConfig.discover()).replace()
        self.match = (match or MatchConfig()).replace()
        self.agent_port = Port(int(agent_port))
        self.opp_port = self.agent_port.opponent
        self.opponent_policy = opponent_policy
        self.obs_fn = obs_fn
        self.reward_fn = reward_fn
        self.max_steps = int(max_steps)
        self.headless = bool(headless)
        self._console_factory = console_factory

        self._console: Optional[Console] = None
        self._prev_state: Optional[GameState] = None
        self._last_state: Optional[GameState] = None
        self._steps: int = 0

        if HAS_GYMNASIUM and spaces is not None:
            self.observation_space = spaces.Box(
                low=-np.inf, high=np.inf, shape=(OBS_DIM,), dtype=np.float32
            )
            self.action_space = spaces.Box(
                low=-1.0, high=1.0, shape=(ACTION_DIM,), dtype=np.float32
            )
        else:
            self.observation_space = None
            self.action_space = None

    def _start_console(self, match: MatchConfig) -> Console:
        if self._console_factory is not None:
            return self._console_factory(self.config, match)
        console = Console(self.config)
        console.run(match=match, headless=self.headless)
        console.connect()
        return console

    def reset(
        self,
        *,
        seed: Optional[int] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        if HAS_GYMNASIUM and hasattr(super(), "reset"):
            super().reset(seed=seed)  # type: ignore[misc]
        self.close()
        match = self.match.replace(seed=seed) if seed is not None else self.match.replace()
        if options and "match" in options:
            match = options["match"]

        self._console = self._start_console(match)
        self._prev_state = None
        self._last_state = None
        self._steps = 0

        # Fast-forward menus/countdown with passthrough until first IN_GAME frame
        while True:
            st = self._console.step(auto_flush=False)
            if st is None:
                raise RuntimeError("IPC disconnected before match reached IN_GAME")
            if st.in_game:
                self._last_state = st
                obs = self.obs_fn(st, self.agent_port)
                return obs, {"frame": st.frame, "match_id": st.match_id, "stage_id": st.stage_id}
            self._console.send(Controller())

    def step(self, action: Any) -> Tuple[np.ndarray, float, bool, bool, Dict[str, Any]]:
        if self._console is None or self._last_state is None:
            raise RuntimeError("call reset() before step()")

        ctrl = Controller()
        ctrl.set(self.agent_port, decode_action(action))
        if self.opponent_policy is not None:
            opp_act = self.opponent_policy(self._last_state)
            if opp_act is not None:
                ctrl.set(self.opp_port, opp_act)
        self._console.send(ctrl)

        self._prev_state = self._last_state
        nxt = self._console.step(auto_flush=False)
        self._steps += 1

        if nxt is None:
            obs = self.obs_fn(self._prev_state, self.agent_port)
            return obs, 0.0, False, True, {"disconnected": True, "steps": self._steps}

        self._last_state = nxt
        reward = self.reward_fn(self._prev_state, nxt, self.agent_port)
        terminated = bool(nxt.is_results)
        truncated = (not terminated) and (self._steps >= self.max_steps)
        obs = self.obs_fn(nxt, self.agent_port)
        info: Dict[str, Any] = {
            "frame": nxt.frame,
            "match_id": nxt.match_id,
            "winner_port": nxt.winner_port,
            "steps": self._steps,
        }
        if terminated or truncated:
            self._console.stop()
        return obs, reward, terminated, truncated, info

    def close(self) -> None:
        if self._console is not None:
            self._console.stop()
            self._console = None
        self._prev_state = None
        self._last_state = None


__all__ = [
    "HAS_GYMNASIUM",
    "OBS_DIM",
    "ACTION_DIM",
    "encode_observation",
    "decode_action",
    "default_reward",
    "UltimateEnv",
]
