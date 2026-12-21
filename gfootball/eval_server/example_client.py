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

"""Example football client.

It creates remote football game with given credentials and plays a few games.
"""

import random

from absl import app
from absl import flags
from absl import logging
import gfootball.env as football_env
from gfootball.env import football_action_set
import grpc
import numpy as np

FLAGS = flags.FLAGS
flags.DEFINE_string('username', None, 'Username to use')
flags.mark_flag_as_required('username')
flags.DEFINE_string('token', None, 'Token to use.')
flags.DEFINE_integer('how_many', 1000, 'How many games to play')
flags.DEFINE_bool('render', False, 'Whether to render a game.')
flags.DEFINE_string('track', '', 'Name of the competition track.')
flags.DEFINE_string('model_name', '',
                    'A model identifier to be displayed on the leaderboard.')
flags.DEFINE_string('inference_model', '',
                    'A path to a Stable-Baselines3 PPO checkpoint (.zip), '
                    'trained on the stacked "extracted" representation. '
                    'Empty for random actions')

NUM_ACTIONS = len(football_action_set.action_set_dict['default'])


def random_actions(obs):
  num_players = 1 if len(obs.shape) == 3 else obs.shape[0]
  a = []
  for _ in range(num_players):
    a.append(random.randint(0, NUM_ACTIONS - 1))
  return a


def generate_actions(obs, model):
  # Single agent case
  if len(obs.shape) == 3:
    obs = obs[np.newaxis]
  # Multiagent -> first dimension is a number of agents you control.
  actions, _ = model.predict(obs)
  return [int(a) for a in actions]


def get_inference_model(inference_model):
  if not inference_model or FLAGS.username == 'random':
    return random_actions
  # Imported here, because random play does not need PyTorch.
  from stable_baselines3 import PPO
  model = PPO.load(inference_model, device='cpu')
  return lambda obs: generate_actions(obs, model)


def main(unused_argv):
  model = get_inference_model(FLAGS.inference_model)
  env = football_env.create_remote_environment(
      FLAGS.username, FLAGS.token, FLAGS.model_name, track=FLAGS.track,
      representation='extracted', stacked=True,
      include_rendering=FLAGS.render)
  for _ in range(FLAGS.how_many):
    ob, _ = env.reset()
    cnt = 1
    done = False
    while not done:
      try:
        action = model(ob)
        ob, rew, done, _, _ = env.step(action)
        logging.info('Playing the game, step %d, action %s, rew %s, done %d',
                     cnt, action, rew, done)
        cnt += 1
      except grpc.RpcError as e:
        print(e)
        break
    print('=' * 50)


if __name__ == '__main__':
  app.run(main)
