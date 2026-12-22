"""Measures the speed of the environment.

Runs random actions and prints the number of environment steps per second (the
median of 5 runs), the time of a step outside the engine and the time of a
reset. Compare two versions on the same machine with no other work, and pin the
process to the same CPU (docker run --cpuset-cpus 0).
"""
import random
import statistics
import time

from absl import logging

from gfootball.env import create_environment
from gfootball.env.football_env import FootballEnv

STEPS = 1000
CASES = [
    # Scenario, representation, stacked, controlled players of each team.
    ('11_vs_11_stochastic', 'raw', False, 1, 0),
    ('11_vs_11_stochastic', 'simple115v2', False, 1, 0),
    ('11_vs_11_stochastic', 'extracted', True, 1, 0),
    ('11_vs_11_stochastic', 'raw', False, 11, 11),
    ('academy_3_vs_1_with_keeper', 'extracted', True, 1, 0),
    ('academy_empty_goal_close', 'extracted', True, 1, 0),
]

logging.set_verbosity(logging.WARNING)
print(f'{"scenario":28}{"observation":20}{"players":>8}{"steps/s":>9}'
      f'{"Python us/step":>16}{"reset ms":>10}')
for level, representation, stacked, left, right in CASES:
    env = create_environment(
        env_name=level, representation=representation, stacked=stacked,
        number_of_left_players_agent_controls=left,
        number_of_right_players_agent_controls=right)
    football_env = env.unwrapped
    assert isinstance(football_env, FootballEnv)
    core = football_env._env
    speeds, python_times, reset_times = [], [], []
    for run in range(5):
        rng = random.Random(run)
        env.reset(seed=run)
        step_time = engine_time = 0.0
        core._steps_time = 0.0
        for _ in range(STEPS):
            action = [rng.randrange(19) for _ in range(left + right)]
            start = time.perf_counter()
            _, _, terminated, _, _ = env.step(action)
            step_time += time.perf_counter() - start
            if terminated:
                # reset() clears the time that the engine used.
                engine_time += core._steps_time
                start = time.perf_counter()
                env.reset()
                reset_times.append(time.perf_counter() - start)
        engine_time += core._steps_time
        speeds.append(STEPS / step_time)
        python_times.append((step_time - engine_time) / STEPS)
    if not reset_times:
        for _ in range(20):
            start = time.perf_counter()
            env.reset()
            reset_times.append(time.perf_counter() - start)
    env.close()
    observation = representation + (' (stacked)' if stacked else '')
    print(f'{level:28}{observation:20}{left + right:>8}'
          f'{statistics.median(speeds):>9.0f}'
          f'{statistics.median(python_times) * 1e6:>16.0f}'
          f'{statistics.median(reset_times) * 1e3:>10.1f}')
