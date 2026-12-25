"""Minimal Gymnasium-style RL loop using libultimate.gym.UltimateEnv.

Install optional extras with:
    pip install -e ".[gym]"
"""
from __future__ import annotations

import numpy as np

import libultimate as ult
from libultimate.gym import ACTION_DIM, UltimateEnv

CONSOLE_CONFIG = ult.ConsoleConfig.discover(
    worker_id=85,
    headless=True,
)

MATCH_CONFIG = ult.MatchConfig(
    p1=ult.Fighter.FOX,
    p2=ult.Fighter.MARIO,
    p1_type="human",
    p2_type="cpu",
    cpu_level=5,
    stage=ult.Stage.FINAL_DESTINATION,
    stocks=3,
)


def main() -> None:
    rng = np.random.default_rng(0)
    env = UltimateEnv(config=CONSOLE_CONFIG, match=MATCH_CONFIG, headless=True)
    try:
        obs, info = env.reset(seed=42)
        total_reward = 0.0
        print("Episode started:", info, "obs shape:", obs.shape)
        while True:
            action = (
                env.action_space.sample()
                if env.action_space is not None
                else rng.uniform(-1.0, 1.0, size=(ACTION_DIM,)).astype(np.float32)
            )
            obs, reward, terminated, truncated, info = env.step(action)
            total_reward += reward
            if terminated or truncated:
                print(f"Episode finished: steps={info.get('steps')} reward={total_reward:.3f} info={info}")
                break
    finally:
        env.close()


if __name__ == "__main__":
    main()
