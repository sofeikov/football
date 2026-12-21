# Copyright 2019 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests of the Gymnasium API: env checker, seeding and render_mode."""

import os
import random
import warnings

from absl.testing import absltest
import gfootball.env as football_env
from gfootball.env import football_action_set
from gfootball.env import football_env as football_env_lib
import gymnasium as gym
from gymnasium.utils import env_checker
import numpy as np

STOCHASTIC_LEVEL = '11_vs_11_stochastic'


def _play(env, seed, steps):
  """Resets the environment and returns the observations of `steps` steps."""
  observation, _ = env.reset(seed=seed)
  observations = [observation]
  actions = np.random.default_rng(0)
  for _ in range(steps):
    action = int(actions.integers(0, env.action_space.n))
    observation, _, terminated, _, _ = env.step(action)
    observations.append(observation)
    if terminated:
      break
  return np.array(observations)


def _create(**kwargs):
  return football_env.create_environment(
      env_name=STOCHASTIC_LEVEL, representation='simple115v2', **kwargs)


class EnvCheckerTest(absltest.TestCase):

  def test_check_env(self):
    """check_env raises an exception if the environment breaks the API."""
    for env_id in ['GFootball-academy_empty_goal_close-simple115v2-v0',
                   'GFootball-11_vs_11_stochastic-simple115-v0',
                   'GFootball-academy_3_vs_1_with_keeper-SMM-v0']:
      env = gym.make(env_id)
      # The render checks need a display. test_render_rgb_array does them.
      env_checker.check_env(env, skip_render_check=True)
      env.close()

  def test_passive_checker_gives_no_warning(self):
    """gymnasium.make adds PassiveEnvChecker. It must stay silent."""
    with warnings.catch_warnings():
      warnings.simplefilter('error')
      env = gym.make('GFootball-academy_empty_goal_close-simple115v2-v0')
      env.reset(seed=1)
      for _ in range(5):
        env.step(football_action_set.action_idle)
      env.close()

  def test_raw_representation_needs_the_checker_off(self):
    """The raw representation has no observation space."""
    env_id = 'GFootball-academy_empty_goal_close-SMM-v0'
    with self.assertRaises(AttributeError):
      gym.make(env_id, representation='raw')
    env = gym.make(env_id, representation='raw', disable_env_checker=True)
    observation, _ = env.reset()
    self.assertIn('ball', observation[0])
    env.close()


class SeedTest(absltest.TestCase):

  def test_seed_gives_the_same_episodes(self):
    env1 = _create()
    env2 = _create()
    # Episodes before the seeded reset must have no effect: env1 has one
    # episode before it and env2 has two.
    env1.reset()
    env2.reset()
    env2.reset()
    first1 = _play(env1, seed=7, steps=60)
    first2 = _play(env2, seed=7, steps=60)
    np.testing.assert_array_equal(first1, first2)
    # reset() without a seed continues the seeded sequence.
    second1 = _play(env1, seed=None, steps=30)
    second2 = _play(env2, seed=None, steps=30)
    np.testing.assert_array_equal(second1, second2)
    # The same seed starts the same sequence again.
    np.testing.assert_array_equal(first1, _play(env1, seed=7, steps=60))
    np.testing.assert_array_equal(second1, _play(env1, seed=None, steps=30))
    env1.close()
    env2.close()

  def test_different_seeds_give_different_episodes(self):
    env = _create()
    a = _play(env, seed=7, steps=60)
    b = _play(env, seed=8, steps=60)
    self.assertFalse(a.shape == b.shape and np.array_equal(a, b))
    env.close()

  def test_seed_sets_engine_seed_and_team_order(self):
    values = []
    for _ in range(4):
      env = _create()
      env.reset(seed=11)
      config = env.unwrapped._config
      seed = config['game_engine_random_seed']
      team_order = config['reverse_team_processing']
      self.assertEqual(bool(seed % 2), team_order)
      values.append((seed, config['episode_number']))
      # The team order stays for the next episodes of the sequence. It is a
      # value of the config and not of one episode, because render() builds
      # an engine from the config in the middle of an episode.
      env.reset()
      self.assertNotEqual(seed, config['game_engine_random_seed'])
      self.assertEqual(team_order, config['reverse_team_processing'])
      self.assertEqual(team_order, config._values['reverse_team_processing'])
      env.close()
    self.assertLen(set(values), 1)

  def test_team_order_of_the_caller_has_priority(self):
    for team_order in (False, True):
      # In the config of a new environment.
      env = _create(
          other_config_options={'reverse_team_processing': team_order})
      # Set after the environment is made.
      env2 = _create()
      env2.unwrapped._config['reverse_team_processing'] = team_order
      env3 = _create()
      env3.unwrapped._config.update({'reverse_team_processing': team_order})
      for e in (env, env2, env3):
        for seed in (11, 12, None):
          e.reset(seed=seed)
          self.assertEqual(
              team_order, e.unwrapped._config['reverse_team_processing'])
        e.close()

  def test_seed_in_config_has_priority(self):
    env = _create(other_config_options={'game_engine_random_seed': 42})
    env.reset(seed=1)
    self.assertEqual(42, env.unwrapped._config['game_engine_random_seed'])
    env.reset()
    self.assertEqual(42, env.unwrapped._config['game_engine_random_seed'])
    env.close()

  def test_no_seed_uses_the_random_module(self):
    env = _create()
    seeds = []
    state = random.getstate()
    try:
      for _ in range(2):
        random.seed(5)
        env.reset()
        seeds.append(env.unwrapped._config['game_engine_random_seed'])
    finally:
      random.setstate(state)
    self.assertEqual(seeds[0], seeds[1])
    env.close()

  def test_render_does_not_change_a_seeded_episode(self):
    """render() in the middle of an episode builds a new engine."""
    if 'UNITTEST_IN_DOCKER' in os.environ:
      # Rendering needs a display.
      return
    state = random.getstate()
    try:
      episodes = []
      for render_at in (None, 20):
        # With this state of the `random` module, the team order of a new
        # environment is not the team order that seed 7 gives.
        random.seed(0)
        env = _create()
        observation, _ = env.reset(seed=7)
        team_order = env.unwrapped._config['reverse_team_processing']
        observations = [observation]
        for step in range(60):
          if step == render_at:
            env.render()
            self.assertEqual(
                team_order, env.unwrapped._config['reverse_team_processing'])
          observation, _, _, _, _ = env.step(
              football_action_set.action_right)
          observations.append(observation)
        env.close()
        episodes.append(np.array(observations))
    finally:
      random.setstate(state)
    np.testing.assert_array_equal(episodes[0], episodes[1])


class RenderModeTest(absltest.TestCase):

  def test_metadata(self):
    metadata = football_env_lib.FootballEnv.metadata
    self.assertEqual(['human', 'rgb_array'], metadata['render_modes'])
    self.assertEqual(10, metadata['render_fps'])
    env = _create()
    self.assertIsNone(env.render_mode)
    self.assertEqual(metadata, env.metadata)
    env.close()

  def test_unknown_render_mode_is_rejected(self):
    with self.assertRaises(ValueError):
      _create(render_mode='ansi')

  def test_render_rgb_array(self):
    if 'UNITTEST_IN_DOCKER' in os.environ:
      # Rendering needs a display.
      return
    env = gym.make('GFootball-academy_empty_goal_close-simple115v2-v0',
                   render_mode='rgb_array')
    self.assertEqual('rgb_array', env.render_mode)
    env.reset(seed=1)
    frame = env.render()
    self.assertEqual((720, 1280, 3), frame.shape)
    self.assertEqual(np.uint8, frame.dtype)
    self.assertGreater(int(frame.max()), 0)
    env.close()
    # With the render checks, the checker makes one environment for each
    # render mode. Only one environment in a process can render, so the
    # environment that is checked has no render mode.
    env = gym.make('GFootball-academy_empty_goal_close-simple115v2-v0')
    env_checker.check_env(env)
    env.close()
    # render=True enables rendering and does not set a render mode. Thus the
    # environments of a vector environment report the same render mode, also
    # if only one of them renders (run_ppo.py --render).
    env = football_env.create_environment(
        env_name='academy_empty_goal_close', render=True)
    self.assertIsNone(env.render_mode)
    env.reset()
    self.assertIsNone(env.render())
    self.assertEqual((720, 1280, 3), env.render(mode='rgb_array').shape)
    env.close()


if __name__ == '__main__':
  absltest.main()
