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


"""Football environment E2E test."""

from absl.testing import parameterized
from collections.abc import Iterable
from multiprocessing import pool
from multiprocessing import Queue
import gfootball
import os
import platform
import sys
import random
import shutil
import tempfile
import threading
import types
import atexit
import unittest
from unittest import mock
import zlib
from absl.testing import absltest
import cv2

from gfootball.env import config
from gfootball.env import football_action_set
from gfootball.env import football_env
from gfootball.env import scenario_builder
from gfootball.env import script_helpers
from gfootball.env import test_conditions
from gfootball_engine import e_PlayerRole, e_Team
import numpy as np
import psutil

# GFOOTBALL_FAST_TESTS=1 makes the two long tests (test_setstate and
# test_symmetry) run 10 steps, not 3000. Use it for a quick local check only.
fast_run = os.environ.get('GFOOTBALL_FAST_TESTS') == '1'


# test___render_agrees_with_reference compares a rendered frame with this
# image. The image has one pixel for each block of 40 x 40 pixels of the frame.
_RENDER_REFERENCE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'testdata',
    'render_reference.png')
_RENDER_REFERENCE_SHAPE = (18, 32)  # Rows and columns of blocks.
# Largest permitted mean difference of the block colours (range 0 to 255).
# Measured values for the frame of the test: 0.24 with Mesa software rendering
# (the renderer that recorded the image), 0.81 with an Intel GPU.
# Measured values for other frames, with Mesa software rendering: 1.9 for the
# frame 5 steps later, 3.7 for the frame 10 steps later, 4.1 or more for
# other scenarios, 5.2 with left and right exchanged, 10.3 upside down, 19
# with red and blue exchanged, 87 for a black frame.
# The test finds a broken or a different picture. It does not find a small
# change of the scene: the frames 5 and 10 steps before give 1.2 and 1.4.
_RENDER_TOLERANCE = 1.5


def block_means(frame, shape=_RENDER_REFERENCE_SHAPE):
  """Returns the mean colour of each block of the frame (rows, columns, 3)."""
  rows, columns = shape
  height, width, channels = frame.shape
  blocks = frame.reshape(rows, height // rows, columns, width // columns,
                         channels)
  return blocks.astype(np.float64).mean(axis=(1, 3))


def observation_hash(observation, hash_value = 0):
  for obs in observation:
    for key, value in sorted(obs.items()):
      hash_value = zlib.adler32(key.encode(), hash_value)
      hash_value = zlib.adler32(np.ascontiguousarray(value).tobytes(),
                                hash_value)
  return hash_value


def compute_hash(env, actions):
  """Computes hash of observations returned by environment for a given scenario.

  Args:
    env: environment
    actions: number of actions

  Returns:
    hash
  """
  o, _ = env.reset()
  hash_value = observation_hash(o)
  done = False
  step = 0
  while not done:
    o, _, done, _, _ = env.step(step % actions)
    hash_value = observation_hash(o, hash_value)
    step += 1
    if step >= 200:
      break
  return hash_value


def run_scenario(cfg, queue, actions, render=False, validation=True):
  env = football_env.FootballEnv(cfg)
  if render:
    env.render()
  obs, _ = env.reset()
  queue.put(obs)
  if validation:
    # Otherwise the following error is generated on Windows:
    #  OverflowError: Python int too large to convert to C long
    # The number can be also derived by
    #  import struct
    #  end = 2 ** (struct.Struct('l').size * 8 - 1) - 1
    end = 999999999999999 if platform.system() != 'Windows' else 2147483647
    env.tracker_setup(0, end)
  done = False
  step = 0
  while not done:
    if isinstance(actions, Iterable):
      if step >= len(actions):
        break
      action = actions[step]
    else:
      action = actions.get()
      if action is None:
        break
    step += 1
    if isinstance(action, Iterable):
      obs, _, done, _, _ = env.step(action)
    else:
      obs, _, done, _, _ = env.step([action, action])
    queue.put(obs)
  queue.put(None)
  env.close()


def normalize_observation(o):
  if o['ball'][0] == -0:
    o['ball'][0] = 0
  if o['ball'][1] == -0:
    o['ball'][1] = 0
  if o['ball_direction'][0] == -0:
    o['ball_direction'][0] = 0
  if o['ball_direction'][1] == -0:
    o['ball_direction'][1] = 0


class FootballEnvTest(parameterized.TestCase):

  def compare_observations(self, l1, l2):
    for o1, o2 in zip(l1, l2):
      if 'frame' in o1 and 'frame' not in o2:
        del o1['frame']
      elif 'frame' in o2 and 'frame' not in o1:
        del o2['frame']
      normalize_observation(o1)
      normalize_observation(o2)
      o1 = str(tuple(sorted(o1.items())))
      o2 = str(tuple(sorted(o2.items())))
      self.assertEqual(o1, o2)

  def test___control_all_players(self):
    """Validate MultiAgentToSingleAgent wrapper and control_all_players flag."""
    try:
      gfootball.env.create_environment(
          env_name='tests.multiagent_wrapper',
          rewards='checkpoints,scoring',
          number_of_left_players_agent_controls=2)
    except AssertionError:
      pass
    else:
      self.assertTrue(False)

    env = gfootball.env.create_environment(
        env_name='tests.multiagent_wrapper',
        rewards='checkpoints,scoring',
        representation='simple115v2',
        number_of_left_players_agent_controls=11,
        number_of_right_players_agent_controls=11)
    obs, _ = env.reset()
    self.assertLen(obs, 22)
    self.assertIn(obs, env.observation_space)

    env = gfootball.env.create_environment(
        env_name='tests.multiagent_wrapper',
        rewards='checkpoints,scoring',
        number_of_left_players_agent_controls=11,
        number_of_right_players_agent_controls=0)
    obs, _ = env.reset()
    self.assertLen(obs, 11)
    self.assertIn(obs, env.observation_space)

    env = gfootball.env.create_environment(
        env_name='tests.multiagent_wrapper',
        rewards='checkpoints,scoring',
        representation='simple115v2',
        number_of_left_players_agent_controls=0,
        number_of_right_players_agent_controls=11)
    obs, _ = env.reset()
    self.assertLen(obs, 11)
    self.assertIn(obs, env.observation_space)

    env = gfootball.env.create_environment(
        env_name='tests.multiagent_wrapper',
        rewards='checkpoints,scoring',
        number_of_left_players_agent_controls=1,
        number_of_right_players_agent_controls=1)
    obs, _ = env.reset()
    self.assertLen(obs, 2)
    self.assertIn(obs, env.observation_space)

    env = gfootball.env.create_environment(
        env_name='tests.multiagent_wrapper',
        rewards='checkpoints,scoring',
        number_of_left_players_agent_controls=1)
    obs, _ = env.reset()
    self.assertEqual(np.shape(obs), (72, 96, 4))
    self.assertIn(obs, env.observation_space)
    obs, _, _, _, _ = env.step([football_action_set.action_left])
    self.assertEqual(np.shape(obs), (72, 96, 4))
    env = gfootball.env.create_environment(
        env_name='tests.multiagent_wrapper',
        rewards='checkpoints,scoring',
        representation='raw',
        number_of_left_players_agent_controls=1,
        number_of_right_players_agent_controls=1)
    obs, _ = env.reset()
    self.assertLen(obs, 2)
    self.assertEqual(obs[0]['sticky_actions'][0], 0)
    self.assertEqual(obs[1]['sticky_actions'][4], 0)
    obs, _, _, _, _ = env.step(
        [football_action_set.action_idle, football_action_set.action_idle])
    obs, _, _, _, _ = env.step(
        [football_action_set.action_left, football_action_set.action_right])
    self.assertLen(obs, 2)
    self.assertEqual(obs[0]['sticky_actions'][0], 1)
    self.assertEqual(obs[1]['sticky_actions'][4], 1)

  def test_score_empty_goal(self):
    """Score on an empty goal."""
    cfg = config.Config()

    env = football_env.FootballEnv(cfg)
    cfg['level'] = 'academy_empty_goal'
    last_o = env.reset()[0][0]
    for _ in range(120):
      o, reward, done, _, _ = env.step(football_action_set.action_right)
      o = o[0]
      if done:
        self.assertEqual(reward, 1)
        break
      self.assertFalse(done)
      self.assertGreaterEqual(o['ball'][0], last_o['ball'][0] - 0.01)
      self.assertGreaterEqual(
          o['left_team'][o['active']][0],
          last_o['left_team'][last_o['active']][0] - 0.01)
      last_o = o
    self.assertTrue(done)
    env.close()

  def test_second_half(self):
    """Test second half feature."""
    cfg = config.Config()
    cfg['level'] = 'tests.second_half'
    env = football_env.FootballEnv(cfg)
    for _ in range(5):
      o, _, done, _, _ = env.step(football_action_set.action_idle)
      self.assertFalse(done)
      self.assertAlmostEqual(o[0]['left_team'][o[0]['active']][0], 0, delta=0.1)
    for _ in range(6):
      self.assertFalse(done)
      o, _, done, _, _ = env.step(football_action_set.action_idle)
      self.assertAlmostEqual(
          o[0]['left_team'][o[0]['active']][0], -0.5, delta=0.1)
    self.assertTrue(done)
    env.close()

  @test_conditions.needs_display
  def test___render_agrees_with_reference(self):
    """Make sure rendering is not broken.

    Different renderers (GPU drivers, Mesa software rendering) give different
    pixels for the same scene, so the test compares mean colours of blocks
    with a tolerance, not a hash of the pixels.

    To record the image again, run this test with
    GFOOTBALL_WRITE_RENDER_REFERENCE=1 and a writable source directory (in
    Docker: mount the checkout on /gfootball and use
    --user "$(id -u):$(id -g)").
    """
    cfg = config.Config({
        'level': 'tests.11_vs_11_hard_deterministic',
    })
    env = football_env.FootballEnv(cfg)
    env.render()
    o, _ = env.reset()
    for _ in range(10):
      o, _, _, _, _ = env.step(football_action_set.action_right)
    env.close()
    frame = o[0]['frame']
    self.assertEqual(frame.shape, (720, 1280, 3))
    actual = block_means(frame)
    if os.environ.get('GFOOTBALL_WRITE_RENDER_REFERENCE') == '1':
      image = np.rint(actual).astype(np.uint8)
      self.assertTrue(
          cv2.imwrite(_RENDER_REFERENCE,
                      cv2.cvtColor(image, cv2.COLOR_RGB2BGR)))
    reference = cv2.imread(_RENDER_REFERENCE)
    assert reference is not None, _RENDER_REFERENCE
    expected = cv2.cvtColor(reference, cv2.COLOR_BGR2RGB).astype(np.float64)
    self.assertLess(np.abs(actual - expected).mean(), _RENDER_TOLERANCE)

  # The hash values agree with one GPU and one driver only. The Linux value
  # (4000732293) was removed: it agreed neither with Mesa software rendering
  # nor with Mesa on an Intel GPU. On Linux,
  # test___render_agrees_with_reference does this check.
  @unittest.skipUnless(
      platform.system() in ('Windows', 'Darwin'),
      'The pixel hash is recorded for Windows and macOS only.')
  @test_conditions.needs_display
  def test___render(self):
    """Make sure rendering is not broken."""
    cfg = config.Config({
        'level': 'tests.11_vs_11_hard_deterministic',
    })
    env = football_env.FootballEnv(cfg)
    env.render()
    o, _ = env.reset()
    hash_value = observation_hash(o)
    for _ in range(10):
      o, _, _, _, _ = env.step(football_action_set.action_right)
      hash_value = observation_hash(o, hash_value)
    expected_hash_value = None
    if platform.system() == 'Windows':
      # On Windows we may have to check four possible values:
      #  for each of architectures (32 or 64 bits)
      #    what SDK was used (latest or from Visual Studio 2017)
      #  We will check only two values once we start using windows-latest VM again
      if sys.maxsize > 2 ** 32:  # x64
        expected_hash_value = 683941870 if hash_value != 3676773624 else 3676773624
      else:  # x86
        expected_hash_value = 1490754124 if hash_value != 2808421794 else 2808421794
    elif platform.system() == 'Darwin':
      expected_hash_value = 1865563121
    self.assertEqual(hash_value, expected_hash_value)
    env.close()

  @test_conditions.needs_display
  def test_dynamic_render(self):
    """Verifies dynamic render support."""
    cfg = config.Config({
        'level': 'tests.11_vs_11_hard_deterministic',
    })
    env = football_env.FootballEnv(cfg)
    o, _ = env.reset()
    for _ in range(10):
      o, _, _, _, _ = env.step(football_action_set.action_right)
      self.assertNotIn('frame', o[0])
      env.render()
      self.assertIn('frame', env.observation()[0])
      self.compare_observations(o, env.observation())
      o, _, _, _, _ = env.step(football_action_set.action_right)
      self.assertIn('frame', env.observation()[0])
      env.disable_render()
      self.compare_observations(o, env.observation())
    env.close()

  def test_different_action_formats(self):
    """Verify different action formats are accepted."""
    cfg = config.Config()
    env = football_env.FootballEnv(cfg)
    env.reset()
    env.step(football_action_set.action_right)
    env.step([football_action_set.action_right])
    env.step(np.array([football_action_set.action_right]))
    env.step(np.array(football_action_set.action_right))
    env.close()

  def test_multi_instance(self):
    """Validates that two instances of the env can run in the same thread."""

    def run_episode():
      cfg = config.Config({
          'level': 'tests.11_vs_11_hard_deterministic'
      })
      env = football_env.FootballEnv(cfg)
      actions = len(football_action_set.get_action_set(cfg))
      hash_value = compute_hash(env, actions)
      env.close()
      return hash_value

    tpool = pool.ThreadPool(processes=2)
    atexit.register(tpool.close)
    run1 = tpool.apply_async(run_episode)
    run2 = tpool.apply_async(run_episode)
    self.assertEqual(run1.get(), run2.get())

  @test_conditions.needs_display
  def test_multi_render(self):
    """Only one rendering instance allowed at a time."""
    cfg = config.Config({})
    env1 = football_env.FootballEnv(cfg)
    env1.render()
    env1.reset()

    env2 = football_env.FootballEnv(cfg)
    try:
      env2.render()
    except AssertionError:
      env1.close()
      env2.close()
      # It is still possible to render.
      env3 = football_env.FootballEnv(cfg)
      env3.reset()
      env3.close()
      return
    assert False, 'Exception expected'

  def test_scenarios_are_at_least_loading(self):
    cfg = config.Config()
    for level in scenario_builder.all_scenarios():
      cfg['level'] = level
      cfg.ScenarioConfig()

  def memory_usage(self):
    process = psutil.Process(os.getpid())
    return process.memory_info().rss

  @test_conditions.needs_display
  def test__memory_usage(self):
    """Make sure memory usage is low when not recording videos."""
    # In the upstream test order this test was the first one, so that the
    # other tests had no effect on the memory usage. With pytest-xdist the
    # order is not fixed.
    cfg = config.Config({'write_video': False})
    env = football_env.FootballEnv(cfg)
    env.render()
    env.reset()
    initial_memory = self.memory_usage()
    for _ in range(100):
      _, _, _, _, _ = env.step(football_action_set.action_right)
    memory_usage = self.memory_usage() - initial_memory
    env.close()
    self.assertGreaterEqual(10000000, memory_usage)

  def test_player_order_invariant(self):
    """Checks that environment behaves the same regardless of players order."""
    players = ['agent:right_players=1', 'lazy:left_players=11']
    cfg = config.Config({
        'level': 'tests.11_vs_11_hard_deterministic',
        'players': players
    })
    env = football_env.FootballEnv(cfg)
    actions = len(football_action_set.get_action_set(cfg))
    hash_value1 = compute_hash(env, actions)
    players = [players[1], players[0]]
    cfg = config.Config({
        'level': 'tests.11_vs_11_hard_deterministic',
        'players': players
    })
    env = football_env.FootballEnv(cfg)
    hash_value2 = compute_hash(env, actions)
    self.assertEqual(hash_value1, hash_value2)
    env.close()

  @parameterized.parameters(range(1))
  def test_setstate(self, seed):
    """Checks setState functionality."""
    cfg1 = config.Config({
        'level': 'tests.symmetric',
        'game_engine_random_seed': seed,
        'reverse_team_processing': False
    })
    cfg2 = config.Config({
        'level': 'tests.symmetric',
        'game_engine_random_seed': seed + 10,
        'reverse_team_processing': False
    })
    env1 = football_env.FootballEnv(cfg1)
    env2 = football_env.FootballEnv(cfg2)
    initial_obs, _ = env1.reset()
    env2.reset()
    initial_state = env1.get_state()
    env2.set_state(initial_state)
    random.seed(seed)
    actions = len(football_action_set.get_action_set(cfg1))
    first_action = random.randint(0, actions - 1)
    first_obs, _, _, _, _ = env1.step(first_action)
    _, _, _, _, _ = env2.step(first_action)
    step = 0
    limit = 10 if fast_run else 3000
    while step < limit:
      step += 1
      action = random.randint(0, actions - 1)
      if step % 10 == 0:
        env2.set_state(initial_state)
        self.compare_observations(initial_obs, env2.observation())
        env2.step(first_action)
        self.compare_observations(first_obs, env2.observation())
        env2.set_state(env1.get_state())
      self.compare_observations(env1.observation(), env2.observation())
      _, _, done1, _, _ = env1.step(action)
      _, _, done2, _, _ = env2.step(action)
      self.assertEqual(done1, done2)
      if done1:
        break
    env1.close()
    env2.close()

  @parameterized.parameters(range(1))
  def test_symmetry(self, seed):
    """Checks game symmetry."""
    cfg1 = config.Config({
        'level': 'tests.symmetric',
        'game_engine_random_seed': seed,
        'players': ['agent:left_players=1,right_players=1'],
        'reverse_team_processing': False,
    })
    cfg2 = config.Config({
        'level': 'tests.symmetric',
        'game_engine_random_seed': seed,
        'players': ['agent:left_players=1,right_players=1'],
        'reverse_team_processing': True,
    })
    random.seed(seed)
    action_cnt = len(football_action_set.get_action_set(cfg1))
    actions = [random.randint(0, action_cnt - 1) for _ in range(10 if fast_run else 3000)]
    queue1 = Queue()
    thread1 = threading.Thread(
        target=run_scenario, args=(cfg1, queue1, actions))
    thread1.start()
    queue2 = Queue()
    thread2 = threading.Thread(
        target=run_scenario, args=(cfg2, queue2, actions))
    thread2.start()
    while True:
      o1 = queue1.get()
      o2 = queue2.get()
      if not o1 or not o2:
        self.assertEqual(o1, o2)
        break
      self.compare_observations(o1[:1], o2[1:])
      self.compare_observations(o2[:1], o1[1:])
    thread1.join()
    thread2.join()

  @parameterized.parameters((1, 'left', True), (0, 'right', True),
                            (1, 'left', False), (0, 'right', False))
  def test_offside(self, episode, team2, reverse):
    cfg = config.Config({
        'level': 'tests.offside_test',
        'players': [f'agent:{team2}_players=1'],
        'episode_number': episode,
        'reverse_team_processing': reverse,
    })
    env = football_env.FootballEnv(cfg)
    env.reset()
    o, _, done, _, _ = env.step(football_action_set.action_long_pass)
    done = False
    while not done and o[0]['right_team'][1][0] == 0:
      o, _, done, _, _ = env.step(football_action_set.action_idle)
    self.assertAlmostEqual(o[0]['ball'][0], 0.6, delta=0.4)
    self.assertAlmostEqual(o[0]['right_team'][0][0], 0.6, delta=0.4)
    self.assertAlmostEqual(o[0]['right_team'][1][0], 0.6, delta=0.4)
    self.assertAlmostEqual(o[0]['left_team'][0][0], -0.6, delta=0.4)
    self.assertAlmostEqual(o[0]['left_team'][1][0], -0.6, delta=0.4)
    env.close()

  @parameterized.parameters((0, 1, True), (1, -1, True), (0, 1, False),
                            (1, -1, False))
  def test_corner(self, episode, factor, reverse):
    cfg = config.Config({
        'level': 'tests.corner_test',
        'players': ['agent:left_players=1,right_players=1'],
        'episode_number': episode,
        'reverse_team_processing': reverse,
    })
    env = football_env.FootballEnv(cfg)
    o, _ = env.reset()
    done = False
    while not done:
      o, _, done, _, _ = env.step([football_action_set.action_left,
                                football_action_set.action_left])
    self.assertAlmostEqual(o[0]['ball'][0], -0.95 * factor, delta=0.1)
    self.assertAlmostEqual(o[0]['ball'][1], 0.4 * factor, delta=0.1)
    self.assertAlmostEqual(o[0]['right_team'][0][0], 1, delta=0.1)
    self.assertAlmostEqual(o[0]['right_team'][1][0], -0.95 * factor, delta=0.1)
    self.assertAlmostEqual(o[0]['left_team'][0][0], -0.95, delta=0.1)
    self.assertAlmostEqual(o[0]['left_team'][1][0], -0.9 * factor, delta=0.2)
    env.close()

  def test_penalty(self):
    cfg = config.Config({
        'level': 'tests.penalty',
        'players': ['agent:left_players=1'],
    })
    env = football_env.FootballEnv(cfg)
    o, _ = env.reset()
    done = False
    while not done:
      o, _, done, _, _ = env.step([football_action_set.action_sliding])
    self.assertAlmostEqual(o[0]['ball'][0], -0.809, delta=0.01)
    self.assertAlmostEqual(o[0]['ball'][1], 0.0, delta=0.01)
    self.assertAlmostEqual(o[0]['right_team'][0][0], 1, delta=0.1)
    self.assertAlmostEqual(o[0]['right_team'][1][0], -0.75, delta=0.1)
    self.assertAlmostEqual(o[0]['left_team'][0][0], -0.95, delta=0.1)
    self.assertAlmostEqual(o[0]['left_team'][1][0], -0.70, delta=0.1)
    env.close()

  @parameterized.parameters((0, -1, True), (1, 1, True), (0, -1, False),
                            (1, 1, False))
  def test_keeper_ball(self, episode, factor, reverse):
    cfg = config.Config({
        'level': 'tests.keeper_test',
        'players': ['agent:left_players=1,right_players=1'],
        'episode_number': episode,
        'reverse_team_processing': reverse,
    })
    env = football_env.FootballEnv(cfg)
    o, _ = env.reset()
    done = False
    while not done:
      o, _, done, _, _ = env.step([football_action_set.action_right,
                                football_action_set.action_right])
    self.assertAlmostEqual(o[0]['ball'][0], -1.0 * factor, delta=0.1)
    self.assertAlmostEqual(o[0]['ball'][1], 0.0, delta=0.1)
    self.assertAlmostEqual(o[0]['right_team'][0][0], 1, delta=0.1)
    self.assertAlmostEqual(o[0]['right_team'][1][0], 0.4, delta=0.1)
    self.assertAlmostEqual(o[0]['left_team'][0][0], -0.9, delta=0.1)
    self.assertAlmostEqual(o[0]['left_team'][1][0], -0.33, delta=0.1)
    env.close()

  @parameterized.parameters((0, True), (1, True), (0, False), (1, False))
  def test_goal(self, episode, reverse):
    cfg = config.Config({
        'level': 'tests.goal_test',
        'players': ['agent:left_players=1,right_players=1'],
        'episode_number': episode,
        'reverse_team_processing': reverse,
    })
    env = football_env.FootballEnv(cfg)
    o, _ = env.reset()
    done = False
    while not done:
      o, _, done, _, _ = env.step(
          [football_action_set.action_right, football_action_set.action_right])
    self.assertAlmostEqual(o[0]['ball'][0], 0.0, delta=0.1)
    self.assertEqual(o[0]['score'][episode], 1)
    self.assertEqual(o[0]['score'][1 - episode], 0)
    env.close()

  @parameterized.parameters(range(1))
  @test_conditions.needs_display
  def test_render_state_equals_norender(self, seed):
    """Checks that rendering game state is the same as non-rendering."""
    cfg1 = config.Config({
        'level': 'tests.symmetric',
        'game_engine_random_seed': seed,
        'players': ['agent:left_players=1,right_players=1'],
        'reverse_team_processing': False,
    })
    cfg2 = config.Config({
        'level': 'tests.symmetric',
        'game_engine_random_seed': seed,
        'players': ['agent:left_players=1,right_players=1'],
        'reverse_team_processing': False,
    })
    random.seed(seed)
    action_cnt = len(football_action_set.get_action_set(cfg1))
    actions = [random.randint(0, action_cnt - 1) for _ in range(50)]
    queue1 = Queue()
    thread1 = threading.Thread(
        target=run_scenario, args=(cfg1, queue1, actions, False, False))
    thread1.start()
    queue2 = Queue()
    thread2 = threading.Thread(
        target=run_scenario, args=(cfg2, queue2, actions, True, False))
    thread2.start()
    while True:
      o1 = queue1.get()
      o2 = queue2.get()
      if not o1 or not o2:
        self.assertEqual(o1, o2)
        break
      self.compare_observations(o1, o2)
    thread1.join()
    thread2.join()

  def test_get_state_wrapper(self):
    env = gfootball.env.create_environment(
        stacked=True,
        env_name='academy_empty_goal',
        rewards='checkpoints,scoring')
    o, _ = env.reset()
    state = env.get_state()
    reward1 = 0
    hash1 = 0
    while reward1 < 0.9:
      o, r, _, _, _ = env.step(football_action_set.action_right)
      reward1 += float(r)
      hash1 = zlib.adler32(o, hash1)
    self.assertAlmostEqual(reward1, 0.9, delta=0.01)
    env.set_state(state)
    hash2 = 0
    reward2 = 0
    while reward2 < 0.9:
      o, r, _, _, _ = env.step(football_action_set.action_right)
      reward2 += float(r)
      hash2 = zlib.adler32(o, hash2)
    self.assertAlmostEqual(reward2, 0.9, delta=0.01)
    self.assertEqual(hash1, hash2)

  def test_restore_after_reset(self):
    cfg = config.Config({
        'level': '11_vs_11_competition',
    })
    env = football_env.FootballEnv(cfg)
    obs, _ = env.reset()
    state = env.get_state()
    env.reset()
    env.set_state(state)
    obs_ = env.observation()
    state_ = env.get_state()
    env.step(0)  # Test if can take step
    self.compare_observations(obs, obs_)
    self.assertEqual(state, state_)

  def test_set_state_with_incorrect_data(self):
    """Incorrect data raises a ValueError and does not change the game."""

    def make_env(level, players='agent:left_players=1'):
      env = football_env.FootballEnv(
          config.Config({'level': level, 'players': [players]}))
      env.reset(seed=1)
      return env

    env = make_env('academy_empty_goal_close')
    state = env.get_state()
    middle = len(state) // 2
    changed_byte = bytes([state[middle] ^ 1])
    for data in (b'', state[:20], state[:-1], state + b'x', state[1:],
                 b'\x01' * len(state),
                 state[:middle] + changed_byte + state[middle + 1:]):
      with self.assertRaises(ValueError):
        env.set_state(data)
      self.assertEqual(env.get_state(), state)

    for other in (make_env('11_vs_11_stochastic'),
                  make_env('academy_empty_goal_close',
                           'agent:left_players=2')):
      other_state = other.get_state()
      with self.assertRaisesRegex(ValueError, 'different scenario config'):
        other.set_state(state)
      self.assertEqual(other.get_state(), other_state)
      other.step(other.action_space.sample())
      other.close()
    env.close()

  def test_info_of_two_environments(self):
    """get_info() of the engine gives the data of its own game."""
    env1 = football_env.FootballEnv(
        config.Config({'level': 'academy_empty_goal_close'}))
    env2 = football_env.FootballEnv(
        config.Config({'level': 'academy_empty_goal'}))
    env1.reset(seed=1)
    expected = env1._env._env.get_info().ball_position[0]
    env2.reset(seed=1)
    self.assertNotEqual(env2._env._env.get_info().ball_position[0], expected)
    self.assertEqual(env1._env._env.get_info().ball_position[0], expected)
    env1.close()
    env2.close()

  def test_player_arrays(self):
    """The arrays of the engine have the values of the player objects."""
    env = football_env.FootballEnv(config.Config())
    env.reset(seed=1)
    for _ in range(30):
      env.step(football_action_set.action_builtin_ai)
    players = env._env._env.get_info().left_team
    arrays = players.to_arrays()
    expected = {
        'position': np.array([[p.position[0], p.position[1]] for p in players]),
        'direction': np.array(
            [[p.direction[0], p.direction[1]] for p in players]),
        'tired_factor': np.array([p.tired_factor for p in players]),
        'active': np.array([p.is_active for p in players]),
        'yellow_card': np.array([p.has_card for p in players]),
        'role': np.array([p.role for p in players]),
    }
    for key, value in expected.items():
      np.testing.assert_array_equal(arrays[key], value)
      self.assertEqual(arrays[key].dtype, value.dtype, key)
    self.assertEqual(
        arrays['designated_player'],
        [p.designated_player for p in players].index(True))
    env.close()

  def test_observation_is_a_copy(self):
    """A change of the observation does not change the environment."""
    env = football_env.FootballEnv(config.Config())
    observation, _ = env.reset(seed=1)
    expected = env._env._env.get_info().left_team[1].position[0]
    observation[0]['left_team'][:] = 7
    observation[0]['ball'][:] = 7
    self.assertEqual(env._env.observation()['left_team'][1][0], expected)
    first = env._env.observation()
    first['score'][0] = 5
    self.assertEqual(env._env.observation()['score'][0], 0)
    env.close()

  def test_second_agent_gets_a_free_player(self):
    """An agent gets a player if the closest one has the built-in AI.

    The engine gave no player to the second agent, and the action "switch"
    then stopped the process.
    """
    env = football_env.FootballEnv(config.Config({
        'level': '11_vs_11_stochastic',
        'players': ['agent:left_players=2'],
        'action_set': 'full',
    }))
    env.reset(seed=8)
    for _ in range(150):
      observation, _, done, _, _ = env.step([
          football_action_set.action_builtin_ai,
          football_action_set.action_switch])
      self.assertFalse(done)
      active = [int(o['active']) for o in observation]
      self.assertNotIn(-1, active)
      self.assertNotEqual(active[0], active[1])
    env.close()

  def test_switch_after_red_card(self):
    """There are more agents than players after a red card."""
    env = football_env.FootballEnv(config.Config({
        'level': '11_vs_11_stochastic',
        'players': ['agent:left_players=11,right_players=11'],
        'action_set': 'full',
    }))
    actions = (football_action_set.action_sliding,
               football_action_set.action_right,
               football_action_set.action_left,
               football_action_set.action_switch)
    generator = random.Random(13)
    env.reset(seed=13)
    for _ in range(1000):
      observation, _, _, _, _ = env.step(
          [generator.choice(actions) for _ in range(22)])
      players = int(observation[0]['left_team_active'].sum() +
                    observation[0]['right_team_active'].sum())
      if players < 22:
        break
    else:
      self.skipTest('no red card in this build')
    for _ in range(50):
      observation, _, _, _, _ = env.step(
          [football_action_set.action_switch] * 22)
    active = [int(o['active']) for o in observation]
    self.assertEqual(active.count(-1), 22 - players)
    env.close()

  @parameterized.parameters((False, False), (False, True), (True, False),
                            (True, True))
  def test_steps_after_set_state(self, order, other_order):
    """The steps after set_state() are equal to the steps after get_state().

    The order of the teams in the two environments can be different.
    """
    def make_env(reverse_team_processing):
      return football_env.FootballEnv(config.Config({
          'level': '5_vs_5',
          'players': ['agent:left_players=1'],
          'reverse_team_processing': reverse_team_processing,
      }))
    env = make_env(order)
    other = make_env(other_order)
    for seed in (2, 11):
      env.reset(seed=seed)
      generator = random.Random(seed)
      actions = [generator.randrange(19) for _ in range(120)]
      states = {}
      observations = []
      for i, action in enumerate(actions):
        if i % 10 == 9:
          states[i] = env.get_state()
        observations.append(env.step(action)[0])
      other.reset(seed=seed + 1)
      for i, state in states.items():
        other.set_state(state)
        self.assertEqual(other.get_state(), state)
        for k in range(i, min(i + 40, len(actions))):
          observation = other.step(actions[k])[0]
          self.compare_observations(observations[k], observation)
    env.close()
    other.close()

  @parameterized.parameters(('5_vs_5', 100), ('tests.offside_test', 30))
  def test_state_of_another_episode(self, level, steps):
    """set_state() restores the formation.

    The formation of these scenarios is different in each second episode. In
    offside_test, the players of the other team are "lazy" then.
    """
    env = football_env.FootballEnv(config.Config({'level': level}))
    env.reset(seed=9)
    state = env.get_state()
    generator = random.Random(9)
    actions = [generator.randrange(19) for _ in range(steps)]
    observations = [env.step(action)[0] for action in actions]
    env.reset()
    env.set_state(state)
    for observation, action in zip(observations, actions):
      self.compare_observations(observation, env.step(action)[0])
    env.close()

  def test_goalkeeper_is_not_the_first_player(self):
    """The engine calculated the roles in an infinite loop."""
    def build_scenario(builder):
      builder.config().game_duration = 100
      for team in (e_Team.e_Left, e_Team.e_Right):
        builder.SetTeam(team)
        builder.AddPlayer(-0.2, 0.1, e_PlayerRole.e_PlayerRole_CM)
        builder.AddPlayer(-1.0, 0.0, e_PlayerRole.e_PlayerRole_GK)

    name = 'gfootball.scenarios.test_goalkeeper'
    module = types.ModuleType(name)
    setattr(module, 'build_scenario', build_scenario)
    with mock.patch.dict(sys.modules, {name: module}):
      env = football_env.FootballEnv(
          config.Config({'level': 'test_goalkeeper'}))
      env.reset(seed=1)
      done = False
      while not done:
        _, _, done, _, _ = env.step(football_action_set.action_right)
      env.close()

  def test_restore_after_done(self):
    cfg = config.Config({
        'level': 'academy_empty_goal_close',
    })
    env = football_env.FootballEnv(cfg)
    env.reset()
    state = env.get_state()
    # Go right until reaching the goal.
    done = False
    while not done:
      _, _, done, _, _ = env.step(5)
    env.set_state(state)
    env.step(0)  # Test if can take step

  def test_first_step_ends_the_episode(self):
    """The first step after reset() and set_state() is the last step."""
    directory = tempfile.mkdtemp()
    self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
    env = football_env.FootballEnv(config.Config({
        'level': 'academy_empty_goal_close',
        'dump_full_episodes': True,
        'tracesdir': directory,
    }))
    env.reset(seed=1)
    done = False
    state = b''
    while not done:
      state = env.get_state()
      _, _, done, _, _ = env.step(football_action_set.action_right)
    env.reset(seed=1)
    env.set_state(state)
    _, _, done, _, info = env.step(football_action_set.action_right)
    self.assertTrue(done)
    dumps = {dump['name']: dump['dump'] for dump in info['dumps']}
    steps = script_helpers.ScriptHelpers().load_dump(dumps['episode_done'])
    self.assertLen(steps, 1)
    env.close()


if __name__ == '__main__':
  absltest.main(failfast=True)
