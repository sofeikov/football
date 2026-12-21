"""Level 0 smoke test: prove the GRF Gym loop runs end-to-end, headless.

Creates an environment, inspects spaces, resets, and drives random actions
through several episodes. Success = it runs N steps without crashing and the
observation/space shapes are consistent.
"""
import numpy as np
from gfootball.env import create_environment

env = create_environment(
    env_name='academy_empty_goal_close',
    representation='simple115v2',
    rewards='scoring,checkpoints',
    number_of_left_players_agent_controls=1,
)
print('action_space      :', env.action_space)
print('observation_space :', env.observation_space)

obs, _ = env.reset()
print('reset obs shape   :', np.asarray(obs).shape)

np.random.seed(0)
episodes, ep_reward, ep_steps = 0, 0.0, 0
for i in range(1000):
    action = env.action_space.sample()
    obs, reward, terminated, truncated, info = env.step(action)
    done = terminated or truncated
    ep_reward += float(reward)
    ep_steps += 1
    if done:
        episodes += 1
        print(f'  episode {episodes}: steps={ep_steps} cum_reward={ep_reward:.3f} '
              f'info_keys={sorted(info.keys())}')
        obs, _ = env.reset()
        ep_reward, ep_steps = 0.0, 0
        if episodes >= 3:
            break

print('SMOKE OK: stepped', i + 1, 'frames across', episodes,
      'episode(s); final obs shape', np.asarray(obs).shape)
env.close()
