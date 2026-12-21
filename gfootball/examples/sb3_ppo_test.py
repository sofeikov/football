# coding=utf-8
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

"""Tests for the Stable-Baselines3 (PyTorch) training example and player.

These tests need the "examples" extra (stable-baselines3, torch).
"""

import os
import tempfile

from absl.testing import absltest
import gfootball.env as football_env
from gfootball.env import observation_preprocessing
from gfootball.env.players import sb3_ppo
from gfootball.examples import models
import gymnasium as gym
import numpy as np
from stable_baselines3 import PPO
import torch

LEVEL = 'academy_empty_goal_close'


def _train_tiny_model(path, policy='cnn', stacked=True):
  """Trains PPO for one very small epoch and saves a checkpoint."""
  env = football_env.create_environment(env_name=LEVEL, stacked=stacked)
  model = PPO('CnnPolicy', env, n_steps=16, batch_size=16, n_epochs=1,
              policy_kwargs=models.POLICY_KWARGS[policy], device='cpu')
  model.learn(total_timesteps=16)
  model.save(path)
  env.close()


class ImpalaCnnTest(absltest.TestCase):

  def test_output_shape(self):
    space = gym.spaces.Box(0, 255, shape=(16, 72, 96), dtype=np.uint8)
    for depths in [(16, 32, 32), (16, 32, 32, 32)]:
      net = models.ImpalaCNN(space, features_dim=256, depths=depths)
      out = net(torch.zeros((2, 16, 72, 96)))
      self.assertEqual((2, 256), tuple(out.shape))


class ObservationStackerTest(absltest.TestCase):

  def test_matches_env_frame_stack(self):
    """The player must build the same observation the policy trained on."""
    env = football_env.create_environment(env_name=LEVEL, stacked=True)
    stacker = sb3_ppo.ObservationStacker(4)
    obs, _ = env.reset()
    for _ in range(10):
      raw = env.unwrapped.observation()
      player_obs = stacker.get(observation_preprocessing.generate_smm(raw))
      np.testing.assert_array_equal(obs, player_obs[0])
      obs, _, terminated, truncated, _ = env.step(env.action_space.sample())
      if terminated or truncated:
        break
    env.close()


class Sb3PpoPlayerTest(absltest.TestCase):

  def _play_against_checkpoint(self, policy, stacked):
    with tempfile.TemporaryDirectory() as tmp:
      checkpoint = os.path.join(tmp, 'model.zip')
      _train_tiny_model(checkpoint, policy=policy, stacked=stacked)
      env = football_env.create_environment(
          env_name=LEVEL,
          extra_players=[
              'sb3_ppo:right_players=1,checkpoint={}'.format(checkpoint)])
      env.reset()
      for _ in range(20):
        _, _, terminated, truncated, _ = env.step(env.action_space.sample())
        if terminated or truncated:
          env.reset()
      env.close()

  def test_cnn_stacked(self):
    self._play_against_checkpoint('cnn', stacked=True)

  def test_gfootball_impala_cnn_not_stacked(self):
    self._play_against_checkpoint('gfootball_impala_cnn', stacked=False)

  def test_wrong_action_set_is_rejected(self):
    with tempfile.TemporaryDirectory() as tmp:
      checkpoint = os.path.join(tmp, 'model.zip')
      _train_tiny_model(checkpoint)
      player_config = {'left_players': 1, 'right_players': 0,
                       'checkpoint': checkpoint}
      with self.assertRaises(AssertionError):
        sb3_ppo.Player(player_config, {'action_set': 'full'})


class EvalClientTest(absltest.TestCase):

  def test_generate_actions(self):
    try:
      from gfootball.eval_server import example_client
    except ImportError as e:
      # The eval server client needs grpcio, which is not a dependency.
      self.skipTest('eval server client is not importable: {}'.format(e))
    with tempfile.TemporaryDirectory() as tmp:
      checkpoint = os.path.join(tmp, 'model.zip')
      _train_tiny_model(checkpoint)
      model = PPO.load(checkpoint, device='cpu')
      single = np.zeros((72, 96, 16), dtype=np.uint8)
      multi = np.zeros((4, 72, 96, 16), dtype=np.uint8)
      for obs, count in [(single, 1), (multi, 4)]:
        actions = example_client.generate_actions(obs, model)
        self.assertLen(actions, count)
        for action in actions:
          self.assertIsInstance(action, int)
          self.assertBetween(action, 0, example_client.NUM_ACTIONS - 1)


if __name__ == '__main__':
  absltest.main()
