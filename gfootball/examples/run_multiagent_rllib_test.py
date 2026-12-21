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


"""Tests of the multi-agent RLlib example.

These tests need Ray RLlib and PyTorch. The package does not install them by
default: see "Train more than one agent" in README.md.
"""

import os
import tempfile
import unittest

from absl.testing import absltest
from absl.testing import parameterized
import numpy as np

try:
  import ray
  import torch  # noqa: F401
except ImportError as e:
  # pytest reports the tests of this file as skipped.
  raise unittest.SkipTest(f'Ray RLlib or PyTorch is not installed: {e}') from e

from gfootball.examples import run_multiagent_rllib


class RllibGFootballTest(parameterized.TestCase):

  @parameterized.parameters(1, 3)
  def test_environment_api(self, num_agents):
    env = run_multiagent_rllib.RllibGFootball(num_agents)
    agents = [f'agent_{x}' for x in range(num_agents)]
    self.assertEqual(env.agents, agents)
    self.assertEqual(env.possible_agents, agents)
    observations, infos = env.reset(seed=1)
    self.assertCountEqual(observations, agents)
    self.assertCountEqual(infos, agents)
    for _ in range(3):
      for agent in agents:
        space = env.get_observation_space(agent)
        self.assertEqual(space.shape, (42, 42, 4))
        self.assertEqual(observations[agent].dtype, np.float32)
        self.assertTrue(space.contains(observations[agent]))
      actions = {agent: env.get_action_space(agent).sample()
                 for agent in agents}
      observations, rewards, terminateds, truncateds, infos = env.step(actions)
      self.assertCountEqual(observations, agents)
      self.assertCountEqual(rewards, agents)
      for reward in rewards.values():
        self.assertIsInstance(reward, float)
      self.assertEqual(terminateds, {'__all__': False})
      self.assertEqual(truncateds, {'__all__': False})
    env.close()

  def test_episode_end(self):
    """The episode of the scenario ends, and all agents stop together."""
    env = run_multiagent_rllib.RllibGFootball(2)
    env.reset()
    for _ in range(1000):
      _, _, terminateds, truncateds, _ = env.step({'agent_0': 0, 'agent_1': 0})
      if terminateds['__all__'] or truncateds['__all__']:
        break
    self.assertTrue(terminateds['__all__'] or truncateds['__all__'])
    env.close()

  def test_policy_mapping(self):
    mapping = run_multiagent_rllib.policy_mapping_fn(2)
    self.assertEqual(
        [mapping(f'agent_{x}', None) for x in range(4)],
        ['policy_0', 'policy_1', 'policy_0', 'policy_1'])


class TrainTest(absltest.TestCase):

  @classmethod
  def tearDownClass(cls):
    super().tearDownClass()
    ray.shutdown()

  def test_train(self):
    """Two training iterations collect samples and write two checkpoints."""
    with tempfile.TemporaryDirectory() as tmp:
      # A relative path: RLlib itself accepts only an absolute path.
      relative = os.path.relpath(os.path.join(tmp, 'checkpoints'))
      self.assertFalse(os.path.isabs(relative))
      args = run_multiagent_rllib.create_parser().parse_args([
          '--num-agents=2', '--num-policies=2', '--num-iters=2',
          '--num-env-runners=0', '--train-batch-size=200',
          '--checkpoint-freq=1', f'--checkpoint-dir={relative}',
      ])
      checkpoint, result = run_multiagent_rllib.train(args)
      self.assertGreaterEqual(result['num_env_steps_sampled_lifetime'], 400)
      for policy in ('policy_0', 'policy_1'):
        self.assertIn(policy, result['learners'])
      self.assertEqual(
          ['iteration_000001', 'iteration_000002'],
          sorted(os.listdir(os.path.join(tmp, 'checkpoints'))))
      self.assertEqual(
          os.path.join(tmp, 'checkpoints', 'iteration_000002'), checkpoint)
      self.assertTrue(os.listdir(checkpoint))

  def test_help_has_a_description(self):
    self.assertIn('Multi-agent PPO training',
                  run_multiagent_rllib.create_parser().format_help())


if __name__ == '__main__':
  absltest.main()
