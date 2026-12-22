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

import os
import shutil
import tempfile
from unittest import mock

import gymnasium as gym
import numpy as np
from absl.testing import absltest
import gfootball.env as football_env
from gfootball.env import football_action_set
from gfootball.env import observation_preprocessing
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


class MarkPointsTest(absltest.TestCase):

  def test_image_types(self):
    points = [-1.0, 0.0, 0.5, 0.2]
    expected = np.zeros((72, 96), dtype=np.uint8)
    observation_preprocessing.mark_points(expected, points)
    self.assertEqual(int((expected == 255).sum()), 2)
    image = np.zeros((72, 96), dtype=np.float32)
    observation_preprocessing.mark_points(image, points)
    np.testing.assert_array_equal(image, expected)


class ConcatenateChannelsTest(absltest.TestCase):

  def test_same_result_as_numpy(self):
    rng = np.random.default_rng(1)
    for shape in ((6, 5, 4), (2, 6, 5, 4), (6, 5, 1), (6, 5, 3), (6, 5, 8),
                  (4,)):
      for dtype in (np.uint8, np.float32, np.float64):
        arrays = [
            rng.integers(0, 256, shape).astype(dtype) for _ in range(4)]
        # Also arrays that are not contiguous.
        for images in (arrays, [a[::-1] for a in arrays]):
          result = wrappers._concatenate_channels(images)
          np.testing.assert_array_equal(
              result, np.concatenate(images, axis=-1))
          self.assertEqual(result.dtype, dtype)


class DumpDirectoryTest(absltest.TestCase):

  def _play_episode(self, **kwargs):
    """Plays one episode and returns the paths of the dumps."""
    env = football_env.create_environment(
        env_name='academy_empty_goal_close', write_full_episode_dumps=True,
        **kwargs)
    env.reset()
    done = False
    while not done:
      _, _, done, _, info = env.step(football_action_set.action_right)
    env.close()
    return [dump['dump'] for dump in info['dumps']]

  def test_default_directory(self):
    """Without a logdir, the dumps go to the temp directory, not to '/'."""
    with tempfile.TemporaryDirectory() as directory:
      with mock.patch.object(tempfile, 'tempdir', directory):
        dumps = self._play_episode()
      self.assertLen(dumps, 1)
      self.assertEqual(os.path.join(directory, 'dumps'),
                       os.path.dirname(dumps[0]))
      self.assertTrue(os.path.exists(dumps[0]))

  def test_logdir(self):
    with tempfile.TemporaryDirectory() as directory:
      logdir = os.path.join(directory, 'new', 'logs')
      dumps = self._play_episode(logdir=logdir)
      self.assertLen(dumps, 1)
      self.assertEqual(logdir, os.path.dirname(dumps[0]))
      self.assertTrue(os.path.exists(dumps[0]))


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

  def _check_state_round_trip(self, **kwargs):
    """The steps after set_state() are equal to the steps after get_state()."""
    env = football_env.create_environment(
        env_name='tests.multiagent_wrapper', **kwargs)
    env.action_space.seed(1)
    env.reset(seed=1)
    for _ in range(20):
      env.step(env.action_space.sample())
    state = env.get_state()
    actions = [env.action_space.sample() for _ in range(30)]
    first = [env.step(action) for action in actions]
    # The designated player can be different now from that in the state.
    env.set_state(state)
    second = [env.step(action) for action in actions]
    for (obs1, reward1, *_), (obs2, reward2, *_) in zip(first, second):
      np.testing.assert_array_equal(obs1, obs2)
      np.testing.assert_array_equal(reward1, reward2)
    env.close()

  def test_get_state_and_set_state(self):
    self._check_state_round_trip(number_of_left_players_agent_controls=1)

  def test_get_state_and_set_state_with_two_players_and_wrappers(self):
    self._check_state_round_trip(
        number_of_left_players_agent_controls=1,
        number_of_right_players_agent_controls=1,
        rewards='scoring,checkpoints', stacked=True, dump_frequency=2)

  def test_set_state_updates_the_controlled_player(self):
    """step() must use the raw observations of the restored state."""
    env = football_env.create_environment(
        env_name='tests.multiagent_wrapper',
        number_of_left_players_agent_controls=1)
    env.reset(seed=1)
    wrapper = env
    while not isinstance(wrapper, wrappers.MultiAgentToSingleAgent):
      wrapper = wrapper.env

    def designated():
      return [observation['designated']
              for observation in wrapper._observation]

    before = designated()
    state = env.get_state()
    for _ in range(300):
      env.step(football_action_set.action_builtin_ai)
      if designated() != before:
        break
    self.assertNotEqual(designated(), before)
    env.set_state(state)
    self.assertEqual(designated(), before)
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
