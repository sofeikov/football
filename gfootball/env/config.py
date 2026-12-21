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


"""Config loader."""

import copy
import tempfile
import os
import platform
from typing import Any

from absl import flags


FLAGS = flags.FLAGS

def parse_player_definition(definition):
  """Parses player definition.

  An example of player definition is: "agent:players=4" or "replay:path=...".

  Args:
    definition: a string defining a player

  Returns:
    A tuple (name, dict).
  """
  name = definition
  d = {'left_players': 0,
       'right_players': 0}
  if ':' in definition:
    # Windows requires special handling of replays, because path may contain ':'
    if platform.system() == 'Windows' and definition.startswith('replay:') \
        and len(definition.split(':')) > 2:
      (name, params) = 'replay', definition.split('replay:')[-1]
    else:
      (name, params) = definition.split(':')
    for param in params.split(','):
      (key, value) = param.split('=')
      d[key] = value
  if d['left_players'] == 0 and d['right_players'] == 0:
    d['left_players'] = 1
  return name, d


def count_players(definition):
  """Returns a number of players given a definition."""
  _, player_definition = parse_player_definition(definition)
  return (int(player_definition['left_players']) +
          int(player_definition['right_players']))


def count_left_players(definition):
  """Returns a number of left players given a definition."""
  return int(parse_player_definition(definition)[1]['left_players'])


def count_right_players(definition):
  """Returns a number of players given a definition."""
  return int(parse_player_definition(definition)[1]['right_players'])


def get_agent_number_of_players(players):
  """Returns a total number of players controlled by an agent."""
  return sum([count_players(player) for player in players
              if player.startswith('agent')])


class Config:

  def __init__(self, values=None):
    self._values: dict[str, Any] = {
        'action_set': 'default',
        'custom_display_stats': None,
        'display_game_stats': True,
        'dump_full_episodes': False,
        'dump_scores': False,
        'players': ['agent:left_players=1'],
        'level': '11_vs_11_stochastic',
        'physics_steps_per_frame': 10,
        'render_resolution_x': 1280,
        'real_time': False,
        'tracesdir': os.path.join(tempfile.gettempdir(), 'dumps'),
        'video_format': 'avi',
        'video_quality_level': 0,  # 0 - low, 1 - medium, 2 - high
        'write_video': False
    }
    self._values['render_resolution_y'] = int(
        0.5625 * self._values['render_resolution_x'])
    if values:
      self._values.update(values)
    # Seed of the game engine for the next episode. FootballEnv.reset() sets
    # it after a call with a seed. None: the scenario builder draws the seed
    # from the `random` module.
    self._next_engine_seed = None
    # True if the next episode is the first one after reset(seed=...).
    self._next_seed_starts_sequence = False
    # True if the scenario builder derived 'reverse_team_processing' from an
    # engine seed, that is, the caller did not set it.
    self.derived_reverse_team_processing = False
    self.NewScenario()
    # The episode number of a new environment. Some scenarios use the episode
    # number, for example to select the team that kicks off.
    self._first_episode_number = self._values['episode_number']

  def restart_episode_number(self):
    """Sets the episode number to its value in a new environment."""
    self._values['episode_number'] = self._first_episode_number

  def set_next_engine_seed(self, seed, starts_sequence=False):
    """Sets the seed of the game engine for the next episode only.

    Args:
      seed: the engine seed.
      starts_sequence: True if the episode is the first one after
        reset(seed=...). The scenario builder then derives
        'reverse_team_processing' from this seed again.
    """
    self._next_engine_seed = seed
    self._next_seed_starts_sequence = starts_sequence

  def take_next_engine_seed(self):
    """Returns (seed, starts_sequence) from set_next_engine_seed and clears it.

    The seed is None if set_next_engine_seed was not called.
    """
    result = (self._next_engine_seed, self._next_seed_starts_sequence)
    self._next_engine_seed = None
    self._next_seed_starts_sequence = False
    return result

  def set_derived_reverse_team_processing(self, value):
    """Sets 'reverse_team_processing' to a value derived from an engine seed.

    The value stays for the next episodes, and for an engine that
    FootballEnvCore.render() builds in the middle of an episode.
    """
    self._values['reverse_team_processing'] = value
    self.derived_reverse_team_processing = True

  def number_of_left_players(self):
    return sum([count_left_players(player)
                for player in self._values['players']])

  def number_of_right_players(self):
    return sum([count_right_players(player)
                for player in self._values['players']])

  def number_of_players_agent_controls(self):
    return get_agent_number_of_players(self._values['players'])

  def __eq__(self, other):
    assert isinstance(other, self.__class__)
    return self._values == other._values and self._scenario_values == other._scenario_values

  def __ne__(self, other):
    return not self.__eq__(other)

  def __getitem__(self, key):
    if key in self._scenario_values:
      return self._scenario_values[key]
    return self._values[key]

  def __setitem__(self, key, value):
    if key == 'reverse_team_processing':
      # The caller set the value: the scenario builder must not replace it.
      self.derived_reverse_team_processing = False
    self._values[key] = value

  def __contains__(self, key):
    return key in self._scenario_values or key in self._values

  def get_dictionary(self):
    cfg = copy.deepcopy(self._values)
    cfg.update(self._scenario_values)
    return cfg

  def set_scenario_value(self, key, value):
    """Override value of specific config key for a single episode."""
    self._scenario_values[key] = value

  def serialize(self):
    return self._values

  def update(self, config):
    if 'reverse_team_processing' in config:
      self.derived_reverse_team_processing = False
    self._values.update(config)

  def ScenarioConfig(self):
    return self._scenario_cfg

  def NewScenario(self, inc = 1):
    if 'episode_number' not in self._values:
      self._values['episode_number'] = 0
    self._values['episode_number'] += inc
    self._scenario_values = {}
    from gfootball.env import scenario_builder
    self._scenario_cfg = scenario_builder.Scenario(self).ScenarioConfig()
