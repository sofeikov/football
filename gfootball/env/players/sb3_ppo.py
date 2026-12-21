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

r"""Player from a PPO checkpoint trained with Stable-Baselines3 (PyTorch).

Example usage with play_game script:
python3 -m gfootball.play_game \
    --players "sb3_ppo:left_players=1,checkpoint=$YOUR_PATH"

$YOUR_PATH is a .zip checkpoint written by gfootball.examples.run_ppo. The
network architecture and the frame stacking are read from the checkpoint.

Optional parameters:
  deterministic=true - take the most probable action (default: sample).
  device=cuda - PyTorch device to run the policy on (default: cpu).

A player definition is split at ':' and ',', so the checkpoint path and the
device name must not contain these characters.
"""

from gfootball.env import football_action_set
from gfootball.env import observation_preprocessing
from gfootball.env import player_base
import gymnasium as gym
import numpy as np
from stable_baselines3 import PPO


class Player(player_base.PlayerBase):
  """An agent loaded from a Stable-Baselines3 PPO checkpoint."""

  def __init__(self, player_config, env_config):
    player_base.PlayerBase.__init__(self, player_config)

    self._action_set = (env_config['action_set']
                        if 'action_set' in env_config else 'default')
    self._deterministic = (
        str(player_config.get('deterministic', 'false')).lower() == 'true')
    self._model = PPO.load(player_config['checkpoint'],
                           device=player_config.get('device', 'cpu'))

    num_actions = len(football_action_set.action_set_dict[self._action_set])
    action_space = self._model.action_space
    assert isinstance(action_space, gym.spaces.Discrete), (
        f'Checkpoint has the action space {action_space}; the player needs '
        'a Discrete action space (one controlled player)')
    assert action_space.n == num_actions, (
        f'Checkpoint has {action_space.n} actions, but action '
        f'set "{self._action_set}" has {num_actions}')
    # The observation is a stack of SMM frames. Stable-Baselines3 stores the
    # shape as (channels, height, width); the channel axis is the smallest.
    smm_layers = len(observation_preprocessing.get_smm_layers(None))
    observation_shape = self._model.observation_space.shape
    assert observation_shape is not None
    channels = min(observation_shape)
    assert channels % smm_layers == 0, (
        'Checkpoint was not trained on the "extracted" (SMM) representation')
    self._stacker = ObservationStacker(channels // smm_layers)

  def take_action(self, observation):
    assert len(observation) == 1, 'Multiple players control is not supported'

    observation = observation_preprocessing.generate_smm(observation)
    observation = self._stacker.get(observation)
    action, _ = self._model.predict(observation,
                                    deterministic=self._deterministic)
    actions = [
        football_action_set.action_set_dict[self._action_set][int(action[0])]
    ]
    return actions

  def reset(self):
    self._stacker.reset()


class ObservationStacker:
  """Utility class that produces stacked observations."""

  def __init__(self, stacking):
    self._stacking = stacking
    self._data = []

  def get(self, observation):
    if self._data:
      self._data.append(observation)
      self._data = self._data[-self._stacking:]
    else:
      self._data = [observation] * self._stacking
    return np.concatenate(self._data, axis=-1)

  def reset(self):
    self._data = []
