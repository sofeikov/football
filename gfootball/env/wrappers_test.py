# Copyright 2019 Google LLC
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


"""Tests for gym wrappers."""

import shutil
import tempfile

import gymnasium as gym
import numpy as np
from absl.testing import absltest
import gfootball.env as football_env
from gfootball.env import test_conditions
from gfootball.env import wrappers


class _RenderRecordingEnv(gym.Env):
  """Minimal env whose render() takes a mode, like FootballEnv."""
  observation_space = gym.spaces.Box(low=0, high=1, shape=(1,))
  action_space = gym.spaces.Discrete(1)

  def render(self, mode='human'):
    return 'rendered:' + mode


class RenderForwardingTest(absltest.TestCase):

  def test_render_mode_reaches_env_through_wrappers(self):
    env = _RenderRecordingEnv()
    env = wrappers._RewardWrapper(env)
    env = wrappers._ObservationWrapper(env)
    env = wrappers._Wrapper(env)
    self.assertEqual('rendered:rgb_array', env.render(mode='rgb_array'))
    self.assertEqual('rendered:rgb_array', env.render('rgb_array'))
    self.assertEqual('rendered:human', env.render())


class PeriodicDumpWriterTest(absltest.TestCase):
  """Tests of create_environment(dump_frequency=N) with N more than 1."""

  _DISABLED = {
      'write_video': False,
      'dump_full_episodes': False,
      'dump_scores': False,
  }

  def _logdir(self):
    # absltest's create_tempdir() needs parsed absl flags, which pytest does
    # not give.
    path = tempfile.mkdtemp(prefix='gfootball_test_')
    self.addCleanup(shutil.rmtree, path, ignore_errors=True)
    return path

  def _dump_config(self, env):
    env_config = env.unwrapped._config
    return {key: env_config[key] for key in self._DISABLED}

  def _check_dump_settings(self, env):
    """Episodes 0 and 2 have the dump settings of the caller, episode 1 none."""
    requested = {
        'write_video': False,
        'dump_full_episodes': True,
        'dump_scores': True,
    }
    env.reset()
    self.assertEqual(self._dump_config(env), requested)
    env.reset()
    self.assertEqual(self._dump_config(env), self._DISABLED)
    env.reset()
    self.assertEqual(self._dump_config(env), requested)

  def test_dump_settings_change_with_the_episode_number(self):
    env = football_env.create_environment(
        env_name='academy_empty_goal_close',
        write_full_episode_dumps=True,
        write_goal_dumps=True,
        logdir=self._logdir(),
        dump_frequency=2)
    self._check_dump_settings(env)
    env.close()

  def test_scenario_with_multiagent_to_single_agent_wrapper(self):
    """The scenario controls all players, the agent controls one player.

    create_environment then puts MultiAgentToSingleAgent between FootballEnv
    and PeriodicDumpWriter.
    """
    env = football_env.create_environment(
        env_name='tests.multiagent_wrapper',
        number_of_left_players_agent_controls=1,
        write_full_episode_dumps=True,
        write_goal_dumps=True,
        logdir=self._logdir(),
        dump_frequency=2)
    self._check_dump_settings(env)
    env.close()


class MultiAgentToSingleAgentTest(absltest.TestCase):

  def test_step_accepts_a_sample_of_the_action_space(self):
    """With one controlled player the action is one number or a list."""
    env = football_env.create_environment(
        env_name='tests.multiagent_wrapper',
        number_of_left_players_agent_controls=1)
    self.assertIsInstance(env.action_space, gym.spaces.Discrete)
    env.reset()
    for action in (0, np.int64(0), np.array(0), np.array([0]), [0],
                   env.action_space.sample()):
      observation, _, _, _, _ = env.step(action)
      self.assertIn(observation, env.observation_space)
    env.close()

  def test_step_with_two_controlled_players(self):
    env = football_env.create_environment(
        env_name='tests.multiagent_wrapper',
        number_of_left_players_agent_controls=1,
        number_of_right_players_agent_controls=1)
    env.reset()
    observation, _, _, _, _ = env.step(env.action_space.sample())
    self.assertIn(observation, env.observation_space)
    env.close()


class SingleAgentWrapperTest(absltest.TestCase):

  def test_consistent_observation_and_action(self):
    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-SMM-v0',
        number_of_left_players_agent_controls=1)

    self.assertEqual(
        gym.spaces.Box(low=0, high=255, shape=(72, 96, 4), dtype=np.uint8),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((72, 96, 4), obs.shape)
    env.close()

    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-SMM-v0',
        number_of_left_players_agent_controls=2)

    self.assertEqual(
        gym.spaces.Box(low=0, high=255, shape=(2, 72, 96, 4), dtype=np.uint8),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((2, 72, 96, 4), obs.shape)
    env.close()

  def test_consistent_observation_and_action_stacked(self):
    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-SMM-v0',
        number_of_left_players_agent_controls=1,
        stacked=True)

    self.assertEqual(
        gym.spaces.Box(low=0, high=255, shape=(72, 96, 16), dtype=np.uint8),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((72, 96, 16), obs.shape)
    env.close()

    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-SMM-v0',
        number_of_left_players_agent_controls=2,
        stacked=True)

    self.assertEqual(
        gym.spaces.Box(low=0, high=255, shape=(2, 72, 96, 16), dtype=np.uint8),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((2, 72, 96, 16), obs.shape)
    env.close()

  @test_conditions.needs_display
  def test_consistent_observation_and_action_pixels(self):
    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-Pixels-v0',
        number_of_left_players_agent_controls=1,
        render=True)

    self.assertEqual(
        gym.spaces.Box(low=0, high=255, shape=(72, 96, 3), dtype=np.uint8),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((72, 96, 3), obs.shape)
    env.close()

    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-Pixels-v0',
        number_of_left_players_agent_controls=2,
        render=True)

    self.assertEqual(
        gym.spaces.Box(low=0, high=255, shape=(2, 72, 96, 3), dtype=np.uint8),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((2, 72, 96, 3), obs.shape)
    env.close()

  def test_consistent_observation_and_action_floats(self):
    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-simple115-v0',
        number_of_left_players_agent_controls=1)

    self.assertEqual(
        gym.spaces.Box(
            low=-np.inf, high=np.inf, shape=(115,), dtype=np.float32),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((115,), obs.shape)
    env.close()

    env = gym.make(
        'gfootball:GFootball-11_vs_11_easy_stochastic-simple115-v0',
        number_of_left_players_agent_controls=2)

    self.assertEqual(
        gym.spaces.Box(
            low=-np.inf, high=np.inf, shape=(2, 115), dtype=np.float32),
        env.observation_space)

    env.reset()
    obs, _, _, _, _ = env.step(env.action_space.sample())
    self.assertEqual((2, 115), obs.shape)
    env.close()

if __name__ == '__main__':
  absltest.main()
