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

"""Trains a PPO agent on football_env with Stable-Baselines3 (PyTorch)."""

import functools
import os
import tempfile
import time
from typing import Any

from absl import app
from absl import flags
import gfootball.env as football_env
from gfootball.examples import models
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.logger import configure
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import SubprocVecEnv


FLAGS = flags.FLAGS

flags.DEFINE_string('level', 'academy_empty_goal_close',
                    'Defines type of problem being solved')
flags.DEFINE_enum('state', 'extracted_stacked', ['extracted',
                                                 'extracted_stacked'],
                  'Observation to be used for training.')
flags.DEFINE_enum('reward_experiment', 'scoring',
                  ['scoring', 'scoring,checkpoints'],
                  'Reward to be used for training.')
flags.DEFINE_enum('policy', 'cnn', sorted(models.POLICY_KWARGS),
                  'Policy architecture')
flags.DEFINE_integer('num_timesteps', int(2e6),
                     'Number of timesteps to run for.')
flags.DEFINE_integer('num_envs', 8,
                     'Number of environments to run in parallel.')
flags.DEFINE_integer('nsteps', 128, 'Number of environment steps per epoch; '
                     'batch size is nsteps * nenv')
flags.DEFINE_integer('noptepochs', 4, 'Number of updates per epoch.')
flags.DEFINE_integer('nminibatches', 8,
                     'Number of minibatches to split one epoch to.')
flags.DEFINE_integer('save_interval', 100,
                     'How frequently checkpoints are saved (in epochs). '
                     '0 disables checkpoints.')
flags.DEFINE_integer('seed', 0, 'Random seed.')
flags.DEFINE_float('lr', 0.00008, 'Learning rate')
flags.DEFINE_float('ent_coef', 0.01, 'Entropy coeficient')
flags.DEFINE_float('gamma', 0.993, 'Discount factor')
flags.DEFINE_float('cliprange', 0.27, 'Clip range')
flags.DEFINE_float('max_grad_norm', 0.5, 'Max gradient norm (clipping)')
flags.DEFINE_bool('render', False, 'If True, environment rendering is enabled.')
flags.DEFINE_bool('dump_full_episodes', False,
                  'If True, trace is dumped after every episode.')
flags.DEFINE_bool('dump_scores', False,
                  'If True, sampled traces after scoring are dumped.')
flags.DEFINE_string('load_path', None, 'Path to load initial checkpoint from.')
flags.DEFINE_string('logdir', None,
                    'Directory for logs, checkpoints and the final model. '
                    'A run overwrites the files of an earlier run in the same '
                    'directory. Default: a new directory in the system temp '
                    'directory, with the start time in its name.')
flags.DEFINE_string('device', 'auto',
                    'PyTorch device: auto, cpu, cuda, cuda:0, ...')


def create_single_football_env(iprocess, level, stacked, rewards, logdir,
                               dump_scores, dump_full_episodes, render):
  """Creates gfootball environment.

  SubprocVecEnv runs this function in a new process. absl flags are not parsed
  in that process, so all settings come in as arguments.
  """
  env = football_env.create_environment(
      env_name=level, stacked=stacked,
      rewards=rewards,
      logdir=logdir,
      write_goal_dumps=dump_scores and (iprocess == 0),
      write_full_episode_dumps=dump_full_episodes and (iprocess == 0),
      render=render and (iprocess == 0),
      dump_frequency=50 if render and iprocess == 0 else 0)
  env = Monitor(env, os.path.join(logdir, str(iprocess)))
  return env


def train(_):
  """Trains a PPO policy."""
  logdir = FLAGS.logdir or os.path.join(
      tempfile.gettempdir(),
      time.strftime('gfootball_ppo-%Y-%m-%d-%H-%M-%S'))
  os.makedirs(logdir, exist_ok=True)
  print(f'Log directory: {logdir}')
  vec_env = SubprocVecEnv([
      functools.partial(
          create_single_football_env, i,
          level=FLAGS.level,
          stacked=('stacked' in FLAGS.state),
          rewards=FLAGS.reward_experiment,
          logdir=logdir,
          dump_scores=FLAGS.dump_scores,
          dump_full_episodes=FLAGS.dump_full_episodes,
          render=FLAGS.render)
      for i in range(FLAGS.num_envs)
  ])

  ppo_kwargs: dict[str, Any] = dict(
      n_steps=FLAGS.nsteps,
      batch_size=FLAGS.nsteps * FLAGS.num_envs // FLAGS.nminibatches,
      n_epochs=FLAGS.noptepochs,
      max_grad_norm=FLAGS.max_grad_norm,
      gamma=FLAGS.gamma,
      ent_coef=FLAGS.ent_coef,
      # OpenAI Baselines ppo2 used 0.5 * (0.5 * squared error) as the value
      # loss. Stable-Baselines3 uses vf_coef * squared error, so 0.25 gives the
      # same weight. Baselines also clipped the value update; this is not done
      # here.
      vf_coef=0.25,
      learning_rate=FLAGS.lr,
      clip_range=FLAGS.cliprange,
      seed=FLAGS.seed,
      device=FLAGS.device)
  if FLAGS.load_path:
    # The network architecture comes from the checkpoint; --policy is ignored.
    model = PPO.load(FLAGS.load_path, env=vec_env, **ppo_kwargs)
  else:
    model = PPO('CnnPolicy', vec_env,
                policy_kwargs=models.POLICY_KWARGS[FLAGS.policy],
                **ppo_kwargs)
  model.set_logger(configure(logdir, ['stdout', 'csv']))

  # CheckpointCallback counts calls; there is one call per step of the
  # vectorized environment, so one epoch is `nsteps` calls.
  checkpoint_callback = None
  if FLAGS.save_interval > 0:
    checkpoint_callback = CheckpointCallback(
        save_freq=FLAGS.save_interval * FLAGS.nsteps,
        save_path=os.path.join(logdir, 'checkpoints'),
        name_prefix='ppo')
  model.learn(total_timesteps=FLAGS.num_timesteps,
              callback=checkpoint_callback,
              log_interval=1)
  final_model_path = os.path.join(logdir, 'final_model')
  model.save(final_model_path)
  print(f'Saved the final model to {final_model_path}.zip')
  vec_env.close()


if __name__ == '__main__':
  app.run(train)
