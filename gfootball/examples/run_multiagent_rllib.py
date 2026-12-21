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


"""Multi-agent PPO training of GFootball with Ray RLlib.

Each controlled player is one RLlib agent. The agents are mapped to
`--num-policies` policies (RLModules), which train at the same time.

The example needs Ray RLlib and PyTorch. Ray RLlib is not a dependency of the
package, and PyTorch is only in the `examples` extra. The example was tested
with Ray 2.61.0:
  uv pip install torch "ray[rllib]==2.61.0"

Quick check on a CPU (2 iterations):
  python3 -m gfootball.examples.run_multiagent_rllib --num-iters=2 \\
      --num-env-runners=1 --train-batch-size=400
"""

import argparse
import os
import tempfile

import gfootball.env as football_env
import gymnasium as gym
import numpy as np
from ray.rllib.algorithms.ppo import PPOConfig
from ray.rllib.core.rl_module.default_model_config import DefaultModelConfig
from ray.rllib.env.multi_agent_env import MultiAgentEnv
from ray.tune.registry import register_env

ENV_NAME = 'gfootball'


def create_parser():
  parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
  parser.add_argument('--num-agents', type=int, default=3,
                      help='Number of players of the left team that the '
                      'agents control.')
  parser.add_argument('--num-policies', type=int, default=3,
                      help='Number of policies. Agent N uses the policy '
                      'N modulo this number.')
  parser.add_argument('--num-iters', type=int, default=100000,
                      help='Number of training iterations.')
  parser.add_argument('--num-env-runners', type=int, default=10,
                      help='Number of processes that collect samples. 0: the '
                      'main process collects them.')
  parser.add_argument('--num-gpus', type=float, default=0,
                      help='Number of GPUs for the learner.')
  parser.add_argument('--train-batch-size', type=int, default=2000,
                      help='Number of environment steps for each iteration.')
  parser.add_argument('--checkpoint-freq', type=int, default=50,
                      help='Save a checkpoint each time this number of '
                      'iterations is complete. 0: only at the end.')
  parser.add_argument('--checkpoint-dir',
                      default=os.path.join(tempfile.gettempdir(),
                                           'gfootball_rllib'),
                      help='Directory for the checkpoints. Each checkpoint '
                      'gets a subdirectory iteration_N.')
  return parser


class RllibGFootball(MultiAgentEnv):
  """A wrapper that makes GFootball an RLlib multi-agent environment."""

  def __init__(self, num_agents):
    super().__init__()
    self.env = football_env.create_environment(
        env_name='test_example_multiagent', stacked=False,
        write_goal_dumps=False, write_full_episode_dumps=False, render=False,
        dump_frequency=0,
        number_of_left_players_agent_controls=num_agents,
        channel_dimensions=(42, 42))
    self.agents = [f'agent_{x}' for x in range(num_agents)]
    self.possible_agents = list(self.agents)
    env_action_space = self.env.action_space
    env_observation_shape = self.env.observation_space.shape
    assert env_observation_shape is not None
    if num_agents > 1:
      # The environment has one array of observations and one array of
      # actions for all players. Each agent gets one row.
      assert isinstance(env_action_space, gym.spaces.MultiDiscrete)
      action_space = gym.spaces.Discrete(env_action_space.nvec[0])
      shape = env_observation_shape[1:]
    else:
      action_space = env_action_space
      shape = env_observation_shape
    # The minimap (SMM) observation has the values 0 and 255 (uint8). The
    # default RLlib network needs float32, so the wrapper gives 0.0 to 1.0.
    observation_space = gym.spaces.Box(
        low=0.0, high=1.0, shape=shape, dtype=np.float32)
    self.action_spaces = {agent: action_space for agent in self.agents}
    self.observation_spaces = {
        agent: observation_space for agent in self.agents}

  def _per_agent(self, values):
    """Splits the values of the environment into one value for each agent."""
    if len(self.agents) == 1:
      return {self.agents[0]: values}
    return {agent: values[pos] for pos, agent in enumerate(self.agents)}

  def _observation(self, observation):
    return self._per_agent(observation.astype(np.float32) / 255.0)

  def reset(self, *, seed=None, options=None):
    observation, info = self.env.reset(seed=seed, options=options)
    return (self._observation(observation),
            {agent: info for agent in self.agents})

  def step(self, action_dict):
    actions = [action_dict[agent] for agent in self.agents]
    if len(self.agents) == 1:
      actions = actions[0]
    observation, reward, terminated, truncated, info = self.env.step(actions)
    rewards = {agent: float(value)
               for agent, value in self._per_agent(reward).items()}
    # All agents stop at the same time, so only "__all__" is necessary.
    return (self._observation(observation), rewards,
            {'__all__': terminated}, {'__all__': truncated},
            {agent: info for agent in self.agents})

  def close(self):
    self.env.close()


def policy_mapping_fn(num_policies):
  """Returns the function that maps an agent to its policy."""

  def mapping(agent_id, episode=None, **kwargs):
    del episode, kwargs
    return f'policy_{int(agent_id[len("agent_"):]) % num_policies}'

  return mapping


def build_config(args):
  """Returns the PPO configuration for the arguments."""
  register_env(ENV_NAME, lambda _: RllibGFootball(args.num_agents))
  return (
      PPOConfig()
      .environment(ENV_NAME)
      .env_runners(num_env_runners=args.num_env_runners,
                   num_envs_per_env_runner=1)
      .learners(num_gpus_per_learner=args.num_gpus)
      .training(
          lr=2.5e-4,
          lambda_=0.95,
          kl_coeff=0.2,
          vf_clip_param=10.0,
          entropy_coeff=0.01,
          train_batch_size_per_learner=args.train_batch_size,
          minibatch_size=min(500, args.train_batch_size),
          num_epochs=10)
      .rl_module(model_config=DefaultModelConfig(vf_share_layers=True))
      .multi_agent(
          policies={f'policy_{i}' for i in range(args.num_policies)},
          policy_mapping_fn=policy_mapping_fn(args.num_policies))
  )


def train(args):
  """Trains. Returns the path of the last checkpoint and the last result."""
  # RLlib accepts only an absolute path or a URI for a checkpoint.
  checkpoint_dir = os.path.abspath(os.path.expanduser(args.checkpoint_dir))
  algo = build_config(args).build_algo()
  checkpoint = None
  result = None
  steps_before = 0
  try:
    for iteration in range(1, args.num_iters + 1):
      result = algo.train()
      steps = int(result.get('num_env_steps_sampled_lifetime', 0))
      if steps <= steps_before:
        # RLlib continues when the processes that collect samples fail.
        raise RuntimeError(
            f'Iteration {iteration} collected no environment steps. Look '
            'for the errors of the env runners in the output above.')
      steps_before = steps
      mean_return = result.get('env_runners', {}).get('episode_return_mean')
      print(f'iteration {iteration}: {steps} environment steps, '
            f'mean episode return {mean_return}', flush=True)
      if (iteration == args.num_iters or
          (args.checkpoint_freq and iteration % args.checkpoint_freq == 0)):
        checkpoint = algo.save_to_path(
            os.path.join(checkpoint_dir, f'iteration_{iteration:06d}'))
        print(f'Saved a checkpoint to {checkpoint}', flush=True)
  finally:
    algo.stop()
  return checkpoint, result


if __name__ == '__main__':
  train(create_parser().parse_args())
