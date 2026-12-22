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


"""Allows different types of players to play against each other."""

from typing import Any

import copy
import importlib
from absl import logging

from gfootball.env import config as cfg
from gfootball.env import constants
from gfootball.env import football_action_set
from gfootball.env import football_env_core
from gfootball.env import observation_rotation
import gymnasium as gym
import numpy as np


class FootballEnv(gym.Env):
  """Allows multiple players to play in the same environment."""

  # One step of the environment is 100 ms of game time.
  metadata = {'render_modes': ['human', 'rgb_array'], 'render_fps': 10}

  def __init__(self, config: cfg.Config, render_mode: str | None = None):
    if (render_mode is not None and
        render_mode not in self.metadata['render_modes']):
      raise ValueError(f'Unsupported render_mode: {render_mode!r}')
    self.render_mode = render_mode
    # True after reset() got a seed. From then on, self.np_random gives the
    # seed of the game engine for each episode.
    self._seeded_by_reset = False
    self._config = config
    player_config = {'index': 0}
    # There can be at most one agent at a time. We need to remember its
    # team and the index on the team to generate observations appropriately.
    self._agent = None
    self._agent_index = -1
    self._agent_left_position = -1
    self._agent_right_position = -1
    self._players = self._construct_players(config['players'], player_config)
    self._env = football_env_core.FootballEnvCore(self._config)
    self._num_actions = len(football_action_set.get_action_set(self._config))
    self._cached_observation = None

  # gym.Env declares action_space as an attribute that can be set. Here it is
  # a read-only property: the config gives the value.
  @property
  def action_space(self) -> gym.spaces.Space:  # ty: ignore[incompatible-property-override]
    if self._config.number_of_players_agent_controls() > 1:
      return gym.spaces.MultiDiscrete(
          [self._num_actions] * self._config.number_of_players_agent_controls())
    return gym.spaces.Discrete(self._num_actions)

  def _construct_players(self, definitions, config):
    result = []
    left_position = 0
    right_position = 0
    for definition in definitions:
      (name, d) = cfg.parse_player_definition(definition)
      config_name = f'player_{name}'
      if config_name in config:
        config[config_name] += 1
      else:
        config[config_name] = 0
      try:
        player_factory = importlib.import_module(
            f'gfootball.env.players.{name}')
      except ImportError as e:
        logging.error('Failed loading player "%s"', name)
        logging.error(e)
        if e.name == 'pygame':
          logging.error('The "%s" player needs pygame. Install it with: '
                        'uv pip install pygame', name)
        exit(1)
      player_config = copy.deepcopy(config)
      player_config.update(d)
      player = player_factory.Player(player_config, self._config)
      if name == 'agent':
        assert not self._agent, 'Only one \'agent\' player allowed'
        self._agent = player
        self._agent_index = len(result)
        self._agent_left_position = left_position
        self._agent_right_position = right_position
      result.append(player)
      left_position += player.num_controlled_left_players()
      right_position += player.num_controlled_right_players()
      config['index'] += 1
    return result

  def _convert_observations(self, original, player,
                            left_player_position, right_player_position):
    """Converts generic observations returned by the environment to
       the player specific observations.

    Args:
      original: original observations from the environment.
      player: player for which to generate observations.
      left_player_position: index into observation corresponding to the left
          player.
      right_player_position: index into observation corresponding to the right
          player.
    """
    observations = []
    # All players share one copy of the frame.
    frame = football_env_core.copy_value(original.get('frame'))
    for is_left in [True, False]:
      num_players = (player.num_controlled_left_players() if is_left
                     else player.num_controlled_right_players())
      if num_players == 0:
        continue
      adopted = original if is_left or player.can_play_right(
      ) else observation_rotation.flip_observation(original, self._config)
      prefix = 'left' if is_left or not player.can_play_right() else 'right'
      position = left_player_position if is_left else right_player_position
      for x in range(num_players):
        o = {}
        for v in constants.EXPOSED_OBSERVATIONS:
          o[v] = football_env_core.copy_value(adopted[v])
        assert (len(adopted[prefix + '_agent_controlled_player']) == len(
            adopted[prefix + '_agent_sticky_actions']))
        o['designated'] = adopted[prefix + '_team_designated_player']
        if position + x >= len(adopted[prefix + '_agent_controlled_player']):
          o['active'] = -1
          o['sticky_actions'] = []
        else:
          o['active'] = (
              adopted[prefix + '_agent_controlled_player'][position + x])
          o['sticky_actions'] = np.array(
              adopted[prefix + '_agent_sticky_actions'][position + x])
        # There is no frame for players on the right ATM.
        if is_left and frame is not None:
          o['frame'] = frame
        observations.append(o)
    return observations

  def _action_to_list(self, a):
    if isinstance(a, np.ndarray):
      return a.tolist()
    if not isinstance(a, list):
      return [a]
    return a

  def _get_actions(self):
    obs = self._env.shared_observation()
    left_actions = []
    right_actions = []
    left_player_position = 0
    right_player_position = 0
    for player in self._players:
      # The agent does not use the observations: step() gave it the actions.
      adopted_obs = [] if player is self._agent else (
          self._convert_observations(obs, player, left_player_position,
                                     right_player_position))
      left_player_position += player.num_controlled_left_players()
      right_player_position += player.num_controlled_right_players()
      a = self._action_to_list(player.take_action(adopted_obs))
      num_players = player.num_controlled_players()
      assert num_players == len(
          a), f'Player provided {len(a)} actions instead of {num_players}.'
      if not player.can_play_right():
        for x in range(player.num_controlled_right_players()):
          index = x + player.num_controlled_left_players()
          a[index] = observation_rotation.flip_single_action(
              a[index], self._config)
      left_actions.extend(a[:player.num_controlled_left_players()])
      right_actions.extend(a[player.num_controlled_left_players():])
    actions = left_actions + right_actions
    return actions

  def step(self, action: Any) -> tuple[Any, Any, bool, bool, dict[str, Any]]:
    action = self._action_to_list(action)
    if self._agent:
      self._agent.set_action(action)
    else:
      assert len(
          action
      ) == 0, f'step() received {len(action)} actions, but no agent is playing.'

    _, reward, done, info = self._env.step(self._get_actions())
    score_reward = reward
    if self._agent:
      reward = ([reward] * self._agent.num_controlled_left_players() +
                [-reward] * self._agent.num_controlled_right_players())
    self._cached_observation = None
    info['score_reward'] = score_reward
    # gym's `done` maps to gymnasium's `terminated`; the engine has no
    # time-limit truncation, so `truncated` is always False.
    return (self.observation(), np.array(reward, dtype=np.float32), done, False,
            info)

  def reset(self, *, seed: int | None = None,
            options: dict[str, Any] | None = None) -> tuple[Any, dict[str, Any]]:
    """Starts a new episode.

    Args:
      seed: seed of the random number generator of the environment. A call
        with a seed starts the same sequence of episodes in each environment
        with the same config: the game engine gets the seed of each episode
        from that generator, and the episode number starts again (some
        scenarios use it to select the team that kicks off). The order in
        which the engine processes the teams ('reverse_team_processing') is
        derived from the first engine seed, if the config does not set it.
        Without a seed
        in this call and in all calls before it, the engine seed comes from
        the `random` module. A 'game_engine_random_seed' value in the config
        has priority over this argument. Scenarios with
        `deterministic = True` do not use a seed.
      options: not used.
    """
    super().reset(seed=seed)
    if seed is not None:
      self._seeded_by_reset = True
      self._config.restart_episode_number()
    if self._seeded_by_reset:
      self._config.set_next_engine_seed(
          int(self.np_random.integers(0, 2000000000, endpoint=True)),
          starts_sequence=seed is not None)
    self._env.reset()
    for player in self._players:
      player.reset()
    self._cached_observation = None
    return self.observation(), {}

  def observation(self) -> Any:
    if not self._cached_observation:
      if self._agent:
        self._cached_observation = self._convert_observations(
            self._env.shared_observation(), self._agent,
            self._agent_left_position, self._agent_right_position)
      else:
        self._cached_observation = self._env.observation()
    return self._cached_observation

  def write_dump(self, name: str) -> Any:
    return self._env.write_dump(name)

  def close(self) -> None:
    self._env.close()

  def get_state(self, to_pickle: dict[str, Any] | None = None) -> bytes:
    return self._env.get_state({} if to_pickle is None else to_pickle)

  def set_state(self, state: bytes) -> dict[str, Any]:
    self._cached_observation = None
    return self._env.set_state(state)

  def tracker_setup(self, start: int, end: int) -> None:
    self._env.tracker_setup(start, end)

  def render(self, mode: str | None = None) -> np.ndarray | None:
    """Enables rendering and returns the current frame in 'rgb_array' mode.

    Args:
      mode: 'human' or 'rgb_array'. Default: the render_mode of the
        environment, or 'human' if the environment has no render_mode.

    Returns:
      The frame as an RGB array of shape (height, width, 3) and type uint8 in
      'rgb_array' mode, else None.
    """
    if mode is None:
      mode = self.render_mode or 'human'
    self._cached_observation = None
    result = self._env.render(mode=mode)
    return result if mode == 'rgb_array' else None

  def disable_render(self) -> None:
    self._cached_observation = None
    return self._env.disable_render()
